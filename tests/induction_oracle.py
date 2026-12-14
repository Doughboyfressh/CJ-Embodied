"""Check induced branches by brute force over all assignments on small grids."""

import itertools
import unittest
from bisect import bisect_left

if __package__:
    from .discovery_oracle import Formula, lessons
else:
    from discovery_oracle import Formula, lessons
from cj import engine


def candidates(pool, points):
    """Assign every distinct input a matching lesson, then count constant runs."""
    xs = sorted({x for x, _ in points})
    choices = [[ref for ref, f in pool.items() if all(f(x) == y for t, y in points if x == t)]
               for x in xs]
    programs = []
    for labels in itertools.product(*choices):
        runs = [(key, [x for _, x in group])
                for key, group in itertools.groupby(zip(labels, xs), key=lambda pair: pair[0])]
        if runs:
            programs.append(runs)
    if not programs:
        return "conflict" if xs else "missing", []
    shortest = min(map(len, programs))
    best = [p for p in programs if len(p) == shortest]
    return ("limit", []) if shortest > 3 or len(best) > 8 else (None, best)


def evaluate(pool, program, x):
    refs = [ref for ref, _ in program]
    thin = [len(xs) == 1 for _, xs in program]
    cuts = [[left[-1], right[0] - 1]
            for (_, left), (_, right) in zip(program, program[1:])]
    # Either extreme of each cut suffices to reach every possible branch
    # for one given query. Adjacent branches may produce the same number.
    regions = {bisect_left(bounds, x) for bounds in itertools.product(*cuts)}
    outputs = [pool[refs[i]](x) for i in sorted(regions)]
    return dict(lessons=refs, cuts=cuts, thin=thin, outputs=outputs)


def expected(pool, points, x):
    verdict, programs = candidates(pool, points)
    routes = [evaluate(pool, p, x) for p in programs]
    outputs = {y for route in routes for y in route["outputs"]}
    if not verdict:
        if None in outputs:
            verdict = "range"
        else:
            verdict = "value" if len(outputs) == 1 else "disputed"
    answer = verdict == "value"
    ready = (answer and len(routes) == 1 and not any(routes[0]["thin"])
             and all(lo == hi for lo, hi in routes[0]["cuts"]))
    gates = dict(verdict=verdict, value=outputs.pop() if answer else None,
                 answer=answer, act=ready, learn=ready)
    return routes, gates


