"""Check that both runtimes rebuild operations from scratch and can refuse them."""

import itertools
import random
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cj import engine, study, study_primitives


def measurements(series):
    return [[i + 1, i, value] for i, value in enumerate(series)]


class StudyOrigin(unittest.TestCase):
    example = list(map(int, "101010101110010000111011101001111111111011011001"))

    def test_verified_operations_are_independent_of_the_host_tables(self):
        report = study.review(measurements(self.example), native=True)
        self.assertEqual((report["status"], report["forecast"]), ("supported", 1))
        self.assertEqual(report["model"]["features"], [5, 10, 22, 4, 4])
        calls = []

        def execute(argv, data=b""):
            if "--examine" in argv:
                calls.append((argv, data))
            return original(argv, data)

        original = engine._execute
        with patch.object(engine, "_execute", side_effect=execute):
            study._verify(self.example, report, {}, False)
        self.assertEqual(len(calls), 2)
        for argv, data in calls:
            self.assertEqual(argv[-1], "--examine")
            self.assertEqual(list(map(int, data.splitlines())),
                             [48, 5, *self.example, 8, 10, 1, 2, 7, *([0] * 12)])
        # Alter a cell and the recorded status separately. Neither claim
        # can survive the independent program and score reconstruction.
        for key, value in (("copy_lag", 99), ("forecast", 0), ("status", "retired")):
            with self.assertRaisesRegex(ValueError, "disagree"):
                study._verify(self.example, {**report, key: value}, {}, False)
        report["model"]["program"][0][0][-1] += 1
        with self.assertRaisesRegex(ValueError, "disagree"):
            study._verify(self.example, report, {}, True)

    def test_disagreement_and_extra_claims_fail_closed(self):
        answers = []
        original = engine._execute

        def wrong(argv, data=b""):
            result = original(argv, data)
            if "--examine" not in argv:
                return result
            answers.append(result)
            return result + b"extra\n" if len(answers) == 1 else result

        with patch.object(engine, "_execute", side_effect=wrong):
            with self.assertRaisesRegex(ValueError, "disagree"):
                study.review(measurements(self.example))
        self.assertEqual(answers[0], answers[1])
        with patch.object(engine, "_both", return_value=answers[0] + b"extra\n"):
            with self.assertRaisesRegex(ValueError, "disagree"):
                study.review(measurements(self.example))

    def test_alphabet_changes_preserve_deductions_after_a_real_journal_replay(self):
        series = [9999 if value else 17 for value in self.example]
        positions = random.Random(29).sample(range(48), 48)
        commands = [f"teach seq {i} {series[i]}" for i in positions]
        obs = engine.run(commands, study="seq")[-1]["observations"]
        self.assertEqual([row[2] for row in obs], series)
        report = study.review(obs)
        initial = study.review(measurements(self.example))
        for key in ("criterion", "accepted", "orders", "survivors", "status"):
            self.assertEqual(report[key], initial[key])
        self.assertEqual(report["model"]["program"][:-1], [
            [[s, 9999 if x else 17, y] for s, x, y in op]
            for op in initial["model"]["program"][:-1]])
        self.assertEqual(report["forecast"], 9999)
        self.assertEqual(report["model"]["witnesses"], initial["model"]["witnesses"])

    def test_largest_window_and_alternative_factorizations(self):
        rng = random.Random(89)
        series = [rng.randrange(2) for _ in range(12)]
        while len(series) < 256:
            series.append(series[-2] ^ series[-3] ^ series[-7] ^ series[-11] ^ series[-12])
        journal = [f"teach a {i} {x}" for i, x in enumerate(series)]
        obs = engine.run(journal, study="a")[-1]["observations"]
        self.assertEqual(len(obs), 256)
        report = study.review(obs)
        self.assertEqual(report["end"], 240)
        self.assertEqual(len(report["trials"]), 16)
        for order in itertools.islice(itertools.permutations([2, 3, 7, 11, 12]), 0, 120, 23):
            program = study_primitives.fit(series[:240], order)
            model = dict(order=order, program=program)
            direct = study._trial(series, model, 240)
            study._verify(series, dict(direct, model=model), {}, False)

    def test_invalid_input_cannot_supply_a_program(self):
        for order in ([], [0], [13], [1, 1], [1, 2, 3, 4, 5, 6]):
            payload = "".join(f"{v}\n" for v in [48, len(order), *self.example, *order, *([0] * 12)])
            with self.assertRaises(ValueError):
                engine._both(["--examine"], payload.encode(), False)


if __name__ == "__main__":
    unittest.main()
