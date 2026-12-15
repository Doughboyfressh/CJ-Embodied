"""Check both Terra targets against independent physical expectations."""

from itertools import product
from pathlib import Path
import sys
import unittest

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cj import runtime


def sample(scene, bias, x, y, tick, drive):
    request = bytes((scene, bias, x, y, tick, drive))
    return runtime.run("terra", request, backend="check")


class TerraTests(unittest.TestCase):
    def test_grip_follows_drive_independently_of_gap_and_time(self):
        # Hold every other field fixed while moving through the load boundary.
        # Include drives a normal gripper would never produce at these ticks.
        for x, tick, bias, load in product((1, 4), (1, 14), range(6), range(1, 5)):
            for drive in (0, bias + load - 1, bias + load, 13):
                with self.subTest(x=x, tick=tick, bias=bias, load=load, drive=drive):
                    expected = int(drive - bias >= load)
                    self.assertEqual(sample(0, bias, x, load, tick, drive), bytes([expected]))

    def test_transition_and_persistence_with_normal_drive(self):
        # CJ's normal gripper and the lamp have matching transition times.
        for scene in (0, 1):
            for bias, x, y in ((0, 1, 1), (0, 4, 1), (2, 1, 3), (3, 4, 2), (5, 4, 4)):
                for tick in range(1, 15):
                    with self.subTest(scene=scene, bias=bias, x=x, y=y, tick=tick):
                        expected = int(tick >= x + y + bias)
                        drive = max(0, tick - x)
                        self.assertEqual(sample(scene, bias, x, y, tick, drive),
                                         bytes([expected]))

    def test_lamp_and_controls_ignore_drive(self):
        for tick, y, drive in product((1, 8, 9, 14), (1, 4), (0, 13)):
            for scene, reading in ((1, int(tick >= 9 + y)), (2, 1),
                                   (3, 0), (4, int(tick >= 9))):
                with self.subTest(scene=scene, tick=tick, y=y, drive=drive):
                    self.assertEqual(sample(scene, 5, 4, y, tick, drive), bytes([reading]))
        self.assertEqual(sample(4, 0, 1, 4, 1, 0), b"\x01")

    def test_rejects_incomplete_extra_and_out_of_range_fields(self):
        valid = bytes((0, 0, 1, 1, 1, 0))
        invalid = [b"", valid[:-1], valid + b"\0"]
        for pos, value in ((0, 5), (1, 6), (2, 0), (2, 5), (3, 0), (3, 5),
                           (4, 0), (4, 15), (5, 14), (0, 255), (5, 255)):
            invalid.append(valid[:pos] + bytes([value]) + valid[pos + 1:])
        for payload in invalid:
            for backend in ("fabric", "native"):
                with self.subTest(payload=payload, backend=backend):
                    with self.assertRaisesRegex(RuntimeError, "Terra"):
                        runtime.run("terra", payload, backend=backend)


if __name__ == "__main__":
    unittest.main()
