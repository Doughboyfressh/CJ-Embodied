"""Reject fabricated changes of representation even on matching engine outputs."""

import unittest

if __package__:
    from . import utility_wire
else:
    import utility_wire


class BoundaryWire(unittest.TestCase):
    output = staticmethod(utility_wire.UtilityWire.output)
    receive = staticmethod(utility_wire.UtilityWire.receive)
    reject_edits = utility_wire.UtilityWire.reject_edits
    audit = utility_wire.UtilityWire.audit

    history = "prrqrsqqppqqrpqqqrrsqqspsprr"
    active = ":boundary:4:1,1,5,5:47,1,8,9,0,0,1,1,6,0,1,2,4,8,16,1"
    right = "15,3,28,28,28,13/7,2,28,28,13/3,1,28,13/1/2/4/8"
    left = "15,1,28,13,13,13/1/14,2,28,13,13/2/12,3,28,13/4/8"
    balanced = "15,2,28,28,13,13/3,1,28,13/1/2/12,3,28,13/4/8"

    def test_recoverability_counts_contexts_including_all_copies(self):
        strategy, wire, reject = self.audit(self.history)
        report = strategy["boundary"]
        self.assertEqual(report["status"], "active")
        self.assertEqual(report["program"], dict(
            classes=[0, 0, 1, 1], lags=[1, 2, 3, 4, 6], degree=1, terms=[0, 1, 2, 4, 8, 16],
            counts=[2, 1, 1, 0, 1, 0, 0, 0, 2, 0, 0, 1, 0, 0, 0, 0,
                    2, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 1, 0, 0, 0],
            recoverable=8, witnesses=[[137, 141], [137, 145], [137, 149], [125, 137], [129, 137]],
            checks=[[1, 2, 4, 11, 16, 28], [1, 2, 8, 11], [1, 4, 8, 11, 16, 22],
                    [1, 11, 22, 28], [2, 4, 16, 22], [2, 8, 22, 28], [4, 8, 16, 28]]))
        # Context zero had two observations. Removing only one copy
        # leaves a duplicate. Removing both makes its answer ambiguous.
        # All ten comparison cases and the next forecast are distinct
        # from one another and absent from the fit.
        self.assertTrue(all(row["inferred"] for row in report["trials"]))
        contexts = [row["operands"] for row in report["trials"]] + [report["operands"]]
        self.assertEqual([sum(bit << i for i, bit in enumerate(row)) for row in contexts],
                         [17, 3, 7, 14, 12, 25, 18, 21, 10, 5, 27])
        self.assertEqual((report["operands"], report["members"]), ([1, 1, 0, 1, 1], [3, 4]))
        block = self.active
        reject(block, [
            "", block + block, block + ",0", block[:-2], block[:-1] + "0",
            block.replace(":4:", ":04:"), block.replace(":1,1,5,5:", ":1,1,1,1:"),
            block.replace(":47,", ":047,"), block.replace(":47,", ":31,"),
            block.replace("47,1,8,9", "47,1,9,9"), block.replace("47,1,8,9", "47,1,8,12"),
            block.replace("6,0,1,2,4,8,16", "5,0,1,2,4,8,16"),
            # Reordering terms, inserting two cancelling constants, and
            # complementing all five inputs and the result preserve predictions.
            block.replace("6,0,1,2,4,8,16", "6,1,0,2,4,8,16"),
            block.replace("6,0,1,2,4,8,16", "8,0,0,0,1,2,4,8,16"),
            ":boundary:4:1,1,5,5:47,1,8,9,1,1,0,0,6,0,1,2,4,8,16,0",
        ])
        # A valid search on the same bank, with correctly recomputed cost,
        # still loses to the optimum at the learned weights.
        self.assertIn(self.right, wire)
        reject(wire, [wire.replace(self.right, self.balanced)
                      .replace("w:3:28:13:search:21:3:", "w:2:28:13:search:24:2:")])
        # Both paths identify q in two questions. Only the first path
        # belongs to the optimum at the historical policy's weights.
        reject("169;2,1;2,1;", ["169;2,1;1,2;"])

    def test_interactions_have_local_masks_and_one_independent_check(self):
        history = "pspspqqprsprqrrrrqssspqqpqqs"
        plan, wire, reject = self.audit(history)
        report = plan["boundary"]
        self.assertEqual(report["program"]["lags"], [1, 2, 3, 6])
        self.assertEqual(report["program"]["checks"], [[0, 2, 4, 6, 9, 11, 13, 15]])
        self.assertEqual(report["operands"], [1, 0, 0, 0])
        self.assertEqual(report["members"], [1, 2])
        self.assertEqual(plan["representation"]["weights"], [1, 2, 1, 2])
        block = ":boundary:4:5,5,1,1:39,2,8,12,0,0,1,1,6,0,1,4,5,6,8,0"
        self.assertIn(block + ":representation:0:1,2,1,2:-", wire)
        reject(block, [
            block.replace("39,2,8,12", "39,1,8,12"), block.replace("39,2,8,12", "39,2,12,12"),
            # These edits preserve today's answer. The last variable is
            # local bit 3, even though its time lag is six.
            block.replace("4,5,6,8,0", "4,5,6,32,0"), block.replace("4,5,6,8,0", "3,5,6,8,0"),
        ])
        before, _, reject = self.audit(history, omit_last=True)
        self.assertNotIn("boundary", before)
        reject(":revision:", [block + ":revision:"])

    def test_better_holdout_cannot_break_a_fit_tie(self):
        # Same four lags, degree, eight recoverable and twelve observed
        # contexts. Only the second grouping predicts all ten holdouts.
        # Both deployments produce the same tree, with different costs.
        plan, wire, reject = self.audit("pprrqprsqqpspqspspsssspppssp")
        report = plan["boundary"]
        self.assertEqual(report["status"], "outscored")
        self.assertEqual(report["program"]["classes"], [0, 1, 0, 1])
        winner = ":boundary:1:12,5,4,11:30,2,8,12,0,1,0,1,4,0,1,6,9,0"
        other = ":boundary:4:5,1,1,5:30,2,8,12,0,1,1,0,3,3,10,12,0"
        self.assertIn(winner, wire)
        reject(wire, [wire.replace(winner, other).replace(":search:61:", ":search:21:")])

    def test_a_weaker_self_check_cannot_be_promoted_after_validation(self):
        plan, wire, reject = self.audit("psprspqqssqsprprsqppprqppsss")
        report = plan["boundary"]
        self.assertEqual(report["status"], "outscored")
        # Both are four-input parity laws. The second recovers just
        # four distinct contexts but would pass both later comparisons.
        winner = ":boundary:1:1,1,1,1:53,1,10,10,0,0,1,1,4,1,2,4,8,0"
        other = ":boundary:4:5,1,1,1:57,1,4,6,0,1,1,1,4,1,2,4,8,0"
        self.assertIn(winner, wire)
        reject(wire, [wire.replace(winner, other).replace(self.balanced, self.left)
                      .replace("w:2:28:13:search:8:2:", "w:1:28:13:search:13:3:")])

    def test_a_perfect_interpolant_cannot_supply_its_own_check(self):
        # This cubic predicts every held-out state and improves both
        # question counts. But all eight distinct rows were needed to fit
        # eight coefficients, leaving zero independent parity checks.
        plan, wire, reject = self.audit("rqrrrsqqrqqprrrsqpspqqsssspp")
        self.assertIsNone(plan["boundary"]["program"])
        absent = ":boundary:0:3,1,1,1:-"
        cubic = ":boundary:4:1,1,5,5:11,3,0,8,0,0,1,1,4,1,4,6,7,1"
        self.assertIn(absent, wire)
        reject(wire, [wire.replace(absent, cubic).replace(self.left, self.right)
                      .replace("w:1:28:13:search:11:3:", "w:3:28:13:search:21:3:")])

    def test_no_second_fit_after_a_failed_two_input_comparison(self):
        plan, wire, reject = self.audit("rsssqrrppqrqrssqsrqqqrqsssqs")
        self.assertEqual(plan["representation"]["status"], "outscored")
        self.assertIsNone(plan["boundary"]["program"])
        # A three-input program would pass. An earlier representation
        # already fit, so seeing its failure cannot reopen model selection.
        absent = ":boundary:0:1,1,1,1:-"
        later = ":boundary:4:1,1,5,5:26,2,8,8,0,0,1,1,4,0,2,3,4,1"
        self.assertIn(absent, wire)
        reject(wire, [wire.replace(absent, later).replace(self.balanced, self.right)
                      .replace("w:2:28:13:search:8:2:", "w:3:28:13:search:21:3:")])

    def test_priority_holds_even_on_the_identical_tree(self):
        plan, wire, reject = self.audit("qpqpqpppqrpsqpspprpprrpqspsp")
        self.assertEqual(plan["revision"]["status"], "active")
        self.assertEqual(plan["boundary"]["status"], "superseded")
        self.assertIn(":boundary:5:3,1,1,1:", wire)
        reject(wire, [wire.replace(":boundary:5:3,1,1,1:", ":boundary:4:5,1,1,1:")
                      .replace(":search:11:", ":search:13:")])

    def test_monitor_uses_the_predicted_state_even_when_costs_tie(self):
        plan, wire, reject = self.audit("pqprspqpspppqrqpsrrqqppsppsrq")
        report = plan["boundary"]
        self.assertEqual(report["status"], "retired")
        trial = report["trials"][-1]
        self.assertEqual(report["retired"], trial["lesson"])
        self.assertEqual((trial["predicted"], trial["actual"]), (0, 1))
        self.assertEqual([trial[k] for k in ("cost", "baseline", "uniform")], [2, 2, 2])
        # Today it favors q,r,s. The balanced tree also wins with
        # those weights, so changing only the cost would be plausible.
        self.assertIn(":boundary:3:1,1,1,1:", wire)
        reject(wire, [wire.replace(":boundary:3:1,1,1,1:", ":boundary:4:1,5,5,5:")
                      .replace(":search:8:", ":search:32:")])


if __name__ == "__main__":
    unittest.main(verbosity=2)
