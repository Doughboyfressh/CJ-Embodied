"""Cross-check executable expressions against independent continuation rules."""

import json
import sys
import unittest
from itertools import combinations
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cj import equations, evaluation, inquiry, learning, study, transfer
from cj.program import (compile_candidate, compose, evaluate, feature, features, fit_columns,
                        fit_inputs, induce, induce_columns, rollout)
from cj.study_primitives import fit
from tools.challenges.second import binary_partitions
from tools.replay_framework import compound_teacher, generate, teacher
from tools.replay_rewrite import sample


def freeze(kind, **parameters):
    expression = compile_candidate(kind, dict(status="retired", forecast=99999, **parameters))
    return json.loads(json.dumps(expression))


class ReplayProgram(unittest.TestCase):
    def test_compose_reuses_rules_and_table_values_after_detachment(self):
        cells = [[0, 3], [1, 7], [2, 4]]
        table = compile_candidate("table", dict(cells=cells))
        cells[0][1] = 999
        rule = freeze("rule", square=1, slope=2, intercept=-5)
        self.assertEqual(rollout(compose(rule, table), [], 5), [10, 58, 19])
        cycle = freeze("rule", cycle=[2, 0, None, 1])
        self.assertEqual(rollout(compose(table, cycle), [], 5), [4, 3])
        self.assertEqual(evaluate(compose(table, cycle), 7), 7)

    def test_held_out_suffix_is_inaccessible_even_through_composition(self):
        history = [22, 57, 41, 99]
        read = ["history", ["input"]]
        for index in (-1, 2, 3, 4):
            self.assertIsNone(evaluate(compose(read, index), 2, history))
        self.assertEqual(evaluate(compose(read, 1), 2, history), 57)
        branch = ["if", ["lt", ["input"], 2], ["range", 4, 4, 5], read]
        self.assertEqual(evaluate(branch, 1, history), 4)
        self.assertIsNone(evaluate(branch, 2, history))
        self.assertIsNone(evaluate(["range", 6, 4, 5], 1))

    def test_learned_lags_feed_their_own_outputs_back_into_sparse_operations(self):
        sequence = list(map(int, "100101111"))
        for _ in range(200):
            sequence.append(sequence[-5] ^ sequence[-9])
        past = sequence[:48]
        model = dict(order=[5, 9], program=fit(past, [5, 9]))
        expression = freeze("report", model=model)
        self.assertIsNone(evaluate(expression, 8, sequence))
        self.assertIsNone(evaluate(expression, 9, [7] * 9))
        self.assertEqual(rollout(expression, past, 161), sequence[48:])
        self.assertEqual(past, sequence[:48])

    def test_substitutions_match_full_generation_expansion(self):
        rules = ((0, 1, 2), (0, 2), (1,))
        labels = [23, 14, 0]
        word = [0]
        while len(word) < 268:
            word = [q for s in word for q in rules[s]]
        expected = [labels[q] for q in word[:268]]
        direct = freeze("replacement", grammar=rules, labels=labels)
        for kind in ("transfer", "relation"):
            self.assertEqual(freeze(kind, grammar=rules, labels=labels), direct)
        self.assertEqual(rollout(direct, [], 268), expected)

    def test_hidden_and_factored_graphs_match_forward_tabulation(self):
        for seed in range(3):
            for model in (teacher(seed), compound_teacher(seed)):
                graph = freeze("framework", model=model)
                self.assertEqual(freeze("analogy", model=model), graph)
                self.assertEqual(rollout(graph, [], 128), generate(model, 128))

    def test_visible_law_reads_digits_in_the_required_direction(self):
        for model in (dict(outputs=[40, 20], rows=[[0, 1], [1, 0]]),
                      dict(outputs=[2, 4, 8], rows=[[0, 1], [1, 2], [2, 1]])):
            law = equations.derive(model)
            expr = freeze("framework", law=law)
            self.assertEqual(rollout(expr, [], 128), generate(model, 128))
            self.assertEqual(evaluate(expr, 4**300 + 9), equations.predict(law, 4**300 + 9))

    def test_search_classes_and_polynomials_are_terms_of_the_same_program(self):
        classes = [0, 1, 1, 0]
        form = freeze("representation", classes=classes, lags=[1, 3], table=[[0, 1], [1, 0]])
        poly = freeze("boundary", classes=classes, lags=[1, 2, 3], terms=[0, 2, 5])
        ids = [1, 2, 3, 1, 4, 3, 3, 4, 4, 2]
        for t in range(3, len(ids) + 1):
            a, b, c = (classes[ids[t - lag] - 1] for lag in (1, 2, 3))
            self.assertEqual(evaluate(form, t, ids), a ^ c)
            self.assertEqual(evaluate(poly, t, ids), 1 ^ b ^ (a & c))

    def test_constructor_reuses_the_incoming_map_for_both_occurrences(self):
        ids = ["pqrs".index(letter) + 1 for letter in "rrsqsrspqqqpppqssqppsspqqspqrsrrrrss"]
        machine = dict(events=[0, 1, 0, 1], outputs=[1, 1, 0, 0],
                       transitions=[[1, 1], [1, 2], [3, 0], [2, 3]])
        ordinary = freeze("language", **machine)
        constructor = freeze("constructor", source=machine, word="XHHXX")
        for t in range(26, len(ids)):
            target = int(ids[t] > 2)
            self.assertEqual(evaluate(constructor, t, ids), target)
            self.assertNotEqual(evaluate(ordinary, t, ids), target)
            self.assertIsNone(evaluate(constructor, t, ids[:t - 1]))

    def test_invalid_or_nonterminating_programs_fail_closed(self):
        with self.assertRaises(ValueError):
            freeze("table", cells=[[1, 2], [1, 3]])
        with self.assertRaises(ValueError):
            freeze("report", model=dict(order=[0], program=[[]]))
        for expr in (["input", 3], ["div", 2, 0], ["unknown"], True,
                     ["mul", ["data", [1]], 3], ["loop", 0, 0, 1, 0, 0, 0]):
            with self.assertRaises(ValueError):
                evaluate(expr, 1)


