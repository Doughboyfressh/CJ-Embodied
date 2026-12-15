"""The host stores one history even if a reply is lost or two callers race."""

from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest
from unittest.mock import Mock, patch

from cj.journal import Journal


def apply(events, request):
    return {"seen": len(events), "input": request}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode("ascii")


class JournalTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name)
        self.path = self.home / "life.json"
        self.log = Journal(self.path)

    def test_read_only_and_reopen(self):
        path = self.home / "future" / "life.json"
        self.assertEqual(Journal(path).read(), [])
        self.assertFalse(path.parent.exists())
        first = self.log.append({"message": "café"}, apply, expected=0)
        second = self.log.append({"signal": [True, 0, None]}, apply, expected=1)
        self.assertEqual(first["seq"], 1)
        self.assertEqual(second["prev"], first["hash"])
        self.assertEqual(second["result"]["seen"], 1)
        self.assertEqual(Journal(self.path).read(), [first, second])
        self.assertEqual(self.path.read_bytes(), canonical([first, second]) + b"\n")
        self.assertEqual(self.path.stat().st_mode & 0o077, 0)

    def test_identical_retry_precedes_revision_check(self):
        first = self.log.append({"a": 1, "b": False}, apply, op="grip", expected=0)
        self.log.append({}, apply)
        never = Mock(side_effect=AssertionError("Unexpected second action"))
        self.assertEqual(self.log.append({"b": False, "a": 1}, never,
                                         expected=0, op="grip"), first)
        for op, req, revision in [("grip", {"a": True, "b": False}, 2),
                                  ("open", {}, 1), (None, {}, True)]:
            with self.assertRaises(ValueError):
                self.log.append(req, never, op=op, expected=revision)
        self.assertEqual(len(self.log.read()), 2)

    def test_bad_types_do_not_publish(self):
        deep = {}
        for _ in range(520):
            deep = {"x": deep}
        for request in (None, [], deep, {1: "bad"}, {"x": (1, 2)}, {"x": 2**63},
                        {"x": float("nan")}, {"x": 1.0}, {"x": "\ud800"}):
            with self.assertRaises(ValueError):
                self.log.append(request, apply)
        for op in ("", 1, False):
            with self.assertRaises(ValueError):
                self.log.append({}, apply, op=op)
        with self.assertRaises(ValueError):
            self.log.append({}, lambda *_: [])
        self.assertFalse(self.path.exists())

    def test_tamper_and_noncanonical_forms(self):
        first = self.log.append({"a": 1}, apply, op="a")
        second = self.log.append({"a": 2}, apply, op="b")
        raw = self.path.read_bytes()
        invalid = [b"", b"[]\n", b"}\n", b"\xff", raw[:-1], raw + b" ",
                   raw.replace(b'"a":1', b'"a":3'),
                   raw.replace(b'"seq":1', b'"seq":1,"seq":1')]
        # A digest alone is insufficient. Verify links, types and uniqueness.
        boolean_seq = dict(first, seq=True)
        del boolean_seq["hash"]
        boolean_seq["hash"] = hashlib.sha256(canonical(boolean_seq)).hexdigest()
        invalid.append(canonical([boolean_seq]) + b"\n")
        for change in ({"seq": 3}, {"op": "a"}, {"prev": "0" * 64},
                       {"extra": 3}, {"request": []}, {"result": 7}):
            modified = dict(second, **change)
            del modified["hash"]
            modified["hash"] = hashlib.sha256(canonical(modified)).hexdigest()
            invalid.append(canonical([first, modified]) + b"\n")
        for data in invalid:
            self.path.write_bytes(data)
            with self.assertRaises(ValueError):
                self.log.read()
            with self.assertRaises(ValueError):
                self.log.append({"a": 1}, apply, op="a")
            self.assertEqual(self.path.read_bytes(), data)

    def test_reject_nonregular_paths(self):
        self.log.append({}, apply)
        linked = self.home / "linked"
        os.link(self.path, linked)
        symlink = self.home / "alias"
        symlink.symlink_to(self.path)
        pipe = self.home / "pipe"
        os.mkfifo(pipe)
        for path in (self.home, linked, symlink, pipe):
            with self.assertRaises(ValueError):
                Journal(path).read()
            with self.assertRaises(ValueError):
                Journal(path).append({}, apply)
        linked.unlink()
        self.assertEqual(len(self.log.read()), 1)

    def test_interrupted_publication_and_lost_ack(self):
        first = self.log.append({}, apply)
        with patch("cj.journal.os.replace", side_effect=OSError("interrupted")):
            with self.assertRaises(OSError):
                self.log.append({}, apply, op="move")
        self.assertEqual(self.log.read(), [first])
        self.assertEqual(list(self.home.iterdir()), [self.path])
        with patch("cj.journal.os.fsync", side_effect=[None, OSError("lost ack")]):
            with self.assertRaises(OSError):
                self.log.append({}, apply, op="move", expected=1)
        retry = Journal(self.path).append({}, apply, op="move", expected=1)
        self.assertEqual(self.log.read(), [first, retry])
        self.assertEqual(retry["seq"], 2)

    def test_competing_writers(self):
        start = Barrier(6)

        def write(i):
            start.wait(timeout=10)
            try:
                return Journal(self.path).append({"i": i}, apply, expected=0)
            except ValueError as exc:
                if "Stale revision" not in str(exc):
                    raise
                return None

        with ThreadPoolExecutor(6) as workers:
            results = list(workers.map(write, range(6)))
        winners = [r for r in results if r is not None]
        self.assertEqual(len(winners), 1)
        self.assertEqual(self.log.read(), winners)

    def test_concurrent_retry_runs_transition_once(self):
        transition = Mock(side_effect=apply)
        start = Barrier(5)

        def write(_):
            start.wait(timeout=10)
            return Journal(self.path).append({}, transition, op="one", expected=0)

        with ThreadPoolExecutor(5) as workers:
            receipts = list(workers.map(write, range(5)))
        transition.assert_called_once()
        self.assertEqual(receipts, self.log.read() * 5)


if __name__ == "__main__":
    unittest.main()
