"""Enumerate rival formulas and procedures independently of Origin's search."""

import itertools
import sys
import unittest
from pathlib import Path
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cj import engine


class Formula(NamedTuple):
    slope: int
    intercept: int = 0
    square: int = 0

    def __call__(self, x):
        return self.square * x**2 + self.slope * x + self.intercept


def lessons(skills):
    """Use enough calibration points to identify each given formula."""
    journal = []
    for name, rule in skills.items():
        if rule.square:
            journal.append(f"catalog {name} v2")
        start = max(0, -rule.intercept)
        for x in range(start, start + 2 + rule.square):
            journal.append(f"teach {name} {x} {rule(x)}")
        journal.append(f"predict {name} {start}")
        journal.append(f"learn {len(journal)}")
    return journal


def formulas(points):
    # All taught points must imply the same intercept.
    for square, slope in itertools.product((0, 1), range(10)):
        offsets = {y - square * x**2 - slope * x for x, y in points}
        if len(offsets) == 1:
            yield Formula(slope, offsets.pop(), square)


def execute(skills, order, x):
    first, last = order
    mid = skills[first](x)
    return mid, skills[last](mid) if 0 <= mid <= 999 else None


def candidates(scope, points, traces):
    if len(scope) > 4 or not points:
        return [], []
    direct = [] if traces else list(formulas(points))
    pairs = []
    for order in itertools.permutations(sorted(scope), 2):
        if all(execute(scope, order, x)[1] == y for x, y in points) and all(
                execute(scope, order, x)[0] == y for x, y in traces):
            pairs.append(order)
    return direct, pairs


def challenge(scope, direct, pairs):
    # Scan the entire common domain. An endpoint experiment takes priority
    # even if a smaller input could distinguish the first step.
    if len(direct) + len(pairs) < 2:
        return None
    trace = None
    for x in range(1000):
        samples = [execute(scope, order, x) for order in pairs]
        if any(y is None for _, y in samples):
            continue
        outputs = [rule(x) for rule in direct] + [y for _, y in samples]
        legal = list(dict.fromkeys(y for y in outputs if 0 <= y <= 9999))
        if len(legal) >= 2:
            return dict(name="z", input=x, outputs=legal[:2])
        mids = list(dict.fromkeys(mid for mid, _ in samples))
        if trace is None and len(mids) >= 2:
            trace = dict(name="z", input=x, outputs=mids[:2], kind="first")
    return trace


def expected(scope, points, traces, x):
    direct, pairs = candidates(scope, points, traces)
    rules = [{k: v for k, v in rule._asdict().items() if k != "square" or v} for rule in direct]
    procedures = []
    for order in pairs:
        mid, y = execute(scope, order, x)
        procedures.append(dict(first=order[0], second=order[1], intermediate=mid, value=y))
    stage = dict(name="z", input=x, rules=rules, scope=sorted(scope)[:5], pairs=procedures)
    outputs = {rule(x) for rule in direct} | {pair["value"] for pair in procedures}
    if len(scope) > 4:
        verdict = "limit"
    elif not points:
        verdict = "missing"
    elif not outputs:
        verdict = "conflict"
    elif None in outputs:
        verdict = "range"
    else:
        verdict = "value" if len(outputs) == 1 else "disputed"
    agreed = verdict == "value"
    unique = agreed and len(direct) + len(pairs) == 1
    return dict(subject="z", input=x, catalog="discovery-v1", stages=[stage],
                verdict=verdict, value=next(iter(outputs)) if agreed else None,
                answer=agreed, learn=unique, act=unique)


