"""Solve the same hidden tasks with the old and synthesized measurement orders."""

import itertools
import random
import sys
import unittest

if __package__:
    from .discovery_oracle import Formula, lessons
else:
    from discovery_oracle import Formula, lessons
from cj import engine


def trees(candidates, questions, weights):
    """Enumerate complete trees on a tiny, known answer matrix."""
    if len(candidates) == 1:
        yield (0, 0, -1, ()), dict(candidates=candidates)
        return
    for x, answers in questions.items():
        groups = {}
        for n in candidates:
            groups.setdefault(answers[n - 1], []).append(n)
        if len(groups) == 1:
            continue
        subtrees = [trees(group, questions, weights) for group in groups.values()]
        for children in itertools.product(*subtrees):
            ranks, nodes = zip(*children)
            cost = sum(weights[n - 1] for n in candidates) + sum(r[0] for r in ranks)
            depth = 1 + max(r[1] for r in ranks)
            branches = [dict(output=y, next=node) for y, node in zip(groups, nodes)]
            yield (cost, depth, x, ranks), dict(candidates=candidates, input=x, branches=branches)


def oracle(worlds, sources):
    # Independent teacher functions, never values read from CJ. Different
    # numeric answers describing the same split need just one representative.
    partitions = {}
    for x in range(1000):
        answers = [f(x) for f in worlds]
        split = tuple(answers.index(y) for y in answers)
        if len(set(split)) > 1:
            partitions.setdefault(split, (x, answers))
    questions = dict(partitions.values())
    candidates = list(range(1, len(worlds) + 1))
    weights = [1 + len(ids) for ids in sources]
    rank, tree = min(trees(candidates, questions, weights), key=lambda item: item[0])
    return dict(name="w", sources=sources, cost=rank[0], depth=rank[1],
                partitions=len(questions), truncated=False, tree=tree)


def train(a, b, mode, examples):
    log = lessons(dict(a=a, b=b))
    # Freeze the six lessons before any can borrow a previous decision.
    for name in "pqrstu":
        log.extend([f"catalog {name} v3", f"scope {name} {mode}"])
    ids = []
    for name, rows in zip("pqrstu", examples):
        log.extend(f"teach {name} {x} {y}" for x, y in rows)
        log.extend([f"predict {name} 0", f"learn {len(log) + 1}"])
        ids.append(len(log))
    log.extend(["catalog w v3", "scope w invent2"])
    return log, ids


def boundaries(seed):
    rng = random.Random(seed)
    # Leave an unmeasured point on each side of every possible switch.
    cuts = rng.sample(range(2, 998, 2), 6) if seed else list(range(2, 8))
    slope = rng.randrange(5) if seed else 1
    a, b = Formula(slope, 10), Formula(slope, 20)
    reports = [[(x, (b if x >= cut else a)(x)) for x in range(cut - 2, cut + 2)]
               for cut in cuts]
    log, ids = train(a, b, "induce", reports)
    # Reverse the functions. A whole earlier lesson can no longer fit.
    worlds = {n: (lambda x, cut=cut: (a if x >= cut else b)(x)) for n, cut in zip(ids, cuts)}
    log.extend([f"teach w 0 {b(0)}", f"teach w 998 {a(998)}", f"predict w {sorted(cuts)[3]}"])
    return log, worlds, dict(zip(ids, cuts))


