"""Check both Terra targets against independent timing expectations."""

from pathlib import Path
import sys
import unittest

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cj import runtime


def sample(scene, bias, x, y, idle, tick):
    request = bytes((scene, bias, x, y, idle, tick))
    return runtime.run("terra", request, backend="check")


class TerraTests(unittest.TestCase):
    def test_transition_and_persistence(self):
        # Both mechanisms must cross the same threshold despite their
        # different internal dynamics, including at the limits of the range.
        for scene in (0, 1):
            for bias, x, y in ((0, 1, 1), (0, 4, 1), (2, 1, 3), (3, 4, 2), (5, 4, 4)):
                for tick in range(1, 15):
                    with self.subTest(scene=scene, bias=bias, x=x, y=y, tick=tick):
                        expected = int(tick >= x + y + bias)
                        self.assertEqual(sample(scene, bias, x, y, 0, tick),
                                         bytes((expected, tick + 2)))

    def test_only_post_trigger_time_can_change_the_reading(self):
        # Equal total time, different time since the trigger.
        for scene in (0, 1):
            self.assertEqual(sample(scene, 1, 2, 3, 0, 6), bytes((1, 8)))
            self.assertEqual(sample(scene, 1, 2, 3, 1, 5), bytes((0, 8)))
            self.assertEqual(sample(scene, 1, 2, 3, 4, 6), bytes((1, 12)))

    def test_instant_broken_and_single_input_controls(self):
        for tick in (1, 8, 9, 14):
            for y in (1, 4):
                for scene, reading in ((2, 1), (3, 0), (4, int(tick >= 9))):
                    self.assertEqual(sample(scene, 5, 4, y, 4, tick),
                                     bytes((reading, tick + 6)))
        self.assertEqual(sample(4, 0, 1, 4, 0, 1), bytes((1, 3)))

    def test_rejects_incomplete_extra_and_out_of_range_fields(self):
        valid = bytes((0, 0, 1, 1, 0, 1))
        invalid = [b"", valid[:-1], valid + b"\0"]
        for pos, value in ((0, 5), (1, 6), (2, 0), (2, 5), (3, 0), (3, 5),
                           (4, 5), (5, 0), (5, 15), (0, 255)):
            invalid.append(valid[:pos] + bytes([value]) + valid[pos + 1:])
        for payload in invalid:
            for backend in ("fabric", "native"):
                with self.subTest(payload=payload, backend=backend):
                    with self.assertRaisesRegex(RuntimeError, "Terra"):
                        runtime.run("terra", payload, backend=backend)


if __name__ == "__main__":
    unittest.main()
