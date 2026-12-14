"""Recover hidden schedule classes and score unseen combinations of them."""

import itertools
import random
import sys
import unittest

if __package__:
    from .evolution_limits import ordered
    from .utility_trials import CUTS, RULES, forecast, lineage, paths, prepare, trees, utility
else:
    from evolution_limits import ordered
    from utility_trials import CUTS, RULES, forecast, lineage, paths, prepare, trees, utility
from cj import engine


def schedules(seed, groups=("p", "qr", "s"), lags=(1, 4), sign=1, offset=0):
    """Only the teacher knows the state. It samples a fresh alias at every step."""
    rng = random.Random(seed)
    states = [rng.randrange(3) for _ in range(6)]
    a, b = lags
    for t in range(6, 36):
        states.append((sign * (states[t - b] - states[t - a]) + offset) % 3)
    return "".join(rng.choice(groups[i]) for i in states)


def hypotheses(labels, n):
    """For orders 2 and 3 all Latin squares are affine modulo the order.

    Their first row and column are permutations, hence affine at these
    sizes. Those two borders uniquely determine every remaining cell.
    """
    if len(set(labels)) < n:
        return
    for size in (2, 3):
        symbols = list(range(size))
        squares = [[[(u * x + v * y + w) % size for y in symbols] for x in symbols]
                   for u, v, w in itertools.product(symbols[1:], symbols[1:], symbols)]
        for code in itertools.product(symbols, repeat=n):
            if sorted(set(code), key=code.index) != symbols:
                continue
            states = [code[i] for i in labels]
            if min(states[6:].count(i) for i in symbols) < 2:
                continue
            for a, b in itertools.combinations(range(1, 7), 2):
                if len(set(labels[6 - b:])) < n:
                    continue
                pairs = [(states[t - a], states[t - b]) for t in range(6, 18)]
                coverage = len(set(pairs))
                if coverage < (3 if size == 2 else 6):
                    continue
                fits = [op for op in squares if [op[x][y] for x, y in pairs] == states[6:]]
                if len(fits) == 1:
                    table = fits[0]
                elif not fits and coverage == size ** 2:
                    # With full support, read the first observed outcome
                    # of every pair and replay all remaining occurrences.
                    table = [[states[6 + pairs.index((x, y))] for y in symbols] for x in symbols]
                    if [table[x][y] for x, y in pairs] != states[6:]:
                        continue
                    if len(set(map(tuple, table))) < size or len(set(zip(*table))) < size:
                        continue
                else:
                    continue
                counts = [[pairs.count((x, y)) for y in symbols] for x in symbols]
                rank = not fits, size, -coverage, a, b, code
                yield rank, dict(classes=list(code), lags=[a, b], table=table, counts=counts)


