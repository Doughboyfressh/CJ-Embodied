"""Measure a hidden function only where CJ requests, then test every other input."""

import random
import sys
import unittest
from bisect import bisect_left

if __package__:
    from .discovery_oracle import Formula, lessons
else:
    from discovery_oracle import Formula, lessons
from cj import engine


class InductionTrials(unittest.TestCase):
    cases = 8

    def trial(self, seed):
        rng = random.Random(seed)
        # Disjoint outputs on 0..31 isolate structure learning from aliases.
        skills = {name: Formula(rng.randrange(1, 10), i * 300 + 1)
                  for i, name in enumerate(rng.sample("abcdef", 6))}
        a, b, c = rng.sample(list(skills), 3)
        labels = ([a], [a, b], [a, b, a], [a, b, c])[seed % 4]
        # Each run has at least two inputs, including narrow hidden returns.
        boundaries = rng.sample(range(1, 32 - len(labels)), len(labels) - 1)
        cuts = [x + i for i, x in enumerate(sorted(boundaries))]

        def measure(x):
            return skills[labels[bisect_left(cuts, x)]](x)

        log = lessons(skills) + ["catalog z v3", "scope z induce"]
        observed = set()

        def observe(x):
            self.assertIn(x, range(32))
            self.assertNotIn(x, observed)
            observed.add(x)
            log.append(f"teach z {x} {measure(x)}")

        for x in rng.sample([0, 1, 30, 31], 4):
            observe(x)
        # Revisit a known endpoint. The test supplies no interior query.
        log.append("predict z 0")
        ref = len(log)
        checks = 0
        while True:
            current, audit = engine.run(log, view=ref, audit=True)[-2:]
            trial = audit["challenge"]
            if len(observed) == 4 and seed % 4 == 2:
                # Both endpoints fit the same skill. With no structural
                # check, the initially authorized lesson would be wrong.
                self.assertTrue(current["learn"])
                self.assertEqual(current["stages"][0]["routes"][0]["cuts"], [])
                self.assertEqual(trial["kind"], "check")
            if not trial:
                break
            checks += trial.get("kind") == "check"
            observe(trial["input"])  # Ignore hypothetical values, even if neither fits.
        self.assertTrue(current["learn"])
        route, = current["stages"][0]["routes"]
        self.assertEqual(route["lessons"], [4 * (1 + list(skills).index(k)) for k in labels])
        self.assertEqual(route["cuts"], [[x, x] for x in cuts])
        if seed % 4 == 2:
            self.assertGreater(checks, 0)
            self.assertIsNotNone(audit["lost"]["lesson"])
        unseen = sorted(set(range(32)) - observed)
        self.assertTrue(unseen)
        log.extend(["predict z 0", f"learn {len(log) + 1}"])
        saved = len(log)
        log.extend(f"apply {saved} {x}" for x in unseen)
        answers = engine.run(log)[saved + 1:]
        self.assertEqual([r["value"] for r in answers], [measure(x) for x in unseen])
        return len(unseen), checks

    def test_full_journal_keeps_all_eight_ties(self):
        # Two names for each behavior. Eight equally short assignments
        # survive, despite complete agreement on every measured output.
        skills = {name: Formula(1, 10 * (i // 2)) for i, name in enumerate("abcdefgh")}
        log = lessons(skills) + ["catalog z v3", "scope z induce"]
        for k in range(221):
            x = k * 59 % 221  # permute 0..220
            y = x + (0 if x < 73 else 10 if x < 146 else 20)
            log.append(f"teach z {x} {y}")
        log.append("predict z 100")
        current, audit = engine.run(log, view=256, audit=True)[-2:]
        routes = current["stages"][0]["routes"]
        self.assertEqual(len(routes), 8)
        self.assertTrue(all(r["cuts"] == [[72, 72], [145, 145]] for r in routes))
        self.assertEqual(current["value"], 110)
        self.assertFalse(current["learn"] or current["act"])
        self.assertIsNone(audit["challenge"])

    def test_blind_trials(self):
        unseen = checks = 0
        for seed in range(self.cases):
            with self.subTest(seed=seed):
                count, tests = self.trial(seed)
                unseen += count
                checks += tests
        print(f"{self.cases} tasks, {checks} structural checks, {unseen} held-out inputs")


if __name__ == "__main__":
    if "--full" in sys.argv:
        sys.argv.remove("--full")
        InductionTrials.cases = 100
    unittest.main(verbosity=2)
