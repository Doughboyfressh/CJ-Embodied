"""Reconstruct the learned memory limits and their witnesses across CLI restarts."""

import unittest

if __package__:
    from . import evolution_trials, profile_evolution
    from .profile_recursive import ProfileCase
else:
    import evolution_trials
    import profile_evolution
    from profile_recursive import ProfileCase


class ProfileBoundary(ProfileCase):
    prepare = profile_evolution.ProfileEvolution.prepare

    def check_extrapolation(self, active, lessons, history):
        result = active["strategy"]["boundary"]
        rival = result["extrapolation"]
        proof = rival["lessons"]
        self.assertEqual(proof, [ref for ref in lessons[6:] if ref in proof])
        citation = next(line for line in active["reply"].splitlines() if "every rule up to degree 2" in line)
        for ref in proof:
            self.assertIn(ref, citation)
        self.assertIn("At degree 3, the rule", active["reply"])
        self.assertIn("agrees on every observed case and predicts 1 here", active["reply"])

        # Reconstruct contexts from the original journal order. The rival
        # matches every fit and trial but predicts the opposite at mask 1.
        def context(t):
            return sum((history[t - lag] in "rs") << i for i, lag in enumerate((1, 2, 3, 6)))

        rows = {lessons[t]: context(t) for t in range(6, len(lessons))}
        query = context(len(lessons))
        self.assertNotIn(query, rows.values())
        terms = rival["terms"]
        self.assertEqual(rival["degree"], 3)
        self.assertEqual(terms, [m for m in range(16) if m in terms])
        self.assertEqual(max(bin(m).count("1") for m in terms), 3)
        for t, x in enumerate(rows.values(), 6):
            self.assertEqual(sum(x & m == m for m in terms) % 2, int(history[t] in "rs"))
        self.assertEqual(sum(query & m == m for m in terms) % 2, 1 - result["predicted"])

        # Every monomial of lower degree at the query is forced by the
        # same XOR of the cited lessons. So is any sum of those monomials.
        for m in range(16):
            if bin(m).count("1") < rival["degree"]:
                self.assertEqual(sum(rows[ref] & m == m for ref in proof) % 2, int(query & m == m))
        self.assertEqual(sum(history[lessons.index(ref)] in "rs" for ref in proof) % 2, result["predicted"])

    def test_four_inputs_then_correct_a_failed_prediction(self):
        # Reserve all scopes and ask the disputed question before teaching
        # any of the solutions. Defer the last validation and monitor saves.
        history = "pspspqqprsprqrrrrqssspqqpqqs" + "r"
        log, _, value, examples = evolution_trials.prepare(history, ask_first=True)
        view = log.index("predict w 2") + 1
        target, (last, wrong) = self.prepare(log, view, {ref for ref, _ in examples[27:]})
        question = f"How did you change your learning limits for {target}?"
        before = self.call("ask", question)
        self.assertNotIn("boundary", before["strategy"])
        self.assertIn("at least 28", before["reply"])
        self.assertEqual(before["permissions"], dict(answer=False, act=False, lesson=False))

        last_lesson = self.save("learn", last)
        active = self.call("ask", question, "--native")
        plan = active["strategy"]
        self.assertIsNone(plan["representation"]["program"])
        self.assertEqual(plan["representation"]["weights"], [1, 2, 1, 2])
        result = plan["boundary"]
        self.assertEqual(result["status"], "active")
        lessons = [f"{self.profile}:{i}" for i, _ in examples[:27]] + [last_lesson]
        witnesses = [[lessons[i], lessons[j]] for i, j in ((7, 9), (6, 11), (6, 8), (7, 8))]
        self.assertEqual(result["program"], dict(
            classes=[0, 0, 1, 1], lags=[1, 2, 3, 6], degree=2, terms=[0, 1, 4, 5, 6, 8],
            counts=[1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 0, 1, 0, 1],
            recoverable=8, witnesses=witnesses, checks=[[0, 2, 4, 6, 9, 11, 13, 15]]))
        for lag, (first, second) in zip(result["program"]["lags"], witnesses):
            self.assertIn(f"Without lag {lag}, lessons {first} and {second}", active["reply"])
        trials = result["trials"]
        self.assertEqual([row["lesson"] for row in trials], lessons[18:])
        self.assertNotIn([1, 0, 0, 0], [row["operands"] for row in trials])
        self.assertEqual((result["operands"], result["predicted"]), ([1, 0, 0, 0], 0))
        self.check_extrapolation(active, lessons, history[:28])
        self.assertEqual((result["members"], result["weights"]), ([1, 2], [5, 5, 1, 1]))
        self.assertEqual(active["challenge"], dict(name="w", input=1, outputs=[value("p", 1), value("s", 1)]))
        for text in ("The wider rule is active", "Next state = 1 XOR A XOR C XOR A*C XOR B*C XOR D",
                     f"A=1 from lesson {last_lesson}", "Self-checks recover 8 of 12 distinct contexts",
                     "The inferred context ABCD=1000 predicts state 0", "cannot authorize action or learning"):
            self.assertIn(text, active["reply"])
        search = self.call("ask", f"How would you search for {target}?", "--reply")
        self.assertIn("Current weights in alternative order are 5, 5, 1, 1", search)
        self.assertEqual(search.count("Current weights in alternative order"), 1)
        self.deny("act", target)
        self.deny("learn", target)

        # The first encounter with 1000 is r, outside the predicted group.
        failed = self.save("learn", wrong)
        retired = self.call("ask", question)
        audit = retired["strategy"]["boundary"]
        self.assertEqual((audit["status"], audit["retired"]), ("retired", failed))
        self.assertNotIn("extrapolation", audit)
        self.assertEqual(audit["trials"][-1], dict(
            lesson=failed, phase="monitor", operands=[1, 0, 0, 0], predicted=0, actual=1,
            cost=3, baseline=2, uniform=2, inferred=True))
        self.assertIn(failed, retired["reply"])
        self.assertEqual(audit["weights"], retired["strategy"]["representation"]["weights"])
        self.assertEqual(retired["challenge"]["input"], 2)

        # Correct this subject at x=2. Its former r lesson loses authority
        # immediately. The corrected evidence alone cannot count as a new
        # training example, even once x=1 distinguishes q from p.
        subject = self.events[wrong]["state"]["subject"]
        source = self.events[wrong]["state"]["active"][0]
        self.save("correct", f"{self.profile}:{source}", value("q", 2))
        self.assertEqual(self.call("recall", target)["strategy"], plan)
        self.deny("apply", failed, 5)
        self.deny("learn", wrong)
        extra = self.save("teach", subject, 1, value("q", 1))
        fresh = self.save("predict", subject, 0)
        self.assertEqual(self.call("recall", target)["strategy"], plan)
        replacement = self.save("learn", fresh)
        corrected = self.call("explain", target, "--native")
        restored = corrected["strategy"]["boundary"]
        self.assertEqual(restored["status"], "active")
        self.assertNotIn("extrapolation", restored)  # Today's context occurred during fitting.
        self.assertEqual(restored["program"], result["program"])
        self.assertEqual(restored["trials"][:-1], trials)
        self.assertEqual(restored["trials"][-1], dict(
            lesson=replacement, phase="monitor", operands=[1, 0, 0, 0], predicted=0, actual=0,
            cost=2, baseline=2, uniform=2, inferred=True))
        self.assertEqual((restored["members"], restored["weights"]), ([3, 4], [1, 1, 5, 5]))
        self.assertEqual(corrected["challenge"]["input"], 3)
        for answer in (active, retired, corrected):
            for key in ("event", "state", "support", "permissions", "freshness", "lost"):
                self.assertEqual(answer[key], before[key])

        # The learned rule disappears when only 27 eligible lessons remain.
        self.save("withdraw", extra)
        self.assertEqual(self.call("recall", target)["strategy"], plan)
        source = self.events[last]["state"]["active"][-1]
        self.save("withdraw", f"{self.profile}:{source}")
        self.assertEqual(self.call("recall", target)["strategy"], before["strategy"])
        self.assertEqual(self.call("history")["events"], list(self.events.values()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
