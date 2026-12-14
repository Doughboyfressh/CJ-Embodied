"""Reject false reports of how a search policy earned its score."""

import unittest

if __package__:
    from . import induction_wire, strategy_wire
else:
    import induction_wire
    import strategy_wire


class AssessmentWire(unittest.TestCase):
    output = staticmethod(strategy_wire.StrategyWire.output)
    receive = staticmethod(strategy_wire.StrategyWire.receive)
    reject_edits = strategy_wire.StrategyWire.reject_edits
    options = dict(view=49, audit=True)

    @staticmethod
    def save(commands, names, labels):
        for name, label in zip(names, labels):
            reading = {"p": "2 12", "s": "4 24"}[label]
            commands += [f"teach {name} 0 20", f"teach {name} 6 16", f"teach {name} {reading}"]
            commands += [f"predict {name} 3", f"learn {len(commands) + 1}"]

    def history(self, labels):
        # w still has four possible switches. Freeze every new subject
        # before solving any of them. m and n are already frozen.
        commands = strategy_wire.StrategyWire.thresholds()
        names = "mncdefghijkl"[:len(labels)]
        for name in names[2:]:
            commands += [f"catalog {name} v3", f"scope {name} invent2"]
        self.save(commands, names, labels)
        return commands

    def audit(self, commands):
        rows = self.output(commands, "--view", "49", "--audit")
        state, audit = self.receive(commands, rows, **self.options)[-2:]
        self.assertFalse(state["act"] or state["learn"])
        return rows, audit["strategy"]

    def test_first_trial_must_exclude_its_own_outcome(self):
        commands = self.history("ppp")
        rows, strategy = self.audit(commands)
        # The prefix pp has only one known successor of p. Using the
        # held-out p would give context the one-question path too early.
        review = ":review:1:4,1,1,1:2,1,1,2:66;3,2;2;2;3,2"
        self.assertTrue(rows[-1].endswith(review))
        self.assertEqual(strategy["cost"], 12)
        self.assertEqual(strategy["evaluation"], dict(
            policy="history", weights=[4, 1, 1, 1], context=[1],
            scores=dict(uniform=2, history=1, recent=1, context=2),
            episodes=[dict(lesson=ref, candidate=1) for ref in (56, 61, 66)],
            trials=[dict(lesson=66, paths=dict(uniform=[3, 2], history=[2],
                                              recent=[2], context=[3, 2]))]))
        self.reject_edits(commands, rows, review, [
            "", review + review, review + ":", review + "/", review.replace("review", "trial"),
            ":review:1:4,1,1,1:2,1,1,1:66;3,2;2;2;2",  # leaked label, adjusted score
            review.replace(":1:4,", ":01:4,"), review.replace(":1:4,", ":4:4,"),
            review.replace("4,1,1,1", "3,1,1,1"), review.replace("4,1,1,1", "4,1,1"),
            review.replace("4,1,1,1", "04,1,1,1"), review.replace("4,1,1,1", "4,1,0,1"),
            review.replace("2,1,1,2", "2,1,2,2"), review.replace("2,1,1,2", "2,1,1,02"),
            review.replace("2,1,1,2", "2,1,1"), review.replace("66;", "066;"),
            review.replace("66;", "61;"), review.replace("66;", "65;"),
            review.replace(";2;2;", ";2;"), review.replace(";2;2;", ";2;;"),
            review.replace(";2;2;", ";02;2;"), review.replace(";2;2;", ";2;2;2;"),
        ], **self.options)
        # Recent ties history, context loses, and both refit to the same
        # tree. Updating cost and weights cannot justify choosing either.
        wire = rows[-1].split("|")[-1]
        self.reject_edits(commands, rows, wire, [
            wire.replace(":review:1:4,", ":review:2:3,").replace(":search:12:", ":search:11:"),
            wire.replace(":review:1:4,", ":review:3:3,").replace(":search:12:", ":search:11:"),
            wire.replace(":review:1:4,", ":review:1:3,").replace(":search:12:", ":search:11:"),
        ], **self.options)

    def test_each_question_must_help_identify_the_held_out_candidate(self):
        commands = self.history("pps")
        rows, strategy = self.audit(commands)
        review = ":review:0:1,1,1,1:2,3,3,2:66;3,4;2,3,4;2,3,4;3,4"
        self.assertTrue(rows[-1].endswith(review))
        self.assertEqual(strategy["evaluation"]["context"], [])
        self.assertEqual(strategy["cost"], 8)
        self.reject_edits(commands, rows, review, [
            review.replace("review:0:", "review:3:"),  # same weights and score, loses tie
            review.replace(";3,4;", ";3,2;"),  # identifies p instead of s
            review.replace(";3,4;", ";4,3;"),  # singleton after the first question
            review.replace(";3,4;", ";5,4;"),  # absent from question bank
            review.replace(";2,3,4;", ";2,2,4;", 1),
            review.replace(";2,3,4;", ";3,2,4;", 1),  # 2 is useless after 3 for s
            ":review:0:1,1,1,1:1,3,3,2:66;3;2,3,4;2,3,4;3,4",  # premature stop
            # Both replacement paths finish at s. The uniform final
            # tree starts at 3, and must agree with both equal priors.
            ":review:0:1,1,1,1:2,3,3,2:66;2,4;2,3,4;2,3,4;2,4",
        ], **self.options)

    def test_only_the_last_eight_are_scored_in_order(self):
        commands = self.history("ps" * 6)
        rows, strategy = self.audit(commands)
        assessment = strategy["evaluation"]
        self.assertEqual(assessment["context"], [1, 4] * 4)
        self.assertEqual([e["lesson"] for e in assessment["episodes"]], list(range(74, 130, 5)))
        self.assertEqual(strategy["cost"], 11)
        # Older lessons still train the first scored search. History
        # already has two votes each for p and s when 94 is withheld.
        trials = ["94;3,2;2;3,2;3,2", "99;3,4;2,4;3,4;4", "104;3,2;2;3,2;2",
                  "109;3,4;2,4;3,4;4", "114;3,2;2;3,2;2", "119;3,4;2,4;3,4;4",
                  "124;3,2;2;3,2;2", "129;3,4;2,4;3,4;4"]
        header = ":review:3:3,1,1,1:"
        review = header + "16,12,16,9:" + "/".join(trials)
        self.assertTrue(rows[-1].endswith(review))
        self.reject_edits(commands, rows, review, [
            header + "14,11,14,8:" + "/".join(trials[1:]),  # omitted trial, repaired totals
            review.replace("94;", "84;"),  # same candidate, wrong window
            review.replace("104;", "114;"),
            review.replace("/".join(trials[2:5]), "/".join(reversed(trials[2:5]))),
            review.replace("16,12,16,9", "12,16,16,9"),
            review.replace("3,1,1,1", "1,1,1,3"),  # suffix end instead of successor
            # A legal two-step path to s contradicts other uniform
            # trials on the very same candidate pool.
            review.replace("99;3,4;", "99;2,4;"),
        ], **self.options)

    def test_duplicate_and_retired_lessons_cannot_supply_the_third_episode(self):
        commands = self.history("ppp") + ["learn 65"]
        rows, strategy = self.audit(commands)
        self.assertEqual(strategy["sources"], [[56, 61, 66], [], [], []])
        self.reject_edits(commands, rows, "66;", ["67;"], **self.options)
        review = ":review:" + rows[-1].split(":review:")[1]
        commands += ["withdraw 59"]  # retire 61, leaving two independent subjects
        after, strategy = self.audit(commands)
        self.assertEqual(strategy["sources"], [[56, 66], [], [], []])
        self.assertNotIn("evaluation", strategy)
        self.assertNotIn(":review:", after[-1])
        with self.assertRaises(ValueError):
            self.receive(commands, after[:-1] + [after[-1] + review], **self.options)

    def test_indistinguishable_transfers_train_history_but_cannot_be_scored(self):
        commands = induction_wire.InductionWire.library(2)
        for name in "prsq":
            commands += [f"catalog {name} v3", f"scope {name} induce"]
        for name, cut in zip("prsq", (2, 4, 5, 2)):
            # Only w sees q, a later switch indistinguishable from p.
            # The older subjects can still solve p uniquely.
            if name == "q":
                for subject in "mncdef":
                    commands += [f"catalog {subject} v3", f"scope {subject} invent2"]
            commands += [f"teach {name} {x} {x + (10 if x < cut else 20)}"
                         for x in range(cut - 2, cut + 2)]
            commands += [f"predict {name} 0", f"learn {len(commands) + 1}"]
        commands += ["catalog w v3", "scope w invent2", "teach w 0 20", "teach w 6 16", "predict w 3"]
        self.save(commands, "mncdef", "pppsss")
        rows = self.output(commands, "--view", "57", "--audit")
        strategy = self.receive(commands, rows, view=57, audit=True)[-1]["strategy"]
        self.assertEqual(strategy["sources"], [[62, 67, 72], [], [77, 82, 87], []])
        self.assertEqual(strategy["evaluation"]["episodes"],
                         [dict(lesson=ref, candidate=3) for ref in (77, 82, 87)])
        # Only history prefers the indistinguishable pair on account of
        # those sources. Recent can identify s in a single measurement.
        review = ":review:2:1,1,3,1:2,2,1,2:87;2,4;2,4;4;2,4"
        self.assertTrue(rows[-1].endswith(review))
        self.reject_edits(commands, rows, review, [
            review.replace("87;", "72;"),
            review.replace("2,2,1,2:", "2,1,1,2:").replace("87;2,4;2,4;", "87;2,4;4;"),
        ], view=57, audit=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
