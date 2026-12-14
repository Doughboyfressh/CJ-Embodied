"""Compare a learned repair with the previous search on fresh, hidden tasks."""

import itertools
import sys
import unittest
from collections import Counter, defaultdict
from functools import lru_cache

if __package__:
    from .assessment_trials import (POLICIES, RULES, four_switches, pin, preferences,
                                    reference, route, save, trees)
else:
    from assessment_trials import (POLICIES, RULES, four_switches, pin, preferences,
                                   reference, route, save, trees)
from cj import engine

METHODS = ("revised", "previous", *POLICIES)
PAIRS = tuple(itertools.combinations_with_replacement(range(7), 2))


@lru_cache(None)
def paths(weights):
    # Exhaust every complete tree on ordered, nested splits. Replacing
    # inputs by their ranks preserves both partitions and tie order.
    choices = list(range(1, len(weights) + 1))
    questions = {i: [j <= i for j in choices] for i in choices[:-1]}
    tree = min(trees(choices, questions, weights), key=lambda item: item[0])[1]
    return [route(tree, i) for i in choices]


@lru_cache(8192)
def controls(remaining, past):
    votes = preferences(past)[1]
    return {m: tuple(1 + votes[m].count(k) for k in remaining) for m in POLICIES}


def forecast(remaining, past, cuts, lessons, *, allow_repeat=True):
    """Compute every policy from teacher labels, without reading CJ's answer."""
    n = len(past)

    def path(t, weights):
        return [cuts[remaining[i - 1]] for i in paths(weights)[remaining.index(past[t])]]

    ordinary = {t: {m: path(t, w) for m, w in controls(remaining, past[:t]).items()}
                for t in range(2, n)}

    def incumbent(t):
        def cost(m):
            return sum(len(ordinary[i][m]) for i in range(max(2, t - 8), t))
        return min(POLICIES, key=cost) if t >= 3 else "history"

    plans = controls(remaining, past).copy()
    plans["revised"] = plans["previous"] = plans[incumbent(n)]
    if n < 20:
        return plans, None

    start = 10 + (n - 20) // 8 * 8
    fit, validation = range(start, start + 6), range(start + 6, start + 10)
    monitor = range(start + 10, n)
    baseline = {t: ordinary[t][incumbent(t)] for t in range(start - 4, n)}

    def margin(t, span, comparator):
        def cost(i):
            if comparator == 4:
                return min(map(len, ordinary[i].values()))
            return len(ordinary[i][POLICIES[comparator]])
        return sum(len(baseline[i]) - cost(i) for i in range(t - span, t))

    def weights(t, pair):
        votes = [past[t - lag] for lag in pair if lag]
        return tuple(1 + 2 * votes.count(k) for k in remaining)

    def candidates():
        # Score against six fit cases only. Neither validation nor the
        # current hidden answer can break a tie between hypotheses.
        repairs = {p: [len(path(t, weights(t, p))) for t in fit] for p in PAIRS}
        before = [len(baseline[t]) for t in fit]
        for span, comparator in itertools.product(range(1, 5), range(5)):
            gaps = [margin(t, span, comparator) for t in fit]
            for threshold in set(gaps):
                mask = [gap >= threshold for gap in gaps]
                if threshold <= 0 or not 2 <= sum(mask) <= 4:
                    continue
                for pair, after in repairs.items():
                    cost = sum(b if yes else a for a, b, yes in zip(before, after, mask))
                    if cost < min(sum(before), sum(after)):
                        yield cost, sum(mask), 2 - pair.count(0), span, comparator, threshold, pair

    winner = min(candidates(), default=None)
    # Search for the shortest prior copy of all six fit labels. A
    # perfect copy may still cost more questions than a competing tree.
    period = next((lag for lag in range(1, start + 1)
                   if all(past[t] == past[t - lag] for t in fit)), None)
    if not allow_repeat:
        period = None
    if period:
        cost = sum(len(path(t, weights(t, (0, period)))) for t in fit)
        if cost >= sum(len(baseline[t]) for t in fit) or (winner and cost >= winner[0]):
            period = None
    program = gap = retired = training = check = None
    status = "none"
    if period:
        program = dict(period=period)
        pair = (0, period)
    elif winner:
        _, _, _, span, comparator, threshold, pair = winner
        program = dict(span=span, reference=(*POLICIES, "best")[comparator],
                       threshold=threshold, lags=list(pair))
        gap = margin(n, span, comparator)

    rows = {}
    for t in range(start, n):
        phase = "fit" if t in fit else "validation" if t in validation else "monitor"
        value = margin(t, span, comparator) if program and not period else None
        rows[t] = dict(lesson=lessons[t], phase=phase, incumbent=incumbent(t), path=baseline[t],
                       margin=value, triggered=bool(period or (winner and value >= threshold)),
                       repair=path(t, weights(t, pair)) if program else None)

    def summary(times):
        trials = [rows[t] for t in times]
        return dict(incumbent=sum(len(r["path"]) for r in trials),
                    repair=sum(len(r["repair"]) for r in trials),
                    conditional=sum(len(r["repair"] if r["triggered"] else r["path"]) for r in trials),
                    triggers=sum(r["triggered"] for r in trials))

    if program:
        def mismatch(t):
            return period is not None and past[t] != past[t - period]

        training, check = summary(fit), summary(validation)
        if (check["triggers"] < 2 or check["conditional"] >= check["incumbent"]
                or check["conditional"] > check["repair"] or any(map(mismatch, validation))):
            status = "rejected"
        else:
            retired = next((lessons[t] for t in monitor if rows[t]["triggered"] and
                            (mismatch(t) or len(rows[t]["repair"]) > len(baseline[t]))), None)
            if retired is not None:
                status = "retired"
            elif period or gap >= threshold:
                status = "active"
                plans["revised"] = weights(n, pair)
            else:
                status = "ready"
    return plans, dict(status=status, weights=list(plans["revised"]), program=program, margin=gap,
                       retired=retired, fit=training, validation=check, trials=list(rows.values()))


