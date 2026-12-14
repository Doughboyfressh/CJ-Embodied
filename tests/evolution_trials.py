"""Evaluate newly composed lag programs on fresh CJ tasks."""

import itertools
import random
import sys
import unittest
from functools import lru_cache

if __package__:
    from .assessment_trials import RULES, pin, save
    from .revision_trials import forecast, paths
else:
    from assessment_trials import RULES, pin, save
    from revision_trials import forecast, paths
from cj import engine

CUTS = dict(zip(RULES, range(1, 5)))
LAGS = range(1, 5)


def prepare(history, seed=0, anchor=0, *, ask_first=False):
    """Four recurring schedules agree at the anchor and disagree at 1, 2, 3."""
    low, high = sorted(random.Random(seed).sample(range(1, 30), 2))

    def value(rule, x):
        return high if x % 4 >= CUTS[rule] else low

    log, ids = [], {}
    for k in RULES:
        if k != "s":
            log.append(f"catalog {k} v4")
        for x in range(4 if k != "s" else 2):
            log.append(f"teach {k} {x} {value(k, x)}")
        ids[k] = save(log, k)

    # Reserve every scope before learning the first solution. Adjacent
    # reports identify one schedule and leave room for up to 36 lessons.
    names = ["m" + chr(97 + i // 26) + chr(97 + i % 26) for i in range(len(history))]
    pin(log, names + ["w"], "invent2")
    target = [f"teach w {anchor} {low}", "predict w 2"]
    if ask_first:
        log.extend(target)
    examples = []
    for name, k in zip(names, history):
        for x in (CUTS[k] - 1, CUTS[k]):
            log.append(f"teach {name} {x} {value(k, x)}")
        examples.append((save(log, name), k))
    if not ask_first:
        log.extend(target)
    return log, ids, value, examples


def votes(remaining, past, lag):
    return tuple(3 if k == past[-lag] else 1 for k in remaining)


def lineage(remaining, past, revision, *, fixed=None):
    """Exhaust the edits to each parent, scoring only the designated rows."""
    n = len(past)
    if n < 28:
        return None, []
    start = 10 + ((n - 20) // 8) * 8
    costs = {}
    for t in range(start - 14, n):
        for lag in LAGS:
            tree = paths(votes(remaining, past[:t], lag))
            costs[t, lag] = len(tree[remaining.index(past[t])])

    @lru_cache(None)
    def select(program, t, signal):
        if len(program) == 1:
            return program[0]
        parent, delay, alternate = program[:-2], program[-2], program[-1]
        return alternate if fires(parent, t - delay, signal) else select(parent, t, signal)

    def fires(program, t, signal):
        lag = select(program, t, signal)
        if signal == "miss":
            return past[t] != past[t - lag]
        return costs[t, lag] > min(costs[t, j] for j in LAGS)

    def design(begin, penalty, signal):
        rows = range(begin, begin + 6)

        def loss(program):
            total = 0
            for t in rows:
                lag = select(program, t, signal)
                total += costs[t, lag] + penalty * (past[t] != past[t - lag])
            return total

        best, seed = min((loss((lag,)), lag) for lag in LAGS)
        parent, fit = (seed,), [best]
        for _ in range(2):
            proposals = []
            for delay in (1, 2):
                if 2 <= sum(fires(parent, t - delay, signal) for t in rows) <= 4:
                    for lag in LAGS:
                        child = parent + (delay, lag)
                        proposals.append((loss(child), child))
            if not proposals or min(proposals)[0] >= fit[-1]:
                break
            score, parent = min(proposals)
            fit.append(score)
        return parent, fit

    pilots = []
    for penalty, signal in itertools.product(range(3), ("miss", "slow")):
        program, fit = design(start - 10, penalty, signal)
        held = [costs[t, select(program, t, signal)] for t in range(start - 4, start)]
        pilots.append(dict(penalty=penalty, signal=signal, program=list(program), fit=fit, costs=held))
    chosen = min(range(len(pilots)), key=lambda i: sum(pilots[i]["costs"]))
    if fixed is not None:  # Offline comparison with the same method on every history.
        chosen = fixed
    signal = pilots[chosen]["signal"]
    program, fit = design(start, pilots[chosen]["penalty"], signal)
    trials = []
    for t, trial in enumerate(revision["trials"], start):
        lags = [select(program[:i], t, signal) for i in range(1, len(program) + 1, 2)]
        control = trial["repair"] if trial["triggered"] else trial["path"]
        trials.append(dict(lesson=trial["lesson"], phase=trial["phase"], lags=lags,
                           costs=[costs[t, lag] for lag in lags],
                           baseline=len(trial["path"]), revision=len(control)))

    def wins(rows):
        totals = [sum(col) for col in zip(*([r["baseline"], r["revision"], *r["costs"]] for r in rows))]
        # A grandchild must beat the seed and its immediate parent.
        return totals[-1] < min(totals[:-1])

    retired = None
    if len(program) == 1:
        status = "none"
    elif not wins(trials[:6]):
        status = "outscored"
    elif not wins(trials[6:10]):
        status = "rejected"
    else:
        retired = next((r["lesson"] for r in trials[10:]
                        if r["costs"][-1] > min(r["baseline"], r["revision"])), None)
        # Drop each scored case in turn without changing the prefix
        # that later rules consulted. A single decisive win is fragile.
        held = trials[6:]
        stable = all(sum(r[key] - r["costs"][-1] for r in held if r is not omitted) > 0
                     for omitted in held for key in ("baseline", "revision"))
        status = "retired" if retired is not None else "active" if stable else "provisional"
    current = [select(program[:i], n, signal) for i in range(1, len(program) + 1, 2)]
    lag = current[-1]
    weights = list(votes(remaining, past, lag)) if status == "active" else revision["weights"]
    return dict(status=status, weights=weights, chosen=chosen, pilots=pilots, program=list(program),
                fit=fit, lag=lag, retired=retired, trials=trials), current


def evolve(remaining, past, revision):
    return lineage(remaining, past, revision)[0]


# A purpose-selected prefix, followed by a repeating tail. All four
# continuations at each checkpoint are tried, including the unexpected ones.
SEQUENCE = "pssppsppppppspssppsp" + "sssp" * 4


class EvolutionTrials(unittest.TestCase):
    anchors = (4,)

    def check_plan(self, audit, remaining, examples):
        subset = [(i, k) for i, k in examples if k in remaining]
        past = "".join(k for _, k in subset)
        plans, revision = forecast(remaining, past, CUTS, [i for i, _ in subset])
        evolution, current = lineage(remaining, past, revision)
        plan = audit["strategy"]
        self.assertEqual(plan.get("revision"), revision)
        self.assertEqual(plan.get("evolution"), evolution)
        deployed = tuple(evolution["weights"]) if evolution else plans["revised"]
        routes = paths(deployed)
        self.assertEqual(plan["depth"], max(map(len, routes)))
        self.assertEqual(plan["cost"], sum(w * len(p) for w, p in zip(deployed, routes)))

        def ask(weights):
            return CUTS[remaining[paths(weights)[0][0] - 1]]

        self.assertEqual(audit["challenge"]["input"], ask(deployed))
        self.assertEqual(plan["tree"]["input"], ask(deployed))
        return ask(plans["revised"]), [ask(votes(remaining, past, lag)) for lag in current]

    def test_same_target_from_first_validation_through_next_fit(self):
        log, _, _, examples = prepare(SEQUENCE, ask_first=True)
        view = log.index("predict w 2") + 1
        prior = None
        for n in range(27, 37):
            prefix = log[:examples[n - 1][0]]
            audit = engine.run(prefix, view=view, audit=True)[-1]
            self.check_plan(audit, RULES, examples[:n])
            report = audit["strategy"].get("evolution")
            if n == 27:
                self.assertIsNone(report)
            elif n == 36:
                self.assertEqual(report["program"], [4])
                self.assertEqual(report["status"], "none")
            else:
                self.assertEqual(report["program"], [2, 1, 4, 2, 3])
                self.assertEqual(report["fit"], [11, 10, 8])
                if prior:
                    self.assertEqual(report["pilots"], prior["pilots"])
                    self.assertEqual(report["trials"][:-1], prior["trials"])
                if n < 32:
                    self.assertEqual(report["status"], "active")
                else:
                    self.assertEqual(report["status"], "retired")
                    self.assertEqual(report["retired"], examples[31][0])
            prior = report

    def test_held_out_cost_can_choose_a_different_generator(self):
        # These prefixes were selected to exercise non-default winners.
        for past, chosen in (("qqqqqpsppqqpqspppsqpsspqssqp", 3),
                             ("sqqqpppqqpspqpsqspqqppsspqss", 2)):
            log, _, _, examples = prepare(past)
            audit = engine.run(log, view=len(log), audit=True)[-1]
            self.check_plan(audit, RULES, examples)
            report = audit["strategy"]["evolution"]
            self.assertEqual(report["chosen"], chosen)
            self.assertEqual(report["status"], "active")
            pilots = report["pilots"]
            self.assertLess(sum(pilots[chosen]["costs"]), sum(pilots[0]["costs"]))
            fixed, _ = lineage(RULES, past, audit["strategy"]["revision"], fixed=0)
            if chosen == 3:
                # The alternative criterion created an edit that the
                # usual method would never have kept. It helps s but
                # makes both middle outcomes more expensive.
                self.assertEqual((fixed["program"], report["program"]), ([3], [3, 2, 4]))
                self.assertEqual([sum(t["costs"][-1] for t in r["trials"][6:10])
                                  for r in (fixed, report)], [8, 6])
                self.assertEqual([list(map(len, paths(tuple(r["weights"]))))
                                  for r in (fixed, report)], [[2, 2, 2, 2], [2, 3, 3, 1]])
            else:
                # A better pilot need not change the fresh program.
                self.assertEqual(fixed["program"], report["program"])
                self.assertEqual(fixed["weights"], report["weights"])

    def measure(self, past, anchor):
        log, ids, value, examples = prepare(past, seed=len(past), anchor=anchor)
        view = len(log)
        costs = {m: {} for m in ("evolved", "previous", "seed", "parent")}

        def follow(journal, remaining, methods):
            state, audit = engine.run(journal, view=view, audit=True)[-2:]
            ops = state["stages"][0]["operators"]
            self.assertEqual([op["branches"] for op in ops], [[ids[k]] for k in remaining])
            if len(remaining) == 1:
                identified = len(journal) - view
                # A unique choice with a gap is still ineligible to save.
                # Count and supply any extra observations CJ requests.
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
                # The three new inputs uniquely distinguish all four rules.
                self.assertEqual(len({tuple(value(k, x) for x in probes) for k in RULES}), 4)
                replies = engine.run(saved + [f"apply {len(saved)} {x}" for x in probes])
                self.assertEqual([r["value"] for r in replies[-3:]], [value(remaining, x) for x in probes])
                for m in methods:
                    costs[m][remaining] = identified, len(journal) - view
                return

            self.assertFalse(state["act"] or state["learn"])
            x = audit["challenge"]["input"]
            asks = dict.fromkeys(methods, x)
            if len(remaining) >= 3:
                previous, generation = self.check_plan(audit, remaining, examples)
                if remaining == RULES:
                    self.assertEqual(generation[-1], x)
                    asks.update(previous=previous, seed=generation[0], parent=generation[1])
                else:
                    # After any split there are too few matching episodes
                    # for evolution. All methods return to regular search.
                    self.assertFalse(generation)
                    self.assertEqual(x, previous)
            else:
                self.assertEqual(x, CUTS[remaining[0]])

            # Only share a replay between methods asking the same question.
            for ask in sorted(set(asks.values())):
                asking = [m for m in methods if asks[m] == ask]
                replies = {}
                for k in remaining:
                    replies.setdefault(value(k, ask), []).append(k)
                self.assertEqual(len(replies), 2)
                for y, group in replies.items():
                    follow(journal + [f"teach w {ask} {y}"], "".join(group), asking)

        follow(log, RULES, costs.keys())
        return costs

    def test_new_generation_helps_then_hurts_on_the_same_tail(self):
        # Both anchors give identical answers. Swapping sides changes
        # which order needs extra measurements for permission to save.
        for anchor in self.anchors:
            for n in (29, 31):
                with self.subTest(anchor=anchor, n=n):
                    rows = self.measure(SEQUENCE[:n], anchor)
                    truth = SEQUENCE[n]
                    deployed = rows["evolved"][truth]
                    old = rows["previous"][truth]
                    self.assertEqual(rows["seed"], rows["parent"])
                    if n == 29:
                        self.assertEqual(rows["seed"], rows["previous"])
                        self.assertEqual((deployed[0], old[0]), (1, 2))
                    else:
                        self.assertEqual(rows["seed"], rows["evolved"])
                        self.assertEqual((deployed[0], old[0]), (2, 1))
                    if len(self.anchors) > 1:
                        print(f"After {n} solves, anchor {anchor}, next {truth}", rows, flush=True)


if __name__ == "__main__":
    if "--full" in sys.argv:
        sys.argv.remove("--full")
        EvolutionTrials.anchors = (0, 4)
    unittest.main(verbosity=2)
