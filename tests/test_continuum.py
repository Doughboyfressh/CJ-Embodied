"""Storage invariants independent of the transition being learned."""

from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
import os
from pathlib import Path
import stat
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cj import continuum as log


BIRTH = {"kind": "birth", "seed": 7}
MOVE = {"kind": "act", "motor": "a"}


def transition(events, request):
    prior = events[-1]["result"]["time"] if events else -1
    return {"time": prior + 1, "kind": request["kind"]}


class Continuum(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "life.json"

    def save(self, op, request=MOVE, **options):
        return log.append(self.path, request, op, transition, **options)

    def start(self):
        return self.save("start", BIRTH, expected=0)

    def test_birth_snapshot_and_retry(self):
        with self.assertRaises(ValueError):
            self.save("early")
        self.assertFalse(self.path.exists())
        _, first, duplicate = self.start()
        self.assertFalse(duplicate)
        self.assertEqual(first["prev"], log.GENESIS)
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        events, second, _ = self.save("motor", expected=1)
        self.assertEqual(second["prev"], first["hash"])
        self.assertEqual(log.read(self.path), events)
        log.verify(events, transition)
        raw = self.path.read_bytes()
        events[0]["request"]["seed"] = 0
        self.assertEqual(log.read(self.path)[0]["request"]["seed"], 7)
        latest, retried, duplicate = self.save("start", dict(seed=7, kind="birth"), expected=0)
        self.assertTrue(duplicate)
        self.assertEqual((retried, len(latest)), (latest[0], 2))
        for op, request, expected in [("new", BIRTH, 2), ("motor", BIRTH, 2), ("new", MOVE, 1)]:
            with self.assertRaises(ValueError):
                self.save(op, request, expected=expected)
        self.assertEqual(raw, self.path.read_bytes())

    def test_requests_are_lossless_and_callbacks_cannot_change_history(self):
        self.start()
        raw = self.path.read_bytes()
        for invalid in (2.5, float("nan"), ("a",), {4: "b"}, b"abc"):
            with self.assertRaises(ValueError):
                self.save("bad", dict(MOVE, invalid=invalid))
        for invalid in ("", 0, "\n", "  ", "x" * 129):
            with self.assertRaises(ValueError):
                self.save(invalid)
        for invalid in (-1, True, 1.0, "1"):
            with self.assertRaises(ValueError):
                self.save("bad", expected=invalid)
        with self.assertRaises(ValueError):
            log.append(self.path, MOVE, "bad", lambda *_: {"bad": 1.0}, verify_all=lambda _: None)
        self.assertEqual(raw, self.path.read_bytes())

        def derive(history, request):
            answer = transition(history, request)
            history.clear()
            request.clear()
            return answer

        check = lambda history: log.verify(history, transition)
        log.append(self.path, MOVE, "next", derive, verify_all=check)
        actual = log.read(self.path)
        self.assertEqual(actual[0]["request"], BIRTH)
        self.assertEqual(actual[1]["request"], MOVE)
        log.verify(actual, transition)

    def test_corruption_and_noncanonical_forms_stop_replay(self):
        self.start()
        rows, _, _ = self.save("second")
        original = self.path.read_bytes()
        inputs = [b"", original[:-1], original + b" ", original.replace(b'"seed":7', b'"seed":8'),
                  original.replace(b'"version":1', b'"version":true'),
                  original.replace(b'"version":1', b'"version":1,"version":1')]
        truncated = json.loads(original)
        truncated["events"].pop()
        inputs.append(log._json(truncated) + b"\n")
        for index, edit in [(0, dict(seq=True)), (1, dict(op="start")), (1, dict(seq=3)),
                            (1, dict(request=BIRTH)), (1, dict(prev=log.GENESIS)), (1, dict(extra=0))]:
            altered = deepcopy(rows)
            altered[index].update(edit)
            for n, event in enumerate(altered):
                if n > index:
                    event["prev"] = altered[n - 1]["hash"]
                event["hash"] = log._digest(event)
            inputs.append(log._encode(altered))
        for raw in inputs:
            self.path.write_bytes(raw)
            with self.assertRaises(ValueError):
                log.read(self.path)
            with self.assertRaises(ValueError):
                self.save("third")
            self.assertEqual(raw, self.path.read_bytes())

    def test_valid_checksums_cannot_justify_a_different_observation(self):
        self.start()
        rows, _, _ = self.save("second")
        rows[0]["result"]["time"] = False  # Compares equal to 0 in Python.
        rows[0]["hash"] = log._digest(rows[0])
        rows[1]["prev"] = rows[0]["hash"]
        rows[1]["hash"] = log._digest(rows[1])
        raw = log._encode(rows)
        self.path.write_bytes(raw)
        with self.assertRaisesRegex(ValueError, "event 1"):
            log.verify(log.read(self.path), transition)
        for op in ("second", "third"):
            with self.assertRaisesRegex(ValueError, "event 1"):
                self.save(op)
            with self.assertRaisesRegex(ValueError, "replay failed"):
                self.save(op, verify_all=lambda _: False)
        self.assertEqual(raw, self.path.read_bytes())

    def test_rejection_before_and_after_atomic_replace(self):
        self.start()
        initial = self.path.read_bytes()
        with patch.object(os, "replace", side_effect=OSError("rename failed")):
            with self.assertRaises(OSError):
                self.save("motor")
        self.assertEqual(initial, self.path.read_bytes())
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])
        sync = os.fsync

        def interrupt(fd):
            if stat.S_ISDIR(os.fstat(fd).st_mode):
                raise OSError("sync interrupted")
            sync(fd)

        with patch.object(os, "fsync", side_effect=interrupt):
            with self.assertRaisesRegex(OSError, "sync interrupted"):
                self.save("motor", expected=1)
        raw = self.path.read_bytes()
        self.assertNotEqual(raw, initial)
        current, row, duplicate = self.save("motor", expected=1)
        self.assertTrue(duplicate)
        self.assertEqual((row["seq"], len(current)), (2, 2))
        self.assertEqual(self.path.read_bytes(), raw)

    def test_writers_compete_at_one_revision(self):
        self.start()

        def attempt(op):
            try:
                return self.save(op, expected=1)[2]
            except ValueError as exc:
                self.assertIn("Stale", str(exc))
                return None

        with ThreadPoolExecutor(max_workers=6) as pool:
            result = list(pool.map(attempt, map(str, range(10))))
            self.assertEqual((result.count(False), result.count(None)), (1, 9))
            duplicates = list(pool.map(lambda _: self.save("same")[2], range(10)))
            self.assertEqual((duplicates.count(False), duplicates.count(True)), (1, 9))
            list(pool.map(self.save, map(str, range(10, 20))))
        rows = log.read(self.path)
        self.assertEqual(len(rows), 13)
        self.assertEqual([r["result"]["time"] for r in rows], list(range(13)))
        log.verify(rows, transition)

    def test_links_and_nonfiles_cannot_redirect_a_commit(self):
        self.start()
        raw = self.path.read_bytes()
        alias = self.path.with_name("alias")
        for make in (lambda: alias.symlink_to(self.path), lambda: alias.hardlink_to(self.path),
                     lambda: os.mkfifo(alias)):
            make()
            with self.assertRaises((ValueError, OSError)):
                log.append(alias, MOVE, "redirect", transition)
            self.assertEqual(self.path.read_bytes(), raw)
            alias.unlink()


if __name__ == "__main__":
    unittest.main()
