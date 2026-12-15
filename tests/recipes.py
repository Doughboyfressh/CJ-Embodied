"""Run actual Axiom receipts at the question and at fresh inputs."""

import json
import sys
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cj import engine, program, recipes

if __package__:
    from .discovery_oracle import Formula, lessons
    from .invention_oracle import learn, reports, selectors
    from .recursive_oracle import tower
else:
    from discovery_oracle import Formula, lessons
    from invention_oracle import learn, reports, selectors
    from recursive_oracle import tower


class RecipeReplay(unittest.TestCase):
    def run_log(self, log):
        proofs = engine.run(log)
        before = deepcopy(proofs)
        stages = [recipes.replay(state, proofs) for state in proofs]
        self.assertEqual(proofs, before)
        # A round-trip removes object identity and all references to the compiler.
        return proofs, json.loads(json.dumps(stages))

    def test_votes_use_features_and_keep_conflict(self):
        proofs, runs = self.run_log(["marble sinks", "metal sinks", "catalog v2", "ball sinks"])
        self.assertEqual(runs[0][0]["outputs"], [0, 0, 0, 1])
        self.assertEqual(runs[2][0]["outputs"], [1])
        self.assertEqual(runs[3][0]["outputs"], [1, 0])
        self.assertEqual(runs[-1][0]["programs"], [])
        density, light_red = runs[3][0]["programs"]
        self.assertEqual([program.evaluate(density, i) for i in range(5)], [1, 1, 0, 0, 1])
        self.assertEqual([program.evaluate(light_red, i) for i in range(5)], [1, 1, 0, 0, 0])
        with self.assertRaises(ValueError):
            recipes.replay(dict(proofs[0], floating=[]), proofs)

    def test_agreeing_backends_cannot_drop_a_tied_candidate(self):
        # Each deletion preserves both the wire shape and the local vote.
        # Detect it by inducing the full set from the same observations.
        log = ["teach a 0 8", "catalog a v2", "catalog a v4", "catalog v2"]
        data = ("\n".join(log) + "\n").encode("ascii")
        rows = engine._execute([engine._native(), "--engine"], data).decode().splitlines()
        for index, token in enumerate(("round-v1,", "/9,8", "/19,8", "/22,8,,,", ",light-red-v1")):
            with self.subTest(token=token):
                altered = list(rows)
                altered[index] = rows[index].replace(token, "")
                self.assertNotEqual(rows[index], altered[index])
                proof = engine._proof(altered[index], index)
                recipes.replay(proof, [])
                wire = ("\n".join(altered) + "\n").encode("ascii")
                with patch.object(engine, "_both", return_value=wire):
                    with self.assertRaisesRegex(ValueError, "recipe disagrees"):
                        engine.run(log)

    def test_stream_correction_and_probe_refit_their_active_examples(self):
        log = ["marble sinks", "metal sinks", "predict", "correct 1 floats"]
        proofs = engine.run(log, probe=(3, 4))
        self.assertEqual(proofs[3]["rules"], ["density-v1"])
        self.assertEqual(proofs[-2]["rules"], ["round-v1", "light-v1"])
        self.assertEqual(proofs[-1]["rules"], ["round-v1", "light-v1", "density-v1"])

    def test_composed_questions_check_intermediate_and_answer(self):
        log = lessons(dict(a=Formula(2, -1), b=Formula(0, 1, 1)))
        proofs, runs = self.run_log(log + ["predict b/a 0", "predict b/a 3"])
        self.assertEqual(proofs[-2]["verdict"], "range")
        self.assertEqual(runs[-2][0]["outputs"], [-1])
        self.assertEqual([s["outputs"] for s in runs[-1]], [[5], [26]])
        with self.assertRaises(ValueError):
            recipes.replay(dict(proofs[-1], value=25), proofs)
        proofs[-1]["stages"][0]["rules"][0]["slope"] = 3
        with self.assertRaises(ValueError):
            recipes.replay(proofs[-1], proofs)

    def test_cycles_keep_unknown_cells_and_distinct_alternatives(self):
        log = ["predict lamp 1", "catalog lamp v4", "teach lamp 0 8", "predict lamp 0",
               "teach lamp 1 3", "teach lamp 2 5", "teach lamp 3 8",
               "predict lamp 0", "predict lamp 8"]
        proofs, runs = self.run_log(log)
        self.assertEqual(runs[1][0]["outputs"], [])
        self.assertEqual(proofs[4]["verdict"], "partial")
        self.assertIsNone(program.evaluate(runs[4][0]["programs"][-1], 1))
        self.assertEqual(runs[-2][0]["outputs"], [8, 8])
        self.assertEqual(runs[-1][0]["outputs"], [5, 8])
        self.assertEqual(runs[-2][0]["programs"], runs[-1][0]["programs"])
        with self.assertRaises(ValueError):
            recipes.replay(dict(proofs[-1], answer=True, verdict="value", value=5), proofs)

    def test_saved_nested_pairs_stop_at_first_invalid_input(self):
        log, _ = tower(4)
        proofs, runs = self.run_log(log + ["predict c 2", "predict c 7"])
        self.assertEqual(runs[-2][0]["outputs"], [65537])
        self.assertEqual(runs[-1][0]["outputs"], [None])
        self.assertEqual(runs[-2][0]["programs"], runs[-1][0]["programs"])
        pair, = proofs[-2]["stages"][0]["pairs"]
        pair["path"][1] += 1
        with self.assertRaises(ValueError):
            recipes.replay(proofs[-2], proofs)

    def test_query_and_probe_use_their_own_surviving_candidates(self):
        log, _ = tower(4)
        question = engine.run(log, query="c 2")
        current = recipes.replay(question[-1], question[:-1])
        self.assertEqual(current[0]["outputs"], [65537])
        log.append("predict c 2")
        proofs = engine.run(log, probe=(len(log), 2))
        self.assertEqual(recipes.replay(proofs[-2], proofs), current)
        self.assertEqual(proofs[-1]["verdict"], "expired")
        self.assertEqual(recipes.replay(proofs[-1], proofs)[0]["programs"], [])

    def test_route_extremes_preserve_both_gaps_and_return_to_default(self):
        base = lessons({n: Formula(1, b) for n, b in zip("abcd", (10, 20, 30, 40))})
        base += ["catalog p v3", "scope p induce"]
        log = base + [f"teach p {x} {x + (20 if x in (5, 6) else 10)}" for x in (0, 1, 5, 6, 9, 10)]
        _, runs = self.run_log(log + ["predict p 4", "predict p 7", "predict p 9"])
        self.assertEqual([r[0]["outputs"] for r in runs[-3:]], [[14, 24], [27, 17], [19, 19]])
        self.assertEqual(runs[-3][0]["programs"], runs[-1][0]["programs"])

        log = base + [f"teach p {x} {x + (20 if x in (2, 3) else 10)}" for x in range(6)]
        log += ["predict p 7", f"learn {len(log) + 1}"]
        log += reports("z", [(0, 30), (2, 42), (4, 34)]) + ["predict z 6"]
        _, runs = self.run_log(log)
        selector, = runs[-1][0]["programs"]
        self.assertEqual([program.evaluate(selector, i) for i in range(6)], [30, 31, 42, 43, 34, 35])

    def test_learned_binary_relation_becomes_a_reusable_test(self):
        log, pool, signals = selectors()
        group = {1, 2, 5, 6}
        learn(log, pool, signals, "r", 12, 16, group, range(4))
        log += reports("z", [(x, pool[12 if x in group else 16](x)) for x in (0, 1, 3)])
        proofs, runs = self.run_log(log + ["predict z 6"])
        expr, = runs[-1][0]["programs"]
        for x in range(10):
            self.assertEqual(program.evaluate(expr, x), pool[12 if x in group else 16](x))
        operator, = proofs[-1]["stages"][0]["operators"]
        operator["selected"] = 16
        with self.assertRaises(ValueError):
            recipes.replay(proofs[-1], proofs)


if __name__ == "__main__":
    unittest.main()
