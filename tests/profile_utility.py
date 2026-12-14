"""Check a learned estimate of first-question savings across CLI restarts."""

import unittest

if __package__:
    from . import evolution_trials, profile_evolution
    from .profile_recursive import ProfileCase
else:
    import evolution_trials
    import profile_evolution
    from profile_recursive import ProfileCase


class ProfileUtility(ProfileCase):
    prepare = profile_evolution.ProfileEvolution.prepare

    def test_signed_estimate_changes_only_the_search_and_retires_after_a_loss(self):
        # The four schedules agree at zero. Hold back seven lesson saves
        # so the same disputed prediction crosses the 28-lesson boundary.
        history = "psspppqspsqrspssppprpspsrppqqqqr" + "rp"
        log, _, value, examples = evolution_trials.prepare(history, ask_first=True)
        view = log.index("predict w 2") + 1
        target, pending = self.prepare(log, view, {ref for ref, _ in examples[27:]})
        question = f"How did you invent the search for {target}?"
        before = self.call("ask", question)
        self.assertNotIn("utility", before["strategy"])
        self.assertIn("at least 28", before["reply"])
        self.assertEqual(before["permissions"], dict(answer=False, act=False, lesson=False))

        # Both probes matter. Matching bits favor the balanced tree,
        # opposite bits favor isolating p with the first question.
        self.save("learn", pending[0])
        balanced = self.call("ask", question)
        first = balanced["strategy"]["utility"]
        self.assertEqual(first["program"], dict(
            probes=[dict(lag=1, input=2), dict(lag=3, input=3)], alternative=1,
            counts=[3, 3, 3, 5], savings=[-2, 3, 3, -4],
            coefficients=[-90, 225, 225, -468], denominator=135))
        self.assertEqual((first["status"], first["context"], first["score"]), ("active", [1, 1], -108))
        self.assertEqual(balanced["strategy"]["evolution"]["weights"], [14, 4, 4, 10])
        self.assertEqual(first["weights"], [1, 1, 1, 1])
        self.assertEqual(balanced["challenge"]["input"], 2)
        for prediction in pending[1:-2]:
            self.save("learn", prediction)
        active = self.call("ask", question, "--native")
        plan = active["strategy"]
        proposal = plan["utility"]
        self.assertEqual(proposal["program"], first["program"])
        self.assertEqual(proposal["trials"][:10], first["trials"])
        self.assertEqual([t["lesson"] for t in proposal["trials"]],
                         [row["lesson"] for row in plan["evaluation"]["episodes"][18:]])
        self.assertEqual((proposal["context"], proposal["score"], proposal["input"]), ([0, 1], 135, 1))
        self.assertEqual(active["challenge"], dict(name="w", input=1, outputs=[value("p", 1), value("s", 1)]))
        self.assertEqual((plan["cost"], plan["depth"]), (9, 3))
        for text in ("The learned evaluator is active", "- 468*A*B", "AB=00", "AB=11",
                     "validation", "cannot authorize action or learning"):
            self.assertIn(text, active["reply"])
        self.assertEqual(self.call("recall", target)["strategy"], plan)
        self.deny("act", target)
        self.deny("learn", target)

        # The estimate promises one question saved. The next lesson
        # would cost one extra instead. Even a later win cannot revive it.
        adverse, favorable = pending[-2:]
        failed = self.save("learn", adverse)
        retired = self.call("ask", question)
        audit = retired["strategy"]["utility"]
        self.assertEqual((audit["status"], audit["retired"]), ("retired", failed))
        self.assertEqual(audit["trials"][-1], dict(
            lesson=failed, phase="monitor", context=[0, 1], score=135, gain=-1, baseline=2, uniform=2, cost=3))
        self.assertEqual((audit["input"], retired["challenge"]["input"]), (1, 2))
        self.assertIn(failed, retired["reply"])
        self.save("learn", favorable)
        held = self.call("explain", target)
        self.assertEqual(held["strategy"]["utility"]["retired"], failed)
        self.assertEqual(held["strategy"]["utility"]["trials"][-1]["gain"], 1)
        for answer in (balanced, active, retired, held):
            for field in ("event", "state", "support", "permissions", "freshness", "lost"):
                self.assertEqual(answer[field], before[field])

        for prediction, expected in ((favorable, retired["strategy"]), (adverse, plan)):
            report = self.events[prediction]["state"]["active"][-1]
            self.save("withdraw", f"{self.profile}:{report}")
            self.assertEqual(self.call("recall", target)["strategy"], expected)
        self.assertEqual(self.call("history")["events"], list(self.events.values()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
