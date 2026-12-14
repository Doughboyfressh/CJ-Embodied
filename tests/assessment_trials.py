"""Test search policies on identical evidence with unseen continuations."""

import itertools
import random
import sys
import unittest

if __package__:
    from .discovery_oracle import Formula, lessons
    from .strategy_trials import trees
else:
    from discovery_oracle import Formula, lessons
    from strategy_trials import trees
from cj import engine

RULES = "pqrs"
POLICIES = ("uniform", "history", "recent", "context")


def pin(log, names, mode):
    for name in names:
        log.extend([f"catalog {name} v3", f"scope {name} {mode}"])


def save(log, name):
    log.extend([f"predict {name} 0", f"learn {len(log) + 1}"])
    return len(log)


def four_switches(seed=0):
    # Teach four switches and reverse the output roles on every subsequent
    # subject. Even boundaries leave fresh inputs on both sides for testing.
    rng = random.Random(seed)
    cuts = dict(zip(RULES, sorted(rng.sample(range(2, 998, 2), 4))))
    slope = rng.randrange(6)
    a, b = Formula(slope, 10), Formula(slope, 20)
    log = lessons(dict(a=a, b=b))

    def outcome(rule, x):
        return (b if x < cuts[rule] else a)(x)

    pin(log, RULES, "induce")
    ids = {}
    for rule, cut in cuts.items():
        for x in range(cut - 2, cut + 2):
            log.append(f"teach {rule} {x} {(a if x < cut else b)(x)}")
        ids[rule] = save(log, rule)
    return log, cuts, outcome, ids


def setup(history, seed=0, *, ask_first=False):
    log, cuts, outcome, ids = four_switches(seed)
    # Pin all tasks before learning any solutions. No source can borrow
    # a candidate from another task or depend on the fresh target w.
    names = ["m" + chr(97 + i) for i in range(len(history))]
    pin(log, names + ["w"], "invent2")
    target = [f"teach w {x} {outcome('p', x)}" for x in (0, 998)] + [f"predict w {cuts['q']}"]
    if ask_first:
        log.extend(target)
    examples = []
    for name, rule in zip(names, history):
        for x in (0, cuts[rule] - 1, cuts[rule], 998):
            log.append(f"teach {name} {x} {outcome(rule, x)}")
        examples.append((save(log, name), rule))
    if not ask_first:
        log.extend(target)
    return log, cuts, outcome, ids, examples


def preferences(past):
    # Group every nonempty substring having a known next label by its
    # length and text. This includes overlapping repeats in the prefix.
    successors = {}
    for end in range(1, len(past)):
        for start in range(end):
            successors.setdefault(past[start:end], []).append(past[end])
    suffix = max((key for key, values in successors.items()
                  if past.endswith(key) and len(values) >= 2), key=len, default="")
    return suffix, dict(uniform="", history=past, recent=past[-2:],
                        context=successors.get(suffix, []))


def route(tree, candidate):
    xs = []
    while "input" in tree:
        xs.append(tree["input"])
        tree, = [b["next"] for b in tree["branches"] if candidate in b["next"]["candidates"]]
    return xs


def reference(remaining, cuts, outcome, examples):
    # All distinct partitions are induced by cuts except the last one.
    # Enumerate all complete trees from the teachers, independently of CJ.
    choices = list(range(1, len(remaining) + 1))
    questions = {cuts[k]: [outcome(r, cuts[k]) for r in remaining] for k in remaining[:-1]}

    def optimal(votes):
        weights = [1 + votes.count(k) for k in remaining]
        rank, tree = min(trees(choices, questions, weights), key=lambda item: item[0])
        return weights, rank, tree

    eligible = [(ref, k) for ref, k in examples if k in remaining]
    past = "".join(k for _, k in eligible)
    episodes = [dict(lesson=ref, candidate=remaining.index(k) + 1) for ref, k in eligible]
    trials = []
    scores = dict.fromkeys(POLICIES, 0)
    for i in range(max(2, len(episodes) - 8), len(episodes)):
        _, training = preferences(past[:i])
        paths = {}
        for policy in POLICIES:
            tree = optimal(training[policy])[2]
            path = route(tree, episodes[i]["candidate"])
            paths[policy] = path
            scores[policy] += len(path)
        trials.append(dict(lesson=episodes[i]["lesson"], paths=paths))

    suffix, proposals = preferences(past)
    winner = min(POLICIES, key=scores.get) if trials else "history"
    weights, rank, tree = optimal(proposals[winner])
    strategy = dict(name="w", cost=rank[0], depth=rank[1], tree=tree, truncated=False,
                    partitions=len(questions),
                    sources=[[ref for ref, k in eligible if k == r] for r in remaining])
    if trials:
        strategy["evaluation"] = dict(policy=winner, weights=weights, scores=scores, episodes=episodes,
                                      trials=trials, context=[remaining.index(k) + 1 for k in suffix])
    controls = {policy: optimal(proposals[policy])[2]["input"] for policy in ("uniform", "history")}
    return strategy, controls


