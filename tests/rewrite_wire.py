"""Check cross-subject sequence evidence at the verified replay boundary."""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cj import engine, store


def series(name, count):
    return [f"teach {name} {i} {i % 3}" for i in range(count)]


def ask(commands, x):
    return engine.run(commands, query=f"target {x}", consult=True)[-1]


class RewriteWire(unittest.TestCase):
    sources = series("zeta", 60) + series("alpha", 60)

    def test_collect_all_other_subjects_without_resolving_disagreements(self):
        log = (series("zeta", 60) + series("iris", 60) + series("alpha", 60)[::-1]
               + series("target", 16) + [
                   "teach alpha 10 9999", "teach zeta 59 2", "correct 1 99", "correct 199 8",
                   "catalog alpha v3", "trace alpha 11 4", "correct 202 5", "teach beta 10 15",
                   "teach iris 123 88", "marble sinks", "recover",
               ])
        study = engine.run(log, study="target", native=True)[-1]
        self.assertEqual(list(study["sources"]), ["alpha", "iris", "zeta"])
        alpha = [[180 - i, i, i % 3] for i in range(60)]
        alpha.insert(11, [197, 10, 9999])  # contradictory duplicate
        iris = [[61 + i, i, i % 3] for i in range(60)] + [[205, 123, 88]]
        zeta = [[i + 1, i, i % 3] for i in range(60)] + [[198, 59, 2]]
        zeta[0] = [200, 0, 8]
        self.assertEqual(study, dict(subject="target", sources=dict(alpha=alpha, iris=iris, zeta=zeta),
                                     observations=[[181 + i, i, i % 3] for i in range(16)]))
        self.assertEqual(ask(log, 16), study)

    def test_only_distinct_active_final_coordinates_fill_a_source_gap(self):
        log = self.sources + series("target", 16)
        original = ask(log, 16)
        self.assertIn("sources", original)
        missing = log + ["withdraw 69", "teach alpha 60 1", "teach alpha 7 1",
                         "catalog alpha v3", "trace alpha 8 2", "correct 141 9"]
        self.assertEqual(ask(missing, 16), {})
        self.assertNotIn("sources", engine.run(missing, study="target")[-1])
        restored = ask(missing + ["teach alpha 8 2"], 16)
        self.assertEqual(restored["observations"], original["observations"])
        self.assertEqual([row for row in restored["sources"]["alpha"] if row[1] == 8], [[143, 8, 2]])

    def test_short_prefixes_require_two_other_subjects(self):
        short = self.sources + series("target", 15) + ["teach target 2 2", "teach target 17 2"]
        self.assertNotIn("sources", engine.run(short, study="target")[-1])
        for x in (15, 16, 17):
            self.assertEqual(ask(short, x), {})
        single = series("alpha", 60)
        for x in (16, 47):
            self.assertEqual(ask(single + series("target", x), x), {})
            self.assertIn("sources", ask(self.sources + series("target", x), x))
        for x in (48, 60):
            # A complete target cannot count itself as a second source.
            log = single + series("target", x)
            expected = dict(subject="target", observations=[[61 + i, i, i % 3] for i in range(x)])
            self.assertEqual(ask(log, x), expected)
            self.assertEqual(engine.run(log, study="target")[-1], expected)
            self.assertIn("sources", ask(self.sources + series("target", x), x))

    def test_only_a_stage_at_the_next_input_consults_even_if_already_answered(self):
        log = self.sources + series("target", 16)
        for query in ("cube", "target 15", "target 17", "target/alpha 16"):
            self.assertEqual(engine.run(log, query=query, consult=True)[-1], {})
        values = self.sources + [f"teach target {i} {2 * i + 1}" for i in range(16)]
        proof, advice = engine.run(values, query="target 16", consult=True)[-2:]
        self.assertTrue(proof["answer"])
        self.assertEqual(advice, engine.run(values, study="target")[-1])
        self.assertIn("sources", advice)

    def test_study_ask_and_saved_reviews_share_one_replay_each(self):
        log = self.sources + series("target", 16) + ["predict target 16"]
        proofs = engine.run(log)
        expected = engine.run(log, study="target")[-1]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "profile"
            profile = store.resolve(path, "init").profile
            events = [dict(id=f"{profile}:{i}", command=command, state=proofs[i], op=str(i), at=None)
                      for i, command in enumerate(log, 1)]
            raw = store._encode(dict(profile=profile, events=events))
            path.write_bytes(raw)
            ref = events[-1]["id"]
            for action, args in (("study", ["target"]), ("ask", ["target", "16"]),
                                 ("ask", [ref]), ("explain", [ref]), ("recall", [ref])):
                with patch.object(engine, "_both", wraps=engine._both) as replay:
                    view = store.resolve(path, action, args)
                # One journal replay. The same locked call also verifies
                # selected programs on native Origin and Fabric.
                modes = [call.args[0][0] for call in replay.call_args_list]
                self.assertEqual(modes.count("--engine"), 1)
                self.assertEqual(modes[0], "--engine")
                self.assertIn("--rewrite", modes)
                self.assertEqual(view.decision, proofs.current.decision)
                self.assertEqual(view.details if action == "study" else view.consultation, expected)
                self.assertEqual(view.state, proofs[-1])
                self.assertEqual(path.read_bytes(), raw)
            # An intact target receipt cannot excuse a forged source receipt.
            events[0]["state"]["ticks"] += 1
            path.write_bytes(store._encode(dict(profile=profile, events=events)))
            with self.assertRaisesRegex(ValueError, "stored proof differs"):
                store.resolve(path, "ask", ["target", "16"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
