"""Check the boundary between public evidence, decisions and lived trials."""

import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cj import life, runtime
from cj.life import Session, trial


class LifeTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "life.json"
        self.session = Session(self.path)

    def test_grip_evidence_changes_a_new_lamp_decision_across_restarts(self):
        for x, y, idle in [(1, 1, 0), (4, 1, 0), (1, 4, 0), (1, 1, 4)] * 3:
            self.session.commit(trial("grip", x, y, idle))
        raw = self.path.read_bytes()
        ready = Session(self.path).read()
        preview = ready.decide(3, 2, 2)
        self.assertEqual((preview["models"], preview["tick"], preview["prediction"]),
                         (1, 7, 1))
        self.assertEqual(preview["rule"], [1, 1, 2, 0])
        self.assertEqual(preview["evidence"], list(range(1, 13)))
        self.assertEqual(self.path.read_bytes(), raw)

        self.session.commit(dict(kind="forget", ref=10))
        revised = Session(self.path).read()
        self.assertEqual(revised.status()["spent"], ready.status()["spent"])
        alternative = revised.decide(3, 2, 2)
        self.assertNotIn(10, alternative["evidence"])
        self.assertEqual(alternative["models"], 2)
        self.assertIsNone(alternative["prediction"])
        self.assertEqual(revised.decide(1, 1, 0, 4)["prediction"], 1)
        self.assertEqual(self.session.why(11)["withdrawn_since"], [10])

        self.session.commit(dict(kind="restore", ref=10))
        event = Session(self.path).commit(trial("lamp", 3, 2, 2))
        self.assertEqual(event["result"]["decision"], preview)
        self.assertEqual(event["result"]["reading"], 1)
        self.assertEqual(event["result"]["spent"], ready.status()["spent"] + 11)
        self.assertEqual(Session(self.path).why(event["seq"]),
                         dict(event=event, withdrawn_since=[]))

    def test_guest_inputs_and_order(self):
        with patch.object(life, "run", wraps=runtime.run) as guest:
            current = self.session.read()
            current.apply(trial("grip", 2, 3, idle=4, tick=6, bias=5))
            current.apply(trial("lamp", 1, 4, idle=2, tick=8, bias=1))
            current.decide(3, 2)
        # The kernel sees only the query and public samples. A preview never
        # asks Terra to simulate a trial, even though it can issue a prediction.
        self.assertEqual([c.args for c in guest.call_args_list], [
            ("kernel", bytes([2, 3, 4, 6])),
            ("terra", bytes([0, 5, 2, 3, 4, 6])),
            ("kernel", bytes([1, 4, 2, 8, 2, 3, 4, 6, 0])),
            ("terra", bytes([1, 1, 1, 4, 2, 8])),
            ("kernel", bytes([3, 2, 0, 0, 2, 3, 4, 6, 0, 1, 4, 2, 8, 1])),
        ])
        self.assertFalse(self.path.exists())

    def test_conflict_blocks_automatic_trial_until_corrected(self):
        initial = self.session.read().decide(1, 1)
        self.assertIsNone(initial["prediction"])
        self.assertIsNotNone(initial["tick"])
        self.session.commit(trial("instant", 1, 1, tick=3))
        self.session.commit(trial("broken", 1, 1, tick=3))
        before = self.path.read_bytes()
        conflict = self.session.read().decide(1, 1)
        self.assertEqual(conflict["models"], 0)
        self.assertIsNone(conflict["tick"])
        self.assertIsNone(conflict["prediction"])
        with self.assertRaises(ValueError):
            self.session.commit(trial("lamp", 1, 1))
        self.assertEqual(self.path.read_bytes(), before)
        self.session.commit(dict(kind="forget", ref=2))
        self.assertEqual(self.session.read().decide(1, 1, tick=3)["prediction"], 1)

    def test_retry_is_free_and_rejects_rehashed_fake_decision(self):
        def encode(data):
            return json.dumps(data, sort_keys=True, separators=(",", ":")).encode("ascii")

        request = trial("grip", 1, 2, tick=4)
        first = self.session.commit(request, op="one", expected=0)
        original = self.path.read_bytes()
        retry = Session(self.path).commit(request, op="one", expected=0)
        self.assertEqual(retry, first)
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(self.session.read().status()["spent"], 6)

        # Change an uncertain prediction to the actual reading and rehash it.
        # The chain is valid but the decision is impossible at that point.
        first["result"]["decision"]["prediction"] = first["result"]["reading"]
        del first["hash"]
        first["hash"] = hashlib.sha256(encode(first)).hexdigest()
        forged = encode([first]) + b"\n"
        self.path.write_bytes(forged)
        session = Session(self.path)
        self.assertEqual(session.journal.read(), [first])
        with self.assertRaisesRegex(ValueError, "Replay"):
            session.read()
        with self.assertRaisesRegex(ValueError, "Replay"):
            session.commit(request, op="one", expected=0)
        self.assertEqual(self.path.read_bytes(), forged)

    def test_invalid_requests_and_budgets_do_not_commit(self):
        req = trial("grip", 1, 1, tick=1)
        self.session.commit(req)
        original = self.path.read_bytes()
        for invalid in (True, {}, dict(req, scene="unknown"), dict(req, x=True),
                        dict(req, bias=False), dict(req, extra=1), dict(req, idle=-1),
                        dict(req, tick=15), dict(req, y=5), dict(kind="forget", ref=True),
                        dict(kind="restore", ref=1), dict(kind="forget", ref=2)):
            with self.subTest(request=invalid), self.assertRaises(ValueError):
                self.session.commit(invalid)
        # Restrict the budget to the already completed trial to exercise each
        # refusal independently without paying for hundreds of replay steps.
        for name, limit in (("ENERGY", 3), ("MAX_TRIALS", 1)):
            with patch.object(life, name, limit), self.assertRaises(ValueError):
                self.session.commit(req)
        self.assertEqual(self.path.read_bytes(), original)

    def test_no_fallback_or_measurement_after_kernel_failure(self):
        with patch.object(life, "run", side_effect=RuntimeError("trap")) as guest:
            with self.assertRaisesRegex(RuntimeError, "trap"):
                self.session.commit(trial("lamp", 2, 3))
        self.assertEqual([c.args[0] for c in guest.call_args_list], ["kernel"])
        self.assertFalse(self.path.exists())


if __name__ == "__main__":
    unittest.main()