class AssessmentTrials(unittest.TestCase):
    orders = ("pqrs", "srqp")

    def test_new_lessons_cannot_rewrite_earlier_trials(self):
        # Keep one live prediction and the same questions throughout.
        log, cuts, outcome, _, examples = setup("pspspspsssss", ask_first=True)
        view = log.index(f"predict w {cuts['q']}") + 1
        previous = []
        for n in range(3, len(examples) + 1):
            with self.subTest(episodes=n):
                prefix = log[:examples[n - 1][0]]
                audit = engine.run(prefix, view=view, audit=True)[-1]
                expected, _ = reference(RULES, cuts, outcome, examples[:n])
                self.assertEqual(audit["strategy"], expected)
                trials = audit["strategy"]["evaluation"]["trials"]
                # Only the newest trial enters, even when the oldest drops.
                self.assertEqual(trials[:-1], previous[-7:])
                previous = trials

    def measure(self, history, policy, seed=0):
        log, cuts, outcome, ids, examples = setup(history, seed)
        view = len(log)
        counts = {method: {} for method in ("adaptive", "uniform", "history")}

        def follow(commands, remaining, methods):
            # Ask before choosing the truth. Follow *every* possible real
            # reply on independent copies, re-planning at every fork.
            state, audit = engine.run(commands, view=view, audit=True)[-2:]
            ops = state["stages"][0]["operators"]
            self.assertEqual([op["tests"] for op in ops], [[ids[k]] for k in remaining])
            if len(remaining) == 1:
                self.assertTrue(state["act"] and state["learn"])
                cut = cuts[remaining]
                probes = (cut - 1, cut + 1)
                self.assertTrue(set(probes).isdisjoint(int(c.split()[2]) for c in commands
                                                       if c.startswith("teach w ")))
                saved = commands + [log[-1], f"learn {len(commands) + 1}"]
                results = engine.run(saved + [f"apply {len(saved)} {x}" for x in probes])
                self.assertEqual([p["value"] for p in results[-2:]],
                                 [outcome(remaining, x) for x in probes])
                for method in methods:
                    counts[method][remaining] = len(commands) - view
                return

            self.assertFalse(state["act"] or state["learn"])
            x = audit["challenge"]["input"]
            if len(remaining) >= 3:
                plan, controls = reference(remaining, cuts, outcome, examples)
                self.assertEqual(audit["strategy"], plan)
                self.assertEqual(x, plan["tree"]["input"])
                if remaining == RULES:
                    self.assertEqual(plan["evaluation"]["policy"], policy)
            else:
                self.assertEqual(x, cuts[remaining[0]])
                controls = dict(uniform=x, history=x)
            # The two controls choose independently from the same remaining
            # evidence. Replay their measurements too, sharing identical logs.
            inputs = dict(adaptive=x, **controls)
            for ask in sorted({inputs[m] for m in methods}):
                asking = [m for m in methods if inputs[m] == ask]
                groups = {}
                for k in remaining:
                    groups.setdefault(outcome(k, ask), []).append(k)
                self.assertEqual(len(groups), 2)
                for y, group in groups.items():
                    follow(commands + [f"teach w {ask} {y}"], "".join(group), asking)

        follow(log, RULES, counts.keys())
        return {method: [rows[k] for k in RULES] for method, rows in counts.items()}

    def test_stationary_shifted_and_misleading_experience(self):
        for i, (history, winner) in enumerate((("p" * 8, "history"),
                                                ("p" * 8 + "s" * 4, "recent"),
                                                ("pppssq", "uniform")), 1):
            with self.subTest(history=history):
                counts = self.measure(history, winner, i)
                self.assertEqual(counts["uniform"], [2, 2, 2, 2])
                if winner == "recent":
                    # If the new pattern persists, recency helps. If the
                    # next task switches back, it costs one extra question.
                    self.assertEqual(counts["history"], [1, 3, 3, 2])
                    self.assertEqual(counts["adaptive"], [2, 3, 3, 1])
                else:
                    self.assertEqual(counts["adaptive"], counts[winner])

    def test_identical_frequencies_different_order(self):
        continued = broken = 0
        for order in self.orders:
            with self.subTest(order=order):
                counts = self.measure(order * 4, "context")
                # All four rules occur four times each. Both controls
                # take two questions on all four possible continuations.
                for method in ("history", "uniform"):
                    self.assertEqual(counts[method], [2, 2, 2, 2])
                next_rule = RULES.index(order[0])
                continued += counts["adaptive"][next_rule]
                broken += sum(v for i, v in enumerate(counts["adaptive"]) if i != next_rule)
        if len(self.orders) == 24:
            self.assertEqual((continued, broken), (36, 168))
            print(f"Continuing cycles used {continued} questions versus 48. "
                  f"Broken cycles used {broken} versus 144.")
        else:
            self.assertEqual((continued, broken), (2, 16))


if __name__ == "__main__":
    if "--full" in sys.argv:
        sys.argv.remove("--full")
        AssessmentTrials.orders = ["".join(p) for p in itertools.permutations(RULES)]
    unittest.main(verbosity=2)
