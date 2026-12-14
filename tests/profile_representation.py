"""Reconstruct a learned operation from live lessons across CLI restarts."""

import unittest

if __package__:
    from . import evolution_trials, profile_evolution
    from .profile_recursive import ProfileCase
else:
    import evolution_trials
    import profile_evolution
    from profile_recursive import ProfileCase


class ProfileRepresentation(ProfileCase):
    prepare = profile_evolution.ProfileEvolution.prepare

    def withdraw_evidence(self, prediction):
        report = self.events[prediction]["state"]["active"][-1]
        self.save("withdraw", f"{self.profile}:{report}")

    def test_unseen_pair_wrong_state_and_alternate_continuation(self):
        # The target and all the teaching subjects were scoped before
        # learning. The last four are solved but still await a lesson save.
        history = "pqsqsqqpsssqqqrprprssrpspqsp" + "qpr"
        log, _, value, examples = evolution_trials.prepare(history, ask_first=True)
        view = log.index("predict w 2") + 1
        target, pending = self.prepare(log, view, {ref for ref, _ in examples[27:]})
        last, wrong, right, alias = pending
        question = f"How did you represent experience for {target}?"
        before = self.call("ask", question)
        self.assertNotIn("representation", before["strategy"])
        self.assertIn("at least 28", before["reply"])
        self.assertEqual(before["permissions"], dict(answer=False, act=False, lesson=False))

        final_validation = self.save("learn", last)
        active = self.call("ask", question, "--native")
        plan = active["strategy"]
        report = plan["representation"]
        self.assertEqual(report["status"], "active")
        self.assertEqual(report["program"], dict(
            classes=[0, 1, 1, 2], lags=[1, 4],
            table=[[0, 1, 2], [2, 0, 1], [1, 2, 0]],
            counts=[[0, 1, 1], [0, 3, 4], [1, 2, 0]]))
        trials = report["trials"]
        self.assertEqual([row["lesson"] for row in trials],
                         [row["lesson"] for row in plan["evaluation"]["episodes"][18:]])
        self.assertEqual(trials[-1]["lesson"], final_validation)
        # Even after validation, CJ has never seen the pair (0, 0).
        self.assertNotIn([0, 0], [row["operands"] for row in trials])
        self.assertEqual((report["operands"], report["predicted"], report["members"]), ([0, 0], 0, [1]))
        self.assertEqual(report["weights"], [5, 1, 1, 1])
        self.assertEqual(active["challenge"], dict(name="w", input=1, outputs=[value("p", 1), value("s", 1)]))
        for text in ("The learned representation is active", "validation",
                     f"At lag 1, lesson {final_validation} supplies row 0",
                     "At lags 1 and 4, the inferred entry (0, 0) predicts state 0",
                     "Current weights in alternative order are 5, 1, 1, 1", "cannot authorize action or learning"):
            self.assertIn(text, active["reply"])
        search = self.call("ask", f"How would you search for {target}?", "--reply")
        self.assertIn("Current weights in alternative order are 5, 1, 1, 1", search)
        self.assertEqual(search.count("Current weights in alternative order"), 1)
        self.assertEqual(self.call("recall", target)["strategy"], plan)
        self.deny("act", target)
        self.deny("learn", target)

        # Both control searches also need two questions for q. A wrong
        # state alone must retire this model, even on a tie in cost.
        failed = self.save("learn", wrong)
        retired = self.call("ask", question)
        audit = retired["strategy"]["representation"]
        self.assertEqual((audit["status"], audit["retired"]), ("retired", failed))
        self.assertEqual(audit["trials"][-1], dict(
            lesson=failed, phase="monitor", operands=[0, 0], predicted=0, actual=1,
            cost=2, baseline=2, uniform=2, inferred=True))
        self.assertEqual(audit["weights"], retired["strategy"]["utility"]["weights"])
        self.assertEqual(retired["challenge"]["input"], 3)
        self.assertIn(failed, retired["reply"])
        self.withdraw_evidence(wrong)
        self.assertEqual(self.call("recall", target)["strategy"], plan)

        # With p instead of q the inferred cell succeeds. The next
        # prediction groups q and r together, leaving both paths open.
        confirmed = self.save("learn", right)
        grouped = self.call("ask", question)
        proposal = grouped["strategy"]["representation"]
        self.assertEqual(proposal["program"], report["program"])
        self.assertEqual(proposal["trials"][:-1], trials)
        self.assertEqual(proposal["trials"][-1], dict(
            lesson=confirmed, phase="monitor", operands=[0, 0], predicted=0, actual=0,
            cost=1, baseline=2, uniform=2, inferred=True))
        self.assertEqual((proposal["members"], proposal["weights"]), ([2, 3], [1, 5, 5, 1]))
        self.assertEqual(grouped["challenge"]["input"], 2)
        self.save("learn", alias)
        matched = self.call("explain", target, "--native")
        result = matched["strategy"]["representation"]
        self.assertEqual(result["status"], "active")
        self.assertEqual(result["trials"][-1]["actual"], 1)
        for answer in (active, retired, grouped, matched):
            for key in ("event", "state", "support", "permissions", "freshness", "lost"):
                self.assertEqual(answer[key], before[key])

        for prediction, expected in ((alias, grouped["strategy"]), (right, plan), (last, before["strategy"])):
            self.withdraw_evidence(prediction)
            self.assertEqual(self.call("recall", target)["strategy"], expected)
        self.assertEqual(self.call("history")["events"], list(self.events.values()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
