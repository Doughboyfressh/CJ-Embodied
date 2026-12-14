"""Replay a two-generation search strategy across real profile restarts."""

import unittest

if __package__:
    from .evolution_trials import prepare as schedules
    from .profile_recursive import ProfileCase
    from .revision_limits import journal
else:
    from evolution_trials import prepare as schedules
    from profile_recursive import ProfileCase
    from revision_limits import journal
from cj import engine, store


class ProfileEvolution(ProfileCase):
    def prepare(self, commands, target, deferred):
        # Leave the last predictions unsaved as lessons. All later changes
        # use the CLI and independently check the initial receipts.
        log, pending = [], []
        for i, command in enumerate(commands, 1):
            if i in deferred:
                pending.append(f"{self.profile}:{len(log)}")
            else:
                log.append(command)
        states = engine.run(log)
        for i, command in enumerate(log, 1):
            ref = f"{self.profile}:{i}"
            self.events[ref] = dict(id=ref, op=f"op{i}", at=None, command=command, state=states[i])
        self.path.write_bytes(store._encode(dict(profile=self.profile, events=list(self.events.values()))))
        return f"{self.profile}:{target}", pending

    def test_provisional_search_needs_more_than_one_favorable_lesson(self):
        history = "ppsspppsspssspspspsppsppsssp"
        commands, _, _, examples = schedules(history + "pss", ask_first=True)
        view = commands.index("predict w 2") + 1
        target, (loss, win, again) = self.prepare(commands, view, {i for i, _ in examples[-3:]})
        question = f"How did you improve the search for {target}?"
        initial = self.call("ask", question)
        plan = initial["strategy"]
        self.assertEqual(plan["evolution"]["status"], "provisional")
        self.assertEqual(plan["evolution"]["weights"], plan["revision"]["weights"])
        self.assertEqual(initial["challenge"]["input"], 1)
        self.assertIn("The evolved search is provisional", initial["reply"])
        self.assertIn("Remaining question savings are 0 against the baseline and -1 against the revision",
                      initial["reply"])

        # A loss retires even an undeployed proposal. Withdraw that
        # subject's evidence to try two favorable outcomes instead.
        failed = self.save("learn", loss)
        stopped = self.call("recall", target)["strategy"]["evolution"]
        self.assertEqual((stopped["status"], stopped["retired"]), ("retired", failed))
        report = self.events[loss]["state"]["active"][-1]
        self.save("withdraw", f"{self.profile}:{report}")
        self.assertEqual(self.call("recall", target)["strategy"], plan)
        for prediction, expected in ((win, "provisional"), (again, "active")):
            self.save("learn", prediction)
            now = self.call("ask", question, "--native")
            evolved = now["strategy"]["evolution"]
            self.assertEqual(evolved["status"], expected)
            self.assertEqual(evolved["program"], plan["evolution"]["program"])
            self.assertEqual(now["permissions"], initial["permissions"])

    def test_learn_from_parent_errors_then_retire_on_a_slower_search(self):
        # Three candidates agree at zero. Input 1 isolates the identity,
        # input 2 isolates doubling, and the third doubles only at 1.
        history = "122211223122213131213212112322212112" + "22"
        commands, view, lessons = journal(history, "p", ["p", "", ""], 3)
        target, pending = self.prepare(commands, view, set(lessons[27:]))
        question = f"How did you improve the search for {target}?"
        before = self.call("ask", question)
        self.assertIn("at least 28", before["reply"])
        self.assertNotIn("evolution", before["strategy"])
        self.assertEqual(before["permissions"], dict(answer=False, act=False, lesson=False))

        # The first block finds only a single lag. Its terms stay fixed
        # until the next block has a complete set of validation outcomes.
        self.save("learn", pending[0])
        first = self.call("ask", question)["strategy"]["evolution"]
        self.assertEqual((first["status"], first["program"]), ("none", [2]))
        for prediction in pending[1:-3]:
            self.save("learn", prediction)
        prior = self.call("recall", target)["strategy"]
        for field in ("program", "pilots", "chosen", "fit"):
            self.assertEqual(prior["evolution"][field], first[field])

        # Two generators tie on the four pilot cases. The lower index
        # wins. Its pilot chose lag 2, yet retraining grows two children.
        last, failure, later = pending[-3:]
        learned = self.save("learn", last)
        active = self.call("ask", question, "--native")
        strategy = active["strategy"]
        evolved = strategy["evolution"]
        pilots = evolved["pilots"]
        self.assertEqual([sum(p["costs"]) for p in pilots], [6, 6, 6, 5, 6, 5])
        self.assertEqual(evolved["chosen"], 3)
        self.assertEqual(pilots[3], dict(penalty=1, signal="slow", program=[2], fit=[13], costs=[1, 1, 1, 2]))
        self.assertEqual(evolved["program"], [1, 2, 2, 1, 3])
        self.assertEqual(evolved["fit"], [14, 12, 10])
        self.assertEqual((evolved["status"], evolved["lag"]), ("active", 3))
        trials = evolved["trials"]
        self.assertEqual(trials[-1]["lesson"], learned)
        self.assertEqual([row["lesson"] for row in trials],
                         [e["lesson"] for e in strategy["evaluation"]["episodes"][26:]])
        # The seed was fast but its child was slow on the preceding
        # case. The child's error makes the next generation choose lag 3.
        self.assertEqual(trials[-2]["costs"], [1, 2, 2])
        self.assertEqual(trials[-1]["lags"], [1, 2, 3])
        self.assertEqual(trials[-1]["costs"], [2, 2, 1])
        validation = trials[6:]
        self.assertEqual([sum(costs) for costs in zip(*(row["costs"] for row in validation))], [7, 7, 6])
        self.assertEqual([sum(row[k] for row in validation) for k in ("baseline", "revision")], [8, 8])
        self.assertEqual(strategy["revision"]["weights"], [15, 18, 6])
        self.assertEqual(evolved["weights"], [3, 1, 1])
        self.assertEqual(active["challenge"], dict(name="z", input=1, outputs=[1, 2]))
        for text in ("The evolved search is active", "lag 3", "slow", "validation",
                     "Current weights in alternative order are 3, 1, 1", "cannot authorize action or learning"):
            self.assertIn(text, active["reply"])
        reply = self.call("ask", f"How would you search for {target}?", "--reply")
        self.assertIn("The evolved search is active", reply)
        self.deny("act", target)
        self.deny("learn", target)

        # Lesson 37 exposes a slower choice than the baseline, even
        # though the evolved method ties the previous revision.
        failed = self.save("learn", failure)
        retired = self.call("ask", question)
        audit = retired["strategy"]["evolution"]
        self.assertEqual((audit["status"], audit["retired"]), ("retired", failed))
        self.assertEqual(audit["trials"][:-1], trials)
        self.assertEqual(audit["trials"][-1], dict(
            lesson=failed, phase="monitor", lags=[1, 1, 3], costs=[1, 1, 2], baseline=1, revision=2))
        self.assertEqual(audit["weights"], retired["strategy"]["revision"]["weights"])
        self.assertEqual(retired["challenge"]["input"], 2)
        self.assertIn(failed, retired["reply"])
        self.save("learn", later)
        held = self.call("explain", target)
        self.assertEqual(held["strategy"]["evolution"]["retired"], failed)
        for answer in (active, retired, held):
            for key in ("event", "state", "support", "permissions", "freshness", "lost"):
                self.assertEqual(answer[key], before[key])

        for prediction, expected in ((later, retired["strategy"]), (failure, strategy), (last, prior)):
            report = self.events[prediction]["state"]["active"][-1]
            self.save("withdraw", f"{self.profile}:{report}")
            self.assertEqual(self.call("recall", target)["strategy"], expected)
        self.assertEqual(self.call("history")["events"], list(self.events.values()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
