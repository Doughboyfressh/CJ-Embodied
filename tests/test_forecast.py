"""Forecast from measured points with a frozen design and separate validation."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cj.mind import forecast


class ForecastTests(unittest.TestCase):
    def test_steady_change_survives_sequence_threshold(self):
        for n in (3, 95, 96, 128):
            for slope in (-3, 0, 1):
                with self.subTest(n=n, slope=slope):
                    answer, cases = forecast([(i, 7 + i * slope) for i in range(n)])
                    self.assertEqual(answer["value"], 7 + n * slope)
                    self.assertEqual(answer["validation"], 1 if n < 96 else n - 72)
                    self.assertEqual(cases, [((((), slope),), (), slope)] * (answer["validation"] + 1))

    def test_holdout_can_veto_but_cannot_change_representation(self):
        points = [(i, 2 * i - 5) for i in range(96)]
        for index in (72, 95):
            changed = points.copy()
            changed[index] = index, -1000
            answer, cases = forecast(changed)
            self.assertEqual(answer, dict(input=96, value=None, status="withheld",
                                          terms=[], validation=24))
            self.assertEqual(cases, [])

    def test_transfer_uses_recipient_measurements_for_change_and_origin(self):
        source = [(i, 5 * i + 17) for i in range(96)]
        recipient = [(i, 60 - 2 * i) for i in range(48)]
        answer, cases = forecast(recipient, donor=source)
        self.assertEqual(answer["value"], -36)
        self.assertEqual([vote for _, _, vote in cases], [5] * 25 + [-2] * 13)
        # An unrelated but learnable recurrence cannot rescue this projection.
        unrelated = [(i, i.bit_count() % 2) for i in range(96)]
        self.assertIsNotNone(forecast(unrelated)[0]["value"])
        self.assertIsNone(forecast(unrelated, donor=source)[0]["value"])

    def test_transfer_of_lagged_expression_still_checks_both_suffixes(self):
        source = [(i, i.bit_count() % 2) for i in range(96)]
        fresh = [(i, 70 + 9 * v) for i, v in source[:48]]
        self.assertIsNone(forecast(fresh)[0]["value"])
        answer, _ = forecast(fresh, donor=source)
        self.assertEqual(answer["terms"], ["mod2", "quotient2"])
        self.assertEqual(answer["value"], 70 + 9 * source[48][1])
        self.assertEqual(answer["validation"], 12)
        self.assertIsNone(forecast(fresh[:-1] + [(47, 999)], donor=source)[0]["value"])
        with self.assertRaises(ValueError):
            forecast(fresh, donor=source[:-1] + [(95, 999)])

    def test_invalid_measurements_never_authorize_extrapolation(self):
        sparse = [(1, 19), (4, 13), (7, 7)]
        self.assertEqual(forecast(sparse, 9)[0]["value"], 3)
        for points in (sparse[:2], sparse + [(7, 5)], sparse + [(9, 6)],
                       sparse + [(8, True)], sparse[::-1]):
            with self.assertRaises(ValueError):
                forecast(points, 10)
        with self.assertRaises(ValueError):
            forecast(sparse, 4)
        source = [(i, i) for i in range(96)]
        for target, donor in ((sparse, source), (source[:47], source),
                              (source[:48], source[:95]), (source, [])):
            with self.assertRaises(ValueError):
                forecast(target, donor=donor)


if __name__ == "__main__":
    unittest.main()
