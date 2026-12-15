"""Measurement continuity and autonomous forecasts using the one shared fit."""

import hashlib
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cj import experience, transform


def binary_partitions(count):
    """Independent generating function coefficients of ∏(1 + z^k + z^(2k)) mod 3."""
    ways = [1] + [0] * (count - 1)
    k = 1
    while k < count:
        for i in range(count - 1, k - 1, -1):
            ways[i] = (ways[i] + ways[i-k] + (ways[i-2*k] if i >= 2*k else 0)) % 3
        k *= 2
    return ways


def _journal(entries, first=None):
    """Small v1/v2 fixtures with intentionally untrusted claims in old state."""
    profile = "a" * 32
    events = []
    document = dict(version=1, profile=profile, events=events)
    if first is not None:
        document.update(version=2, first=first)
    for i, (command, active, *target) in enumerate(entries, 1):
        state = dict(active=active, value=9999, answer=True, act=True, learn=True)
        if target:
            state.update(subject=target[0], input=target[1])
        event = dict(id=f"{profile}:{i}", at=f"{profile}:{i-1}", op=f"op{i}",
                     command=command, state=state)
        if first is not None and i >= first:
            event["decision"] = {"value": -999, "executable": True}
        events.append(event)
    return document


def _encode(document):
    def canonical(obj):
        return json.dumps(obj, separators=(",", ":"), sort_keys=True).encode("ascii")
    digest = hashlib.sha256(canonical(document)).hexdigest()
    return canonical(dict(document, sha256=digest)) + b"\n"


class MeasurementTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "old.cj"

    def test_import_only_final_measurements_from_both_profiles(self):
        entries = [
            ("teach a 0 7", [1], "a", 0),
            ("teach a 1 8", [1, 2], "a", 1),
            ("predict a 2", [1, 2], "a", 2),
            ("learn 3", [1, 2], "a", 2),
            ("apply 4 3", [1, 2], "a", 3),
            ("renew 3", [1, 2], "a", 2),
            ("plan 3", [1, 2], "a", 2),
            ("execute 7", [1, 2], "a", 2),
            ("ball floats", [9]),
            ("correct 9 sinks", [10]),
            ("withdraw 10", []),
            ("catalog z v3", [], "z", 0),
            ("trace z 0 7", [13], "z", 0),
            ("correct 13 6", [14], "z", 0),
            ("teach z 0 2", [14, 15], "z", 0),
            ("withdraw 14", [15], "z", 0),
            ("correct 15 3", [17], "z", 0),
            ("recover", []),
            ("teach b 1 9", [19], "b", 1),
            ("predict b/a 5", [1, 2, 19], "b/a", 5),
        ]
        for first in (None, 1, 14):
            with self.subTest(first=first):
                source = _encode(_journal(entries, first))
                self.path.write_bytes(source)
                self.assertEqual(experience.legacy(self.path), [
                    dict(name="a", points=[[0, 7], [1, 8]]),
                    dict(name="b", points=[[1, 9]]),
                    dict(name="z", points=[[0, 3]]),
                ])
                self.assertEqual(self.path.read_bytes(), source)

    def test_stream_and_corrected_trace_are_never_measurements(self):
        entries = [("metal sinks", [1]), ("correct 1 floats", [2]),
                   ("catalog z v3", [], "z", 0), ("trace z 2 3", [4], "z", 2),
                   ("correct 4 7", [5], "z", 2)]
        for subset in ([], entries[:2], entries):
            self.path.write_bytes(_encode(_journal(subset)))
            self.assertEqual(experience.legacy(self.path), [])

    def test_conflicting_final_measurements_require_resolution(self):
        entries = [("teach x 1 4", [1], "x", 1), ("teach x 1 5", [1, 2], "x", 1)]
        self.path.write_bytes(_encode(_journal(entries)))
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            experience.legacy(self.path)
        for command, ids in (("withdraw 1", [2]), ("correct 1 5", [2, 3])):
            self.path.write_bytes(_encode(_journal(entries + [(command, ids, "x", 1)])))
            self.assertEqual(experience.legacy(self.path), [dict(name="x", points=[[1, 5]])])

    def test_reject_corrupt_envelopes_and_inconsistent_events(self):
        entries = [("teach a 0 1", [1], "a", 0), ("correct 1 3", [2], "a", 0)]
        good = _encode(_journal(entries))
        invalid = [good[:-1], b" " + good, good.replace(b"teach a 0 1", b"teach a 0 2"),
                   b"{}\n", _encode(_journal(entries, 3)), _encode(_journal(entries, True))]
        for patch in (dict(at="wrong"), dict(id="wrong"), dict(op="op1"),
                      dict(state={"active": [2]}), dict(decision=None),
                      dict(command="correct 2 3"), dict(command="teach  0 3"),
                      dict(command="correct 1 03"), dict(command="correct 1 sinks"),
                      dict(command="unknown"), dict(command="correct 1 1")):
            doc = _journal(entries, 2)
            doc["events"][1].update(patch)
            invalid.append(_encode(doc))
        invalid.append(_encode(_journal(entries + [("withdraw 1", [2], "a", 0)])))
        invalid.append(_encode(_journal([("wood sinks", [1]), ("correct 1 4", [2])])))
        catalog = ("catalog z v3", [], "z", 0)
        invalid.append(_encode(_journal([catalog, ("scope z auto", [], "z", 0)])))
        invalid.append(_encode(_journal([catalog, ("trace z 1 5", [2], "z", 1),
                                         ("scope z induce", [2], "z", 0)])))
        for i, raw in enumerate(invalid):
            with self.subTest(case=i):
                self.path.write_bytes(raw)
                with self.assertRaises(ValueError):
                    experience.legacy(self.path)
                self.assertEqual(self.path.read_bytes(), raw)

    def test_import_requires_a_regular_bounded_profile(self):
        self.path.write_bytes(_encode(_journal([])))
        alternate = self.path.with_suffix(".link")
        alternate.symlink_to(self.path)
        with self.assertRaises(OSError):
            experience.legacy(alternate)
        alternate.unlink()
        os.link(self.path, alternate)
        with self.assertRaises(ValueError):
            experience.legacy(self.path)
        alternate.unlink()
        os.mkfifo(alternate)
        with self.assertRaises(ValueError):
            experience.legacy(alternate)
        self.path.write_bytes(b" " * ((1 << 20) + 1))
        with self.assertRaises(ValueError):
            experience.legacy(self.path)

    def test_relearn_from_import_then_transfer_terms_to_fresh_labels(self):
        truth = binary_partitions(4096)
        entries = [(f"teach old {i} {y}", list(range(1, i+2)), "old", i)
                   for i, y in enumerate(truth[:96])]
        self.path.write_bytes(_encode(_journal(entries, 1)))
        source, = experience.legacy(self.path)
        rows, query = experience.examples(source["points"])
        rule = transform.fit(rows, width=3, validation=24)
        self.assertEqual(rule.status, "supported")
        self.assertEqual(set(rule.terms), {"lag1", "mod2", "quotient2"})
        self.assertEqual(rule.evidence, tuple(range(13, 97)))
        self.assertEqual(rule.predict(query), truth[96])
        generated = truth[:96]
        for _ in range(4000):
            generated.append(rule.predict(experience.features(generated)))
        self.assertEqual(generated[96:], truth[96:])

        fresh = [(71, 43, 814)[v] for v in truth]
        rows, query = experience.examples(list(enumerate(fresh[:48])))
        self.assertIsNone(rule.predict(query))
        transfer = transform.fit(rows, width=3, validation=12, projection=rule.terms)
        self.assertEqual(transfer.status, "supported")
        self.assertTrue(set(rule.cells.values()).isdisjoint(transfer.cells.values()))
        generated = fresh[:48]
        while len(generated) < len(fresh):
            generated.append(transfer.predict(experience.features(generated)))
        self.assertEqual(generated[48:], fresh[48:])

        ref, frame, y = rows[-1]
        rows[-1] = ref, frame, y + 1
        veto = transform.fit(rows, width=3, validation=12, projection=rule.terms)
        self.assertEqual(veto.status, "rejected")
        self.assertIsNone(veto.predict(query))

    def test_sparse_differences_use_shared_transform_and_abstain(self):
        rows, query, base, span = experience.changes([[1, 19], [4, 13], [7, 7]], 9)
        rule = transform.fit(rows, width=3, validation=1)
        self.assertEqual(rule.evidence, (2, 3))
        self.assertEqual(base + span * rule.predict(query), 3)
        rows, query, _, _ = experience.changes([[0, 3], [2, 5], [4, 9]], 5)
        self.assertIsNone(transform.fit(rows).predict(query))

    def test_invalid_domains(self):
        for points in ([], [[0, 2]], [[1, 1], [1, 1]], [[0, 1], [2, 4]],
                       [[1, 1], [0, 2]], [[0, True], [2, 3]], [[0, 1], ["x", 2]]):
            with self.assertRaises(ValueError):
                experience.changes(points, 7)
        with self.assertRaises(ValueError):
            experience.changes([[0, 0], [2, 2]], True)
        for points in ([], [(i, i) for i in range(12)], [(i, i) for i in range(1, 14)],
                       [(i, i) for i in range(14) if i != 6]):
            with self.assertRaises(ValueError):
                experience.examples(points)
        with self.assertRaises(ValueError):
            experience.features([0]*11)


if __name__ == "__main__":
    unittest.main()
