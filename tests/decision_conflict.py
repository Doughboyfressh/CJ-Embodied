"""An accepted exception rule and a transferred recurrence disagree on z(22)."""

import json
import sys
from unittest.mock import patch
import unittest

if __package__:
    from .profile_recursive import DRIVER, ProfileCase
else:
    from profile_recursive import DRIVER, ProfileCase

sys.path.insert(0, str(DRIVER.parent))
from cj import engine, store


# Observations of a three-state recurrence with rows [0,2], [1,0,2,2]
# and [2,1,2,2]. The target maps state 0 to 20 and the other states to 10.
SIGNAL = "022122122120112122122202121222122120112120220020112111212121"


class DecisionConflict(ProfileCase):
    def conflict(self, result, *, composed=False):
        self.assertEqual(result["decision"]["status"], "conflict")
        self.assertIsNone(result["decision"]["value"])
        if not composed:
            self.assertEqual(result["study"]["analogy"]["forecast"], 20)
        if "state" in result:
            for gate in ("answer", "act", "learn"):
                self.assertFalse(result["state"][gate], gate)

    def seed(self, *extra):
        # The two constant lessons explain z as 10 with exceptions at
        # 0 and 11. Leave the donor one observation short of validation.
        commands = ["teach a 0 10", "teach a 1 10", "predict a 0", "learn 3",
                    "teach b 0 20", "teach b 1 20", "predict b 0", "learn 7",
                    "catalog z v3", "scope z invent2"]
        commands.extend(f"teach z {x} {20 if x in (0, 11) else 10}" for x in range(22))
        commands.extend(f"teach s {x} {y}" for x, y in enumerate(SIGNAL[:-1]))
        commands.extend(extra)
        proofs = engine.run(commands)
        for i, command in enumerate(commands, 1):
            ref = f"{self.profile}:{i}"
            self.events[ref] = dict(id=ref, op=f"op{i}", at=None, command=command, state=proofs[i])
        self.path.write_bytes(store._encode(dict(profile=self.profile, events=list(self.events.values()))))

    def test_donor_alone_can_challenge_a_saved_rule(self):
        self.seed()
        prediction = self.save("predict", "z", 22)
        rule = self.events[prediction]["state"]
        self.assertEqual(rule["stages"][0]["operators"][0]["exceptions"], [0, 11])
        self.assertEqual(self.call("ask", prediction)["answer"], 10)
        lesson = self.save("learn", prediction)
        plan = self.save("plan", prediction)
        self.assertIn(plan, self.call("status")["plans"])

        donor = self.save("teach", "s", 59, SIGNAL[59])
        direct = self.call("ask", "z", 22)
        self.conflict(direct)
        self.assertIsNone(direct["answer"])
        self.assertNotIn("z(22) gives 10", direct["reply"])
        self.conflict(self.call("study", "z"))
        for action in ("ask", "explain", "recall"):
            saved = self.call(action, prediction, "--native")
            self.conflict(saved)
            self.assertEqual(saved["event"], self.events[prediction])
            self.assertEqual(saved["permissions"], dict(act=False, answer=False, lesson=False))
            self.assertFalse(saved["usable"])
            if action == "ask":
                self.assertIsNone(saved["answer"])
        counterfactual = self.call("probe", prediction, donor)
        self.assertEqual(counterfactual["decision"], direct["decision"])
        self.assertEqual(counterfactual["without_decision"]["value"], 10)
        self.assertEqual(counterfactual["without_decision"]["status"], "accepted")
        self.assertEqual(counterfactual["without"]["value"], 10)
        self.assertEqual(saved["lost"]["answer"], donor)
        status = self.call("status")
        self.assertNotIn(lesson, status["lessons"])
        self.assertNotIn(plan, status["plans"])
        self.deny("execute", plan)
        self.call("simulate", prediction, reject=True)
        self.deny("predict", "z", 22)
        self.deny("act", prediction)
        self.deny("learn", prediction)
        self.deny("renew", prediction)
        self.deny("apply", lesson)
        self.deny("apply", lesson, 22)

        # Only the new measurement at 22 can make 22 a literal exception.
        # Both explanations then independently give 10 at 23.
        measurement = self.save("teach", "z", 22, 20)
        agreement = self.call("ask", "z", 23)
        self.assertEqual(agreement["decision"]["status"], "accepted")
        self.assertEqual(agreement["decision"]["value"], 10)
        self.assertEqual(agreement["answer"], 10)
        self.assertEqual(agreement["study"]["analogy"]["forecast"], 10)
        fresh = self.save("predict", "z", 23)
        self.save("act", fresh)

        # Undo the measurements in reverse. Replaying the journal must
        # restore the dispute and then the original answer, in that order.
        self.save("withdraw", measurement)
        self.conflict(self.call("ask", "z", 22))
        self.save("withdraw", donor)
        restored = self.call("ask", "z", 22)
        self.assertEqual(restored["answer"], 10)
        self.assertEqual(restored["decision"]["status"], "accepted")
        self.deny("renew", prediction)
        self.deny("execute", plan)
        self.assertEqual(self.call("recall", prediction)["lost"]["answer"], donor)
        self.assertEqual(self.call("history")["events"], list(self.events.values()))

    def test_dispute_follows_the_input_through_composition_and_lesson_reuse(self):
        self.seed("teach shift 0 3", "teach shift 1 4")
        lesson = self.save("learn", self.save("predict", "z", 0))
        cases = [("z/shift", 19, 10), ("shift/z", 22, 13)]
        saved = []
        for subject, x, expected in cases:
            prediction = self.save("predict", subject, x)
            state = self.events[prediction]["state"]
            self.assertEqual(state["value"], expected)
            self.assertTrue(state["act"])
            saved.append(prediction)

        self.save("teach", "s", 59, SIGNAL[59])
        for (subject, x, _), prediction in zip(cases, saved):
            with self.subTest(subject=subject):
                answer = self.call("ask", subject, x)
                self.conflict(answer, composed=True)
                self.assertIsNone(answer["answer"])
                recall = self.call("recall", prediction, "--native")
                self.conflict(recall, composed=True)
                self.assertFalse(recall["usable"])
                self.deny("act", prediction)

        # Check the requested input even when the lesson itself was
        # learned at a measured input that still has an accepted answer.
        self.deny("apply", lesson, 22)
        good = self.save("apply", lesson, 0)
        self.assertEqual(self.events[good]["state"]["value"], 20)

    def test_a_recomputed_checksum_cannot_change_a_joint_receipt(self):
        self.seed(f"teach s 59 {SIGNAL[59]}")
        before = self.path.read_bytes()
        both = engine._both

        def substitute(args, data, native):
            if args == ["--resolve"]:
                return b"accepted|1|7\n"
            return both(args, data, native)

        with patch.object(engine, "_both", side_effect=substitute):
            with self.assertRaisesRegex(ValueError, "proposals disagree"):
                store.resolve(self.path, "predict", ["s", "60"], op="blocked")
        self.assertEqual(self.path.read_bytes(), before)
        prediction = self.save("predict", "s", 60)
        self.save("teach", "other", 0, 1)
        saved = self.path.read_bytes()
        body = json.loads(saved)
        self.assertEqual((body["version"], body["first"]), (2, len(self.events) - 1))
        self.assertEqual(self.call("recall", prediction)["original_decision"],
                         self.events[prediction]["decision"])
        for field in ("basis", "value", "permission", "missing"):
            events = json.loads(saved)["events"]
            record = events[-2]["decision"]
            if field == "basis":
                record["stages"][0]["basis"] = "a" * 64
            elif field == "permission":
                record["permissions"]["answer"] = 0
            elif field == "missing":
                del events[-1]["decision"]
            else:
                record["value"] = 0
            self.path.write_bytes(store._encode(dict(profile=self.profile, events=events)))
            self.call("history", reject=True)
            self.deny("teach", "other", 1, 2)

    def test_provisional_composition_in_either_order_cannot_grant_permission(self):
        self.seed("teach shift 0 3", "teach shift 1 4", f"teach s 59 {SIGNAL[59]}")
        forecast = self.call("study", "s")["study"]["framework"]["forecast"]
        self.assertEqual(forecast, 1)
        # shift(s(60)) requires evaluating the outer expression on the
        # provisional inner result. s(shift(57)) reaches the same gap.
        for subject, x, expected in (("shift/s", 60, 4), ("s/shift", 57, 1)):
            with self.subTest(subject=subject):
                result = self.call("ask", subject, x)
                self.assertEqual(result["decision"]["status"], "provisional")
                self.assertEqual(result["decision"]["value"], expected)
                self.assertIsNone(result["answer"])
                for gate in ("answer", "act", "learn"):
                    self.assertFalse(result["state"][gate], gate)


if __name__ == "__main__":
    unittest.main(verbosity=2)
