"""Check the boundary between public evidence, decisions and lived trials."""

import hashlib
import json
import subprocess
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
        plan = ready.plan(3, 2, 2)
        preview = plan["decision"]
        self.assertEqual(plan["body"], dict(drive=4, cost=11, allowed=True))
        self.assertEqual(plan["status"]["spent"], 97)
        self.assertEqual((preview["models"], preview["tick"], preview["prediction"]),
                         (1, 7, 1))
        self.assertEqual(preview["rule"], [1, 1, 2, 0])
        self.assertEqual(preview["evidence"], list(range(1, 13)))
        self.assertEqual(self.path.read_bytes(), raw)

        self.session.commit(dict(kind="forget", ref=10))
        revised = Session(self.path).read()
        self.assertEqual(revised.status()["spent"], ready.status()["spent"])
        self.assertEqual(revised.plan(3, 2, 2)["body"], dict(drive=2, cost=9, allowed=True))
        # With the same load and energy, only a correction distinguishes
        # these histories. The change in drive alters the physical outcome.
        request = trial("grip", 3, 2, idle=2)
        self.assertEqual(ready.fork().apply(request)["reading"], 1)
        self.assertEqual(revised.fork().apply(request)["reading"], 0)
        self.assertEqual(ready.plan(3, 2, 2), plan)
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

    def test_each_measurement_is_one_step_and_previews_receive_only_public_events(self):
        with patch.object(life, "run", wraps=runtime.run) as guest:
            current = self.session.read()
            current.apply(trial("grip", 2, 3, idle=4, tick=6, bias=5))
            current.apply(trial("lamp", 1, 4, idle=2, tick=8, bias=1))
            current.apply(dict(kind="forget", ref=1))
            preview = current.plan(3, 2)
        # Each step receives the setup once. Only the returned public event
        # crosses into the next query, even when later withdrawn.
        first = bytes([2, 3, 4, 6, 0])
        both = first + bytes([1, 4, 2, 8, 1])
        corrected = both + bytes([0, 1, 0, 0, 0])
        self.assertEqual([c.args for c in guest.call_args_list], [
            ("step", bytes([0, 5, 2, 3, 4, 6])),
            ("step", bytes([1, 1, 1, 4, 2, 8]) + first),
            ("kernel", bytes(4) + corrected),
            ("kernel", bytes([3, 2, 0, 0]) + corrected),
        ])
        self.assertEqual(preview["decision"]["evidence"], [2])
        self.assertEqual(preview["status"]["spent"], 24)
        self.assertFalse(self.path.exists())

    def test_replay_uses_whole_steps_with_binary_ticks_and_probe(self):
        session = Session(self.path, backend="check")
        session.commit(trial("grip", 1, 4, tick=10))
        session.commit(trial("lamp", 3, 4, tick=13))
        session.commit(trial("lamp", 2, 1, probe=True))
        first = bytes([1, 4, 0, 10, 1])
        both = first + bytes([3, 4, 0, 13, 1])
        with patch.object(life, "run", wraps=runtime.run) as guest:
            state = session.read()
        self.assertEqual([c.args for c in guest.call_args_list], [
            ("step", bytes([0, 2, 1, 4, 0, 10])),
            ("step", bytes([1, 2, 3, 4, 0, 13]) + first),
            ("step", bytes([1, 2, 2, 1, 0, 255]) + both),
        ])
        self.assertTrue(all(c.kwargs == {"backend": "check"} for c in guest.call_args_list))
        self.assertEqual(state.status()["trials"], 3)

    def test_cli_plan_reopens_without_consuming_a_trial(self):
        self.session.commit(trial("grip", 3, 2, tick=6))
        before = self.path.read_bytes()
        cmd = [Path(__file__).resolve().parents[1] / "cj.sh", "--backend", "check",
               "--life", self.path, "plan", "3", "2", "--idle", "2", "--tick", "7"]
        plan = json.loads(subprocess.check_output(cmd))
        self.assertEqual(plan, self.session.read().plan(3, 2, 2, 7))
        self.assertEqual(plan["status"]["remaining"], 504)
        self.assertEqual(plan["decision"]["evidence"], [1])
        self.assertEqual(plan["body"], dict(drive=4, cost=11, allowed=True))
        self.assertEqual(self.path.read_bytes(), before)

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

    def test_replay_checks_motor_commands_even_when_the_signal_is_unchanged(self):
        def encode(data):
            return json.dumps(data, sort_keys=True, separators=(",", ":")).encode("ascii")

        self.session.commit(trial("grip", 1, 1, tick=4))
        self.session.commit(trial("grip", 1, 1, tick=6))
        original = self.path.read_bytes()
        for drive in (4, None):  # Either 4 or the actual 5 would hold this load.
            events = json.loads(original)
            last = events[-1]
            self.assertEqual(last["result"].pop("drive"), 5)
            if drive is not None:
                last["result"]["drive"] = drive
            del last["hash"]
            last["hash"] = hashlib.sha256(encode(last)).hexdigest()
            self.path.write_bytes(encode(events) + b"\n")
            self.assertEqual(self.session.journal.read(), events)
            with self.assertRaisesRegex(ValueError, "Replay disagreement at event 2"):
                self.session.read()

    def test_invalid_requests_do_not_commit(self):
        req = trial("grip", 1, 1, tick=1)
        self.session.commit(req)
        original = self.path.read_bytes()
        for invalid in (True, {}, dict(req, scene="unknown"), dict(req, x=True),
                        dict(req, bias=False), dict(req, extra=1), dict(req, idle=-1),
                        dict(req, tick=15), dict(req, y=5), dict(kind="forget", ref=True),
                        dict(kind="restore", ref=1), dict(kind="forget", ref=2)):
            with self.subTest(request=invalid), self.assertRaises(ValueError):
                self.session.commit(invalid)
        self.assertEqual(self.path.read_bytes(), original)

    def test_history_limits_the_next_action_even_after_withdrawal(self):
        current = life.State(backend="check")
        cold = current.plan(1, 1)
        for _ in range(25):
            current.apply(trial("grip", 1, 1, idle=4, tick=14))
        current.apply(trial("grip", 1, 1, tick=4))
        for ref in range(1, 27):
            current.apply(dict(kind="forget", ref=ref))
        plan = current.plan(1, 1)
        self.assertEqual(plan["status"]["remaining"], 6)
        self.assertEqual(plan["decision"]["evidence"], [])
        self.assertEqual(plan["decision"]["models"], cold["decision"]["models"])
        self.assertEqual((cold["decision"]["tick"], plan["decision"]["tick"]), (7, 4))
        self.assertEqual(plan["body"], dict(drive=3, cost=6, allowed=True))
        self.assertFalse(current.plan(1, 1, tick=7)["body"]["allowed"])
        with patch.object(life, "run", wraps=runtime.run) as guest:
            with self.assertRaisesRegex(ValueError, "energy"):
                current.apply(trial("grip", 1, 1, tick=7))
        self.assertEqual([c.args[0] for c in guest.call_args_list], ["step"])
        self.assertEqual(current.plan(1, 1), plan)
        last = current.apply(trial("grip", 1, 1))
        self.assertEqual(last, dict(decision=plan["decision"], drive=3, cost=6, reading=1, spent=512))
        current.apply(dict(kind="forget", ref=53))
        self.assertEqual(current.status()["remaining"], 0)
        self.assertFalse(current.plan(1, 1)["body"]["allowed"])
        with self.assertRaisesRegex(ValueError, "energy"):
            current.apply(trial("grip", 1, 1))

    def test_malformed_step_or_failed_acceptance_leaves_life_unmodified(self):
        current = self.session.read()
        request = trial("grip", 1, 1, tick=3)
        planned = runtime.run("kernel", bytes([1, 1, 0, 3]))
        accepted = b"1 1 5 507 5 0\n\n1\n"
        event = bytes([1, 1, 0, 3, 0])
        malformed = [
            planned, planned + accepted, planned + accepted + event + b"\0",
            planned + b"1 1 5 507 5 1\n\n1\n" + event,  # conflicting signal
            planned + b"2 1 5 507 5 0\n\n1\n" + event,  # wrong revision
            planned + b"1 0 5 507 5 0\n\n\n" + event,   # lost trial
            planned + b"1 1 6 506 6 0\n\n1\n" + event,  # altered cost
            planned + b"1 1 6 506 5 0\n\n1\n" + event,  # excess charge
            planned + b"1 1 5 506 5 0\n\n1\n" + event,  # incorrect balance
            planned + b"1 1 5 507 5 0\n1\n\n" + event,  # unsolicited withdrawal
            planned + b"1 1 5 507 5 0\n\n2\n" + event,  # wrong evidence
        ]
        for i in range(len(event)):
            changed = event[:i] + bytes([event[i] + 2]) + event[i+1:]
            malformed.append(planned + accepted + changed)
        for reply in malformed:
            with self.subTest(reply=reply):
                with patch.object(life, "run", return_value=reply), self.assertRaises(ValueError):
                    current.apply(request)
                self.assertEqual(current.status()["revision"], 0)
        self.assertFalse(self.path.exists())

    def test_no_fallback_or_commit_after_step_failure(self):
        with patch.object(life, "run", side_effect=RuntimeError("trap")) as guest:
            with self.assertRaisesRegex(RuntimeError, "trap"):
                self.session.commit(trial("lamp", 2, 3))
        self.assertEqual([c.args[0] for c in guest.call_args_list], ["step"])
        self.assertFalse(self.path.exists())


if __name__ == "__main__":
    unittest.main()
