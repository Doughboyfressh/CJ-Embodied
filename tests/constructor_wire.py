"""Check rule-maker claims even when both backends agree on a forged audit."""

import unittest

if __package__:
    from . import language_wire, utility_wire
else:
    import language_wire
    import utility_wire


class ConstructorWire(unittest.TestCase):
    output = staticmethod(utility_wire.UtilityWire.output)
    receive = staticmethod(utility_wire.UtilityWire.receive)
    reject_edits = utility_wire.UtilityWire.reject_edits
    audit = utility_wire.UtilityWire.audit
    trees = language_wire.LanguageWire.trees
    balanced = language_wire.LanguageWire.balanced

    history = "qpsqprqppqspqsqqrqssrqsrqrqsssrppqrp"
    active = ":constructor:4:5,5,1,1:4,0,0,1,1,0,1,0,1,0,0,1,0,1,1,2,2,3,0,0,3,10,3,0,1,2"

    def promote(self, wire, claim, bit):
        """Give a forged p,q versus r,s constructor its true optimal search."""
        fields = wire.split(":")
        self.assertEqual(fields[4], "search")
        fields[1], fields[5], fields[6], fields[10] = str(1 + 2 * bit), "21", "3", self.trees[bit]
        index = fields.index("constructor")
        weights = ("5,5,1,1", "1,1,5,5")[bit]
        fields[index + 1:index + 4] = ["4", weights, claim]
        return ":".join(fields)

    def test_source_word_and_entire_map_must_replay(self):
        plan, wire, reject = self.audit(self.history)
        report = plan["constructor"]
        self.assertEqual((report["status"], report["map"], report["predicted"], report["members"]),
                         ("active", [3, 0, 1, 2], 0, [1, 2]))
        program = report["program"]
        self.assertEqual(program["word"], "HXH")
        self.assertEqual(program["source"]["conflict"], [137, 169])
        self.assertEqual(program["source"]["transitions"], [[1, 1], [2, 2], [3, 0], [0, 3]])
        self.assertEqual([r["lesson"] for r in program["design"]], list(range(177, 206, 4)))
        self.assertEqual([r["ordinary"] for r in program["design"]], [0, 0, 0, 0, 0, 1, 0, 0])
        self.assertEqual([r["actual"] for r in program["design"]], [1, 1, 1, 0, 1, 1, 0, 1])
        self.assertEqual([r["lesson"] for r in report["trials"]], list(range(209, 246, 4)))
        block = self.active
        self.assertIn(block + ":language:0:1,1,1,1:-", wire)
        reject(block, [
            "", block + block, block + ",0", block[:-2],
            block.replace(":4:", ":04:"), block.replace(":4,", ":3,"),
            block.replace(":5,5,1,1:", ":1,1,1,1:"), block.replace(",10,", ",010,"),
            block.replace(",10,", ",5,"), block.replace("2,2,3,0", "2,2,3,1"),
            block[:-7] + "3,1,0,2",  # preserves the entire visible forecast
            # HHXHXXH generates identical maps on this history, but is longer.
            block.replace(",10,", ",150,"),
            # Conjugating both source and map by the permutation (1 3)
            # preserves every forecast, but violates canonical visit order.
            ":constructor:4:5,5,1,1:4,0,0,1,1,0,1,0,1,0,0,1,0,3,3,0,1,1,0,2,2,10,1,2,3,0",
        ])
        reject(wire, [wire.replace(self.trees[0], self.balanced)
                      .replace("w:1:28:13:search:21:3:", "w:2:28:13:search:24:2:")])
        # Both routes identify q in two questions. The old policy matters.
        reject("209;2,1;2,1;2,1;2,1/", ["209;2,1;1,2;2,1;2,1/"])
        before, _, reject = self.audit(self.history, omit_last=True)
        self.assertNotIn("constructor", before)
        reject(":language:", [block + ":language:"])

    def test_monitor_observes_the_answer_only_after_its_forecast(self):
        # q and s give the same new event and hence the same next map.
        # The last forecast is right for q and wrong for s.
        accepted, _, reject = self.audit(self.history + "q")
        failed, wire, reject_failed = self.audit(self.history + "s")
        good, bad = accepted["constructor"], failed["constructor"]
        self.assertEqual(good["program"], bad["program"])
        self.assertEqual(good["trials"][:-1], bad["trials"][:-1])
        for report in (good, bad):
            last = report["trials"][-1]
            self.assertEqual((last["phase"], last["lesson"], last["map"], last["predicted"]),
                             ("monitor", 251, [3, 0, 1, 2], 0))
            self.assertEqual((report["map"], report["predicted"]), ([2, 0, 1, 3], 1))
        self.assertEqual((good["status"], good["weights"]), ("active", [1, 1, 5, 5]))
        self.assertEqual((bad["status"], bad["retired"]), ("retired", 251))
        self.assertEqual(bad["weights"], failed["language"]["weights"])
        reject(",10,2,0,1,3:language:", [",10,3,0,1,2:language:"])
        claim = wire.split(":constructor:")[1].split(":")[2]
        reject_failed(wire, [self.promote(wire, claim, 1)])

    def test_equal_shortest_words_cannot_be_resolved_by_later_evidence(self):
        for history, claims in [
            # HXX and XHH both pass every trial, ending at the same map.
            ("psspqrprrprrqqspqrsqpqpqpqpqqpppqqpq",
             ["4,0,0,1,1,0,1,0,1,0,1,1,0,1,3,2,2,0,3,3,2,11,3,3,3,3",
              "4,0,0,1,1,0,1,0,1,0,1,1,0,1,3,2,2,0,3,3,2,12,3,3,3,3"]),
            # Both HXXXXX and XHHXXX fit during design. Only XHHXXX
            # survives all later observations, too late to select it.
            ("spsqsqsqrsrsrrpsqrqrprsqsqsppqsppqrs",
             ["3,0,0,1,1,0,1,0,1,1,0,1,2,1,0,0,1,0,103,1,1,1"]),
        ]:
            with self.subTest(history=history):
                plan, wire, reject = self.audit(history)
                for key in ("representation", "boundary", "language"):
                    self.assertIsNone(plan[key]["program"])
                self.assertEqual(plan["constructor"], dict(
                    status="none", weights=plan["language"]["weights"], program=None,
                    map=[], predicted=None, members=[], retired=None, trials=[]))
                reject(wire, [self.promote(wire, claim, 0) for claim in claims])

    def test_later_success_cannot_supply_missing_design_evidence(self):
        # Every proposed word is uniquely shortest, fits all ten trials
        # and beats both controls in both phases.
        for history, claim, bit in [
            # HXX saw only event 1 at steps 17..24. Step 25 is event 0,
            # but its target is the first check, outside training.
            ("qsppqqsqppqqrsqpqqqsqqsqqrsqqrrrspqs",
             "3,0,0,1,1,0,1,0,1,0,1,0,2,1,1,2,2,0,11,0,0,0", 0),
            # XXH saw only group 1 at steps 18..25. The first group 0
            # in the continuation appears two checks later.
            ("srpspsqrssrqsqrrpssssrssssrpsrssrqpr",
             "3,0,0,1,1,0,1,0,1,1,0,1,1,0,2,2,0,1,14,0,2,1", 1),
            # HX is ordinary replay. There is no evidence for replacing it.
            ("ssqprsqpsrrrssqqprsprsqqqprspssqpssq",
             "3,0,0,1,1,0,1,0,1,1,1,0,1,1,0,2,0,2,5,2,2,2", 0),
        ]:
            with self.subTest(history=history):
                plan, wire, reject = self.audit(history)
                for key in ("representation", "boundary", "language", "constructor"):
                    self.assertIsNone(plan[key]["program"])
                reject(wire, [self.promote(wire, claim, bit)])

    def test_old_fit_blocks_new_design_even_when_it_loses(self):
        for history, layer, status, claim in [
            ("spsqpsqprqsqpsqqsqprqqqpsssssrprpssr", "representation", "outscored",
             "3,0,0,1,1,0,1,0,1,1,0,0,2,1,0,2,0,0,23,2,2,2"),
            ("qprsssssrsrrqpsrpsqqpsprsqprsqqqqprs", "boundary", "outscored",
             "3,0,0,1,1,0,1,0,1,0,1,1,1,0,2,2,0,1,36,0,2,1"),
            ("qrqrqspqrqrpqppqrqspqqspqqspppqpppqr", "language", "rejected",
             "3,0,0,1,1,0,1,0,1,0,1,0,2,1,0,2,0,0,47,2,2,2"),
        ]:
            with self.subTest(layer=layer):
                plan, wire, reject = self.audit(history)
                self.assertEqual(plan[layer]["status"], status)
                self.assertIsNone(plan["constructor"]["program"])
                reject(wire, [self.promote(wire, claim, 0)])

    def test_perfect_predictions_cannot_override_cost_ties_or_older_winners(self):
        for history, totals, winner, bit in [
            ("qssqsspsqssqrrsqrrrrrsspssprsspsrrsr", [7, 7, 8], None, 1),
            ("sqssprspsrsqrsprsprsspssprsspssqrrrr", [8, 9, 8], None, 1),
            ("rsqsrspsrsqrprqrqssqrspqsrrrrsqrsppq", [5, 8, 8], "revision", 1),
            ("qprsqspqsqrsqsqsqssrqpqpppppppqqqppp", [5, 7, 8], "utility", 0),
        ]:
            with self.subTest(history=history):
                plan, wire, reject = self.audit(history)
                report = plan["constructor"]
                self.assertEqual(report["status"], "superseded" if winner else "rejected")
                if winner:
                    self.assertEqual(plan[winner]["status"], "active")
                self.assertEqual(report["weights"], plan["language"]["weights"])
                self.assertTrue(all(t["predicted"] == t["actual"] for t in report["trials"]))
                validation = report["trials"][6:]
                self.assertEqual([sum(t[k] for t in validation) for k in ("cost", "baseline", "uniform")],
                                 totals)
                claim = wire.split(":constructor:")[1].split(":")[2]
                reject(wire, [self.promote(wire, claim, bit)])


if __name__ == "__main__":
    unittest.main()
