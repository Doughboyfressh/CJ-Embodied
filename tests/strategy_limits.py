"""Exercise the search frontier and the largest tied operator set."""

import itertools
import unittest

if __package__:
    from .discovery_oracle import Formula, lessons
else:
    from discovery_oracle import Formula, lessons
from cj import engine


class StrategyLimits(unittest.TestCase):
    def test_only_the_domain_endpoints_separate_the_candidates(self):
        # Everything in between gives x+1. Both isolated exceptions
        # must survive when the planner skips uniform intervals.
        log = lessons(dict(a=Formula(1, 1), b=Formula(1, 2)))
        log.extend(["catalog p v3", "scope p invent2", "catalog q v3", "scope q invent2"])
        for name, start, exception in (("p", 0, 0), ("q", 997, 999)):
            for x in range(start, start + 3):
                log.append(f"teach {name} {x} {x + 1 + (x == exception)}")
            log.extend([f"predict {name} 0", f"learn {len(log) + 1}"])
        log.extend(["catalog w v3", "scope w invent2", "teach w 5 6", "predict w 3"])
        state, audit = engine.run(log, view=len(log), audit=True)[-2:]
        self.assertTrue(state["answer"])
        self.assertFalse(state["learn"] or state["act"])
        tree = audit["strategy"]["tree"]
        self.assertEqual((tree["input"], tree["branches"][0]["next"]["input"]), (0, 999))
        self.assertEqual(audit["strategy"]["partitions"], 2)

    def test_last_admitted_partition_and_first_omitted_partition(self):
        # Changing a single phase introduces one extra equality pattern.
        # Count partitions from the teachers over the full input domain.
        for phase, count in ((8, 32), (9, 33)):
            with self.subTest(count=count):
                cycles = [(0, 0, 2), (0, 405, 630, 315), (0, 145, 270, 0),
                          (0, phase, 0), (0, 765, 0, 495)]
                log = lessons(dict(a=Formula(1), b=Formula(5), c=Formula(9)))
                for name, cycle in zip("defgh", cycles):
                    log.append(f"catalog {name} v4")
                    log.extend(f"teach {name} {x} {cycle[x % len(cycle)]}" for x in range(6))
                    log.extend([f"predict {name} 3", f"learn {len(log) + 1}"])
                log.extend(["catalog z v3", "scope z invent2", "teach z 0 0", "predict z 0"])
                partitions = {}
                for x in range(1, 1000):
                    answers = [x, 5 * x, 9 * x] + [c[x % len(c)] for c in cycles]
                    split = tuple(answers.index(y) for y in answers)
                    partitions.setdefault(split, (x, answers))
                self.assertEqual(len(partitions), count)
                x, answers = partitions[tuple(range(8))]
                plan = engine.run(log, view=len(log), audit=True)[-1]["strategy"]
                self.assertEqual(plan["partitions"], 32)
                self.assertEqual(plan["truncated"], count > 32)
                self.assertEqual((plan["cost"], plan["depth"], plan["tree"]["input"]), (8, 1, x))
                self.assertEqual([b["output"] for b in plan["tree"]["branches"]], answers)

    def test_eight_way_binary_search_in_a_full_journal(self):
        log = lessons(dict(a=Formula(1), b=Formula(2)))
        names = "pqrstu"
        for name in names:
            log.extend([f"catalog {name} v3", f"scope {name} invent2"])
        # Each selector switches at its own input and four shared inputs.
        # The six singletons, twelve pairs and the default give 19 splits.
        pairs = [a + b for a, b in itertools.combinations(names, 2) if a + b not in ("pq", "rs", "tu")]
        for name in names:
            for x, group in enumerate([*names, *pairs], 1):
                log.append(f"teach {name} {x} {2 * x if name in group else x}")
            log.extend([f"predict {name} 1", f"learn {len(log) + 1}"])
        log.extend(["catalog z v3", "scope z invent2", "teach z 0 0"])
        log.extend(["scope z invent2"] * (255 - len(log)))
        log.append("predict z 0")
        state, audit = engine.run(log, view=256, audit=True)[-2:]
        self.assertFalse(state["act"] or state["learn"])
        plan = audit["strategy"]
        self.assertEqual((plan["partitions"], plan["truncated"]), (19, False))
        # No 4/4 split exists. Input 7 is the first 3/5 split, and its
        # children attain the minimum binary path lengths of 5 and 12.
        self.assertEqual((plan["cost"], plan["depth"], plan["tree"]["input"]), (25, 4, 7))


if __name__ == "__main__":
    unittest.main(verbosity=2)
