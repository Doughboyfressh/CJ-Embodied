"""Change only access to a learned test. Keep every target report fixed."""

import random
import sys
import unittest

if __package__:
    from .discovery_oracle import Formula, lessons
else:
    from discovery_oracle import Formula, lessons
from cj import engine


class InventionTrials(unittest.TestCase):
    cases = 6

    def trial(self, seed):
        rng = random.Random(seed)
        # Randomize the correspondence between locations and latent bits.
        # No periodic input formula or aligned cut is needed. Eight rows
        # cover the full cube. Three further locations are hidden on w.
        first = rng.randrange(990)
        xs = list(range(first, first + 11))
        rng.shuffle(xs)
        single = rng.choice([1, 2, 4])
        bits = dict(zip(xs, [*range(8), single, 7 - single, 0]))
        roles = [Formula(rng.randint(0, 4), 1000 * i + 1) for i in range(4)]
        rng.shuffle(roles)
        a, b, c, d = roles
        log = lessons(dict(zip("abcd", roles)))
        # Pin p, q and t independently so none can use another as a shortcut.
        for name in "pqt":
            log.extend([f"catalog {name} v3", f"scope {name} invent"])

        def teach(name, points, rule):
            for x in rng.sample(points, len(points)):
                log.append(f"teach {name} {x} {rule(bits[x])(x)}")

        def save(name):
            log.extend([f"predict {name} {first}", f"learn {len(log) + 1}"])
            return len(log)

        for name, bit in zip("pq", (1, 2)):
            teach(name, xs, lambda v: b if v & bit else a)
            save(name)
        log.extend(["catalog r v3", "scope r invent"])
        # Only four demonstrations on r. No instruction defines its operator.
        teach("r", xs[:4], lambda v: d if v in (1, 2) else c)
        teach("t", xs, lambda v: b if v & 4 else a)
        t = save("t")
        log.append("catalog w v3")

        def target(v):
            # Reverse the roles as well as adding a third dependency.
            return c if v in (1, 2, 4, 7) else d

        held = xs[8:]
        training = xs[:8]
        rng.shuffle(training)
        reports = [f"teach w {x} {target(bits[x])(x)}" for x in training]
        # Same lessons, observations and prediction requests in both
        # histories. Only the ordering of the binding and r's learn differs.
        log.append(f"predict r {xs[0]}")
        learn = f"learn {len(log)}"
        pin = "scope w invent"
        control = log + [pin, learn] + reports
        candidate = log + [learn, pin] + reports
        r = len(log) + 1
        queries = [f"predict w {x}" for x in held]
        before = engine.run(control + queries)[-len(held):]
        self.assertTrue(all(row["verdict"] == "disputed" for row in before))

        candidate += queries
        candidate.append(f"learn {len(candidate)}")
        saved = len(candidate)
        candidate.extend(f"apply {saved} {x}" for x in held)
        after = engine.run(candidate)
        self.assertEqual(after[r]["stages"][0]["operators"][0]["table"], 6)
        rule, = after[saved]["stages"][0]["operators"]
        self.assertEqual((rule["tests"], rule["table"]), ([t, r], 6))
        expected = [target(bits[x])(x) for x in held]
        self.assertEqual([row["value"] for row in after[saved - len(held):saved]], expected)
        # Each side of the new switch must be exercised on fresh inputs.
        self.assertEqual({row["stages"][0]["operators"][0]["selected"]
                          for row in after[saved + 1:]}, {12, 16})
        self.assertEqual([row["value"] for row in after[saved + 1:]], expected)

    def test_third_dependency_requires_an_invented_operator(self):
        for seed in range(self.cases):
            with self.subTest(seed=seed):
                self.trial(seed)

    def test_full_journal_preserves_ties_and_checks_a_missing_exception(self):
        log = lessons(dict(a=Formula(1), b=Formula(1, 1)))
        for name in "cdefgh":
            log += [f"catalog {name} v3", f"scope {name} induce"]
        for i, name in enumerate("cdefgh", 1):
            for x in range(2*i - 2, 2*i + 4):
                log.append(f"teach {name} {x} {x + int(2*i <= x < 2*i + 2)}")
            log.extend([f"predict {name} {i}", f"learn {len(log)+1}"])
        log += ["catalog abcdefgh v3", "scope abcdefgh invent", "teach abcdefgh 999 1000"]
        log += [f"teach abcdefgh {x} {x}" for x in range(0, 733, 4)]
        log.append("predict abcdefgh 996")
        current, audit = engine.run(log, view=256, audit=True)[-2:]
        operators = current["stages"][0]["operators"]
        self.assertEqual(len(operators), 4)
        self.assertTrue(all(op["exceptions"] == [999] for op in operators))
        self.assertEqual(current["value"], 996)
        self.assertFalse(current["learn"] or current["act"])
        self.assertEqual(audit["challenge"], dict(name="abcdefgh", input=2, outputs=[2, 3]))


if __name__ == "__main__":
    if "--full" in sys.argv:
        sys.argv.remove("--full")
        InventionTrials.cases = 100
    unittest.main(verbosity=2)
