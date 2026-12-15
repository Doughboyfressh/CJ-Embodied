"""Rebuild a rule maker from ordinary lessons across CLI restarts."""

import unittest

if __package__:
    from . import evolution_trials, profile_evolution
    from .profile_recursive import ProfileCase
else:
    import evolution_trials
    import profile_evolution
    from profile_recursive import ProfileCase


class ProfileConstructor(ProfileCase):
    prepare = profile_evolution.ProfileEvolution.prepare

    def test_reuse_a_failed_source_correct_a_miss_then_withdraw_its_evidence(self):
        history = "rrsqsrspqqqpppqssqppsspqqspqrsrrrrss"
        log, _, value, examples = evolution_trials.prepare(history + "r", ask_first=True)
        view = log.index("predict w 2") + 1
        target, (last, wrong) = self.prepare(log, view, {ref for ref, _ in examples[35:]})
        question = f"How did you invent a rule maker for {target}?"

        # The first machine has already failed. Its graph is still
        # recoverable from the first 18 lessons when a new review opens.
        before = self.call("ask", question)
        self.assertIn("at least 36", before["reply"])
        self.assertNotIn("constructor", before["strategy"])
        self.assertNotIn("construction", before["strategy"])
        self.assertEqual(before["permissions"], dict(answer=False, act=False, lesson=False))
        prior = before["strategy"]["language"]
        self.assertEqual(prior["status"], "outscored")

        saved = self.save("learn", last)
        lessons = [f"{self.profile}:{ref}" for ref, _ in examples[:35]] + [saved]
        active = self.call("ask", question, "--native")
        plan = active["strategy"]
        for key in ("representation", "boundary", "language"):
            self.assertIsNone(plan[key]["program"])
        self.assertEqual(plan["language"]["weights"], [2, 2, 1, 1])
        report = plan["constructor"]
        self.assertEqual(report["status"], "active")
        program = report["program"]
        self.assertEqual(program["source"], prior["program"])
        a, b = lessons[13], lessons[15]
        self.assertEqual(program["source"]["conflict"], [a, b])
        self.assertEqual(program["word"], "XHHXX")

        # The earlier machine's first eight failed or successful
        # predictions become design evidence. The next ten are withheld.
        design = program["design"]
        self.assertEqual([row["lesson"] for row in design], lessons[18:26])
        for row, old in zip(design, prior["trials"]):
            self.assertEqual((row["lesson"], row["ordinary"], row["actual"]),
                             (old["lesson"], old["predicted"], old["actual"]))
        self.assertEqual(design[0], dict(lesson=lessons[18], event=1, map=[3, 0, 3, 1],
                                         actual=0, ordinary=1))
        self.assertEqual(sum(row["ordinary"] != row["actual"] for row in design), 5)
        trials = report["trials"]
        self.assertEqual([row["lesson"] for row in trials], lessons[26:])
        self.assertTrue(all(row["predicted"] == row["actual"] != row["ordinary"] for row in trials))
        self.assertEqual([sum(row[k] for row in trials) for k in ("cost", "baseline", "uniform")],
                         [16, 20, 20])
        self.assertEqual((report["map"], report["predicted"], report["members"], report["weights"]),
                         ([2, 2, 2, 2], 0, [1, 2], [5, 5, 1, 1]))
        self.assertEqual(active["challenge"]["input"], 1)
        built = plan["construction"]
        self.assertEqual(built["seed"], [2, 2, 3, 1])
        self.assertEqual((len(built["maps"]), len(built["outputs"])), (35, 28))
        self.assertEqual(built["blocks"][built["maps"].index(report["map"])], built["current"])
        self.assertEqual(built["outputs"][built["current"]], report["predicted"])
        for text in ("The learned rule maker is active", "Its update is XHHXX",
                     f"Lessons {a} and {b}", f"On lesson {lessons[18]}, HX predicted group 1",
                     "35 reachable maps", "28 distinct states", "The current map [2, 2, 2, 2]",
                     "proposal 10, baseline 12, uniform 12", "proposal 6, baseline 8, uniform 8",
                     "cannot authorize action or learning"):
            self.assertIn(text, active["reply"])
        for query in ("How would you search", "How did you replace the math",
                      "How did you change your learning limits", "How did you represent experience"):
            text = self.call("ask", f"{query} for {target}?", "--reply")
            self.assertIn("XHHXX", text)
            self.assertIn("Current weights in alternative order are 5, 5, 1, 1", text)
            self.assertEqual(text.count("Current weights in alternative order"), 1)
        self.deny("act", target)
        self.deny("learn", target)

        # A single later lesson in the wrong group retires the update.
        # Its receipt and the fitted source remain available for diagnosis.
        failed = self.save("learn", wrong)
        stopped = self.call("ask", question)
        retired = stopped["strategy"]["constructor"]
        self.assertEqual((retired["status"], retired["retired"]), ("retired", failed))
        self.assertEqual(retired["program"], program)
        self.assertEqual(retired["trials"][:-1], trials)
        self.assertEqual(retired["trials"][-1], dict(
            lesson=failed, phase="monitor", map=report["map"], predicted=0, actual=1, ordinary=0,
            cost=3, baseline=2, uniform=2))
        self.assertIn(f"On lesson {failed}", stopped["reply"])
        self.assertEqual(retired["weights"], stopped["strategy"]["language"]["weights"])

        # Correct r to q. The invalid lesson cannot be reused. A fresh
        # measurement and prediction require their own explicit save.
        subject = self.events[wrong]["state"]["subject"]
        source = self.events[wrong]["state"]["active"][0]
        self.save("correct", f"{self.profile}:{source}", value("q", 2))
        self.assertEqual(self.call("recall", target)["strategy"], plan)
        self.deny("apply", failed, 5)
        self.deny("learn", wrong)
        self.save("teach", subject, 1, value("q", 1))
        fresh = self.save("predict", subject, 0)
        self.assertEqual(self.call("recall", target)["strategy"], plan)
        replacement = self.save("learn", fresh)
        corrected = self.call("explain", target, "--native")
        restored = corrected["strategy"]["constructor"]
        self.assertEqual(restored["status"], "active")
        self.assertEqual(restored["program"], program)
        self.assertEqual(restored["trials"][:-1], trials)
        self.assertEqual(restored["trials"][-1], dict(
            lesson=replacement, phase="monitor", map=report["map"], predicted=0, actual=0, ordinary=0,
            cost=2, baseline=2, uniform=2))
        self.assertEqual((restored["map"], restored["members"], corrected["challenge"]["input"]),
                         ([1, 1, 1, 1], [3, 4], 3))

        # Remove one of the original conflict witnesses at the journal
        # limit. There are still 36 solutions, but the source has gone.
        witness = self.events[a]["state"]["active"][0]
        self.save("withdraw", f"{self.profile}:{witness}")
        lost = self.call("ask", question)
        remaining = lost["strategy"]
        self.assertEqual([row["lesson"] for row in remaining["evaluation"]["episodes"]],
                         [ref for ref in lessons if ref != a] + [replacement])
        self.assertNotIn("construction", remaining)
        self.assertEqual(remaining["constructor"]["status"], "none")
        self.assertIsNone(remaining["constructor"]["program"])
        self.assertEqual(remaining["constructor"]["weights"], remaining["language"]["weights"])
        self.assertIn("No rule maker qualified", lost["reply"])
        for answer in (active, stopped, corrected, lost):
            for key in ("event", "state", "support", "permissions", "freshness", "lost"):
                self.assertEqual(answer[key], before[key])
        self.assertEqual(len(self.events), 256)
        self.assertEqual(self.call("history")["events"], list(self.events.values()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
