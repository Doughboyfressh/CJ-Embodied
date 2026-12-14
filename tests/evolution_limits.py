"""Stress recursive search evolution with 32 to 39 solved subjects."""

import unittest

if __package__:
    from .assessment_trials import pin, save
    from .discovery_oracle import Formula, lessons
    from .revision_limits import names
else:
    from assessment_trials import pin, save
    from discovery_oracle import Formula, lessons
    from revision_limits import names
from cj import engine


def ordered(history, n=4):
    """Rank the alternatives by the last input at which they double x."""
    log = lessons(dict(a=Formula(1), b=Formula(2)))
    switches = "pqrstu"[:n - 2]
    pin(log, switches, "induce")
    for i, name in enumerate(switches, 1):
        cut = 2 * i + 1
        log.extend(f"teach {name} {x} {2 * x if x < cut else x}" for x in range(cut - 2, cut + 2))
        save(log, name)

    pin(log, "z", "invent2")
    log.extend(["teach z 0 0", "predict z 2"])
    view = len(log)
    subjects = names(len(history))
    pin(log, subjects, "invent2")
    # The two extreme rules enter memory before the intermediate switches.
    candidates = [1, *range(3, n + 1), 2]
    episodes = []
    for name, rank in zip(subjects, map(int, history)):
        # Two adjacent observations suffice to identify each rule.
        start = max(1, min(2 * rank - 2, 2 * n - 3))
        for x in (start, start + 1):
            y = 2 * x if rank == n or x < 2 * rank - 1 else x
            log.append(f"teach {name} {x} {y}")
        episodes.append(dict(lesson=save(log, name), candidate=candidates[rank - 1]))
    return log, view, episodes


