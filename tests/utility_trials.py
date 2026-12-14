"""Learn the value of a question on earlier episodes and test it on unseen ones."""

import itertools
import math
import random
import sys
import unittest

if __package__:
    from .assessment_trials import route, trees
    from .evolution_trials import CUTS, RULES, forecast, lineage, paths, prepare
else:
    from assessment_trials import route, trees
    from evolution_trials import CUTS, RULES, forecast, lineage, paths, prepare
from cj import engine


def enumerate_bank():
    # Exhaust all complete ordered trees. For every possible opening,
    # retain the cheapest uniform continuation with the usual tie order.
    ids = list(range(1, 5))
    bank = {x: [j <= x for j in ids] for x in ids[:-1]}
    ranked = sorted(trees(ids, bank, [1] * len(ids)), key=lambda item: item[0])
    depths = {}
    for _, tree in ranked:
        depths.setdefault(tree["input"], [len(route(tree, j)) for j in ids])
    return ranked[0][1]["input"], depths


UNIFORM, DEPTHS = enumerate_bank()
PROBES = tuple(itertools.product(range(1, 5), sorted(DEPTHS)))


def utility(past, trials, weights, superseded):
    """Independent reference for the four ordered schedules in prepare()."""
    if len(past) < 28:
        return None
    report = dict(status="none", weights=list(weights), uniform=UNIFORM, program=None,
                  context=None, score=None, input=None, retired=None, trials=[])
    begin = 18 + 8 * ((len(past) - 28) // 8)
    labels = [RULES.index(k) for k in past]

    def bits(t, probes):
        return [int(labels[t - lag] < x) for lag, x in probes]

    def gain(t, alternative):
        i = labels[t]
        return DEPTHS[UNIFORM][i] - DEPTHS[alternative][i]

    def candidates():
        for probes in itertools.combinations(PROBES, 2):
            cells = [[] for _ in range(4)]
            for t in range(begin - 14, begin):
                a, b = bits(t, probes)
                cells[2 * a + b].append(t)
            counts = list(map(len, cells))
            if min(counts) < 2:
                continue
            for other in DEPTHS:
                if other == UNIFORM:
                    continue
                groups = [[gain(t, other) for t in cell] for cell in cells]
                signs = [{g > 0 for g in values if g} for values in groups]
                if any(len(s) != 1 for s in signs):
                    continue
                savings = list(map(sum, groups))
                route_q = [s > 0 for s in savings]
                if route_q[:2] == route_q[2:] or route_q[::2] == route_q[1::2]:
                    continue
                if sum(g > 0 for cell in groups for g in cell) < 3:
                    continue
                scale = math.prod(counts)
                v = [s * (scale // n) for s, n in zip(savings, counts)]
                coeff = [v[0], v[2] - v[0], v[1] - v[0], v[3] - v[2] - v[1] + v[0]]
                if coeff[-1]:
                    rank = (-sum(max(0, s) for s in savings), -min(counts), probes, other)
                    yield rank, dict(probes=[dict(lag=j, input=x) for j, x in probes],
                                     alternative=other, counts=counts, savings=savings,
                                     coefficients=coeff, denominator=scale)

    choice = min(candidates(), key=lambda pair: pair[0], default=None)
    if not choice:
        return report
    (_, _, probes, other), program = choice
    report["program"] = program

    def prediction(t):
        a, b = bits(t, probes)
        terms = [1, a, b, a * b]
        return [a, b], sum(x * y for x, y in zip(terms, program["coefficients"]))

    context, score = prediction(len(past))
    report.update(context=context, score=score, input=other if score > 0 else UNIFORM)
    rows = report["trials"]
    for t, trial in enumerate(trials, begin):
        context, score = prediction(t)
        uniform = DEPTHS[UNIFORM][labels[t]]
        cost = DEPTHS[other][labels[t]] if score > 0 else uniform
        phase = "check" if t < begin + 6 else "validation" if t < begin + 10 else "monitor"
        rows.append(dict(lesson=trial["lesson"], phase=phase, context=context, score=score,
                         gain=gain(t, other), baseline=trial["baseline"], uniform=uniform, cost=cost))

    def mistake(row):
        return row["gain"] != 0 and (row["gain"] > 0) != (row["score"] > 0)

    def improves(group):
        return not any(map(mistake, group)) and all(
            sum(row[key] - row["cost"] for row in group) > 0 for key in ("baseline", "uniform"))

    if not improves(rows[:6]):
        report["status"] = "outscored"
    elif not improves(rows[6:10]):
        report["status"] = "rejected"
    elif not all(improves(rows[:i] + rows[i + 1:10]) for i in range(10)):
        report["status"] = "outscored"
    else:
        for row in rows[10:]:
            if mistake(row) or row["cost"] > row["baseline"]:
                report.update(status="retired", retired=row["lesson"])
                break
        else:
            if superseded:
                report["status"] = "superseded"
            else:
                report.update(status="active", weights=[1] * len(RULES))
    return report


def schedules(seed, conjunction=False):
    # Scenarios are deliberately selected to exercise two different
    # relations. A seeded nuisance controls all other switches, so the
    # teacher need not repeat any particular sequence of raw solutions.
    rng = random.Random(seed)
    text = "".join(rng.choices(RULES, k=3))
    while len(text) < 36:
        a = text[-1] in "pq"  # Last answer at input 2.
        if conjunction:
            b = text[-3] == "p"  # Three back at input 1.
            other = rng.choice("pqr")
            text += "s" if a and b else other
        else:
            b = text[-3] in "pqr"  # Three back at input 3.
            other = rng.choice("qrs")
            text += "p" if a != b else other
    return text


class UtilityTrials(unittest.TestCase):
    anchors = (0,)

    def check_plan(self, past, examples, value, audit):
        _, previous = forecast(RULES, past, CUTS, [i for i, _ in examples])
        evolution, _ = lineage(RULES, past, previous)
        plan = audit["strategy"]
        self.assertEqual(plan["revision"], previous)
        self.assertEqual(plan["evolution"], evolution)
        superseded = "active" in (previous["status"], evolution["status"])
        report = utility(past, evolution["trials"], evolution["weights"], superseded)
        self.assertEqual(plan["utility"], report)
        old_input = paths(tuple(evolution["weights"]))[0][0]
        chosen = report["input"] if report["status"] == "active" else old_input
        self.assertEqual(audit["challenge"]["input"], chosen)
        bank = {x: [value(k, x) for k in RULES] for x in DEPTHS}
        options = trees([1, 2, 3, 4], bank, report["weights"])
        rank, tree = min((r, t) for r, t in options if t["input"] == chosen)
        self.assertEqual((plan["cost"], plan["depth"], plan["tree"]), (rank[0], rank[1], tree))
        return old_input

    def test_frozen_program_and_all_outcomes_of_review(self):
        history = schedules(16851)
        log, _, value, examples = prepare(history, ask_first=True)
        view = log.index("predict w 2") + 1
        previous = None
        for n in (28, 32, 33, 35, 36):
            audit = engine.run(log[:examples[n - 1][0]], view=view, audit=True)[-1]
            self.check_plan(history[:n], examples[:n], value, audit)
            report = audit["strategy"]["utility"]
            if n == 36:
                self.assertNotEqual(report["program"], previous["program"])
                self.assertEqual(report["trials"][0]["lesson"], examples[26][0])
                continue
            self.assertEqual(report["status"], "active")
            if n == 32:
                self.assertEqual(report["program"]["coefficients"], [-90, 225, 225, -441])
                self.assertEqual(report["program"]["denominator"], 135)
                self.assertEqual((report["context"], report["score"]), ([0, 1], 135))
            if previous:
                self.assertEqual(report["program"], previous["program"])
                self.assertEqual(report["trials"][:len(previous["trials"])], previous["trials"])
            previous = report

        cases = (("ps" * 14, "none"), (schedules(292)[:28], "outscored"),
                 (history[:27] + "r", "rejected"), (schedules(18741)[:28], "superseded"),
                 (history[:32] + "rpp", "retired"), (history[:32] + "q", "active"))
        for past, status in cases:
            with self.subTest(status=status):
                log, _, value, examples = prepare(past)
                audit = engine.run(log, view=len(log), audit=True)[-1]
                self.check_plan(past, examples, value, audit)
                report = audit["strategy"]["utility"]
                self.assertEqual(report["status"], status)
                if status == "retired":
                    self.assertEqual(report["retired"], examples[32][0])
                if status == "active":
                    self.assertEqual(report["trials"][-1]["gain"], 0)

    def measure(self, past, anchor):
        log, ids, value, examples = prepare(past, anchor=anchor)
        view = len(log)
        counts = {"previous": {}, "learned": {}}

        def follow(journal, remaining, methods):
            state, audit = engine.run(journal, view=view, audit=True)[-2:]
            ops = state["stages"][0]["operators"]
            self.assertEqual([op["branches"] for op in ops], [[ids[k]] for k in remaining])
            if len(remaining) == 1:
                identified = len(journal) - view
                # A unique match can still require a gap in the evidence
                # to be filled before CJ can safely save the solution.
                while not state["learn"]:
                    self.assertFalse(state["act"])
                    self.assertEqual(audit["challenge"]["kind"], "fill")
                    x = audit["challenge"]["input"]
                    journal.append(f"teach w {x} {value(remaining, x)}")
                    state, audit = engine.run(journal, view=view, audit=True)[-2:]
                self.assertTrue(state["act"])
                saved = journal + [log[-1], f"learn {len(journal) + 1}"]
                probes = (5, 6, 7)
                measured = {int(c.split()[2]) for c in journal if c.startswith("teach w ")}
                self.assertTrue(measured.isdisjoint(probes))
                self.assertEqual(len({tuple(value(k, x) for x in probes) for k in RULES}), 4)
                applied = engine.run(saved + [f"apply {len(saved)} {x}" for x in probes])
                self.assertEqual([row["value"] for row in applied[-3:]],
                                 [value(remaining, x) for x in probes])
                for m in methods:
                    counts[m][remaining] = identified, len(journal) - view
                return

            self.assertFalse(state["act"] or state["learn"])
            asks = dict.fromkeys(methods, audit["challenge"]["input"])
            if remaining == RULES:
                asks["previous"] = self.check_plan(past, examples, value, audit)
                self.assertEqual(audit["strategy"]["utility"]["status"], "active")
            else:
                # Both methods re-plan after every reply. In these cases
                # every proper subtree has too few examples to fit again.
                self.assertLess(sum(k in remaining for k in past), 28)
                self.assertNotIn("utility", audit.get("strategy", {}))
            for x in sorted(set(asks.values())):
                asking = [m for m in methods if asks[m] == x]
                groups = {}
                for k in remaining:
                    groups.setdefault(value(k, x), []).append(k)
                self.assertEqual(len(groups), 2)
                for y, group in groups.items():
                    follow(journal + [f"teach w {x} {y}"], "".join(group), asking)

        follow(log, RULES, counts.keys())
        return counts

    def test_two_distinct_teachers_and_unexpected_replies(self):
        for seed, n, truth in ((16851, 32, "p"), (29, 28, "s")):
            history = schedules(seed, conjunction=truth == "s")
            self.assertEqual(history[n], truth)
            past = history[:n]
            if truth == "p":
                # The winning switch is absent from all four single lags.
                self.assertNotIn(truth, past[-4:])
            for anchor in self.anchors:
                with self.subTest(seed=seed, anchor=anchor):
                    counts = self.measure(past, anchor)
                    previous, learned = counts["previous"], counts["learned"]
                    self.assertEqual([previous[k][0] for k in RULES], [2] * 4)
                    self.assertEqual(learned[truth][0], 1)
                    self.assertEqual(learned["r"][0], 3)
                    if truth == "p":
                        # A planned zero gain for q can become a real
                        # extra measurement when the next tree changes.
                        self.assertEqual(DEPTHS[1][1], 2)
                        self.assertEqual(learned["q"][0], 3)
                    if len(self.anchors) > 1:
                        print(f"After {n} lessons, anchor {anchor}, next {truth}", counts, flush=True)


if __name__ == "__main__":
    if "--full" in sys.argv:
        sys.argv.remove("--full")
        UtilityTrials.anchors = (0, 4)
    unittest.main(verbosity=2)