class DiscoveryOracle(unittest.TestCase):
    def check(self, skills, points, traces=(), xs=(0, 1, 3, 999), *, prefix=None, ids=None):
        commands = lessons(skills) if prefix is None else list(prefix)
        if ids is None:
            ids = [i for i, cmd in enumerate(commands, 1) if cmd.startswith("learn ")]
        self.assertEqual(len(ids), len(skills))
        scope = dict(zip(ids, skills.values()))
        commands.append("catalog z v3")
        start = len(commands) + 1
        commands.extend(f"teach z {x} {y}" for x, y in points)
        commands.extend(f"trace z {x} {y}" for x, y in traces)
        generation = len(commands)
        active = list(range(start, generation + 1))
        commands.extend(f"predict z {x}" for x in xs)
        index = len(commands)
        proofs = engine.run(commands, view=index, audit=True)
        for n, x in enumerate(xs, generation + 1):
            state = expected(scope, points, traces, x)
            self.assertEqual(proofs[n], dict(state, generation=generation, epoch=0,
                                             active=active, ticks=0, score=0))
        self.assertEqual(proofs[-2], proofs[index])
        audit = proofs[-1]
        self.assertEqual(audit["challenge"], challenge(scope, *candidates(scope, points, traces)))
        self.assertEqual(audit["support"], dict(answer=active if state["answer"] else [],
                                                lesson=active if state["learn"] else []))
        self.assertEqual(audit["permissions"], dict(answer=state["answer"], lesson=state["learn"],
                                                   act=state["act"]))

    def test_small_grid(self):
        grid = [Formula(0), Formula(2), Formula(3, 1), Formula(0, 0, 1), Formula(1, 2, 1)]
        for a, b in itertools.product(grid, repeat=2):
            skills = {"right": a, "left": b}
            points = [(x, b(a(x))) for x in range(3)]
            for count in (1, 2, 3):
                with self.subTest(a=a, b=b, count=count):
                    self.check(skills, points[:count], xs=(0, 3, 999, 1))

    def test_first_step_filters(self):
        skills = {"a": Formula(3), "b": Formula(4)}
        for points in ([], [(1, 12)], [(1, 12), (2, 24)], [(0, 0), (1, 12), (2, 24)]):
            for traces in ([], [(0, 0)], [(1, 3)], [(1, 4)], [(2, 8), (1, 3)]):
                with self.subTest(points=points, traces=traces):
                    self.check(skills, points, traces, xs=(249, 250, 333, 334, 7))

    def test_bounds_and_competing_experiments(self):
        # The intermediate may reach 999, the final output can exceed the
        # teaching range. An out-of-range rival cannot be silently dropped.
        self.check({"a": Formula(9), "b": Formula(9, 9700, 1)},
                   [(0, 9700), (1, 9862)], xs=(0, 111, 112, 999))
        self.check({"a": Formula(2, -5), "b": Formula(3, -1)},
                   [(4, 8), (5, 14)], xs=(0, 2, 3, 4, 7))
        self.check({"a": Formula(0, 2), "b": Formula(0, 2)},
                   [(0, 2), (1, 2)], xs=(0, 999))
        self.check({"a": Formula(1), "b": Formula(1, 1)},
                   [(0, 1), (1, 2), (2, 3)], xs=(0, 998, 999))
        self.check({"a": Formula(2, 1), "b": Formula(0, 0, 1)},
                   [(0, 1), (1, 9)], xs=(2, 3, 499, 500))
        self.check({}, [(0, 9999)])
        self.check({}, [(999, 0)])

    def test_scope_eligibility_and_duplicate_names(self):
        skills = {"a": Formula(3), "b": Formula(4)}
        # Duplicate learn handles, compositions, cube and discovery
        # lessons must not appear as additional primitive candidates.
        prefix = lessons(skills) + [
            "learn 3", "predict a/b 1", "learn 10",
            "marble sinks", "metal sinks", "predict", "learn 14",
            "catalog other v3", "teach other 0 5", "teach other 1 5",
            "predict other 0", "learn 19"]
        points = [(1, 12), (2, 24)]
        self.check(skills, points, prefix=prefix, ids=[4, 8])
        prefix.extend(["teach a 2 6", "predict a 0"])
        self.check({"b": skills["b"]}, points, prefix=prefix, ids=[8])
        self.check(skills, points, prefix=prefix + ["learn 22"], ids=[23, 8])

    def test_two_discovery_stages(self):
        # Each stage agrees on multiplication by 12, but only a trace
        # identifies the order. Ask for the earliest unresolved stage.
        skills = {"a": Formula(3), "b": Formula(4)}
        scope = {4: skills["a"], 8: skills["b"]}
        points = [(0, 0), (1, 12), (2, 24)]
        for left, right in itertools.product(([], [(1, 3)]), repeat=2):
            with self.subTest(left=left, right=right):
                commands = lessons(skills)
                for name, traces in (("z", left), ("w", right)):
                    commands.append(f"catalog {name} v3")
                    commands.extend(f"teach {name} {x} {y}" for x, y in points)
                    commands.extend(f"trace {name} {x} {y}" for x, y in traces)
                commands.append("predict w/z 7")
                current, audit = engine.run(commands, view=len(commands), audit=True)[-2:]
                first = expected(scope, points, left, 7)
                second = expected(scope, points, right, first["value"])
                stages = [first["stages"][0], dict(second["stages"][0], name="w")]
                self.assertEqual(current["stages"], stages)
                self.assertEqual(current["value"], second["value"])
                self.assertEqual(current["act"], first["act"] and second["act"])
                experiment = challenge(scope, *candidates(scope, points, left))
                if not experiment and not right:
                    experiment = dict(challenge(scope, *candidates(scope, points, right)), name="w")
                self.assertEqual(audit["challenge"], experiment)

    def test_procedure_identity_survives_neither_swap_nor_restoration(self):
        # At zero the endpoint AND intermediate agree under either order.
        # Changing a trace at one can still replace the selected procedure.
        prefix = lessons({"a": Formula(3), "b": Formula(4)})
        for name in ("z", "w"):
            prefix.extend([f"catalog {name} v3", f"teach {name} 0 0",
                           f"teach {name} 1 12", f"teach {name} 2 24"])
        for name in ("z", "w"):
            with self.subTest(name=name):
                commands = prefix + [f"trace {name} 1 3", "predict w/z 0"]
                prediction = len(commands)
                commands += [f"correct {prediction-1} 4", f"correct {prediction+1} 3"]
                proofs = engine.run(commands, view=prediction, audit=True)
                self.assertEqual(proofs[prediction]["stages"], proofs[-2]["stages"])
                self.assertEqual(proofs[-2]["value"], 0)
                self.assertEqual(proofs[-1]["lost"], dict(answer=prediction+1, lesson=prediction))
                for native in (False, True):
                    with self.assertRaises(ValueError):
                        engine.run(commands + [f"renew {prediction}"], native=native)

    def test_discovery_does_not_restrict_ordinary_stage_agreement(self):
        prefix = lessons({"a": Formula(3), "b": Formula(4)}) + [
            "catalog z v3", "teach z 1 12", "trace z 1 3", "teach p 1 1", "teach q 12 12"]
        for subject in ("z/p", "q/z"):
            with self.subTest(subject=subject):
                sources = prefix + [f"predict {subject} 1"]
                current, view = engine.run(sources, view=len(sources), audit=True)[-2:]
                self.assertEqual(current["value"], 12)
                self.assertEqual(view["permissions"], dict(answer=True, act=True, lesson=False))
                self.assertEqual(engine.run(sources + [f"act {len(sources)}"])[-1]["ticks"], 1)

    def test_omitting_a_report_removes_its_lesson_from_every_stage(self):
        # A still agrees at zero after its second report is omitted. Its
        # general procedure is gone, even for a duplicate lesson handle.
        for count in (2, 5, 6):
            skills = {name: Formula(i + 3) for i, name in enumerate("abcdef"[:count])}
            commands = lessons(skills) + ["learn 3", "catalog z v3", "teach z 0 0"]
            traces = [(1, 3)] if count == 2 else []
            if traces:
                commands.append("trace z 1 3")
            # The sixth lesson becomes visible after an omission. Five
            # still exceed the budget, so the result must stay limited.
            remaining = {4*i: f for i, f in enumerate(skills.values(), 1) if i != 1}
            target = expected(remaining, [(0, 0)], traces, 0)
            for name in ("z", "z/a", "a/z"):
                with self.subTest(count=count, name=name):
                    journal = commands + [f"predict {name} 0"]
                    current, without = engine.run(journal, probe=(len(journal), 2))[-2:]
                    self.assertEqual(without["active"], [n for n in current["active"] if n != 2])
                    stage = next(s for s in without["stages"] if s["name"] == "z")
                    self.assertEqual(stage, target["stages"][0])
                    for key in ("verdict", "value", "answer", "act", "learn"):
                        self.assertEqual(without[key], target[key])
            if count == 6:
                # A hidden lesson is not a reference in z's current receipt.
                journal = commands + ["predict z 0"]
                for native in (True, False):
                    with self.assertRaises(ValueError):
                        engine.run(journal, native=native, probe=(len(journal), 22))

    def test_full_capacity(self):
        # All 20 direct formulas and 12 ordered pairs survive to the end.
        # Replay and audit must fit within the ordinary Fabric budget.
        self.check({name: Formula(1) for name in "abcd"}, [(0, 0)] * 238, xs=(0,))

    def test_two_full_stages_across_renewals(self):
        # 46 saved predictions, each spanning 144 updates. All 32 candidates
        # at both stages agree at zero. Renewal preserves the answer only.
        base = lessons({name: Formula(1) for name in "abcd"})
        base.extend(["catalog z v3", "catalog u v3", "teach z 0 0", "teach u 0 0"])
        commands = (base + ["predict u/z 0"] * 46 + ["teach u 0 0"] * 144 +
                    [f"renew {n}" for n in range(21, 67)])
        self.assertEqual(len(commands), 256)
        proofs = engine.run(commands, view=21, audit=True)
        current, audit = proofs[-2:]
        self.assertEqual(current["value"], 0)
        self.assertEqual([(len(s["rules"]), len(s["pairs"])) for s in current["stages"]],
                         [(20, 12), (20, 12)])
        self.assertEqual(proofs[211:257], [current] * 46)
        self.assertEqual(audit["changes"], list(range(67, 211)))
        self.assertEqual(audit["permissions"], dict(answer=True, lesson=False, act=False))
        self.assertEqual(audit["lost"], dict(answer=None, lesson=21))

    def test_scope_limit_and_retirement(self):
        for count in range(3, 7):
            skills = {name: Formula(i + 1) for i, name in enumerate("abcdef"[:count])}
            with self.subTest(count=count):
                self.check(skills, [])
                self.check(skills, [(0, 0)])
                self.check(skills, [(1, 12), (2, 24)])
        skills = {name: Formula(i + 1) for i, name in enumerate("abcde")}
        prefix = lessons(skills) + ["withdraw 1"]
        self.check({name: skills[name] for name in "bcde"}, [(0, 0), (1, 12)],
                   prefix=prefix, ids=[8, 12, 16, 20])


if __name__ == "__main__":
    unittest.main(verbosity=2)
