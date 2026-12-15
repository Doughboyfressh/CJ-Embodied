"""Reuse a learned coordinate to shorten a real search across profile restarts."""

import unittest

if __package__:
    from .evolution_trials import prepare
    from .profile_recursive import ProfileCase
else:
    from evolution_trials import prepare
    from profile_recursive import ProfileCase
from cj import engine, program, store
from tools.challenges.second import coastal_headings


def fixture():
    # Record six-valued turns before any of the schedules exist. The tasks
    # below share a binary coordinate with the turns, but no output labels.
    coast = list(coastal_headings())[:60]
    commands = [f"teach coast {x} {y}" for x, y in enumerate(coast)]
    history = "".join("ps"[bin(i).count("1") % 2] for i in range(22))
    tasks, _, value, examples = prepare(history, ask_first=True)
    for command in tasks:
        if command.startswith("learn "):
            command = f"learn {len(coast) + int(command.split()[1])}"
        commands.append(command)
    target = commands.index("predict w 2") + 1
    episodes = [(len(coast) + lesson, 1 if role == "p" else 4) for lesson, role in examples]
    return commands, coast, target, value, episodes


class ProfilePractice(ProfileCase):
    def seed(self):
        # Seed real receipts with both backends. Every CLI invocation
        # replays them in a separate process, including after edits.
        commands, coast, target, value, episodes = fixture()
        states = engine.run(commands)
        for i, command in enumerate(commands, 1):
            ref = f"{self.profile}:{i}"
            self.events[ref] = dict(id=ref, op=f"op{i}", at=None, command=command, state=states[i])
        doc = dict(profile=self.profile, events=list(self.events.values()))
        self.path.write_bytes(store._encode(doc))
        return coast, f"{self.profile}:{target}", value, [
            dict(lesson=f"{self.profile}:{lesson}", candidate=k) for lesson, k in episodes]

    def test_turns_improve_schedule_search_only_while_supported(self):
        coast, target, value, episodes = self.seed()
        study = self.call("study", "coast")["study"]
        self.assertEqual(study["framework"]["model"]["grid"], [[0, 4, 2], [3, 1, 5]])
        question = f"How would you search for {target}?"
        active = self.call("ask", question)
        replay = self.call("recall", target, "--native")
        self.assertEqual(replay["strategy"], active["strategy"])
        self.assertEqual(replay["challenge"], active["challenge"])
        self.assertEqual(active["state"]["verdict"], "disputed")
        self.assertEqual(active["permissions"], dict(answer=False, act=False, lesson=False))
        self.assertEqual(active["challenge"], dict(name="w", input=3, outputs=[28, 13]))
        self.assertIn("Measure w(3) first", active["reply"])
        self.assertIn("coordinate 0 of coast", active["reply"])
        self.assertIn("Current weights in alternative order are 1, 1, 1, 5.", active["reply"])
        self.assertEqual(active["reply"].count("Current weights"), 1)
        self.assertNotIn("CJ keeps the baseline", active["reply"])
        strategy = active["strategy"]
        self.assertEqual(strategy["tree"]["input"], active["challenge"]["input"])
        self.assertEqual(strategy["evaluation"]["episodes"], episodes)
        reuse = strategy["practice"]
        self.assertEqual(reuse["support"], ["analogy"])
        self.assertEqual(reuse["programs"], {"analogy": reuse["program"]})
        roles = [e["candidate"] for e in episodes]
        self.assertEqual(program.rollout(reuse["program"], [], len(roles) + 1), roles + [4])
        self.assertEqual(reuse["weights"], [1, 1, 1, 5])
        self.assertEqual((reuse["source"], reuse["axis"], reuse["root"]), ("coast", 0, 0))
        self.assertEqual(reuse["evidence"], [row[0] for row in study["observations"]])
        self.assertEqual((reuse["predicted"], reuse["prior_input"]), (4, 1))
        self.assertEqual((reuse["predicted_cost"], reuse["prior_cost"]), (1, 2))
        self.assertEqual(reuse["end"], 10)
        trials = reuse["validation"]
        unseen = episodes[reuse["end"]:]
        self.assertEqual([t["lesson"] for t in trials], [e["lesson"] for e in unseen])
        self.assertEqual([t["predicted"] for t in trials], [e["candidate"] for e in unseen])
        self.assertEqual([t["actual"] for t in trials], [t["predicted"] for t in trials])
        self.assertEqual([t["cost"] for t in trials], [1] * 12)
        self.assertEqual(reuse["controls"], dict(uniform=24, history=20, recent=26, context=21, rolling=21))
        self.assertEqual((reuse["cost"], reuse["baseline"], reuse["rival"]), (12, 20, "history"))

        # Fork the journal. Measure how many real answers it takes to
        # isolate the unseen schedule on each branch of the same dispute.
        original, events = self.path, self.events
        self.path = original.with_suffix(".active")
        self.path.write_bytes(original.read_bytes())
        self.events = events.copy()
        x = active["challenge"]["input"]
        self.save("teach", "w", x, value("s", x))
        after = self.call("recall", target)
        solved = after["state"]
        self.assertEqual(len(solved["stages"][0]["operators"]), 1)
        self.assertEqual((solved["verdict"], solved["value"]), ("value", value("s", 2)))
        # Identification does not pay the separate cost of verifying gaps.
        self.assertEqual(after["challenge"], dict(name="w", input=1, kind="fill"))
        self.assertFalse(solved["learn"])
        self.deny("learn", self.save("predict", "w", 2))

        self.path, self.events = original, events
        self.save("withdraw", f"{self.profile}:{len(coast)}")
        reverted = self.call("ask", question)
        self.assertNotIn("practice", reverted["strategy"])
        self.assertIn("Measure w(1) first", reverted["reply"])
        self.assertNotIn("coast", reverted["reply"])
        self.assertEqual(reverted["strategy"]["sources"], strategy["sources"])
        self.assertEqual(reverted["strategy"]["tree"]["candidates"], strategy["tree"]["candidates"])
        self.assertEqual(reverted["strategy"]["evaluation"], strategy["evaluation"])
        self.assertEqual(reverted["challenge"]["input"], reuse["prior_input"])
        for key in ("event", "state", "support", "freshness", "lost", "permissions"):
            self.assertEqual(reverted[key], active[key])

        # Replacing the turn now recovers the identical coordinate, but it
        # cannot be credited with decisions on tasks that predate the repair.
        self.save("teach", "coast", len(coast) - 1, coast[-1])
        repaired = self.call("study", "coast")["study"]
        self.assertEqual(repaired["framework"]["model"], study["framework"]["model"])
        late = self.call("recall", target)
        self.assertEqual(late["strategy"], reverted["strategy"])
        self.assertEqual(late["challenge"], reverted["challenge"])
        self.assertEqual(late["permissions"], active["permissions"])
        x = reverted["challenge"]["input"]
        self.save("teach", "w", x, value("s", x))
        remaining = self.call("recall", target)
        self.assertEqual(remaining["state"]["verdict"], "disputed")
        self.assertEqual(len(remaining["state"]["stages"][0]["operators"]), 3)
        x = remaining["challenge"]["input"]
        self.assertEqual(x, 3)
        self.save("teach", "w", x, value("s", x))
        final = self.call("recall", target)["state"]
        self.assertEqual(len(final["stages"][0]["operators"]), 1)
        self.assertEqual((final["verdict"], final["value"]), ("value", solved["value"]))

    def test_duplicate_cannot_replace_a_retired_trial(self):
        _, target, _, episodes = self.seed()
        # The final two reports, prediction and lesson solve schedule 22.
        # Save that prediction again, then withdraw its last measurement.
        last = len(self.events)
        self.save("learn", f"{self.profile}:{last - 1}")
        repeated = self.call("recall", target)
        strategy = repeated["strategy"]
        self.assertEqual(strategy["evaluation"]["episodes"], episodes)
        self.assertEqual(strategy["practice"]["validation"][-1]["lesson"], episodes[-1]["lesson"])
        self.save("withdraw", f"{self.profile}:{last - 2}")
        shorter = self.call("recall", target, "--native")
        self.assertEqual(shorter["strategy"]["evaluation"]["episodes"], episodes[:-1])
        self.assertNotIn("practice", shorter["strategy"])
        self.assertEqual(shorter["challenge"]["input"], strategy["practice"]["prior_input"])
        self.assertEqual(shorter["permissions"], repeated["permissions"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