class StrategyTrials(unittest.TestCase):
    cases = 2

    def compare(self, log, worlds, cuts=None):
        # Traverse every branch with real measurements. At each shared prefix
        # the previous version must describe the same candidate set. Changing
        # the question order cannot grant permission to an unresolved tie.
        view = len(log)
        binding = log.index("scope w invent2")

        def follow(history, remaining, old, count):
            current, audit = engine.run(history, view=view, audit=True)[-2:]
            ops = current["stages"][0]["operators"]
            refs = [(op["tests"] or op["branches"])[0] for op in ops]
            self.assertEqual(refs, remaining)
            if len(refs) == 1:
                if cuts:
                    self.assertTrue(current["act"] and current["learn"])
                    # The test generator knows the hidden boundary. Only
                    # after CJ has solved the task do we use it to probe an
                    # unseen point on each side. A rival would fail at least
                    # one of these checks.
                    cut = cuts[refs[0]]
                    probes = (cut - 1, cut + 1)
                    self.assertTrue(any(len({f(x) for f in worlds.values()}) > 1 for x in probes))
                    measured = {int(c.split()[2]) for c in history if c.startswith("teach w ")}
                    self.assertTrue(measured.isdisjoint(probes))
                    learned = history + [log[-1], f"learn {len(history) + 1}"]
                    learned += [f"apply {len(learned)} {x}" for x in probes]
                    result = engine.run(learned)
                    self.assertEqual([p["value"] for p in result[-2:]],
                                     [worlds[refs[0]](x) for x in probes])
                    # Both policies must yield identical receipts on the
                    # same commands, including permissions after each report.
                    switched = learned.copy()
                    switched[binding] = "scope w invent2" if old else "scope w invent"
                    self.assertEqual(result, engine.run(switched))
                return {refs[0]: count}
            self.assertFalse(current["act"] or current["learn"])
            options = [worlds[n] for n in refs]
            x = audit["challenge"]["input"]
            if old or len(refs) == 2:
                self.assertNotIn("strategy", audit)
                self.assertEqual(x, next(i for i in range(1000) if len({f(i) for f in options}) > 1))
            else:
                best = oracle(options, [[] for _ in refs])
                self.assertEqual(audit["strategy"], best)
                self.assertEqual(x, best["tree"]["input"])
            groups = {}
            for n in refs:
                groups.setdefault(worlds[n](x), []).append(n)
            self.assertEqual(audit["challenge"], dict(name="w", input=x, outputs=list(groups)[:2]))
            costs = {}
            for y, group in groups.items():
                costs.update(follow(history + [f"teach w {x} {y}"], group, old, count + 1))
            return costs

        old = log.copy()
        old[binding] = "scope w invent"
        return [follow(history, list(worlds), legacy, 0) for history, legacy in ((old, True), (log, False))]

    def test_six_hidden_boundaries(self):
        for seed in range(1, self.cases + 1):
            with self.subTest(seed=seed):
                before, after = self.compare(*boundaries(seed))
                self.assertEqual(sorted(before.values()), [1, 2, 3, 4, 5, 5])
                self.assertEqual(sorted(after.values()), [2, 2, 3, 3, 3, 3])

    def test_equal_first_splits_have_different_futures(self):
        # Inputs 2, 3 and 4 all split six choices into two and four. Only
        # the first leaves four that cannot be divided into two pairs.
        switches = ["pqrstu", "", "pq", "pr", "qs", "t", "", "", ""]
        a, b = Formula(1, 10), Formula(1, 20)

        def value(name, x):
            return (b if x < len(switches) and name in switches[x] else a)(x)

        reports = [[(x, value(name, x)) for x in range(len(switches))] for name in "pqrstu"]
        log, ids = train(a, b, "invent2", reports)
        worlds = {n: (lambda x, name=name: value(name, x)) for n, name in zip(ids, "pqrstu")}
        log.extend(["teach w 0 20", "teach w 1 11", "predict w 3"])
        # Here the endpoint is identification only. A unique whole lesson
        # may still need separate checks for gaps in its supporting evidence.
        before, after = self.compare(log, worlds)
        self.assertEqual((sum(before.values()), max(before.values())), (17, 4))
        self.assertEqual((sum(after.values()), max(after.values())), (16, 3))

    def test_an_uneven_first_split_can_save_a_measurement(self):
        # Asking at 1 or 2 splits five cycles into groups of 2, 2 and 1.
        # Asking at 3 leaves a larger group (3, 1 and 1), but one more
        # question at 1 can distinguish all three members of that group.
        cycles = [(0, 2, 3, 3), (0, 2, 4, 2), (0, 3, 2, 3), (0, 4, 4, 3), (0, 3, 2, 4)]
        log, worlds = [], {}
        for name, cycle in zip("abcde", cycles):
            log.append(f"catalog {name} v4")
            log.extend(f"teach {name} {x} {cycle[x % 4]}" for x in range(6))
            log.extend([f"predict {name} 0", f"learn {len(log) + 1}"])
            worlds[len(log)] = lambda x, values=cycle: values[x % 4]
        log.extend(["catalog w v3", "scope w invent2", "teach w 0 0", "predict w 1"])
        before, after = self.compare(log, worlds)
        self.assertEqual(sorted(before.values()), [1, 2, 2, 2, 2])
        self.assertEqual(sorted(after.values()), [1, 1, 2, 2, 2])

    def test_success_reorders_search_without_changing_target(self):
        log, worlds, _ = boundaries(0)
        view = len(log)
        state, audit = engine.run(log, view=view, audit=True)[-2:]
        self.assertEqual(audit["challenge"]["input"], 3)
        # Teach the fifth switch on another subject. It can affect which
        # question gets asked, even though the target scope is frozen.
        log += ["catalog z v3", "scope z invent2", "teach z 0 20", "teach z 8 18",
                "teach z 5 25", "teach z 6 16", "predict z 7"]
        log.append(f"learn {len(log)}")
        updated, weighted = engine.run(log, view=view, audit=True)[-2:]
        self.assertEqual(updated, state)
        sources = [[], [], [], [], [len(log)], []]
        self.assertEqual(weighted["strategy"], oracle(list(worlds.values()), sources))
        self.assertEqual(weighted["challenge"]["input"], 5)
        log.append(f"withdraw {len(log) - 2}")
        self.assertEqual(engine.run(log, view=view, audit=True)[-2:], [state, audit])


if __name__ == "__main__":
    if "--full" in sys.argv:
        sys.argv.remove("--full")
        StrategyTrials.cases = 25
    unittest.main(verbosity=2)
