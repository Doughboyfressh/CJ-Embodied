"""Show how a saved solution can matter beyond six identical later lessons."""

import itertools
import unittest

if __package__:
    from . import evolution_trials, profile_evolution
    from .profile_recursive import ProfileCase
else:
    import evolution_trials
    import profile_evolution
    from profile_recursive import ProfileCase


class ProfileLanguage(ProfileCase):
    prepare = profile_evolution.ProfileEvolution.prepare

    def test_same_six_lessons_different_state_after_withdrawal(self):
        prefix = "prqqqqqpqqqqqprpssssrpsssrpr"
        suffix = "qqqqqp"
        log, _, value, examples = evolution_trials.prepare(prefix + "r" + suffix, ask_first=True)
        view = log.index("predict w 2") + 1
        target, pending = self.prepare(log, view, {ref for ref, _ in examples[27:]})
        last, wrong, *later = pending
        question = f"How did you replace the math for {target}?"
        before = self.call("ask", question)
        self.assertNotIn("language", before["strategy"])
        self.assertIn("at least 28", before["reply"])
        self.assertEqual(before["permissions"], dict(answer=False, act=False, lesson=False))

        saved = self.save("learn", last)
        active = self.call("ask", question, "--native")
        plan = active["strategy"]
        for section in ("representation", "boundary"):
            self.assertIsNone(plan[section]["program"])
        self.assertEqual(plan["boundary"]["weights"], [2, 2, 1, 1])
        report = plan["language"]
        self.assertEqual(report["status"], "active")
        self.assertEqual((report["state"], report["predicted"], report["members"]), (0, 0, [1, 2]))
        self.assertEqual(report["weights"], [5, 5, 1, 1])
        self.assertEqual(active["challenge"]["input"], 1)

        # Even the full identities of the previous six solutions repeat.
        # Their two continuations belong to different groups.
        lessons = [f"{self.profile}:{i}" for i, _ in examples[:27]] + [saved]
        a, b = lessons[8], lessons[14]
        self.assertEqual((prefix[2:8], prefix[8:14]), (suffix, suffix))
        self.assertEqual((prefix[8], prefix[14]), ("q", "r"))
        self.assertEqual(report["program"], dict(
            classes=[0, 0, 1, 1], events=[0, 1, 0, 1], outputs=[0, 1, 0],
            transitions=[[1, 2], [0, 1], [2, 0]], counts=[[3, 5], [2, 1], [1, 5]],
            conflict=[a, b], distinctions=[[0, 1, []], [0, 2, [0]], [1, 2, []]]))
        # Each event swaps a different pair. Together they generate all
        # permutations of the three states, so no sequence resets them.
        algebra = plan["algebra"]
        self.assertCountEqual(map(tuple, algebra["maps"]), itertools.permutations(range(3)))
        self.assertEqual(algebra["words"][algebra["current"]], "")
        self.assertFalse(algebra["commute"])
        self.assertIsNone(algebra["reset"])
        trials = report["trials"]
        self.assertEqual([t["lesson"] for t in trials], lessons[18:])
        self.assertEqual([sum(t[k] for t in trials) for k in ("cost", "baseline", "uniform")],
                         [13, 20, 20])
        for text in ("The learned state machine is active",
                     f"Lessons {a} and {b} followed the same six groups",
                     "Even the six alternatives were identical in order, [2, 2, 2, 2, 2, 1]",
                     "Events 0 and 1 lead to states [1, 2]",
                     "States 0 and 2 predict the same group now",
                     "Event sequences produce 6 distinct transformations",
                     "No event sequence takes every starting state to a single state",
                     "The current state 0 predicts group 0",
                     "proposal 7, baseline 12, uniform 12",
                     "proposal 6, baseline 8, uniform 8",
                     "cannot authorize action or learning"):
            self.assertIn(text, active["reply"])
        search = self.call("ask", f"How would you search for {target}?", "--reply")
        self.assertIn("Current weights in alternative order are 5, 5, 1, 1", search)
        self.assertEqual(search.count("Current weights in alternative order"), 1)
        self.deny("act", target)
        self.deny("learn", target)

        # A real r contradicts group 0. Its event still advances the
        # machine for diagnosis, while the previous weights take over.
        failed = self.save("learn", wrong)
        retired = self.call("ask", question)
        audit = retired["strategy"]["language"]
        self.assertEqual((audit["status"], audit["retired"], audit["state"]), ("retired", failed, 1))
        self.assertEqual(audit["trials"][-1], dict(
            lesson=failed, phase="monitor", state=0, predicted=0, actual=1, cost=3, baseline=2, uniform=2))
        self.assertIn(f"On lesson {failed}, the proposal predicted group 0", retired["reply"])
        self.assertEqual(audit["weights"], retired["strategy"]["boundary"]["weights"])

        # Correct r to q. The invalidated lesson vanishes from the trace.
        # The corrected input can affect the machine only after a new save.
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
        restored = self.call("explain", target, "--native")["strategy"]["language"]
        self.assertEqual((restored["status"], restored["state"]), ("active", 2))
        self.assertEqual(restored["trials"][:-1], trials)
        self.assertEqual(restored["trials"][-1], dict(
            lesson=replacement, phase="monitor", state=0, predicted=0, actual=0, cost=2, baseline=2, uniform=2))

        # q swaps states 0 and 2 without changing their output. Only the
        # final p exposes the difference. Remove the solution seven places
        # back, keeping the exact same last six lessons and frozen program.
        tail = [self.save("learn", prediction) for prediction in later]
        with_q = self.call("ask", question)
        self.save("withdraw", extra)
        without_q = self.call("ask", question, "--native")
        for answer, prior, state, members, first in (
                (with_q, [replacement], 1, [3, 4], 3), (without_q, [], 2, [1, 2], 1)):
            result = answer["strategy"]["language"]
            self.assertEqual(result["program"], report["program"])
            self.assertEqual(result["trials"][:10], trials)
            self.assertEqual([t["lesson"] for t in result["trials"][10:]], prior + tail)
            self.assertEqual((result["status"], result["state"], result["members"]),
                             ("active", state, members))
            # Consecutive q pairs cancel. Six q's and p reduce to 0,
            # while five q's and p reduce to 10.
            current = answer["strategy"]["algebra"]
            self.assertEqual(current["words"][current["current"]], "0" if prior else "10")
            self.assertIn(f'Lesson {tail[-1]} supplied event 0, taking the machine '
                          f'from state {result["trials"][-1]["state"]} to state {state}.', answer["reply"])
            self.assertEqual(answer["challenge"]["input"], first)
        for answer in (active, retired, with_q, without_q):
            for key in ("event", "state", "support", "permissions", "freshness", "lost"):
                self.assertEqual(answer[key], before[key])

        # Withdrawing the remaining new evidence restores both earlier
        # decisions without any stored copy of the program.
        for prediction in later:
            source = self.events[prediction]["state"]["active"][-1]
            self.save("withdraw", f"{self.profile}:{source}")
        self.assertEqual(self.call("recall", target)["strategy"], plan)
        source = self.events[last]["state"]["active"][-1]
        self.save("withdraw", f"{self.profile}:{source}")
        self.assertEqual(self.call("recall", target)["strategy"], before["strategy"])
        self.assertEqual(self.call("history")["events"], list(self.events.values()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
