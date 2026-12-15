"""Exercise the learner through observations, with Terra outside the decision loop."""

import sys
import unittest
from dataclasses import replace
from itertools import permutations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cj import terra
from cj.mind import Mind


class MindTests(unittest.TestCase):
    def episode(self, world, frames):
        start = len(frames)
        for _ in range(64):
            before = terra.sense(world)
            decision = Mind(terra.ACTIONS, frames).decide(before)
            if before["placed"]:
                self.assertIsNone(decision["action"])
                self.assertEqual(decision["plan"], [])
                return frames[start:]
            self.assertIn(decision["action"], terra.ACTIONS, decision["reason"])
            self.assertEqual(decision["plan"][0], decision["action"])
            self.assertTrue(all(1 <= ref <= len(frames) for ref in decision["evidence"]))
            world = terra.step(world, decision["action"])
            frames.append(dict(seq=len(frames) + 1, before=before,
                               after=terra.sense(world), **decision))
        self.fail(f"Did not place parcel in 64 ticks from {frames[start]['before']}")

    def test_all_wirings_learn_then_take_shortest_route_on_fresh_layout(self):
        for wiring in permutations("abcd"):
            with self.subTest(wiring="".join(wiring)):
                frames = []
                cold = self.episode(terra.new(28, wiring=wiring), frames)
                self.assertFalse(cold[0]["review"]["active"])
                self.assertFalse(cold[0]["predicted"])
                warm = self.episode(terra.new(6, wiring=wiring), frames)
                first = warm[0]
                self.assertTrue(first["review"]["active"])
                self.assertLess(first["review"]["probes"], first["review"]["baseline"])
                self.assertTrue(first["evidence"])
                # Two unobstructed legs, one pickup and one release.
                obs = first["before"]
                shortest = sum(abs(obs["o" + k]) + abs(obs["g" + k] - obs["o" + k])
                               for k in "xy") + 2
                self.assertEqual(len(warm), shortest)
                self.assertLess(sum(f["probes"] for f in warm), sum(f["probes"] for f in cold))
                for f in warm:
                    for key in ("hx", "hy"):
                        self.assertEqual(f["predicted"][key], f["after"][key])

    def test_cold_start_in_corner_retries_blocked_motor_from_another_position(self):
        for hand, wiring in [((0, 0), "acbd"), ((8, 8), "bdca")]:
            with self.subTest(hand=hand):
                world = terra.new(hand=hand, parcel=(2, 6), dock=(6, 2), wiring=wiring)
                frames = self.episode(world, [])
                blocked = frames[0]
                self.assertEqual(blocked["after"]["bump"], 1)
                self.assertNotEqual(frames[1]["action"], blocked["action"])
                self.assertIn(blocked["seq"], frames[1]["evidence"])
                self.assertTrue(any(f["action"] == blocked["action"] and not f["after"]["bump"]
                                    for f in frames[1:]))

    def test_contact_and_fatigue_require_a_real_pickup_and_release(self):
        world = terra.new(hand=(4, 4), parcel=(4, 4), dock=(8, 8), wiring="dcba")
        frames = self.episode(replace(world, energy=0), [])
        self.assertEqual(frames[0]["action"], "rest")
        self.assertTrue(any(f["action"] == "rest" and f["before"]["held"] for f in frames))
        for f in frames:
            if f["after"]["held"] and not f["before"]["held"]:
                self.assertEqual(f["before"]["contact"], 1)
            if f["before"]["energy"] < 2:
                self.assertEqual(f["action"], "rest")
        self.assertEqual(frames[-1]["before"]["held"], 1)
        self.assertEqual(frames[-1]["after"]["held"], 0)
        self.assertEqual(frames[-1]["after"]["placed"], 1)

    def test_reopening_completed_task_does_not_erase_learned_release(self):
        world = terra.new(28)
        frames = []
        for f in self.episode(world, frames):
            world = terra.step(world, f["action"])
        # Pick up the delivered parcel, drop it elsewhere, then try the empty dock.
        for command in ("grip", "b", "open", "a", "grip"):
            before = terra.sense(world)
            decision = Mind(terra.ACTIONS, frames).decide(before, action=command)
            world = terra.step(world, decision["action"])
            frames.append(dict(seq=len(frames) + 1, before=before,
                               after=terra.sense(world), **decision))
        self.assertFalse(world.held or world.placed)
        warm = self.episode(terra.new(6), frames)
        self.assertEqual(warm[-1]["action"], "open")
        self.assertEqual(warm[-1]["predicted"]["held"], 0)

    def test_word_needs_consistent_demonstrations_of_motion(self):
        frames = self.episode(terra.new(28, wiring="bcda"), [])
        obs = terra.sense(terra.new(6, wiring="bcda"))
        left = next(f for f in frames if f["after"]["hx"] < f["before"]["hx"])
        right = next(f for f in frames if f["after"]["hx"] > f["before"]["hx"])
        labels = [(len(frames) + 1, "saffron", left)]
        d = Mind(terra.ACTIONS, frames, labels).decide(obs, word="saffron")
        self.assertEqual(d["action"], left["action"])
        self.assertEqual(d["predicted"]["hx"], obs["hx"] - 1)
        self.assertIn(labels[0][0], d["evidence"])
        conflict = labels + [(len(frames) + 2, "saffron", right)]
        stationary = [(len(frames) + 1, "saffron", frames[-1])]
        for evidence in ([], conflict, stationary):
            with self.assertRaises(ValueError):
                Mind(terra.ACTIONS, frames, evidence).decide(obs, word="saffron")

        # A contradictory label must leave unrelated demonstrations usable.
        up = next(f for f in frames if f["after"]["hy"] < f["before"]["hy"])
        both = conflict + [(len(frames) + 3, "cobalt", up)]
        model = Mind(terra.ACTIONS, frames, both)
        with self.assertRaises(ValueError):
            model.decide(obs, word="saffron")
        self.assertEqual(model.decide(obs, word="cobalt")["action"], up["action"])


if __name__ == "__main__":
    unittest.main()