class InductionOracle(unittest.TestCase):
    def check(self, skills, points, xs=(0, 1, 2, 3, 4, 5, 6, 7, 999), *, prefix=None):
        log = lessons(skills) if prefix is None else list(prefix)
        ids = [i for i, cmd in enumerate(log, 1) if cmd.startswith("learn ")]
        self.assertEqual(len(ids), len(skills))
        pool = dict(zip(ids, skills.values()))
        log.extend(["catalog z v3", "scope z induce"])
        binding = len(log)
        log.extend(f"teach z {x} {y}" for x, y in points)
        active = list(range(binding + 1, len(log) + 1))
        log.extend(f"predict z {x}" for x in xs)
        proofs = engine.run(log, view=len(log), audit=True)
        for x, proof in zip(xs, proofs[-2-len(xs):-2]):
            routes, gates = expected(pool, points, x)
            stage, = proof["stages"]
            self.assertEqual(stage["scope"], ids)
            self.assertEqual(stage["binding"], binding)
            self.assertCountEqual(stage["routes"], routes)
            self.assertEqual({k: proof[k] for k in gates}, gates)
            self.assertEqual(proof["active"], active)
        current, audit = proofs[-2:]
        self.assertEqual(current, proofs[-3])
        self.assertEqual(audit["support"], dict(answer=active if current["answer"] else [],
                                                lesson=active if current["learn"] else []))
        trial = audit["challenge"]
        if trial:
            x = trial["input"]
            self.assertNotIn(x, dict(points))
            routes, gates = expected(pool, points, x)
            if trial.get("kind") == "check":
                self.assertTrue(gates["learn"])
                winner, = routes[0]["lessons"]
                rival = trial["rival"]
                self.assertNotEqual(winner, rival)
                self.assertEqual(trial["outputs"], [gates["value"], pool[rival](x)])
            elif "outputs" in trial:
                self.assertEqual(gates["verdict"], "disputed")
                self.assertEqual(len(set(trial["outputs"])), 2)
                self.assertLessEqual(set(trial["outputs"]), {y for r in routes for y in r["outputs"]})
            else:
                route, = routes
                self.assertEqual(trial["kind"], "fill")
                self.assertTrue(0 <= gates["value"] <= 9999)
                self.assertTrue(route["thin"][bisect_left([hi for _, hi in route["cuts"]], x)])
        return current, trial

    def test_small_grids_and_crossing_lessons(self):
        skills = dict(a=Formula(1), b=Formula(2), c=Formula(0, 2), d=Formula(1, 1))
        for values in itertools.product((0, 1), repeat=5):
            points = [(x, x if bit else 2) for x, bit in zip((0, 1, 2, 4, 7), values)]
            with self.subTest(points=points):
                self.check(skills, points)
        for points in ([], [(3, 17)], [(1, 1), (1, 2)], [(1, 1), (1, 1)]):
            self.check(skills, points)
        # The skills coincide exactly at the disputed cut. Every observable
        # endpoint agrees, yet assigning that input to either side is legal.
        state, trial = self.check(dict(a=Formula(1), b=Formula(0, 2)),
                                  [(0, 0), (1, 1), (2, 2), (3, 2), (4, 2)])
        self.assertEqual(len(state["stages"][0]["routes"]), 2)
        self.assertIsNone(trial)
        # The midpoint itself cannot discriminate. Ask a nearby input
        # where shifting this uncertain boundary would affect the answer.
        state, trial = self.check(dict(a=Formula(1), b=Formula(0, 4)),
                                  [(2, 2), (6, 4)], xs=(2, 3, 5, 6, 4))
        self.assertEqual(state["value"], 4)
        self.assertIn(trial["input"], [3, 5])

    def test_search_for_a_hidden_switch(self):
        skills = dict(a=Formula(1), b=Formula(0, 4), c=Formula(2), d=Formula(3))

        def trial(xs, pool=skills):
            return self.check(pool, [(x, x) for x in xs], xs=(4, 999))[1]

        # The two widest eligible gaps tie. The first rival agrees at
        # the earlier midpoint, so choose the next observable alternative.
        self.assertEqual(trial([13, 7, 1, 14, 0, 1, 7]),
                         dict(name="z", kind="check", input=4, outputs=[4, 8], rival=12))
        self.assertEqual(trial([0, 1, 4, 5]),
                         dict(name="z", kind="check", input=2, outputs=[2, 4], rival=8))
        for xs in ([1, 1, 7, 8], [0, 1, 7, 7], [0, 1, 3, 4]):
            self.assertIsNone(trial(xs))  # repeated anchors or only one unseen input
        # When every rival intersects the fit, search outward from the
        # actual center. At 4 choose 3 before 5, but at 4.5 choose 5 next.
        crossing = dict(a=skills["a"], b=skills["b"])
        self.assertEqual(trial([0, 1, 7, 8], crossing),
                         dict(name="z", kind="check", input=3, outputs=[3, 4], rival=8))
        self.assertEqual(trial([0, 1, 8, 9], crossing),
                         dict(name="z", kind="check", input=5, outputs=[5, 4], rival=8))
        self.assertIsNone(trial([0, 1, 7, 8], dict(skills, alias=skills["a"])))
        # Ignore larger gaps with too little support on one side, and
        # ignore a rival whose forecast does not fit a teachable report.
        pool = dict(a=Formula(1), b=Formula(0, 0, 1), c=Formula(2))
        self.assertEqual(trial([0, 100, 103, 115, 999], pool),
                         dict(name="z", kind="check", input=109, outputs=[109, 218], rival=14))
        # x² cannot be reported after 99. Exhaust the widest gap before
        # trying a narrower one, and abstain when every candidate fails.
        del pool["c"]
        self.assertEqual(trial([93, 94, 98, 112, 113], pool),
                         dict(name="z", kind="check", input=99, outputs=[99, 9801], rival=10))
        self.assertEqual(trial([95, 96, 100, 110, 111], pool),
                         dict(name="z", kind="check", input=98, outputs=[98, 9604], rival=10))
        self.assertIsNone(trial([99, 100, 120, 121], pool))
        # Resolving an actual dispute takes priority over checking a fit.
        log = lessons(skills) + ["catalog z v3", "scope z induce"]
        log += [f"teach z {x} {x}" for x in (0, 1, 7, 8)]
        log += ["catalog w v3", "scope w induce", "teach w 0 0", "predict w/z 4"]
        challenge = engine.run(log, view=len(log), audit=True)[-1]["challenge"]
        self.assertEqual(challenge["name"], "w")

    def test_choose_skills_and_refine_uncertain_boundaries(self):
        skills = dict(a=Formula(2, 1), b=Formula(3, 20), c=Formula(5, 60),
                      d=Formula(4, 100), e=Formula(6, 200), f=Formula(8, 300))
        points = [(9, 19), (2, 5), (6, 38), (8, 44), (0, 1), (12, 25)]
        for pool in (skills, dict(reversed(list(skills.items())))):
            state, trial = self.check(pool, points, xs=(0, 2, 3, 5, 6, 8, 9, 999, 4))
            self.assertEqual(state["verdict"], "disputed")
            self.assertEqual(trial["input"], 4)
            self.assertCountEqual(trial["outputs"], [9, 32])
            fixed = points + [(4, 32), (3, 7)]
            state, trial = self.check(pool, fixed, xs=(0, 3, 4, 8, 9, 999, 5))
            self.assertEqual(state["value"], 35)
            self.assertTrue(state["learn"])
            self.assertIsNone(trial)

    def test_limit_counts_whole_programs(self):
        # At x=0 three aliases fit the first run, then two each for the
        # middle and final runs. One fresh point takes 12 ties down to 8.
        skills = dict(a=Formula(0, 1), b=Formula(0, 1), c=Formula(0, 8),
                      d=Formula(0, 8), e=Formula(1, 1))
        points = [(0, 1), (2, 8), (4, 1)]
        self.assertEqual(self.check(skills, points)[0]["verdict"], "limit")
        state, _ = self.check(skills, points + [(1, 1), (3, 8), (5, 1)])
        self.assertEqual(len(state["stages"][0]["routes"]), 8)
        self.assertTrue(state["answer"])
        self.assertFalse(state["act"])
        state, _ = self.check(dict(a=Formula(1), b=Formula(0, 8)),
                              [(0, 0), (1, 8), (2, 2), (3, 8)])
        self.assertEqual(state["verdict"], "limit")

    def test_revisions_and_omissions_rebuild_the_minimum(self):
        skills = dict(a=Formula(1), b=Formula(0, 30), c=Formula(2))
        pool = dict(zip((4, 8, 12), skills.values()))
        log = lessons(skills) + ["catalog z v3", "scope z induce"]
        points = [(0, 0), (1, 1), (2, 30), (3, 30), (4, 4), (5, 5)]
        log += [f"teach z {x} {y}" for x, y in points]
        # The cut moves and returns while z(1) stays fixed. Omitting
        # its report later admits a new rival for the entire first run.
        log += ["predict z 1", "correct 17 2", "correct 22 30",
                "withdraw 20", "teach z 5 5"]
        current, audit = engine.run(log, view=21, audit=True)[-2:]
        self.assertEqual(audit["lost"], dict(answer=22, lesson=22))
        active = dict(zip((15, 16, 23, 18, 19, 25), points))
        self.assertEqual(current["active"], sorted(active))
        for ref in active:
            reduced = [p for k, p in active.items() if k != ref]
            routes, gates = expected(pool, reduced, 1)
            without = engine.run(log, probe=(21, ref))[-1]
            self.assertCountEqual(without["stages"][0]["routes"], routes)
            self.assertEqual({k: without[k] for k in gates}, gates)

    def test_nested_route_can_fail_inside_a_lesson(self):
        skills = dict(a=Formula(2), s=Formula(0, 0, 1))
        log = lessons(skills) + ["catalog t v3", "scope t 4 10", "teach t 2 16",
                                 "trace t 2 4", "predict t 2", "learn 15"]
        skills["t"] = lambda x: (2*x)**2 if 2*x <= 999 else None
        for points in ([(1, 4), (2, 16)], [(2, 16), (700, 1400)]):
            self.check(skills, points, xs=(0, 2, 499, 500, 699, 700, 999), prefix=log)


if __name__ == "__main__":
    unittest.main(verbosity=2)
