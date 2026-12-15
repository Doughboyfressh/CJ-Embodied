"""Black-box checks of motor dynamics, observation boundaries and replay."""

import json
import sys
import unittest
from dataclasses import FrozenInstanceError, replace
from itertools import permutations, product
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cj import terra


class TerraTests(unittest.TestCase):
    def test_seeded_layout_and_immutable_replay(self):
        layouts = set()
        for seed in range(100):
            w = terra.new(seed)
            self.assertEqual(w, terra.new(seed))
            self.assertEqual(w.wiring, "abcd")
            self.assertEqual(len({w.hand, w.parcel, w.dock}), 3)
            self.assertTrue(all(0 < v < 8 for p in (w.hand, w.parcel, w.dock) for v in p))
            layouts.add((w.hand, w.parcel, w.dock))
        self.assertGreater(len(layouts), 90)
        original = terra.new(hand=[1, 1], parcel=[2, 1], dock=[2, 2])
        with self.assertRaises(FrozenInstanceError):
            original.energy = 0
        data = terra.pack(original)
        data["hand"][0] = 6
        self.assertEqual(original.hand, (1, 1))
        world = original
        for action in ("grip", "b", "grip", "d", "open", "a", "rest"):
            restored = terra.unpack(json.loads(json.dumps(terra.pack(world))))
            self.assertEqual(restored, world)
            world = terra.step(world, action)
            self.assertEqual(terra.step(restored, action), world)
        self.assertTrue(world.placed)
        self.assertFalse(original.held or original.placed)

    def test_every_wiring_is_hidden_until_motion_and_moves_one_cell(self):
        expected = {"a": (3, 4), "b": (5, 4), "c": (4, 3), "d": (4, 5)}
        body = terra.new(4, hand=(4, 4))
        view = terra.sense(body)
        self.assertEqual(set(view), {"ox", "oy", "gx", "gy", "held", "placed", "contact",
                                     "energy", "bump", "tone", "pressure", "hx", "hy",
                                     "left", "right", "vertical"})
        self.assertTrue(all(type(value) is int for value in view.values()))
        for wiring in permutations("abcd"):
            world = terra.new(4, hand=(4, 4), wiring=wiring)
            self.assertEqual(terra.sense(world), view)
            for motor, direction in zip("abcd", wiring):
                moved = terra.step(world, motor)
                self.assertEqual(moved.hand, expected[direction])
                self.assertEqual((moved.parcel, moved.dock), (body.parcel, body.dock))
                self.assertEqual(moved.energy, body.energy - 1)
                self.assertFalse(moved.bump)

    def test_stereo_geometry_and_translation(self):
        for x, y in product(range(9), repeat=2):
            world = terra.new(hand=(4, 4), parcel=(x, y), dock=(2, 7))
            obs = terra.sense(world)
            self.assertEqual((obs["ox"], obs["oy"]), (x - 4, y - 4))
            self.assertEqual((obs["gx"], obs["gy"]), (-2, 3))
            self.assertEqual(obs["left"] - obs["right"], 6)
            self.assertEqual(obs["vertical"], (y - 4) * 3)
        a = terra.sense(terra.new(hand=(2, 2), parcel=(3, 1), dock=(6, 4)))
        b = terra.sense(terra.new(hand=(3, 5), parcel=(4, 4), dock=(7, 7)))
        for channel in a.keys() - {"hx", "hy"}:
            self.assertEqual(a[channel], b[channel], channel)

    def test_four_direction_carry_requires_contact_and_release(self):
        world = terra.new(hand=(1, 1), parcel=(7, 7), dock=(2, 2))
        miss = terra.step(world, "grip")
        self.assertFalse(miss.held)
        self.assertEqual(terra.sense(miss)["pressure"], 0)
        for action in "bbbbbbdddddd":
            world = terra.step(world, action)
            self.assertEqual(world.parcel, (7, 7))
        touched = terra.sense(world)
        self.assertEqual((touched["contact"], touched["held"], touched["pressure"]), (1, 0, 1))
        world = terra.step(world, "grip")
        carried = terra.sense(world)
        self.assertNotEqual(carried["tone"], miss.tone)
        self.assertEqual(carried["pressure"], 2)
        self.assertEqual(carried["left"] - carried["right"], 8)
        for action in "aaaaaccccc":
            world = terra.step(world, action)
            self.assertEqual(world.parcel, world.hand)
            self.assertEqual(terra.sense(world)["contact"], 1)
            self.assertFalse(world.placed)
        self.assertEqual(world.parcel, world.dock)
        world = terra.step(world, "open")
        self.assertTrue(world.placed)
        self.assertEqual(world.energy, terra.CAPACITY - 34)
        self.assertFalse(world.held)
        self.assertTrue(terra.step(world, "b").placed)
        self.assertFalse(terra.step(world, "grip").placed)

    def test_boundary_force_fatigue_and_recovery(self):
        for pos, motor in [((0, 2), "a"), ((8, 5), "b"), ((2, 0), "c"), ((3, 8), "d")]:
            world = terra.new(hand=pos, parcel=pos)
            bumped = terra.step(world, motor)
            self.assertEqual(bumped.hand, pos)
            self.assertTrue(bumped.bump)
            self.assertGreater(terra.sense(bumped)["pressure"], terra.sense(world)["pressure"])
            self.assertFalse(terra.step(bumped, "rest").bump)
        world = terra.new(hand=(3, 4), parcel=(3, 4))
        for _ in range(93):
            world = terra.step(world, "open")
        world = terra.step(world, "grip")
        self.assertEqual(world.energy, 2)
        world = terra.step(world, "b")
        self.assertEqual(world.energy, 0)
        for action in ("b", "open"):
            tired = terra.step(world, action)
            self.assertEqual((tired.hand, tired.parcel), ((4, 4), (4, 4)))
            self.assertTrue(tired.held)
            self.assertNotEqual(tired.tone, world.tone)
            self.assertEqual(terra.unpack(terra.pack(tired)), tired)
        rested = terra.step(tired, "rest")
        self.assertEqual(rested.energy, 8)
        self.assertEqual(terra.step(rested, "d").parcel, (4, 5))
        for _ in range(20):
            rested = terra.step(rested, "rest")
        self.assertEqual(rested.energy, terra.CAPACITY)

    def test_invalid_inputs_and_impossible_checkpoints(self):
        w = terra.new(hand=(4, 4), parcel=(4, 5), dock=(8, 8))
        for changes in (dict(hand=[-1, 2]), dict(dock=(3, 9)), dict(parcel=(False, 4)),
                        dict(seed="1"), dict(wiring="aaaa"), dict(wiring=["ab", "cd"])):
            with self.assertRaises(ValueError):
                terra.new(**changes)
        for action in (None, 1, "move", "ab", ""):
            with self.assertRaises(ValueError):
                terra.step(w, action)
        for changes in (dict(held=True), dict(held=1), dict(energy=1.0), dict(energy=-1),
                        dict(wiring="dcba!"), dict(energy=97), dict(tone=True),
                        dict(tone=-1), dict(tone=4), dict(tone=5), dict(parcel=[3, True]),
                        dict(extra=0), dict(hand=[3]), dict(dock=(1, 2))):
            with self.assertRaises(ValueError):
                terra.unpack(dict(terra.pack(w), **changes))
        with self.assertRaises(ValueError):
            replace(w, hand=[4, 4])
        with self.assertRaises(ValueError):
            terra.unpack({})


if __name__ == "__main__":
    unittest.main()
