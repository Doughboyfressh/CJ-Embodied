"""Vary access to learned decisions and coverage of their combinations."""

import itertools
import random
import sys
import unittest
from collections import Counter

if __package__:
    from .discovery_oracle import Formula, lessons
else:
    from discovery_oracle import Formula, lessons
from cj import engine


class InventionTrials(unittest.TestCase):
    cases = 6
    omissions = (7,)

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
            log.extend([f"catalog {name} v3", f"scope {name} invent2"])

        def teach(name, points, rule):
            for x in rng.sample(points, len(points)):
                log.append(f"teach {name} {x} {rule(bits[x])(x)}")

        def save(name):
            log.extend([f"predict {name} {first}", f"learn {len(log) + 1}"])
            return len(log)

        for name, bit in zip("pq", (1, 2)):
            teach(name, xs, lambda v: b if v & bit else a)
            save(name)
        log.extend(["catalog r v3", "scope r invent2"])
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
        pin = "scope w invent2"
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

    def test_missing_combination_cannot_authorize_an_incorrect_shortcut(self):
        functions = {
            "or": lambda a, b: a or b,
            "xor": lambda a, b: a != b,
            "and": lambda a, b: a and b,
            "left": lambda a, b: a and not b,
            "right": lambda a, b: b and not a,
        }
        totals = Counter()
        for missing in self.omissions:
            # Hold the locations and skill order fixed across omissions.
            rng = random.Random(6137)
            for pair in itertools.product(functions, repeat=2):
                with self.subTest(missing=missing, pair=pair):
                    inner, outer = pair
                    self.check_combination(rng, missing, pair, functions[inner], functions[outer], totals)
        # A policy that refused every action would trivially avoid errors.
        self.assertGreaterEqual(totals["correct eligible"], 16 * len(self.omissions))
        if len(self.omissions) == 8:
            print("Missing combinations across 200 tasks", dict(totals))

    def check_combination(self, rng, missing, pair, inner, outer, totals):
        # The first eight locations span the cube. Three more repeat known
        # combinations at new inputs. CJ receives only the measured values.
        xs = list(range(932, 943))
        rng.shuffle(xs)
        cube = list(itertools.product((False, True), repeat=3))
        states = dict(zip(xs, cube + [cube[4], cube[3], cube[0]]))
        a, b, c, d = Formula(1, 4), Formula(3, 7), Formula(6, 12), Formula(7, 501)
        log = lessons(dict(a=a, b=b, c=c, d=d))
        for name in "pqt":
            log.extend([f"catalog {name} v3", f"scope {name} invent2"])

        def teach(name, locations, choose):
            for x in rng.sample(locations, len(locations)):
                log.append(f"teach {name} {x} {choose(*states[x])(x)}")

        def save(name):
            log.extend([f"predict {name} {min(xs)}", f"learn {len(log) + 1}"])
            return len(log)

        teach("p", xs, lambda p, q, t: b if p else a)
        save("p")
        teach("q", xs, lambda p, q, t: b if q else a)
        save("q")
        log.extend(["catalog r v3", "scope r invent2"])
        teach("r", xs[:8:2], lambda p, q, t: d if inner(p, q) else c)
        r = save("r")
        teach("t", xs, lambda p, q, t: b if t else a)
        t = save("t")
        log.extend(["catalog w v3", "scope w invent2"])

        def target(p, q, t):
            return c if outer(inner(p, q), t) else d

        teach("w", xs[:missing] + xs[missing + 1:8], target)
        x = xs[missing]
        expected = target(*states[x])(x)
        log.append(f"predict w {x}")
        current, audit = engine.run(log, view=len(log), audit=True)[-2:]
        legacy = engine.run([cmd.replace(" invent2", " invent") for cmd in log])[-1]
        self.assertEqual(legacy["value"], current["value"])
        if legacy["act"]:
            totals["old correct eligible" if legacy["value"] == expected else "old wrong eligible"] += 1
        if current["value"] is None:
            totals["withheld"] += 1
        elif current["value"] == expected:
            totals["correct eligible" if current["act"] else "correct provisional"] += 1
        else:
            totals["wrong provisional"] += 1
        if current["value"] != expected:
            self.assertFalse(current["act"] or current["learn"])
            for op in ("act", "learn", "plan"):
                with self.assertRaises(ValueError):
                    engine.run(log + [f"{op} {len(log)}"])
        if missing != 7:
            return
        if pair == ("and", "left"):
            # r alone agrees at all seven examples. Only the absent
            # combination distinguishes r from r AND NOT t.
            self.assertTrue(legacy["act"] and legacy["learn"])
            self.assertNotEqual(current["value"], expected)
            # The target has an earlier unmeasured input inside its span.
            # Test the missing combination before filling that ordinary gap.
            self.assertTrue(min(xs[:7]) < min(xs[7:]) < x < max(xs[:7]))
            self.assertEqual(audit["challenge"], dict(name="w", input=x, kind="fill"))

        # Supply the independent eighth measurement. Save a fresh decision
        # and evaluate the learned procedure at all three held-out locations.
        log.extend([f"teach w {x} {expected}", f"predict w {x}", f"learn {len(log) + 2}"])
        saved = len(log)
        log.extend(f"apply {saved} {z}" for z in xs[8:])
        proofs = engine.run(log)
        self.assertTrue(proofs[saved]["act"])
        self.assertEqual(proofs[saved]["value"], expected)
        if pair == ("and", "left"):
            rule, = proofs[saved]["stages"][0]["operators"]
            self.assertEqual((rule["tests"], rule["table"]), ([r, t], 4))
        self.assertEqual([p["value"] for p in proofs[saved + 1:]],
                         [target(*states[z])(z) for z in xs[8:]])

    def test_repeated_searches_skip_impossible_combinations(self):
        # Six mutually exclusive selectors have no joint positive input.
        # Replaying the same search through event 256 must not exhaust
        # Fabric's budget or ask for a measurement that cannot exist.
        log = lessons(dict(a=Formula(1), b=Formula(1, 1)))
        for name in "pqrstu":
            log.extend([f"catalog {name} v3", f"scope {name} invent2"])
        for i, name in enumerate("pqrstu", 1):
            for x in range(i - 1, i + 2):
                offset = (x == i) != (i != 1)
                log.append(f"teach {name} {x} {x + offset}")
            log.extend([f"predict {name} 0", f"learn {len(log) + 1}"])
        log.extend(["catalog z v3", "scope z invent2"])
        log.extend(f"teach z {x} {x + (x != 1)}" for x in range(7))
        log.extend(["scope z invent2"] * (255 - len(log)))
        log.append("predict z 0")
        current, audit = engine.run(log, view=256, audit=True)[-2:]
        self.assertEqual(current["value"], 1)
        self.assertTrue(current["act"] and current["learn"])
        self.assertIsNone(audit["challenge"])

    def test_full_journal_preserves_ties_and_checks_a_missing_exception(self):
        log = lessons(dict(a=Formula(1), b=Formula(1, 1)))
        for name in "cdefgh":
            log += [f"catalog {name} v3", f"scope {name} induce"]
        for i, name in enumerate("cdefgh", 1):
            for x in range(2*i - 2, 2*i + 4):
                log.append(f"teach {name} {x} {x + int(2*i <= x < 2*i + 2)}")
            log.extend([f"predict {name} {i}", f"learn {len(log)+1}"])
        log += ["catalog abcdefgh v3", "scope abcdefgh invent2", "teach abcdefgh 999 1000"]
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
        InventionTrials.omissions = range(8)
    unittest.main(verbosity=2)