class EvolutionLimits(unittest.TestCase):
    def strategy(self, log, view):
        results = engine.run(log, view=view, audit=True)
        self.assertEqual(results[view], results[-2])
        self.assertFalse(results[-2]["act"] or results[-2]["learn"])
        plan = results[-1]["strategy"]
        self.assertEqual(results[-1]["challenge"]["input"], plan["tree"]["input"])
        return plan

    def test_eight_choices_and_a_two_generation_program(self):
        log, view, episodes = ordered("37252457873654537658646846846846", 8)
        self.assertNotIn("evolution", self.strategy(log[:episodes[26]["lesson"]], view))
        initial = self.strategy(log[:episodes[27]["lesson"]], view)
        first = initial["evolution"]
        self.assertEqual(initial["revision"]["weights"], [1] * 8)
        self.assertEqual(first["weights"], [1, 1, 1, 1, 1, 1, 3, 1])
        self.assertEqual(initial["tree"]["input"], 9)
        log.extend([f"learn {episodes[-1]['lesson'] - 1}"] * 4)
        self.assertEqual(len(log), 256)
        plan = self.strategy(log, view)
        self.assertEqual(plan["evaluation"]["episodes"], episodes)
        self.assertEqual(plan["partitions"], 7)
        row = plan["evolution"]
        self.assertEqual((row["status"], row["chosen"]), ("active", 5))
        self.assertEqual([sum(p["costs"]) for p in row["pilots"]], [13, 13, 13, 13, 13, 12])
        self.assertEqual(row["pilots"][5]["program"], [2, 2, 1])
        self.assertEqual(row["program"], [4, 1, 2, 1, 3])
        self.assertEqual(row["fit"], [26, 25, 22])
        for key in ("pilots", "chosen", "program", "fit"):
            self.assertEqual(row[key], first[key])
        self.assertEqual(row["trials"][:10], first["trials"])
        validation = [t["costs"] for t in row["trials"] if t["phase"] == "validation"]
        self.assertEqual(list(map(sum, zip(*validation))), [13, 15, 8])
        self.assertEqual((row["lag"], row["weights"]), (3, [1, 3, 1, 1, 1, 1, 1, 1]))
        self.assertEqual((plan["cost"], plan["depth"], plan["tree"]["input"]), (29, 4, 7))

    def test_rebuild_at_36_then_deploy_through_the_last_event(self):
        log, view, episodes = ordered("34212431414312231221424324312414141414")
        self.assertEqual((len(log), episodes[-1]["lesson"]), (256, 256))
        old = self.strategy(log[:episodes[34]["lesson"]], view)["evolution"]
        self.assertEqual((old["status"], old["program"]), ("none", [2]))
        for count, question in ((36, 1), (37, 5), (38, 1)):
            plan = self.strategy(log[:episodes[count - 1]["lesson"]], view)
            row = plan["evolution"]
            self.assertEqual((row["chosen"], row["status"]), (4, "active"))
            self.assertEqual(row["program"], [3, 1, 4, 1, 2])
            self.assertEqual(row["fit"], [20, 17, 16])
            self.assertEqual([t["lesson"] for t in row["trials"]],
                             [e["lesson"] for e in episodes[26:count]])
            self.assertEqual(plan["tree"]["input"], question)

    def test_one_validation_win_needs_another_before_deployment(self):
        history = "244323213414431214211341142224312413"

        def branch(tail, count):
            log, view, episodes = ordered(history + tail)
            return self.strategy(log[:episodes[count - 1]["lesson"]], view)

        initial = branch("44", 36)
        frozen = initial["evolution"]
        self.assertEqual((frozen["status"], frozen["program"]), ("provisional", [4, 1, 3]))
        for control in ("baseline", "revision"):
            savings = [t[control] - t["costs"][-1] for t in frozen["trials"][6:]]
            self.assertEqual(savings, [0, 1, 0, 0])
        self.assertEqual(frozen["weights"], initial["revision"]["weights"])
        self.assertEqual(initial["tree"]["input"], 3)

        # A tie leaves the evidence thin, another win permits use, and
        # an excess question retires the program even before deployment.
        for tail, saving, status in (("14", 0, "provisional"), ("44", 1, "active"), ("24", -1, "retired")):
            with self.subTest(tail=tail):
                plan = branch(tail, 37)
                row = plan["evolution"]
                self.assertEqual(row["status"], status)
                self.assertEqual(row["program"], frozen["program"])
                self.assertEqual(row["trials"][:-1], frozen["trials"])
                trial = row["trials"][-1]
                self.assertEqual(trial["baseline"] - trial["costs"][-1], saving)
                if status != "active":
                    self.assertEqual(row["weights"], plan["revision"]["weights"])
        active = branch("44", 38)
        self.assertEqual(active["evolution"]["weights"], [3, 1, 1, 1])
        self.assertEqual(active["revision"]["weights"], [1, 1, 1, 1])
        self.assertEqual(active["tree"]["input"], 1)
        retired = branch("24", 38)["evolution"]
        self.assertEqual(retired["status"], "retired")
        self.assertEqual(retired["retired"], retired["trials"][-2]["lesson"])

    def test_withdrawing_a_harmful_39th_outcome_restores_the_program(self):
        log, view, episodes = ordered("211213223113233333133123331121311133111", 3)
        before = self.strategy(log[:episodes[-2]["lesson"]], view)
        self.assertEqual(before["evolution"]["status"], "active")
        last = episodes[-1]["lesson"]
        log.append(f"learn {last - 1}")
        stopped = self.strategy(log, view)
        row = stopped["evolution"]
        self.assertEqual((row["status"], row["retired"]), ("retired", last))
        self.assertEqual(row["weights"], stopped["revision"]["weights"])
        self.assertEqual(row["trials"][-1]["costs"], [1, 1, 2])
        log.append(f"withdraw {last - 3}")
        self.assertEqual(len(log), 256)
        self.assertEqual(self.strategy(log, view), before)


if __name__ == "__main__":
    unittest.main(verbosity=2)
