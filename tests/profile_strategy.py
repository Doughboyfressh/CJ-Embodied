"""Check that past successes change the questions, never the target proof."""

import unittest

if __package__:
    from .profile_recursive import ProfileCase, local
else:
    from profile_recursive import ProfileCase, local


class ProfileStrategy(ProfileCase):
    def pin(self, names):
        for name in names:
            self.save("catalog", name, "v3")
            self.save("scope", name, "invent")

    def measurements(self, prediction, switches, lessons):
        # Fork the same profile once per possible truth and feed CJ
        # only the real output at each input that he requests.
        original, events = self.path, self.events
        counts = []
        try:
            for name, target in zip("pqrs", lessons):
                self.path = original.with_suffix(f".{name}")
                self.path.write_bytes(original.read_bytes())
                self.events = events.copy()
                count = 0
                while True:
                    now = self.call("ask", prediction)
                    if now["state"]["learn"]:
                        rule, = now["state"]["stages"][0]["operators"]
                        self.assertEqual(rule["tests"], [local(target)])
                        counts.append(count)
                        break
                    self.assertLess(count, 3)
                    x = now["challenge"]["input"]
                    self.save("teach", "w", x, x + (40 if name in switches[x] else 30))
                    count += 1
        finally:
            self.path, self.events = original, events
        return counts

    def test_transfer_and_retirement_across_restarts(self):
        for i, name in enumerate("abcd", 1):
            self.examples(name, 10 * i, 10 * i + 1)
            self.learn(name)

        # Freeze the same vocabulary before any of the four selectors
        # exists. Each one switches at 0, but only p switches at 2.
        self.pin("pqrs")
        switches = ["pqrs", "", "p", "pq", "pqr", "", "", "", ""]
        lessons = []
        for name in "pqrs":
            self.examples(name, *(x + (20 if name in group else 10)
                                  for x, group in enumerate(switches)))
            lessons.append(self.learn(name))

        # All three targets see exactly the same eight source lessons.
        self.pin("wmn")
        reports = self.examples("w", 40, 31)
        prediction = self.save("predict", "w", 3)
        question = f"How would you search for {prediction}?"
        initial = self.call("ask", question)
        self.assertEqual(initial["state"]["verdict"], "disputed")
        operators = initial["state"]["stages"][0]["operators"]
        self.assertEqual([op["tests"] for op in operators], [[local(ref)] for ref in lessons])
        self.assertEqual(initial["permissions"], dict(answer=False, act=False, lesson=False))
        self.assertEqual(initial["challenge"], dict(name="w", input=3, outputs=[43, 33]))
        cold = initial["strategy"]
        self.assertEqual(cold["sources"], [[], [], [], []])
        self.assertEqual((cold["cost"], cold["depth"], cold["partitions"]), (8, 2, 3))
        self.assertFalse(cold["truncated"])
        self.assertEqual(cold["tree"]["input"], 3)
        self.assertEqual([(b["output"], b["next"]["input"]) for b in cold["tree"]["branches"]],
                         [(43, 2), (33, 4)])
        for prompt in (question, prediction):
            reply = self.call("ask", prompt, "--reply")
            for part in ("w(3)", "43", "w(2)", "33", "w(4)"):
                self.assertIn(part, reply)
        balanced = self.measurements(prediction, switches, lessons)
        self.assertEqual(balanced, [2, 2, 2, 2])

        # m uses the same test with reversed outputs. Its two saves
        # represent one success. Merely predicting n earns no weight.
        m_reports = self.examples("m", 30, 41, 32)
        m_pred = self.save("predict", "m", 3)
        m = self.save("learn", m_pred)
        self.save("learn", m_pred)
        n_reports = self.examples("n", 40, 31, 42)
        n_pred = self.save("predict", "n", 3)
        once = self.call("recall", prediction, "--native")["strategy"]
        self.assertEqual(once, dict(cold, cost=10, sources=[[m], [], [], []]))

        # Weights 3,1,1,1 favor isolating p in one measurement. A
        # balanced tree would cost 12, but its worst path is shorter.
        n = self.save("learn", n_pred)
        warm = self.call("ask", question, "--native")
        for key in ("state", "event", "permissions", "support", "freshness", "lost"):
            self.assertEqual(warm[key], initial[key])
        self.assertEqual(warm["challenge"], dict(name="w", input=2, outputs=[42, 32]))
        strategy = warm["strategy"]
        self.assertEqual(strategy["sources"], [[m, n], [], [], []])
        self.assertEqual((strategy["cost"], strategy["depth"]), (11, 3))
        self.assertEqual(strategy["tree"]["input"], 2)
        self.assertEqual(strategy["tree"]["branches"][0], dict(output=42, next=dict(candidates=[1])))
        for command in ("ask", "explain", "recall"):
            self.assertEqual(self.call(command, prediction)["strategy"], strategy)
        for command in ("act", "plan", "learn"):
            self.deny(command, prediction)

        # Measure the cost of transfer if future tasks favor the
        # familiar selector, and if the opposite selector takes over.
        biased = self.measurements(prediction, switches, lessons)
        self.assertEqual(biased, [1, 2, 3, 3])
        for favored, expected in ((0, 11), (3, 15)):
            self.assertEqual(sum(balanced) + 2 * balanced[favored], 12)
            self.assertEqual(sum(biased) + 2 * biased[favored], expected)

        self.save("withdraw", n_reports[2])
        self.assertEqual(self.call("ask", prediction)["strategy"], once)
        self.save("withdraw", m_reports[2])
        restored = self.call("explain", prediction)
        self.assertEqual(restored["strategy"], cold)
        self.assertEqual(restored["state"], initial["state"])

        # Follow the right branch with actual reports. A leaf can't
        # retroactively authorize the earlier disputed prediction.
        reports.append(self.save("teach", "w", 3, 33))
        narrowed = self.call("ask", question)
        self.assertNotIn("strategy", narrowed)
        self.assertIn("No search tree", narrowed["reply"])
        self.assertEqual(narrowed["challenge"], dict(name="w", input=4, outputs=[44, 34]))
        reports.append(self.save("teach", "w", 4, 44))
        self.deny("learn", prediction)
        fresh = self.save("predict", "w", 2)
        resolved = self.call("ask", fresh)
        self.assertIsNone(resolved["challenge"])
        self.assertEqual(resolved["answer"], 32)
        self.assertEqual(resolved["support"]["lesson"], reports)
        rule, = resolved["state"]["stages"][0]["operators"]
        self.assertEqual(rule["tests"], [local(lessons[2])])
        self.save("learn", fresh)
        self.assertEqual(self.call("history")["events"], list(self.events.values()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
