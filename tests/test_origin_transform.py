"""Cross-runtime evidence checks for learned projections."""

import os
import random
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cj import fabric


class OriginTransform(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.backends = fabric._executables()

    def test_signed_bounds_empty_keys_and_unseen_inputs(self):
        lo, hi = -(2**31), 2**31 - 1
        rows = [([hi, 0, lo], hi), ([lo, 0, hi], lo), ([hi, 0, lo], hi)]
        fabric.verify([(rows, [hi, 0, lo], hi), ([], [], None),
                       (rows, [lo, 0, hi], lo), (rows, [hi, 0, hi], None),
                       ([([], -1)] * 2, [], -1), ([([3], 0)], [3], 0)])
        with self.assertRaisesRegex(ValueError, "disagrees"):
            fabric.verify([(rows, [lo, 0, hi], None)])
        with self.assertRaisesRegex(ValueError, "disagrees"):
            fabric.verify([([], [], 0)])

    def test_conflict_anywhere_rejects_the_entire_batch(self):
        conflicted = [([8], 1), ([0], 7), ([-1], 0), ([8], 3)]
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            fabric.verify([([([3], 0)], [3], 0), (conflicted, [0], 7)])
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            fabric.verify([([([], 1), ([], 0)], [], None)])

    def test_only_examples_and_queries_are_transmitted(self):
        rows = [([1, 2], 55), ([3, 0], -94)]
        known, = fabric._batches([(rows, [1, 2], 55)])
        wrong, = fabric._batches([(rows, [1, 2], -1)])
        self.assertEqual(known[0], wrong[0])
        self.assertNotEqual(known[1], wrong[1])

    def test_unsorted_input_and_repeated_queries(self):
        rng = random.Random(411)
        cases = []
        for width in range(4):
            def key():
                return tuple(rng.randrange(-4, 5) for _ in range(width))

            cells = {key(): rng.randrange(-1000000, 1000001) for _ in range(128)}
            rows = list(cells.items()) * 2
            rng.shuffle(rows)
            for _ in range(64):
                x = key()
                cases.append((rows, x, cells.get(x)))
        rng.shuffle(cases)
        fabric.verify(cases)

    def test_bad_dimensions_and_types(self):
        for case in [([], [0] * 4, None), ([([0], 1)], [], 1), ([([], 0)] * 4097, [], 0),
                     ([], [True], None), ([], [-(2**31) - 1], None),
                     ([], [], False), ([], [], 2**31), ([([], 1.0)], [], 1)]:
            with self.assertRaises(ValueError):
                fabric.verify([case])

    def test_frame_limits_and_batch_boundaries(self):
        rows = [([i, -i, i], i) for i in range(4096)]
        another = [([i, -i, i], -i) for i in range(4096)]
        cases = [(rows, [10, -10, 10], 10), (another, [10, -10, 10], -10)]
        self.assertEqual(len(list(fabric._batches(cases))), 2)
        fabric.verify(cases)
        fabric.verify([([([], -2)], [], -2)] * 4097)

    def test_runtime_rejects_malformed_frames_independently(self):
        for words in [[], [0], [1, 4, 0, 1], [1, -1, 0, 1], [1, 0, -1, 1],
                      [1, 0, 0, 4097], [1, 0, 0, 1, 0], [1, 3, 2, 1, 1],
                      [1, 1, 2, 1, 4, 5, 2, 6, 2], [1, 1, 0, 2, 4, 3],
                      [1, 1, 2, 1, 2, 0, 2, 1, 3]]:
            packet = struct.pack(f"<{len(words)}i", *words)
            for command in self.backends:
                result = subprocess.run(command, input=packet, capture_output=True, timeout=10)
                self.assertEqual(result.returncode, 1, (command, words))
                self.assertTrue(result.stderr)

    def test_backend_mismatch_and_failure_are_fatal(self):
        cases = [([([], 7)], [], 7)]
        with patch.object(fabric, "_run", side_effect=[b"7\n", b"?\n"]):
            with self.assertRaisesRegex(ValueError, "Fabric disagree"):
                fabric.verify(cases)
        with patch.dict(os.environ, FABRIC_FUEL="0"):
            with self.assertRaisesRegex(ValueError, "fuel exhausted"):
                fabric.verify(cases)

    def test_failed_guest_build_cannot_publish_a_native_only_cache(self):
        with tempfile.TemporaryDirectory() as build:
            with patch.object(fabric, "_BUILD", Path(build)):
                with patch.object(fabric, "_run", side_effect=[b"", ValueError("guest build failed")]):
                    with self.assertRaisesRegex(ValueError, "guest build failed"):
                        fabric.verify([([([], 7)], [], 7)])
            self.assertFalse(any(Path(build).glob("transform-*")))


if __name__ == "__main__":
    unittest.main()