def prepare(history, seed, *, ask_first=False):
    log, cuts, outcome, ids = four_switches(seed)
    names = ["m" + chr(97 + i // 26) + chr(97 + i % 26) for i in range(len(history))]
    pin(log, names + ["w"], "invent2")
    target = [f"teach w {x} {outcome('p', x)}" for x in (0, 998)] + [f"predict w {cuts['q']}"]
    if ask_first:
        log.extend(target)
    examples = []
    for name, k in zip(names, history):
        # Extreme switches need only one extra discriminating report.
        xs = [0, 998]
        if k != "p":
            xs.append(cuts[k] - 1)
        if k != "s":
            xs.append(cuts[k])
        log.extend(f"teach {name} {x} {outcome(k, x)}" for x in xs)
        examples.append((save(log, name), k))
    if not ask_first:
        log.extend(target)
    return log, cuts, outcome, ids, examples


class RevisionTrials(unittest.TestCase):
    def measure(self, history, seed=0):
        log, cuts, outcome, ids, examples = prepare(history, seed)
        view = len(log)
        self.assertLessEqual(view + 7, 256)
        costs = {method: {} for method in METHODS}

        def follow(journal, remaining, methods):
            if len(remaining) == 1:
                # Two fresh odd probes straddle the hidden switch. Solve
                # and save the rule before asking for either application.
                cut = cuts[remaining]
                probes = (cut - 1, cut + 1)
                measured = {int(c.split()[2]) for c in journal if c.startswith("teach w ")}
                self.assertTrue(measured.isdisjoint(probes))
                saved = journal + [log[-1], f"learn {len(journal) + 1}"]
                final = engine.run(saved + [f"apply {len(saved)} {x}" for x in probes])
                state = final[len(journal) + 1]
                self.assertTrue(state["act"] and state["learn"])
                self.assertEqual(state["stages"][0]["operators"][0]["tests"], [ids[remaining]])
                self.assertEqual([r["value"] for r in final[-2:]], [outcome(remaining, x) for x in probes])
                for method in methods:
                    costs[method][remaining] = len(journal) - view
                return

            state, audit = engine.run(journal, view=view, audit=True)[-2:]
            self.assertFalse(state["act"] or state["learn"])
            ops = state["stages"][0]["operators"]
            self.assertEqual([o["tests"] for o in ops], [[ids[k]] for k in remaining])
            subset = [(ref, k) for ref, k in examples if k in remaining]
            plans, revision = forecast(remaining, "".join(k for _, k in subset), cuts, [i for i, _ in subset])
            asks = {m: cuts[remaining[paths(w)[0][0] - 1]] for m, w in plans.items()}
            if len(remaining) >= 3:
                expected, _ = reference(remaining, cuts, outcome, examples)
                self.assertEqual(asks["previous"], expected["tree"]["input"])
                if revision:
                    expected["revision"] = revision
                    choices = list(range(1, len(remaining) + 1))
                    bank = {cuts[k]: [outcome(r, cuts[k]) for r in remaining] for k in remaining[:-1]}
                    rank, tree = min(trees(choices, bank, plans["revised"]), key=lambda item: item[0])
                    expected.update(cost=rank[0], depth=rank[1], tree=tree)
                self.assertEqual(audit["strategy"], expected)
            self.assertEqual(asks["revised"], audit["challenge"]["input"])
            # Methods taking the same measurement share a replay. After
            # every real reply, recompute all plans on the narrowed set.
            for x in sorted({asks[m] for m in methods}):
                asking = [m for m in methods if asks[m] == x]
                branches = defaultdict(str)
                for k in remaining:
                    branches[outcome(k, x)] += k
                self.assertEqual(len(branches), 2)
                for y, group in branches.items():
                    follow(journal + [f"teach w {x} {y}"], group, asking)
            return revision

        revision = follow(log, RULES, METHODS)
        return revision, {m: [rows[k] for k in RULES] for m, rows in costs.items()}

    def test_selected_repeat_on_fresh_tasks(self):
        # This pattern was selected because the conditional repair wins
        # at 20 and loses at 24. The repeat program can win the fit instead.
        pattern = "sppsspsps" * 3
        for n, previous in ((20, 2), (24, 1)):
            with self.subTest(lessons=n):
                revision, costs = self.measure(pattern[:n])
                self.assertEqual(revision["status"], "active")
                self.assertEqual(revision["program"], dict(period=9))
                i = RULES.index(pattern[n])
                self.assertEqual(costs["revised"][i], 1)
                self.assertEqual(costs["previous"][i], previous)
                self.assertEqual(costs["uniform"], [2] * 4)

    def test_frozen_repeat_retires_even_after_a_cheaper_answer(self):
        # A different switch on lesson 21 breaks the repeat. Keep the
        # same prediction and prior trial paths as new solutions arrive.
        pattern = "sppsspsps" * 3
        pattern = pattern[:20] + "q" + pattern[21:]
        log, cuts, _, _, examples = prepare(pattern, 0, ask_first=True)
        view = log.index(f"predict w {cuts['q']}") + 1
        previous = None
        for n in (20, 21, 24, 27):
            prefix = log[:examples[n - 1][0]]
            audit = engine.run(prefix, view=view, audit=True)[-1]
            revision = audit["strategy"]["revision"]
            expected = forecast(RULES, pattern[:n], cuts, [i for i, _ in examples[:n]])[1]
            self.assertEqual(revision, expected)
            self.assertEqual(revision["status"], "active" if n == 20 else "retired")
            if previous:
                self.assertEqual(revision["program"], previous["program"])
                self.assertEqual(revision["fit"], previous["fit"])
                self.assertEqual(revision["validation"], previous["validation"])
                self.assertEqual(revision["trials"][:len(previous["trials"])], previous["trials"])
                self.assertEqual(revision["retired"], examples[20][0])
                mismatch = revision["trials"][10]
                self.assertLess(len(mismatch["repair"]), len(mismatch["path"]))
            previous = revision

    def test_failed_validation_cannot_promote_the_runner_up(self):
        # Same fit sequence, different validation. Even with a lower
        # question count, the period must reproduce every label.
        past = ("sppsspsps" * 2)[:16] + "prsp"
        log, cuts, _, _, examples = prepare(past, 1)
        audit = engine.run(log, view=len(log), audit=True)[-1]
        revision = audit["strategy"]["revision"]
        refs = [i for i, _ in examples]
        self.assertEqual(revision, forecast(RULES, past, cuts, refs)[1])
        self.assertEqual(revision["program"], dict(period=9))
        self.assertEqual(revision["status"], "rejected")
        self.assertEqual(revision["validation"]["repair"], 6)
        self.assertEqual(revision["validation"]["incumbent"], 9)
        alternate = forecast(RULES, past, cuts, refs, allow_repeat=False)[1]
        self.assertEqual(alternate["status"], "active")
        self.assertEqual(alternate["program"]["lags"], [1, 3])

    def test_selected_four_label_history(self):
        # A different targeted case. The static deployed tree has a
        # three-question path for p. Re-planning solves p in two.
        revision, costs = self.measure("pssqpsrsppspppppqsrs", 2)
        self.assertEqual(revision["program"]["lags"], [1, 2])
        self.assertEqual(len(paths(tuple(revision["weights"]))[0]), 3)
        self.assertEqual(costs["revised"], [2, 3, 3, 1])
        self.assertEqual(costs["previous"], [2, 2, 2, 2])

    def population(self, size):
        # Simulate every prefix in a binary family with no filtering.
        # Re-plan after each reply, including all narrowed subproblems
        # with enough prior lessons to form a new hypothesis.
        cuts = dict(zip(RULES, range(1, 5)))

        @lru_cache(None)
        def projected(remaining, past):
            if len(remaining) <= 2:
                costs = dict.fromkeys(remaining, len(remaining) - 1)
                return None, dict.fromkeys(METHODS, costs)
            plans, revision = forecast(remaining, past, cuts, range(len(past)))
            counts = {}
            for method, weights in plans.items():
                split = paths(weights)[0][0]
                counts[method] = {}
                for group in (remaining[:split], remaining[split:]):
                    prior = "".join(k for k in past if k in group)
                    _, rows = projected(group, prior)
                    for k, v in rows[method].items():
                        counts[method][k] = v + 1
            return revision, counts

        statuses = Counter()
        continued, flipped, all_four = Counter(), Counter(), Counter()
        winners = defaultdict(list)
        for pattern in itertools.product("ps", repeat=size):
            sequence = "".join(pattern) * (28 // size + 1)
            for n in range(20, 28):
                past, hidden = sequence[:n], sequence[n]
                revision, costs = projected(RULES, past)
                statuses[revision["status"]] += 1
                if revision["status"] == "active" and "period" in revision["program"]:
                    winners[n].append((past, hidden, costs))
                for method, by_rule in costs.items():
                    continued[method] += by_rule[hidden]
                    flipped[method] += by_rule["s" if hidden == "p" else "p"]
                    all_four[method] += sum(by_rule.values())
        projected.cache_clear()

        # Actual CJ journals on eight active repeat cases per family.
        # Take one from each prefix length, the midpoint of successive
        # eighths in lexical order. Never select by the measured gain.
        live, reversed_live = Counter(), Counter()
        for i, n in enumerate(range(20, 28)):
            choices = winners[n]
            past, hidden, costs = choices[(2 * i + 1) * len(choices) // 16]
            revision, actual = self.measure(past, i + size)
            self.assertEqual(revision["status"], "active")
            self.assertIn("period", revision["program"])
            for method in METHODS:
                self.assertEqual(actual[method], [costs[method][k] for k in RULES])
                live[method] += actual[method][RULES.index(hidden)]
                reversed_live[method] += actual[method][RULES.index("s" if hidden == "p" else "p")]

        print(f"Oracle on {size}-symbol patterns", dict(statuses))
        print("Oracle with repeating endpoint", dict(continued))
        print("Oracle with reversed endpoint", dict(flipped))
        print("Oracle with all four switches", dict(all_four))
        print("CJ on eight active repeats", dict(live))
        print("CJ on their opposite endpoints", dict(reversed_live))
        return statuses, [[counts[m] for m in METHODS] for counts in (continued, flipped, all_four)]

    @unittest.skipUnless("--full" in sys.argv, "Full population and sampled CJ journal replays")
    def test_all_six_and_nine_symbol_patterns(self):
        # Rows give the next endpoint, opposite endpoint, and all four
        # possible hidden switches. Columns follow METHODS.
        statuses, counts = self.population(6)
        self.assertEqual(statuses, dict(active=288, rejected=192, none=32))
        self.assertEqual(counts, [[518, 525, 1024, 716, 896, 512],
                                  [1026, 1019, 1024, 828, 904, 1032],
                                  [4608, 4608, 4096, 4608, 4352, 4608]])
        statuses, counts = self.population(9)
        self.assertEqual(statuses, dict(active=3267, rejected=696, none=128, retired=5))
        self.assertEqual(counts, [[4289, 5166, 8192, 5640, 7168, 4581],
                                  [8011, 7140, 8192, 6656, 7176, 7777],
                                  [36860, 36854, 32768, 36864, 34816, 36824]])


if __name__ == "__main__":
    if "--full" in sys.argv:
        sys.argv.remove("--full")
    unittest.main(verbosity=2)
