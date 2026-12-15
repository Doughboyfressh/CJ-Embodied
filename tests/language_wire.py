"""Verify a replacement language even when both backends agree on forged claims."""

import unittest

if __package__:
    from . import utility_wire
else:
    import utility_wire


class LanguageWire(unittest.TestCase):
    output = staticmethod(utility_wire.UtilityWire.output)
    receive = staticmethod(utility_wire.UtilityWire.receive)
    reject_edits = utility_wire.UtilityWire.reject_edits
    audit = utility_wire.UtilityWire.audit

    history = "pspqrqqrpspqrprssqsspqsspqrp"
    active = ":language:4:1,1,5,5:4,0,0,1,1,0,1,0,1,0,1,0,1,1,2,3,2,2,3,0,1,1"
    balanced = "15,2,28,28,13,13/3,1,28,13/1/2/12,3,28,13/4/8"
    trees = ("15,1,28,13,13,13/1/14,2,28,13,13/2/12,3,28,13/4/8",
             "15,3,28,28,28,13/7,2,28,28,13/3,1,28,13/1/2/4/8")

    def promote(self, wire, claim, bit):
        """Give a forged p,q versus r,s program its actual optimal tree and cost."""
        fields = wire.split(":")
        self.assertEqual(fields[4], "search")
        fields[1], fields[5], fields[6], fields[10] = str(1 + 2 * bit), "21", "3", self.trees[bit]
        first = fields.index("language")
        weights = ("5,5,1,1", "1,1,5,5")[bit]
        fields[first + 1:first + 4] = ["4", weights, claim]
        return ":".join(fields)

    def test_every_transition_and_the_state_id_must_replay(self):
        plan, wire, reject = self.audit(self.history)
        rule = plan["language"]
        self.assertEqual(rule["program"], dict(
            classes=[0, 0, 1, 1], events=[0, 1, 0, 1], outputs=[0, 1, 0, 1],
            transitions=[[1, 2], [3, 2], [2, 3], [0, 1]],
            counts=[[3, 1], [1, 3], [2, 3], [3, 1]], conflict=[113, 125],
            distinctions=[[0, 1, []], [0, 2, [0]], [0, 3, []], [1, 2, []], [1, 3, [0]], [2, 3, []]]))
        self.assertEqual((rule["status"], rule["state"], rule["predicted"], rule["members"]),
                         ("active", 1, 1, [3, 4]))
        self.assertEqual(rule["weights"], [1, 1, 5, 5])
        self.assertEqual(plan["boundary"]["weights"], [1, 1, 1, 1])
        block = self.active
        self.assertIn(block + ":boundary:0:1,1,1,1:-", wire)
        reject(block, [
            "", block + block, block + ",0", block[:-2],
            block.replace(":4:", ":04:"), block.replace(":4,", ":04,"),
            block.replace(":1,1,5,5:", ":1,1,1,1:"), block.replace(":4,", ":3,"),
            block.replace("3,2,2,3", "3,2,2,0"),
            block[:-1] + "3",  # same output and weights, different hidden state
            # Equivalent event code with the columns swapped in states 1 and 3.
            ":language:4:1,1,5,5:4,0,0,1,1,0,1,1,0,0,1,0,1,1,2,2,3,2,3,1,0,1",
            # Renaming states 1 and 3 preserves all predictions, but violates visit order.
            ":language:4:1,1,5,5:4,0,0,1,1,0,1,0,1,0,1,0,1,3,2,0,3,2,1,1,2,3",
        ])
        # The balanced search is legal, costs 24 at today's weights and loses.
        reject(wire, [wire.replace(self.trees[1], self.balanced)
                      .replace("w:3:28:13:search:21:3:", "w:2:28:13:search:24:2:")])
        # Both history routes identify q in two steps. Only one is optimal
        # at the policy's earlier weights. The recorded score stays unchanged.
        reject("173;2,1;2,1;", ["173;2,1;1,2;"])
        before, _, reject = self.audit(self.history, omit_last=True)
        self.assertNotIn("language", before)
        reject(":revision:", [block + ":revision:"])

    def test_two_events_can_be_needed_to_disprove_a_state_merge(self):
        plan, _, reject = self.audit("sqspprpsqrprpsppsqsqsqrprprp")
        rule = plan["language"]
        self.assertEqual((rule["state"], rule["predicted"]), (2, 1))
        self.assertIn([0, 2, [1, 0]], rule["program"]["distinctions"])
        # Redirecting both edges of state 1 to state 0 preserves the
        # immediate output of each destination but changes later predictions.
        reject(":language:4:1,1,5,5:4,0,0,1,1,0,1,0,1,1,0,1,0,1,1,2,2,1,3,1,0,2", [
            ":language:4:1,1,5,5:4,0,0,1,1,0,1,0,1,1,0,1,0,1,1,0,0,1,3,1,0,2",
        ])

    def test_complete_larger_machine_cannot_replace_the_minimum(self):
        plan, _, reject = self.audit("qsqsqrrrspqrrspqsqsqsqrsppqr")
        self.assertEqual(plan["language"]["program"]["outputs"], [0, 1])
        # Both machines fit all observations, exercise every edge during
        # design and propose the same next output. The third state duplicates 1.
        reject(":language:4:1,1,5,5:2,0,0,1,1,0,1,0,1,0,1,0,1,1,0,1", [
            ":language:4:1,1,5,5:3,0,0,1,1,0,1,0,1,0,1,1,0,1,2,0,1,0,2",
        ])

    def test_equally_small_machines_can_disagree_on_the_next_answer(self):
        plan, wire, reject = self.audit("rrqssspspsprqssspspsprprprqr")
        self.assertIsNone(plan["language"]["program"])
        # Both agree on all 28 observations and pass both cost comparisons.
        # The same 17 transitions support separate four-state explanations.
        reject(wire, [
            self.promote(wire, "4,0,0,1,1,0,1,0,1,1,1,0,1,1,1,2,3,3,0,2,2,1", 1),
            self.promote(wire, "4,0,0,1,1,0,1,0,1,1,1,0,1,1,3,2,0,3,1,2,2,2", 0),
        ])

    def test_later_success_cannot_supply_missing_design_evidence(self):
        for history, claim in [
            # Four fully witnessed four-state machines fit. Two fail later,
            # but validation cannot resolve the original ambiguity.
            ("pprsqrrrsprrsqrrsprrsqsprsqs", "4,0,0,1,1,0,1,0,1,0,0,1,1,1,3,2,2,3,1,2,0,0"),
            # The first transition out of state 2 on event 1 would use
            # the first held-out answer as its training target.
            ("qpqpqqpprpqqpqqppspsqqppsqpq", "3,0,0,1,1,0,1,0,1,0,0,1,1,0,2,0,0,1,0"),
            # No identical six-output histories followed by opposite bits.
            ("qsppqspqsqrqrqrqsqspqrqspqsp", "2,0,0,1,1,0,1,0,1,0,1,0,1,0,0,0"),
        ]:
            with self.subTest(history=history):
                plan, wire, reject = self.audit(history)
                for key in ("representation", "boundary", "language"):
                    self.assertIsNone(plan[key]["program"])
                reject(wire, [self.promote(wire, claim, 0)])

    def test_failed_earlier_comparison_cannot_reopen_model_design(self):
        for history, layer, claim in [
            ("rqrppqrpqrqsqrqspqsqsppqsqrq", "representation", "2,0,0,1,1,0,1,0,1,1,0,1,1,1,0,0"),
            ("pqrqssrqrqrprpsrqrqsrpsrqrqs", "boundary", "3,0,0,1,1,0,1,0,1,0,1,0,0,1,2,1,1,1,1"),
        ]:
            with self.subTest(layer=layer):
                plan, wire, reject = self.audit(history)
                self.assertEqual(plan[layer]["status"], "outscored")
                self.assertIsNone(plan["language"]["program"])
                reject(wire, [self.promote(wire, claim, 1)])

    def test_must_beat_both_validation_controls_and_respect_priority(self):
        for suffix, status, totals in [
            ("rpspqrqqrp", "rejected", [7, 7, 8]),
            ("rpsqrprrqq", "rejected", [8, 9, 8]),
            ("rprrpspppp", "superseded", [4, 7, 8]),
        ]:
            with self.subTest(suffix=suffix):
                plan, wire, reject = self.audit(self.history[:18] + suffix)
                rule = plan["language"]
                self.assertEqual(rule["status"], status)
                self.assertTrue(all(r["predicted"] == r["actual"] for r in rule["trials"]))
                self.assertEqual([sum(r[k] for r in rule["trials"][6:])
                                  for k in ("cost", "baseline", "uniform")], totals)
                if status == "superseded":
                    self.assertEqual(plan["revision"]["status"], "active")
                claim = wire.split(":language:")[1].split(":")[2]
                reject(wire, [self.promote(wire, claim, rule["predicted"])])

    def test_wrong_state_retires_even_on_identical_costs(self):
        plan, _, reject = self.audit("sqppsrrrqppppsrrqpppsqsrqpsrp")
        rule = plan["language"]
        self.assertEqual((rule["status"], rule["retired"]), ("retired", 203))
        self.assertEqual(rule["trials"][-1], dict(lesson=203, phase="monitor", state=1,
                                                  predicted=1, actual=0, cost=2, baseline=2, uniform=2))
        # Advance on the observed event even after the failed trial.
        self.assertEqual((rule["state"], rule["predicted"]), (0, 0))
        reject(":language:3:1,1,1,1:2,0,1,1,0,0,0,1,1,0,1,0,1,0,1,0", [
            ":language:4:1,1,1,1:2,0,1,1,0,0,0,1,1,0,1,0,1,0,1,0",
            ":language:3:1,1,1,1:2,0,1,1,0,0,0,1,1,0,1,0,1,0,1,1",
        ])


if __name__ == "__main__":
    unittest.main(verbosity=2)
