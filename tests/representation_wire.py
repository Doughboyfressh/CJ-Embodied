"""Both engines must justify the learned classes, operation and deployed search."""

import unittest

if __package__:
    from . import utility_wire
else:
    import utility_wire


class RepresentationWire(unittest.TestCase):
    output = staticmethod(utility_wire.UtilityWire.output)
    receive = staticmethod(utility_wire.UtilityWire.receive)
    reject_edits = utility_wire.UtilityWire.reject_edits
    audit = utility_wire.UtilityWire.audit

    history = "pqsqsqqpsssqqqrprprssrpspqsp"
    model = "3,1,4,0,1,1,2,0,1,2,2,0,1,1,2,0,0,1,1,0,3,4,1,2,0,0"
    active = ":representation:4:5,1,1,1:" + model
    weighted = "15,1,28,13,13,13/1/14,2,28,13,13/2/12,3,28,13/4/8"
    balanced = "15,2,28,28,13,13/3,1,28,13/1/2/12,3,28,13/4/8"

    def test_the_first_unseen_pair_has_a_canonical_completion(self):
        strategy, wire, reject = self.audit(self.history)
        report = strategy["representation"]
        self.assertEqual(report["program"], dict(
            classes=[0, 1, 1, 2], lags=[1, 4],
            table=[[0, 1, 2], [2, 0, 1], [1, 2, 0]],
            counts=[[0, 1, 1], [0, 3, 4], [1, 2, 0]]))
        self.assertNotIn([0, 0], [t["operands"] for t in report["trials"]])
        self.assertEqual((report["operands"], report["predicted"], report["members"]),
                         ([0, 0], 0, [1]))
        self.assertEqual(strategy["utility"]["weights"], [1, 3, 3, 3])
        self.assertEqual((strategy["cost"], strategy["depth"]), (13, 3))
        block = self.active
        reject(block, [
            "", block + block, block + ",0", block[:-2], block[:-1] + "1",
            block.replace(":4:", ":04:"), block.replace(":5,1,", ":05,1,"),
            block.replace(":3,1,4,", ":03,1,4,"), block.replace(":3,1,4,", ":3,0,4,"),
            block.replace("0,3,4,1,2,0,0", "0,4,3,1,2,0,0"),  # still twelve cases
            # These edits preserve every prediction and deployment weight.
            # First rename states 1 and 2, then separately reverse both
            # operands and transpose the operation and support counts.
            ":representation:4:5,1,1,1:3,1,4,0,2,2,1,0,1,2,2,0,1,1,2,0,0,1,1,1,0,2,0,4,3,0",
            ":representation:4:5,1,1,1:3,4,1,0,1,1,2,0,2,1,1,0,2,2,1,0,0,0,1,1,3,2,1,4,0,0",
        ])
        # The balanced tree separates all four schedules. Even a correct
        # recount at today's weights cannot make it the chosen optimum.
        reject(wire, [wire.replace("w:1:28:13:search:13:3:", "w:2:28:13:search:16:2:")
                      .replace(self.weighted, self.balanced)])
        # The same root with a different subtree ties on cost and depth.
        reject("14,2,28,13,13/2/12,3,28,13/4/8", ["14,3,28,28,13/6,2,28,13/2/4/8"])

    def test_a_better_holdout_cannot_break_a_tie_between_codes(self):
        strategy, wire, reject = self.audit("qpsprqprrsrpsqppsrssrrppqprs")
        report = strategy["representation"]
        self.assertEqual(report["status"], "outscored")
        self.assertEqual(report["program"]["classes"], [0, 0, 1, 1])
        # At lags 5,6 both XOR on 0011 and equality on 0110 explain
        # twelve outcomes in four cells. Only the second predicts every
        # held-out outcome, costing 10 + 7 versus 12 + 8. It lost the fit
        # tie. Even with the same balanced tree and adjusted cost it fails.
        winner = ":representation:1:1,1,1,1:2,5,6,0,0,1,1,0,1,1,0,2,3,4,3,0"
        other = ":representation:4:1,5,5,1:2,5,6,0,1,1,0,1,0,0,1,3,4,3,2,1"
        self.assertIn(winner, wire)
        reject(wire, [wire.replace(winner, other).replace(":search:8:", ":search:24:")])

    def test_late_evidence_cannot_supply_an_unseen_candidate(self):
        # q and r map to the same state. With r first appearing at
        # check time, the original operation still predicts perfectly,
        # but there is no earlier evidence to assign that state to r.
        labels = self.history[:18].replace("r", "q") + self.history[18:]
        strategy, wire, reject = self.audit(labels)
        self.assertIsNone(strategy["representation"]["program"])
        absent = ":representation:0:1,1,1,1:-"
        self.assertIn(absent, wire)
        reject(wire, [wire.replace(absent, self.active).replace(self.balanced, self.weighted)
                      .replace("w:2:28:13:search:8:2:", "w:1:28:13:search:13:3:")])
        before, _, reject = self.audit(self.history, omit_last=True)
        self.assertNotIn("representation", before)
        reject(":revision:", [absent + ":revision:"])

    def test_lookback_must_actually_reach_the_earliest_candidate(self):
        # With lags 1 and 4, index 2 supplies the first right operand.
        # Swap p and r within their learned state. Now r appears only at
        # index 1, so its state assignment lacks a single fit witness.
        tail = "qsqsspqqqsssspspsqqspqpsq"
        seen, wire, _ = self.audit("qpr" + tail)
        report = seen["representation"]
        self.assertEqual((report["status"], report["program"]["lags"]), ("active", [1, 4]))
        self.assertEqual(report["members"], [1, 3])
        claim = ":representation:" + wire.split(":representation:")[1].split(":utility:")[0]
        missing, wire, reject = self.audit("qrp" + tail)
        self.assertIsNone(missing["representation"]["program"])
        absent = ":representation:0:1,1,1,1:-"
        self.assertIn(absent, wire)
        reject(wire, [wire.replace(absent, claim).replace(":search:8:", ":search:24:")])

    def test_a_wrong_state_retires_even_at_the_same_question_count(self):
        strategy, wire, reject = self.audit(self.history + "q")
        report = strategy["representation"]
        trial = report["trials"][-1]
        self.assertEqual((trial["predicted"], trial["actual"]), (0, 1))
        self.assertEqual([trial[k] for k in ("cost", "uniform", "baseline")], [2, 2, 2])
        self.assertEqual(report["retired"], trial["lesson"])
        retired = ":representation:3:1,1,1,3:" + self.model
        self.assertIn(retired, wire)
        # The operation again predicts p. Replay the entire active plan,
        # leaving all of today's lessons and other policies untouched.
        old = "15,3,28,28,28,13/7,1,28,13,13/1/6,2,28,13/2/4/8"
        reject(wire, [wire.replace(retired, self.active).replace(old, self.weighted)
                      .replace("w:3:28:13:search:11:3:", "w:1:28:13:search:13:3:")])

    def test_non_cancellative_operation_cannot_borrow_the_ninth_cell(self):
        # The same law explains both streams. In the first, every pair
        # occurs in the fit. Its first column is constant, so cancellation
        # cannot justify any missing entry.
        full, _, reject = self.audit("ssrqrsrrpprspssrqsqrpprspssr")
        report = full["representation"]
        self.assertEqual(report["status"], "active")
        self.assertEqual(report["program"]["table"], [[2, 2, 1], [2, 0, 1], [2, 1, 1]])
        prefix = ":representation:4:1,5,5,1:3,2,5,0,1,1,2,2,2,1,2,0,1,2,1,1,"
        complete = prefix + "1,1,1,1,3,1,1,2,1,1"
        partial = prefix + "1,1,1,1,3,1,1,3,0,1"
        reject(complete, [partial])
        # Here (2,2) first appears during check. Even though filling it
        # with 1 predicts all ten held-out states, the fit leaves it open.
        missing, wire, reject = self.audit("sprrqssqrprrppssqssrrprqppss")
        self.assertIsNone(missing["representation"]["program"])
        absent = ":representation:0:1,1,1,1:-"
        self.assertIn(absent, wire)
        reject(wire, [wire.replace(absent, partial).replace(":search:8:", ":search:24:")])

    def test_an_existing_utility_win_takes_priority_on_the_same_tree(self):
        strategy, wire, reject = self.audit("qqrssqrqpsrrpsqprssprqqrrrps")
        report = strategy["representation"]
        self.assertEqual(strategy["utility"]["status"], "active")
        self.assertEqual((report["status"], report["members"]), ("superseded", [1, 2]))
        self.assertEqual(report["weights"], [1, 1, 1, 1])
        # Both programs open at 1, then ask 2 and 3. Even with the
        # exact cost for the proposed weights, only one may be active.
        prior = ":representation:5:1,1,1,1:"
        self.assertIn(prior, wire)
        reject(wire, [wire.replace(prior, ":representation:4:5,5,1,1:")
                      .replace(":search:9:", ":search:21:")])


if __name__ == "__main__":
    unittest.main(verbosity=2)
