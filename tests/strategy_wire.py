"""A proposed search must agree with the journal, even if both backends agree."""

import unittest

if __package__:
    from . import induction_wire
else:
    import induction_wire


class StrategyWire(unittest.TestCase):
    output = staticmethod(induction_wire.InductionWire.output)
    receive = staticmethod(induction_wire.InductionWire.receive)
    reject_edits = induction_wire.InductionWire.reject_edits

    @staticmethod
    def thresholds():
        # Learn switches at 2, 3, 4 and 5. All use a=x+10 below the
        # switch and b=x+20 above it. Both values at each separating
        # input have already appeared in the supporting lessons.
        commands = induction_wire.InductionWire.library(2)
        for name in "pqrs":
            commands += [f"catalog {name} v3", f"scope {name} induce"]
        for cut, name in enumerate("pqrs", 2):
            commands += [f"teach {name} {x} {x + (10 if x < cut else 20)}"
                         for x in range(cut - 2, cut + 2)]
            commands += [f"predict {name} 0", f"learn {len(commands) + 1}"]
        # Freeze three independent searches. Reversing the roles makes
        # four transfers tie on w. A single whole skill cannot explain it.
        for name in "wmn":
            commands += [f"catalog {name} v3", f"scope {name} invent2"]
        return commands + ["teach w 0 20", "teach w 6 16", "predict w 3"]

    def test_cost_and_shape_must_describe_the_same_search(self):
        commands = self.thresholds()
        rows = self.output(commands, "--view", "49", "--audit")
        options = dict(view=49, audit=True)
        state, audit = self.receive(commands, rows, **options)[-2:]
        self.assertFalse(state["act"] or state["learn"])
        self.assertEqual(audit["challenge"], dict(name="w", input=3, outputs=[13, 23]))
        strategy = audit["strategy"]
        self.assertEqual((strategy["cost"], strategy["depth"], strategy["partitions"]), (8, 2, 3))
        self.assertEqual([b["next"]["input"] for b in strategy["tree"]["branches"]], [2, 4])
        header = "w:3:13:23:search:8:2:3:0:///:"
        tree = "15,3,13,13,23,23/3,2,12,22/1/2/12,4,14,24/4/8"
        self.reject_edits(commands, rows, rows[-1].split("|")[-1], [
            "", "w:3:13:23",  # the root already has four known, reportable values
            header + tree,  # missing partition witnesses
        ], **options)
        self.reject_edits(commands, rows, header + tree, [
            header.replace("w:", "q:") + tree,
            header.replace(":3:13:", ":2:13:") + tree,
            header.replace("13:23", "23:13") + tree,
            header.replace("8:2:3:0", "7:2:3:0") + tree,
            header.replace("8:2:3:0", "8:3:3:0") + tree,
            header.replace("8:2:3:0", "8:2:0:0") + tree,
            header.replace("8:2:3:0", "8:2:7:0") + tree,
            header.replace("8:2:3:0", "8:2:3:1") + tree,
            # Dropping a subtree and adjusting the cost still conceals
            # a separation the supporting lessons have witnessed.
            header.replace(":8:", ":6:") + tree.replace("3,2,12,22/1/2", "3"),
        ], **options)
        self.reject_edits(commands, rows, tree, [
            tree + "/8", tree[:-2], tree.replace("15,", "7,"),
            tree.replace("/1/2/", "/2/1/"), tree.replace("/4/8", "/8/8"),
            tree.replace("/12,", "/13,"), tree.replace("/12,", "/012,"),
            tree.replace("12,22", "12,12"), tree.replace("12,22", "22,12"),
            tree.replace("14,24", "14,25"), tree.replace("14,24", "14,24,34"),
            tree.replace("3,2,12,22", "3,3,13,23"), tree.replace("12,4,", "12,0,"),
            tree.replace("3,2,", "3,1000,"), tree.replace("14,24", "14,10000"),
        ], **options)

        # Older journals with the same operator receipts still use their
        # original one-question audit. Neither view is interchangeable.
        legacy = [c.replace("scope w invent2", "scope w invent") for c in commands]
        old = self.output(legacy, "--view", "49", "--audit")
        self.assertNotIn("strategy", self.receive(legacy, old, **options)[-1])
        self.assertEqual(rows[:-1], old[:-1])
        with self.assertRaises(ValueError):
            self.receive(legacy, rows, **options)

    def test_partition_witnesses_include_questions_outside_the_tree(self):
        # At 1 all three cycles are distinct. At 2 only c differs. The
        # second question loses, but its existence and values are known.
        commands = []
        for name, cycle in zip("abc", [(10, 11, 10), (10, 12, 10), (10, 13, 20)]):
            commands += [f"catalog {name} v4"]
            commands += [f"teach {name} {x} {cycle[x % 3]}" for x in range(6)]
            commands += [f"predict {name} 1", f"learn {len(commands) + 1}"]
        commands += ["catalog w v3", "scope w invent2", "teach w 0 10", "predict w 1"]
        rows = self.output(commands, "--view", "31", "--audit")
        options = dict(view=31, audit=True)
        strategy = self.receive(commands, rows, **options)[-1]["strategy"]
        self.assertEqual((strategy["partitions"], strategy["depth"]), (2, 1))
        first, second = "1,11,12,13", "2,10,10,20"
        bank = f":{first}/{second}"
        self.reject_edits(commands, rows, bank, [
            ":" + first, f":{second}/{first}", f":{first}/{first}",
            f":{first}/2,10,10", f":{first}/2,10,10,21", f":{first}/2,10,10,10",
            ":1,11,12,14/" + second, f":{first}/3,11,12,13",
        ], **options)
        # Reduce the count as well. The omitted column is independently
        # witnessed by each source lesson and cannot simply disappear.
        trial = rows[-1].split("|")[-1]
        self.reject_edits(commands, rows, trial, [
            trial.replace(":3:1:2:0:", ":3:1:1:0:").replace(bank, ":" + first),
        ], **options)

    def test_weights_cite_each_matching_live_subject_once(self):
        commands = self.thresholds() + [
            "teach m 0 20", "teach m 6 16", "teach m 2 12",
            "predict m 3", "learn 53", "learn 53",  # duplicate p, events 54 and 55
            "teach n 0 20", "teach n 6 16", "teach n 2 22", "teach n 3 13",
            "predict n 3", "learn 60",  # q, event 61
        ]
        rows = self.output(commands, "--view", "49", "--audit")
        options = dict(view=49, audit=True)
        strategy = self.receive(commands, rows, **options)[-1]["strategy"]
        self.assertEqual(strategy["sources"], [[54], [61], [], []])
        self.assertEqual(strategy["cost"], 12)
        self.reject_edits(commands, rows, "54/61//", [
            "55/61//", "53/61//", "22/61//", "61/54//", "54//61/", "54/61/",
            "54/61///", "054/61//", "54/62//", "54,54/61//", "54,55/61//",
        ], **options)
        # The unweighted tree is identical. Forging the cost as well as
        # the sources must not hide a success or resurrect a retired one.
        self.reject_edits(commands, rows, "12:2:3:0:54/61//", ["8:2:3:0:///"], **options)
        commands += ["withdraw 52"]
        after = self.output(commands, "--view", "49", "--audit")
        strategy = self.receive(commands, after, **options)[-1]["strategy"]
        self.assertEqual(strategy["sources"], [[], [61], [], []])
        self.assertEqual(strategy["cost"], 10)
        with self.assertRaises(ValueError):
            self.receive(commands, after[:-1] + [rows[-1]], **options)

    @staticmethod
    def crossing(slopes):
        commands = []
        for name, slope in zip("abc", slopes):
            commands += [f"teach {name} 0 10", f"teach {name} 1 {10 + slope}",
                         f"predict {name} 3", f"learn {len(commands) + 3}"]
        return commands + ["catalog w v3", "scope w invent2", "teach w 0 10", "predict w 1"]

    def test_one_question_can_have_three_outcomes(self):
        commands = self.crossing([3, 1, 2])
        rows = self.output(commands, "--view", "16", "--audit")
        options = dict(view=16, audit=True)
        audit = self.receive(commands, rows, **options)[-1]
        # The short challenge cites the first two, in operator order.
        self.assertEqual(audit["challenge"]["outputs"], [13, 11])
        branches = audit["strategy"]["tree"]["branches"]
        self.assertEqual([branch["output"] for branch in branches], [13, 11, 12])
        self.reject_edits(commands, rows, "w:1:13:11", ["w:1:13:12", "w:1:11:12"], **options)
        self.reject_edits(commands, rows, "7,1,13,11,12/1/2/4", [
            "7,1,13,11,12/2/4/1", "7,1,13,11,11/1/6",
        ], **options)

    def test_leaf_may_retain_indistinguishable_lessons(self):
        commands = self.crossing([1, 1, 2])
        rows = self.output(commands, "--view", "16", "--audit")
        options = dict(view=16, audit=True)
        audit = self.receive(commands, rows, **options)[-1]
        self.assertEqual(audit["strategy"]["tree"], dict(candidates=[1, 2, 3], input=1, branches=[
            dict(output=11, next=dict(candidates=[1, 2])),
            dict(output=12, next=dict(candidates=[3])),
        ]))
        self.reject_edits(commands, rows, "7,1,11,11,12/3/4", [
            "7,1,11,11,12/1/4", "7,1,11,11,12/1/2/4", "7,1,11,12,11/5/2",
        ], **options)

    def test_fallback_cannot_claim_a_complete_tree(self):
        # Two cycles and c=x+9998 agree at 0 and 1. The first disagreement
        # leaves c outside the reportable range, as does every later input.
        commands = []
        for name, cycle in [("a", (9998, 9999)), ("b", (9998, 9999, 9997))]:
            commands += [f"catalog {name} v4"]
            commands += [f"teach {name} {x} {cycle[x % len(cycle)]}" for x in range(6)]
            commands += [f"predict {name} 2", f"learn {len(commands) + 1}"]
        commands += ["teach c 0 9998", "teach c 1 9999", "predict c 2", "learn 21",
                     "catalog w v3", "scope w invent2", "teach w 0 9998", "predict w 2"]
        rows = self.output(commands, "--view", "26", "--audit")
        options = dict(view=26, audit=True)
        audit = self.receive(commands, rows, **options)[-1]
        self.assertNotIn("strategy", audit)
        self.assertEqual(audit["challenge"], dict(name="w", input=2, outputs=[9998, 9997]))
        header = "w:2:9998:9997"
        self.reject_edits(commands, rows, header, [
            header + ":search:3:1:1:0://:7,2,9998,9997,9999/1/2/4:2,9998,9997,9999",
            header + ":search:3:1:1:0://:7,2,9998,9997,10000/1/2/4:2,9998,9997,10000",
        ], **options)


if __name__ == "__main__":
    unittest.main(verbosity=2)
