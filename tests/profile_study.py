"""Study only live observations from the same verified profile across restarts."""

import fcntl
import os
import sys
import unittest
from unittest.mock import patch

if __package__:
    from .profile_recursive import DRIVER, ProfileCase
else:
    from profile_recursive import DRIVER, ProfileCase

sys.path.insert(0, str(DRIVER.parent))
from cj import cli, store


ORBIT = "001011100010000110010001001101100010010011000111"


class ProfileStudy(ProfileCase):
    def seed(self, name, values):
        # Seed the initial receipts in one dual replay. Every subsequent
        # read and write starts a new CLI and checks the entire history.
        log = [f"teach {name} {x} {y}" for x, y in enumerate(values)]
        proofs = store.engine.run(log)
        for i, command in enumerate(log, 1):
            ref = f"{self.profile}:{i}"
            self.events[ref] = dict(id=ref, op=f"op{i}", at=None, command=command, state=proofs[i])
        doc = dict(profile=self.profile, events=list(self.events.values()))
        self.path.write_bytes(store._encode(doc))
        return [[ref, x, values[x]] for x, ref in enumerate(self.events)]

    def study(self, name, observations, *flags):
        result = self.call("study", name, *flags)
        self.assertEqual(result["profile"], self.profile)
        self.assertEqual(result["snapshot"], f"{self.profile}:{len(self.events)}")
        self.assertTrue(result["reply"])
        self.assertEqual(result["study"]["subject"], name)
        self.assertEqual(result["study"]["observations"], observations)
        self.assertFalse({"event", "duplicate", "state"} & result.keys())
        self.assertIsNone(result.get("answer"))
        self.assertEqual(result["permissions"], dict(answer=False, act=False, lesson=False))
        return result

    def test_only_final_observations_survive_correction_chains(self):
        self.save("catalog", "drum", "v3")
        first = self.save("teach", "drum", 2, 6)
        tenth = self.save("teach", "drum", 10, 9)
        # A corrected trace is still an intermediate measurement.
        trace = self.save("trace", "drum", 2, 5)
        self.save("correct", trace, 7)
        sparse = self.study("drum", [[first, 2, 6], [tenth, 10, 9]])
        self.assertEqual(sparse["study"]["report"]["status"], "insufficient")

        fixed = self.save("correct", self.save("correct", tenth, 4), 5)
        other = self.save("correct", self.save("teach", "other", 2, 2), 3)
        again = self.save("teach", "drum", 2, 7)
        prediction = self.save("predict", "drum", 2)
        zero = self.save("teach", "drum", 0, 1)
        # Both x and event number need numeric ordering (2 precedes 10).
        rows = [[zero, 0, 1], [first, 2, 6], [again, 2, 7], [fixed, 10, 5]]
        current = self.study("drum", rows)
        self.assertEqual(current["study"]["report"]["status"], "conflict")
        self.assertEqual(self.call("study", "drum", "--reply"), current["reply"])
        self.assertEqual(self.call("study", "drum", "--native"), current)
        self.study("other", [[other, 2, 3]])
        self.deny("act", prediction)
        self.deny("learn", prediction)

        self.save("withdraw", fixed)
        self.study("drum", rows[:-1])
        match = self.save("correct", again, 6)
        same = self.study("drum", [rows[0], rows[1], [match, 2, 6]])
        self.assertEqual(same["study"]["report"]["status"], "insufficient")
        for ref in (first, match, zero):
            self.save("withdraw", ref)
        self.study("drum", [])
        self.assertEqual(self.call("history")["events"], list(self.events.values()))

    def test_one_numeric_name_and_no_write_options(self):
        empty = self.study("unknown", [])
        self.assertEqual(empty["study"]["report"]["status"], "insufficient")
        ref = self.save("teach", "drum", 0, 1)
        for args in ((), ("",), ("drum", 2), ("cube",), ("Drum",), ("drum/bell",),
                     ("drumsticks",), (ref,), ("drum", "--at", ref), ("drum", "--op", "op1")):
            with self.subTest(args=args):
                self.call("study", *args, reject=True)
        self.deny("study", "drum")
        self.study("drum", [[ref, 0, 1]])

    def test_held_out_forecast_retires_and_rebuilds_from_live_measurements(self):
        # Generate a nonlinear delayed recurrence, exposing only opaque
        # measurement labels to the CLI. Keep x=48 and x=49 for later.
        bits = list(map(int, "101010101011"))
        table = (1, 1, 1, 0, 0, 1, 1, 0)
        while len(bits) < 50:
            bits.append(table[bits[-5] + 2 * bits[-7] + 4 * bits[-9]])
        values = [(17, 230)[bit] for bit in bits]
        rows = self.seed("echo", values[:47])
        short = self.study("echo", rows)["study"]["report"]
        self.assertEqual((short["status"], short["next_input"]), ("insufficient", 47))
        rows.append([self.save("teach", "echo", 47, values[47]), 47, values[47]])
        prediction = self.save("predict", "echo", 48)
        before = self.call("recall", prediction)
        self.assertIsNone(before["state"]["value"])
        result = self.study("echo", rows)
        report = result["study"]["report"]
        self.assertEqual(before["study"], result["study"])
        original = self.events[prediction]["decision"]
        self.assertEqual(original, before["original_decision"])
        self.assertEqual(original, result["decision"])
        self.assertEqual((original["status"], original["value"]), ("provisional", values[48]))
        self.assertFalse(any(original["permissions"].values()))
        for action, args in (("ask", ("echo", 48)), ("ask", (prediction,)),
                             ("explain", (prediction,))):
            read = self.call(action, *args)
            self.assertEqual(read["study"], result["study"])
            self.assertFalse(read["state"]["answer"] or read["state"]["act"] or read["state"]["learn"])
            if action == "ask":
                self.assertIsNone(read["answer"])
                self.assertIn("provisional forecast", read["reply"])
        self.assertNotIn("study", self.call("ask", "echo", 49))
        self.assertNotIn("study", self.call("ask", "echo", 47))
        self.assertEqual((report["status"], report["length"], report["forecast"]),
                         ("supported", 48, values[48]))
        self.assertFalse(report["accepted"])
        self.assertEqual(report["baseline"]["correct"], 6)
        self.assertEqual(report["copy_lag"], 12)
        self.assertEqual(report["trials"], [dict(
            input=t, predicted=values[t], actual=values[t], copy=values[t - 12], last=values[t - 1])
            for t in range(36, 48)])
        self.assertIn("echo(48) is 17", result["reply"])
        self.assertIn("cannot authorize", result["reply"])
        model = report["model"]
        self.assertEqual(sorted(model["order"]), [5, 7, 9])
        self.assertEqual(sorted(row[0] for row in model["witnesses"]), [5, 7, 9])
        for lag, left, right in model["witnesses"]:
            self.assertNotEqual(values[left], values[right])
            self.assertEqual([k for k in model["order"] if values[left - k] != values[right - k]], [lag])
        # Independently execute each learned operation on the withheld
        # outcomes and the next two measurements, without fitting again.
        operations = [{(s, x): y for s, x, y in cells} for cells in model["program"]]
        self.assertEqual(len(operations), 3)
        for t in range(36, 50):
            state = 0
            for lag, operation in zip(model["order"], operations):
                state = operation[state, values[t - lag]]
            self.assertEqual(state, values[t])
        self.assertEqual(self.call("study", "echo", "--native"), result)
        self.assertEqual(self.call("study", "echo", "--reply"), result["reply"])
        self.assertEqual(self.call("recall", prediction), before)
        self.deny("act", prediction)
        self.deny("learn", prediction)

        wrong = self.save("teach", "echo", 48, values[49])
        missed = self.study("echo", rows + [[wrong, 48, values[49]]])["study"]["report"]
        self.assertEqual(missed["status"], "retired")
        self.assertEqual(missed["model"], model)
        self.assertEqual(missed["trials"][:-1], report["trials"])
        self.assertEqual(missed["trials"][-1]["predicted"], report["forecast"])
        self.assertIsNone(missed["forecast"])
        fixed = self.save("correct", wrong, values[48])
        rows.append([fixed, 48, values[48]])
        corrected = self.study("echo", rows)["study"]["report"]
        self.assertEqual((corrected["status"], corrected["forecast"]), ("supported", values[49]))

        # Even 48 measurements cannot replace a missing early input.
        self.save("withdraw", rows[20][0])
        del rows[20]
        lost = self.study("echo", rows)["study"]["report"]
        self.assertEqual((lost["status"], lost["length"], lost["forecast"]),
                         ("insufficient", 20, None))
        replacement = self.save("teach", "echo", 20, values[20])
        rows.insert(20, [replacement, 20, values[20]])
        self.assertEqual(self.study("echo", rows)["study"]["report"], corrected)
        self.assertEqual(self.call("history")["events"], list(self.events.values()))

    def test_measurement_beyond_a_gap_compares_frozen_rivals_without_refitting(self):
        rows = self.seed("orbit", list(map(int, ORBIT)))
        initial = self.study("orbit", rows)
        report = initial["study"]["report"]
        self.assertEqual(report["status"], "supported")
        self.assertTrue(report["accepted"])
        self.assertEqual(report["baseline"]["correct"], 5)
        self.assertEqual(report["criterion"]["rows"], 5)
        self.assertEqual([(g["moves"], g["correct"]) for g in report["generations"]],
                         [([], 4), ([3], 6)])
        self.assertEqual(report["model"]["order"], [11, 2, 8, 9])
        experiment = report["experiment"]
        self.assertEqual((report["next_input"], experiment["input"]), (57, 57))
        self.assertEqual(experiment["predictions"], [0, 1, 1, 0])
        self.assertEqual(experiment["separated"], 4)
        self.assertNotIn("outcome", experiment)
        self.assertIn("orbit(57)", initial["reply"])

        ref = self.save("teach", "orbit", 57, 1)
        for y, matches, misses in ((1, [1, 2], [0, 3]), (0, [0, 3], [1, 2])):
            if y == 0:
                ref = self.save("correct", ref, y)
            answer = self.study("orbit", rows + [[ref, 57, y]])
            tested = answer["study"]["report"]
            self.assertEqual((tested["length"], tested["next_input"]), (48, 48))
            for key in ("model", "trials", "criterion", "generations"):
                self.assertEqual(tested[key], report[key])
            outcome = dict(actual=y, matching=matches, contradicted=misses, unknown=[])
            self.assertEqual(tested["experiment"], dict(experiment, outcome=outcome))
            if y == 1:
                self.assertEqual(tested["challenge"], dict(input=57, predicted=0, actual=1))
                self.assertEqual(tested["status"], "challenged")
                self.assertIsNone(tested["forecast"])
                self.assertIn("withholds a forecast", answer["reply"])
            else:
                self.assertNotIn("challenge", tested)
                self.assertEqual((tested["status"], tested["forecast"]), ("supported", 1))
        self.save("withdraw", ref)
        self.assertEqual(self.study("orbit", rows)["study"]["report"], report)

    def test_a_verified_journal_cannot_substitute_for_verifying_the_forecast(self):
        self.seed("orbit", list(map(int, ORBIT)))
        before = self.path.read_bytes()
        execute = store.engine._execute

        def change(argv, data=b""):
            output = execute(argv, data)
            if "--examine" in argv and (both or "run-fabric" not in argv):
                # Preserve the operations, past trials and support status.
                self.assertIn(b"|supported|1|", output)
                return output.replace(b"|supported|1|", b"|supported|0|")
            return output

        for both, message in ((False, "Fabric and native"), (True, "independent evaluation")):
            with self.subTest(both=both), patch.object(store.engine, "_execute", side_effect=change):
                with self.assertRaisesRegex(ValueError, message):
                    cli.execute(cli.parse([str(self.path), "study", "orbit"]))
                self.assertEqual(self.path.read_bytes(), before)

    def test_unrelated_invalid_receipt_blocks_the_whole_study(self):
        self.save("teach", "other", 1, 2)
        ref = self.save("teach", "drum", 0, 1)
        self.study("drum", [[ref, 0, 1]])
        # A valid checksum and an intact latest receipt cannot substitute
        # for checking every proof against the journal.
        history = self.call("history")["events"]
        history[0]["state"]["ticks"] += 1
        self.path.write_bytes(store._encode(dict(profile=self.profile, events=history)))
        self.call("study", "drum", reject=True)
        self.call("study", "drum", "--native", reject=True)

    def test_replay_holds_the_shared_profile_lock(self):
        run = store.engine.run

        def check(*args, **kwargs):
            # An independent reader can join, but a writer must wait until
            # the journal and its evidence selection have been verified.
            fd = os.open(self.path.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                with self.assertRaises(BlockingIOError):
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
            finally:
                os.close(fd)
            return run(*args, **kwargs)

        with patch.object(store.engine, "run", side_effect=check) as replay:
            store.resolve(self.path, "study", ["drum"])
        replay.assert_called_once()


if __name__ == "__main__":
    unittest.main(verbosity=2)
