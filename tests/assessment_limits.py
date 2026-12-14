"""Exercise search assessment at the journal and question bank limits."""

import itertools
import unittest

if __package__:
    from .discovery_oracle import Formula, lessons
else:
    from discovery_oracle import Formula, lessons
from cj import engine


def pin(log, names):
    for name in names:
        log.extend([f"catalog {name} v3", f"scope {name} invent2"])


def save(log, name, samples):
    log.extend(f"teach {name} {x} {y}" for x, y in samples)
    log.extend([f"predict {name} 1", f"learn {len(log) + 1}"])
    return len(log)


class AssessmentLimits(unittest.TestCase):
    def strategy(self, log, view):
        results = engine.run(log, view=view, audit=True)
        self.assertEqual(results[view], results[-2])
        self.assertFalse(results[-2]["act"] or results[-2]["learn"])
        return results[-1]["strategy"]

    def test_replay_last_eight_trials_in_a_full_journal(self):
        log = lessons(dict(a=Formula(1), b=Formula(2)))
        # Six selectors with one private input and four pairwise overlaps
        # each. Together with a and b they admit 19 binary partitions.
        names = "pqrstu"
        pin(log, names)
        pairs = [a + b for a, b in itertools.combinations(names, 2) if a + b not in ("pq", "rs", "tu")]
        for name in names:
            save(log, name, ((x, 2 * x if name in group else x)
                             for x, group in enumerate([*names, *pairs], 1)))
        pin(log, "z")
        log.extend(["teach z 0 0", "predict z 10"])
        view = len(log)

        # Freeze all 18 subjects against the same eight skills before
        # solving any. Cycle through b and the six selectors in order.
        subjects = ["w" + c for c in "abcdefghijklmnopqr"]
        pin(log, subjects)
        episodes = []
        for i, name in enumerate(subjects):
            x = i % 7
            adjacent = x + 1 if x < 6 else x - 1
            samples = [(x, 2 * x), (adjacent, adjacent)] if x else [(19, 38), (20, 40)]
            episodes.append(dict(lesson=save(log, name, samples), candidate=x + 2))
        log.extend([f"learn {len(log) - 1}"] * 4)
        self.assertEqual(len(log), 256)
        plan = self.strategy(log, view)
        self.assertEqual((plan["partitions"], plan["truncated"]), (19, False))
        review = plan["evaluation"]
        self.assertEqual(review["episodes"], episodes)
        self.assertEqual([t["lesson"] for t in review["trials"]], [e["lesson"] for e in episodes[-8:]])
        self.assertEqual(review["scores"], dict(uniform=23, history=25, recent=27, context=21))
        # The suffix 2,3,4,5 has two known successors, both 6.
        self.assertEqual(review["context"], [2, 3, 4, 5])
        self.assertEqual(review["policy"], "context")
        self.assertEqual(review["weights"], [1, 1, 1, 1, 1, 3, 1, 1])
        self.assertEqual((plan["cost"], plan["depth"], plan["tree"]["input"]), (29, 4, 8))

    def test_unique_reference_can_still_be_indistinguishable(self):
        log = lessons(dict(a=Formula(1), b=Formula(2)))
        pin(log, "mnopqr")
        # Only the target sees c, a copy of a with a different lesson ID.
        save(log, "c", [(0, 0), (1, 1)])
        pin(log, "z")
        log.extend(["teach z 0 0", "predict z 1"])
        view = len(log)
        ambiguous = [save(log, name, [(1, 1), (2, 2)]) for name in "mno"]
        distinct = [save(log, name, [(1, 2), (2, 4)]) for name in "pq"]
        plan = self.strategy(log, view)
        self.assertEqual(plan["sources"], [ambiguous, distinct, []])
        self.assertNotIn("evaluation", plan)
        distinct.append(save(log, "r", [(1, 2), (2, 4)]))
        review = self.strategy(log, view)["evaluation"]
        self.assertEqual(review["episodes"], [dict(lesson=n, candidate=2) for n in distinct])
        self.assertEqual([t["lesson"] for t in review["trials"]], distinct[-1:])

    def test_replay_uses_the_truncated_question_bank(self):
        # Same 33-partition fixture as StrategyLimits, now with live solves.
        cycles = [(0, 0, 2), (0, 405, 630, 315), (0, 145, 270, 0),
                  (0, 9, 0), (0, 765, 0, 495)]
        log = lessons(dict(a=Formula(1), b=Formula(5), c=Formula(9)))
        for name, cycle in zip("defgh", cycles):
            log.append(f"catalog {name} v4")
            save(log, name, ((x, cycle[x % len(cycle)]) for x in range(6)))
        pin(log, "z")
        log.extend(["teach z 0 0", "predict z 0"])
        view = len(log)
        pin(log, "mno")
        for name, slope in zip("mno", (1, 5, 9)):
            save(log, name, [(997, 997 * slope), (998, 998 * slope)])
        plan = self.strategy(log, view)
        self.assertEqual((plan["partitions"], plan["truncated"]), (32, True))
        paths = dict(uniform=[5], history=[5], recent=[5], context=[5])
        self.assertEqual(plan["evaluation"]["trials"], [dict(lesson=len(log), paths=paths)])


if __name__ == "__main__":
    unittest.main(verbosity=2)
