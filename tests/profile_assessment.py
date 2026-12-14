"""Evaluate the same disputed prediction across restarts and changed evidence."""

import unittest

if __package__:
    from .profile_recursive import ProfileCase, local
else:
    from profile_recursive import ProfileCase, local


class ProfileAssessment(ProfileCase):
    def test_search_learns_from_alternation_and_forgets_retired_lessons(self):
        for name, offset in (("a", 10), ("b", 20)):
            self.examples(name, offset, offset + 1)
            self.learn(name)

        # Learn four switches, then freeze the same six lessons for
        # every subject before any of the reversed switches are solved.
        for name in "pqrs":
            self.save("catalog", name, "v3")
            self.save("scope", name, "induce")
        for cut, name in enumerate("pqrs", 2):
            for x in range(cut - 2, cut + 2):
                self.save("teach", name, x, x + (10 if x < cut else 20))
            self.save("learn", self.save("predict", name, 0))

        for name in "wcdefghi":
            self.save("catalog", name, "v3")
            self.save("scope", name, "invent")
            self.save("teach", name, 0, 20)
            self.save("teach", name, 6, 16)
        target = self.save("predict", "w", 3)
        question = f"How did you evaluate the search for {target}?"
        before = self.call("ask", question)
        self.assertIn("at least three", before["reply"])
        self.assertNotIn("evaluation", before["strategy"])
        self.assertEqual(before["challenge"]["input"], 3)
        self.assertEqual(before["state"]["verdict"], "disputed")
        self.assertEqual(before["permissions"], dict(answer=False, act=False, lesson=False))

        # The outcomes alternate s, p, s, p, s, p, s. Saving the last
        # lesson twice must neither add a trial nor break the pattern.
        reports, lessons = [], []
        candidates = [4, 1, 4, 1, 4, 1, 4]
        for name, candidate in zip("cdefghi", candidates):
            x, y = (4, 24) if candidate == 4 else (2, 12)
            reports.append(self.save("teach", name, x, y))
            prediction = self.save("predict", name, 3)
            lessons.append(self.save("learn", prediction))
        self.save("learn", prediction)

        after = self.call("ask", question, "--native")
        for field in ("event", "state", "support", "freshness", "lost", "permissions"):
            self.assertEqual(after[field], before[field])
        self.assertEqual(after["challenge"], dict(name="w", input=2, outputs=[12, 22]))
        strategy = after["strategy"]
        self.assertEqual(strategy["sources"], [lessons[1::2], [], [], lessons[::2]])
        review = strategy["evaluation"]
        self.assertEqual(review["episodes"], [
            dict(lesson=ref, candidate=k) for ref, k in zip(lessons, candidates)])
        self.assertEqual([t["lesson"] for t in review["trials"]], lessons[2:])
        self.assertEqual([t["paths"]["context"] for t in review["trials"]],
                         [[3, 4], [3, 2], [3, 4], [2], [4]])
        self.assertEqual(review["scores"], dict(uniform=10, history=10, recent=10, context=8))
        self.assertEqual(review["policy"], "context")
        self.assertEqual(review["context"], [4, 1, 4])
        self.assertEqual(review["weights"], [3, 1, 1, 1])
        self.assertIn(f"lesson {lessons[-1]} held out", after["reply"])
        for prompt in (question, f"How would you search for {target}?"):
            reply = self.call("ask", prompt, "--reply")
            for text in ("CJ chose context", "held out", "uniform 10, history 10, recent 10, context 8",
                         "cannot authorize action or learning"):
                self.assertIn(text, reply)
        self.assertEqual(self.call("recall", target)["strategy"], strategy)
        for command in ("act", "plan", "learn"):
            self.deny(command, target)

        # One withdrawal retires both saves. The shortened sequence now
        # favors s. After further withdrawals, the original tree returns.
        self.save("withdraw", reports.pop())
        revised = self.call("explain", target)
        self.assertEqual(revised["challenge"]["input"], 4)
        self.assertEqual(revised["strategy"]["evaluation"]["episodes"], review["episodes"][:-1])
        for report in reports:
            self.save("withdraw", report)
        self.assertEqual(self.call("ask", question)["strategy"], before["strategy"])
        retry = self.call("predict", "w", 3, "--op", f"op{local(target)}")
        self.assertTrue(retry["duplicate"])
        self.assertEqual(retry["event"], before["event"])
        self.assertEqual(self.call("history")["events"], list(self.events.values()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