class Induction(unittest.TestCase):
    def test_all_projections_including_redundant_and_single_kind_inputs(self):
        data = [8, 8, 11, 11] * 5
        bank = [(0, 1), (0, 2), (0, 3), (1, 2), (2, 2), (3, 2)]
        expected = []
        for size in range(1, 4):
            for specs in combinations(bank, size):
                cells = set()
                for t in range(4, len(data)):
                    row = [data[t-k] if op == 0 else data[t//k] if op == 1 else
                           t % k if op == 2 else (t//k) % k for op, k in specs]
                    cells.add((*row, data[t]))
                if len(cells) == len({row[:-1] for row in cells}):
                    expected.append(dict(inputs=list(map(list, specs)), cost=len(cells) + size,
                                         cells=list(map(list, sorted(cells)))))
        found = list(induce(data, features=[*reversed(bank), bank[0]], start=4))
        self.assertEqual(found, expected)
        self.assertEqual(len(features()), 21)
        self.assertEqual(list(induce(data, features=[(0, 1)], start=4)), [])
        for item in found:
            expr = freeze("composition", **item)
            self.assertEqual(rollout(expr, data[:4], len(data) - 4), data[4:])

    def test_generic_columns_and_nested_expressions_use_the_same_exact_fit(self):
        cols = {1: [8, 8, 2, 2], 2: [4, 5, 4, 5], 3: [0, None, 1, 1]}
        targets = [1, 3, 3, 1]
        cells = [[2, 4, 3], [2, 5, 1], [8, 4, 1], [8, 5, 3]]
        self.assertEqual(list(induce_columns(cols, targets)), [((1, 2), cells)])
        self.assertEqual(fit_columns([cols[1], cols[2]], targets), cells)
        self.assertIsNone(fit_columns([cols[1]], targets))
        self.assertIsNone(fit_inputs(targets, [["history", ["input"]]], start=0))
        inner = compose(freeze("rule", cycle=[0, 1]), ["div", ["input"], 2])
        self.assertEqual(fit_inputs([71, 71, 0, 0] * 3, [inner], 0), [[0, 71], [1, 0]])
        self.assertIsNone(fit_inputs([71, 71, 0, 0, 3], [inner], 0))

    def test_binary_partitions_from_a_prefix_with_unfamiliar_numeric_labels(self):
        values = list(binary_partitions())
        for labels in ([0, 1, 2], [9876, 23, 511]):
            series = [labels[x] for x in values]
            design = series[:36]
            candidates = sorted(induce(design), key=lambda c: c["cost"])
            best = candidates[0]
            self.assertLess(best["cost"], candidates[1]["cost"])
            self.assertEqual(best["inputs"], [[0, 1], [1, 2], [2, 2]])
            # Only cells actually witnessed by the cutoff may appear.
            observed = {(design[t-1], design[t//2], t % 2, design[t]) for t in range(12, 36)}
            self.assertEqual(best["cells"], list(map(list, sorted(observed))))
            self.assertEqual(fit_inputs(design, list(map(feature, best["inputs"]))), best["cells"])
            expr = freeze("composition", **best)
            self.assertEqual(rollout(expr, design[:12], 24), design[12:])
            self.assertEqual(rollout(expr, design, 92), series[36:])
            self.assertIsNone(evaluate(expr, 36, [labels[0]] * 36))


class ReplayEvidence(unittest.TestCase):
    def test_a_borrowed_alternative_must_pass_on_its_own_source(self):
        sources, target, _ = sample("late4", 318002)
        cross = transfer.analyze(target[:16], sources)
        histories = {k: evaluation.read([[i + 1, i, y] for i, y in enumerate(values)])
                     for k, values in sources.items()}
        record = dict(transfer=cross)
        learning._check_donors(record, histories)
        donor = cross["sources"][cross["pair"][0]]
        donor["alternatives"] = [[[0, 1], [0]]]
        cross["versions"][0] = 1
        with self.assertRaises(ValueError):
            learning._check_donors(record, histories)

    def test_trials_and_forecast_are_checked_before_any_vote(self):
        values = list(map(int, "100101111"))
        while len(values) < 71:
            values.append(values[-5] ^ values[-9])
        report = study.analyze(values[:59])
        events = [dict(id=str(i)) for i in range(1, 61)]
        rows = [[i + 1, i, value] for i, value in enumerate(values[:59])]
        evidence = dict(subject="pulse", observations=rows)
        with patch.object(study, "review", return_value=report), \
                patch.object(transfer, "review", return_value={}), \
                patch.object(inquiry, "analyze", return_value=dict(status="none")):
            record = learning.review(evidence, events)
            self.assertEqual(record["decision"]["value"], values[59])
            self.assertEqual(rollout(record["programs"]["report"], values[:59], 12), values[59:])
            with patch.object(evaluation, "decide") as decide:
                for part, key in ((report, "forecast"), (report["trials"][-1], "predicted")):
                    with patch.dict(part, {key: 1 - part[key]}), self.assertRaises(ValueError):
                        learning.review(evidence, events)
                # The twelfth sparse input can veto support without filling the gap.
                rows.append([60, 70, 1 - values[70]])
                with self.assertRaises(ValueError):
                    learning.review(evidence, events)
                decide.assert_not_called()

    def test_donor_admission_requires_consistent_equations_and_fresh_checks(self):
        model = dict(outputs=[2, 4], rows=[[0, 1], [1, 0]])
        series = generate(model, 61)
        rows = [[i + 1, i, y] for i, y in enumerate(series)]
        history = evaluation.read(rows)
        source = dict(model=model, end=48, **inquiry.assess(series, model, 48, {}, verify=False))
        with patch.object(inquiry, "analyze", return_value=source):
            self.assertIsNone(learning.checked_source(evaluation.read(rows[:59])))
            self.assertIsNone(learning.checked_source(evaluation.read(rows + [[62, 5, 42]])))
            self.assertEqual(learning.checked_source(history), source)
            with patch.dict(source, validation=source["validation"][:-1]), self.assertRaises(ValueError):
                learning.checked_source(history)
            with patch.dict(model, outputs=[4, 2]), self.assertRaises(ValueError):
                learning.checked_source(history)
            # The first case after the validation window is still binding.
            rows[-1][-1] = 42
            with self.assertRaises(ValueError):
                learning.checked_source(evaluation.read(rows))


if __name__ == "__main__":
    unittest.main()
