"""Regression checks for both helpful and misleading grip experience."""

from pathlib import Path
import sys
import unittest

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cj.life import State, trial

if __package__:
    from .transfer import evaluate, measure
else:
    from transfer import evaluate, measure


class TransferTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = evaluate(backend="check")
        cls.scenes = cls.report["scenes"]

    def test_held_out_trial_checks_preview_and_scorer_without_teaching_source(self):
        source = State(backend="check")
        source.apply(trial("grip", 1, 1, tick=2, bias=0))
        before = source.status()
        choice = source.decide(2, 2, idle=2, tick=4)
        request = trial("lamp", 2, 2, idle=2, tick=4, bias=0)
        self.assertEqual(measure(source, request, choice, first=4), (1, 8))
        with self.assertRaisesRegex(ValueError, "frozen decision"):
            measure(source, request, dict(choice, evidence=[]), first=4)
        with self.assertRaisesRegex(ValueError, "independent scorer"):
            measure(source, request, choice, first=5)
        self.assertEqual(source.status(), before)
        self.assertEqual(source.decide(2, 2, idle=2, tick=4), choice)

    def test_frozen_grip_rule_beats_cold_sampling_on_lamp(self):
        lamp = self.scenes["lamp"]
        self.assertEqual(lamp["trained"]["hits"], 24)
        self.assertEqual(lamp["trained"]["wrong_onset"], 0)
        self.assertEqual(lamp["cold"]["hits"], 4)
        self.assertEqual((lamp["gained_vs_cold"], lamp["lost_vs_cold"]), (20, 0))
        # Waiting until the deadline guarantees light but misses every onset.
        self.assertEqual(lamp["fixed_14"]["positive_samples"], 24)
        self.assertEqual(lamp["fixed_14"]["hits"], 0)
        for policy in ("fixed_1", "fixed_14"):
            self.assertEqual(set(lamp[policy]), {"hits", "positive_samples", "energy"})

    def test_negative_transfer_and_false_confidence_remain_visible(self):
        for name in ("bypass", "instant", "broken"):
            self.assertEqual(self.scenes[name]["trained"]["wrong_onset"], 24)
            self.assertEqual(self.scenes[name]["trained"]["hits"], 0)
        self.assertEqual(self.scenes["bypass"]["lost_vs_cold"], 2)
        self.assertEqual(self.scenes["instant"]["fixed_1"]["hits"], 24)
        self.assertEqual(self.scenes["broken"]["trained"]["positive_samples"], 0)

    def test_paired_probe_detects_mismatches_but_costs_another_trial(self):
        diagnostic = self.report["paired"]
        self.assertEqual(diagnostic["samples_per_case"], 2)
        for name, pair in diagnostic["scenes"].items():
            expected = (24, 0) if name == "lamp" else (0, 24)
            self.assertEqual((pair["compatible"], pair["contradicted"]), expected)
            # Every probe is one tick earlier than the original measurement.
            self.assertEqual(pair["energy"], 300 + 300 - 24)
        self.assertEqual(self.report["samples_per_policy_per_case"], 1)

    def test_training_and_test_costs_are_separate(self):
        self.assertEqual(self.report["training"], {"grip_samples": 72, "energy": 591})
        for scene in self.scenes.values():
            self.assertEqual(scene["cases"], 24)
            self.assertEqual(scene["cold"]["unresolved"], 24)
            self.assertEqual(scene["trained"]["unresolved"], 0)
            for policy, cost in (("trained", 300), ("cold", 294),
                                 ("fixed_1", 120), ("fixed_14", 432)):
                self.assertEqual(scene[policy]["energy"], cost)


if __name__ == "__main__":
    unittest.main()