def oracle(past, examples, rules, prior, weights, superseded):
    """Solve by enumerating question trees in cut order, even for reordered IDs."""
    n = len(rules)
    begin = 18 + 8 * ((len(past) - 28) // 8)
    labels = [rules.index(k) for k in past]
    _, program = min(hypotheses(labels[begin - 18:begin], n), default=(None, None))
    result = dict(status="none", program=program, weights=list(weights), operands=[],
                  predicted=None, members=[], retired=None, trials=[])
    if not program:
        return result

    a, b = program["lags"]
    states = [program["classes"][i] for i in labels]
    order = [rules.index(k) for k in sorted(rules)]
    uniform = paths((1,) * n)
    rows = result["trials"]
    for t in range(begin, len(past) + 1):
        x, y = states[t - a], states[t - b]
        prediction = program["table"][x][y]
        members = [i + 1 for i, state in enumerate(program["classes"]) if state == prediction]
        proposed = [n + 1 if i + 1 in members else 1 for i in range(n)]
        if t == len(past):
            result.update(operands=[x, y], predicted=prediction, members=members)
            break
        tree = paths(tuple(proposed[i] for i in order))
        rank = order.index(labels[t])
        phase = "check" if t < begin + 6 else "validation" if t < begin + 10 else "monitor"
        rows.append(dict(lesson=examples[t][0], phase=phase, operands=[x, y], predicted=prediction,
                         actual=states[t], inferred=not program["counts"][x][y], cost=len(tree[rank]),
                         uniform=len(uniform[rank]), baseline=prior[t - begin]["baseline"]))

    def wins(group):
        correct = all(row["predicted"] == row["actual"] for row in group)
        return correct and all(sum(row[k] - row["cost"] for row in group) > 0
                               for k in ("baseline", "uniform"))

    if not wins(rows[:6]):
        result["status"] = "outscored"
    elif not wins(rows[6:10]):
        result["status"] = "rejected"
    else:
        for row in rows[10:]:
            if row["predicted"] != row["actual"] or row["cost"] > min(row["baseline"], row["uniform"]):
                result.update(status="retired", retired=row["lesson"])
                break
        else:
            if superseded:
                result["status"] = "superseded"
            else:
                result.update(status="active", weights=proposed)
    return result


class RepresentationTrials(unittest.TestCase):
    extra_cases = 0

    def check(self, past, examples, value, audit):
        plan = audit["strategy"]
        _, rev = forecast(RULES, past, CUTS, [i for i, _ in examples])
        evo, _ = lineage(RULES, past, rev)
        earlier = "active" in (rev["status"], evo["status"])
        previous = utility(past, evo["trials"], evo["weights"], earlier)
        self.assertEqual(plan["utility"], previous)
        report = oracle(past, examples, RULES, evo["trials"], previous["weights"],
                        earlier or previous["status"] == "active")
        self.assertEqual(plan["representation"], report)
        bank = {x: [value(k, x) for k in RULES] for x in (1, 2, 3)}
        options = trees([1, 2, 3, 4], bank, report["weights"])
        forced = previous["input"] if previous["status"] == "active" else None
        rank, tree = min((r, t) for r, t in options if forced is None or t["input"] == forced)
        self.assertEqual((plan["cost"], plan["depth"], plan["tree"]), (rank[0], rank[1], tree))
        self.assertEqual(audit["challenge"]["input"], tree["input"])
        return report

    def run_case(self, past):
        log, _, value, examples = prepare(past)
        audit = engine.run(log, view=len(log), audit=True)[-1]
        return self.check(past, examples, value, audit)

    def test_predict_a_cell_never_seen_even_in_validation(self):
        # Deliberately selected teachers. One uses non-adjacent aliases,
        # one reverses the operands and uses the maximum lag.
        cases = ((schedules(21), [0, 1, 1, 2], [1, 4], "p"),
                 (schedules(138, ("pr", "q", "s")), [0, 1, 0, 2], [1, 4], "s"),
                 (schedules(78, lags=(1, 6), sign=-1), [0, 1, 1, 2], [1, 6], "p"))
        for history, classes, lags, truth in cases:
            with self.subTest(history=history):
                past = history[:28]
                log, ids, value, examples = prepare(past)
                view = len(log)
                state, audit = engine.run(log, view=view, audit=True)[-2:]
                report = self.check(past, examples, value, audit)
                program = report["program"]
                self.assertEqual(report["status"], "active")
                self.assertEqual((program["classes"], program["lags"]), (classes, lags))
                self.assertNotEqual(program["table"][1][0], program["table"][0][1])
                x, y = report["operands"]
                self.assertEqual(program["counts"][x][y], 0)
                self.assertTrue(any(row["inferred"] for row in report["trials"]))
                self.assertNotIn([x, y], [row["operands"] for row in report["trials"]])
                self.assertEqual(history[28], truth)
                self.assertEqual(report["members"], [RULES.index(truth) + 1])
                self.assertFalse(state["act"] or state["learn"])
                # Reply both ways to the actual question. The other reply
                # must discard the predicted class and retain all three rivals.
                question = audit["challenge"]["input"]
                self.assertEqual(question, 1 if truth == "p" else 3)
                for answer in {value(k, question) for k in RULES}:
                    branch = log + [f"teach w {question} {answer}"]
                    solved, trace = engine.run(branch, view=view, audit=True)[-2:]
                    remaining = [k for k in RULES if value(k, question) == answer]
                    refs = [op["branches"] for op in solved["stages"][0]["operators"]]
                    self.assertEqual(refs, [[ids[k]] for k in remaining])
                    self.assertEqual(remaining == [truth], len(remaining) == 1)
                    if len(remaining) > 1:
                        self.assertFalse(solved["act"] or solved["learn"])
                        self.assertNotIn("representation", trace["strategy"])

    def test_relabeling_candidates_preserves_the_operation(self):
        # Shuffle the saved rules, changing their numeric answers as well.
        # Renumbering states must carry both arguments AND the output with it.
        past = schedules(21)[:28]
        base = dict(zip(RULES, (0, 1, 1, 2)))
        orders = itertools.permutations(RULES) if self.extra_cases else ("rpsq", "srqp")
        for seed, order in enumerate(orders, 52):
            with self.subTest(order=order):
                log, ids, _, _ = prepare(past, seed=seed)
                groups = {}
                start = 0
                for name, end in ids.items():
                    groups[name] = log[start:end - 1]
                    start = end
                commands = []
                for name in order:
                    commands.extend(groups[name])
                    commands.append(f"learn {len(commands)}")
                commands.extend(log[start:])
                audit = engine.run(commands, view=len(commands), audit=True)[-1]
                report = audit["strategy"]["representation"]
                states = list(dict.fromkeys(base[k] for k in order))
                table = [[states.index((y - x) % 3) for y in states] for x in states]
                self.assertEqual(report["status"], "active")
                self.assertEqual(report["program"]["classes"], [states.index(base[k]) for k in order])
                self.assertEqual(report["program"]["table"], table)
                self.assertEqual(report["program"]["lags"], [1, 4])
                self.assertEqual(report["members"], [order.index("p") + 1])
                self.assertEqual(audit["challenge"]["input"], 1)

    def test_non_cancellative_operator_needs_every_cell_in_training(self):
        # Same rule, same held-out solutions. The second training prefix
        # lacks (2, 0), and a later occurrence cannot fill that gap.
        table = [[1, 0, 1], [1, 2, 0], [2, 2, 1]]
        tail = "pprssssqpr"
        for prefix, coverage in (("qsrpspprpqrssssqpq", 9), ("pqrppppqrqqssssrpr", 8)):
            history = prefix + tail
            states = [0 if k == "p" else 2 if k == "s" else 1 for k in history]
            pairs = [(states[t - 1], states[t - 4]) for t in range(6, 28)]
            self.assertEqual([table[x][y] for x, y in pairs], states[6:])
            self.assertEqual(len(set(pairs[:12])), coverage)
            self.assertEqual(len(set(pairs)), 9)
            report = self.run_case(history)
            if coverage == 8:
                self.assertEqual(report["status"], "none")
                continue
            self.assertEqual(report["status"], "active")
            self.assertEqual(report["program"]["table"], table)
            self.assertEqual(report["program"]["lags"], [1, 4])
            self.assertFalse(any(t["inferred"] for t in report["trials"]))
            self.assertEqual(report["members"], [1])

        # A binary table also explains this prefix, but only the ternary
        # description admits cancellation, so it takes priority.
        past = schedules(94)[:28]
        proposals = hypotheses([RULES.index(k) for k in past[:18]], 4)
        self.assertEqual({r[:2] for r, _ in proposals}, {(True, 2), (False, 3)})
        self.assertEqual(len(self.run_case(past)["program"]["table"]), 3)

    def test_window_and_retirement_follow_the_same_open_prediction(self):
        history = schedules(21)
        log, _, value, examples = prepare(history, ask_first=True)
        view = log.index("predict w 2") + 1
        previous = None
        for n in (27, 28, 29, 31, 35, 36):
            audit = engine.run(log[:examples[n - 1][0]], view=view, audit=True)[-1]
            if n == 27:
                self.assertNotIn("representation", audit["strategy"])
                continue
            report = self.check(history[:n], examples[:n], value, audit)
            if n == 36:
                self.assertNotEqual(report["program"], previous["program"])
                continue
            self.assertEqual(report["status"], "active")
            if previous:
                self.assertEqual(report["program"], previous["program"])
                self.assertEqual(report["trials"][:len(previous["trials"])], previous["trials"])
            previous = report

        # Wrong state in each of the three held-out windows. The fit
        # remains unchanged, and the first monitor mistake is permanent.
        for t, status in ((18, "outscored"), (27, "rejected"), (28, "retired")):
            changed = history[:t] + ("s" if history[t] == "p" else "p") + history[t + 1:32]
            report = self.run_case(changed)
            self.assertEqual(report["program"], previous["program"])
            self.assertEqual(report["status"], status)
            if t == 28:
                self.assertEqual(report["retired"], report["trials"][10]["lesson"])

    def test_fit_alone_breaks_ties_and_correct_predictions_can_still_lose(self):
        cases = (("ps" * 14, "none"),
                 ("sprspqprrsprqpqprrpsqssrqprs", "active"),
                 ("rrsqrqrqsprsqpqpsqppqspsrqsr", "outscored"),
                 ("srppspprqqrrrsrprprqpprqsqrq", "rejected"),
                 ("qqrssqrqpsrrpsqprssprqqrrrps", "superseded"),
                 ("spssqrrrpsrrspssssrqrrpsqrspspss", "retired"))
        for past, status in cases:
            with self.subTest(past=past):
                report = self.run_case(past)
                self.assertEqual(report["status"], status)
                self.assertTrue(all(r["predicted"] == r["actual"] for r in report["trials"]))
                if status == "active":
                    labels = [RULES.index(k) for k in past[:18]]
                    self.assertGreater(len(list(hypotheses(labels, 4))), 1)
                    self.assertEqual(report["members"], [3, 4])
                    self.assertEqual(report["weights"], [1, 1, 5, 5])
                if status == "retired":
                    row = next(r for r in report["trials"] if r["lesson"] == report["retired"])
                    self.assertGreater(row["cost"], row["baseline"])

    def test_five_candidates_and_a_competing_simpler_representation(self):
        # Candidate order differs from cut order. In the second case
        # binary and ternary descriptions both fit. Even though ternary
        # would predict better, validation must not select it retroactively.
        for seed, status in ((47, "active"), (21, "outscored")):
            past = schedules(seed, ("1", "23", "45"))[:28]
            log, view, episodes = ordered(past, 5)
            plan = engine.run(log, view=view, audit=True)[-1]["strategy"]
            self.assertEqual(plan["evaluation"]["episodes"], episodes)
            examples = [(e["lesson"], k) for e, k in zip(episodes, past)]
            _, rev = forecast("12345", past, dict(zip("12345", range(1, 10, 2))),
                              [i for i, _ in examples])
            evo, _ = lineage("12345", past, rev)
            self.assertNotIn("active", (evo["status"], rev["status"], plan["utility"]["status"]))
            self.assertEqual(plan["utility"]["weights"], [1] * 5)
            report = oracle(past, examples, "15234", evo["trials"], [1] * 5, False)
            self.assertEqual(plan["representation"], report)
            self.assertEqual(report["status"], status)
            if seed == 47:
                self.assertEqual(report["program"]["classes"], [0, 1, 2, 2, 1])
                self.assertEqual(report["weights"], [6, 1, 1, 1, 1])
                self.assertEqual(plan["tree"]["input"], 1)
            else:
                labels = [e["candidate"] - 1 for e in episodes[:18]]
                self.assertEqual({rank[1] for rank, _ in hypotheses(labels, 5)}, {2, 3})
                self.assertEqual(len(report["program"]["table"]), 2)

    def test_unselected_teachers(self):
        # Include weak and failed fits, with no filtering by status.
        rng = random.Random(879)
        for seed in range(3 + self.extra_cases):
            lags = sorted(rng.sample(range(1, 7), 2))
            history = schedules(seed, lags=lags, sign=rng.choice((-1, 1)), offset=rng.randrange(3))
            self.run_case(history[:rng.randrange(28, 37)])


if __name__ == "__main__":
    if "--full" in sys.argv:
        sys.argv.remove("--full")
        RepresentationTrials.extra_cases = 60
    unittest.main(verbosity=2)
