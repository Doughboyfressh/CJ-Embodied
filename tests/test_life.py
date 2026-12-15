"""End-to-end invariants for one embodied history, including cold replay."""

from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cj import continuum, fabric, terra
from cj.life import Session


def move(action=None, word=None):
    return dict(kind="move", action=action, word=word)


class LifeTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "life.json"
        self.session = Session(self.path)
        self.session.commit(dict(kind="birth", seed=0, wiring="bcda"), op="birth")

    def test_restart_preserves_body_predictions_and_reasons(self):
        initial = terra.new(0, wiring="bcda")
        self.session.commit(move())
        world = terra.step(initial, "a")
        before = self.session.read()
        self.assertEqual(before.world, world)
        frame, = before.frames
        self.assertEqual(frame["before"], terra.sense(initial))
        self.assertEqual(frame["after"], terra.sense(world))
        self.assertEqual(frame["predicted"], {})
        raw = self.path.read_bytes()
        decision = before.decide(action="a")
        self.assertEqual(decision["evidence"], [frame["seq"]])
        self.assertEqual(decision["predicted"]["hx"], world.hand[0] + 1)
        restarted = Session(self.path).read()
        self.assertEqual(restarted.world, before.world)
        self.assertEqual(restarted.frames, before.frames)
        self.assertEqual(restarted.decide(action="a"), decision)
        self.assertEqual(raw, self.path.read_bytes())
        self.session.commit(move("a"))
        last = Session(self.path).read().frames[-1]
        self.assertEqual(last["predicted"], decision["predicted"])
        self.assertEqual(last["after"], terra.sense(terra.step(world, "a")))

    def test_retry_never_moves_twice_or_uses_a_stale_revision(self):
        event = self.session.commit(move("a"), op="reach", expected=1)
        self.session.commit(move("c"), expected=2)
        raw = self.path.read_bytes()
        restarted = Session(self.path)
        self.assertEqual(restarted.commit(move("a"), op="reach", expected=1), event)
        with self.assertRaises(ValueError):
            restarted.commit(move("b"), op="reach")
        with self.assertRaises(ValueError):
            restarted.commit(move("a"), op="new", expected=1)
        self.assertEqual(len(restarted.read().frames), 2)
        self.assertEqual(self.path.read_bytes(), raw)

    def test_retraction_and_restoration_change_knowledge_without_moving_the_hand(self):
        ref = self.session.commit(move("a"))["seq"]
        label = self.session.commit(dict(kind="label", ref=ref, word="east"))["seq"]
        state = self.session.read()
        known = state.decide(word="east")
        self.assertEqual(known["action"], "a")
        self.assertEqual(known["evidence"], [ref, label])
        for target in (ref, label):
            self.session.commit(dict(kind="forget", ref=target))
            forgotten = Session(self.path).read()
            self.assertEqual(forgotten.world, state.world)
            with self.assertRaises(ValueError):
                forgotten.decide(word="east")
            motion = forgotten.decide(action="a")
            self.assertEqual(bool(motion["predicted"]), target == label)
            self.session.commit(dict(kind="restore", ref=target))
            restored = Session(self.path).read()
            self.assertEqual(restored.world, state.world)
            self.assertEqual(restored.decide(word="east"), known)

    def test_word_transfers_to_new_scene_with_same_wiring(self):
        ref = self.session.commit(move("a"))["seq"]
        self.session.commit(dict(kind="label", ref=ref, word="east"))
        self.session.commit(dict(kind="scene", seed=3))
        scene = terra.new(3, wiring="bcda")
        self.assertEqual(self.session.read().world, scene)
        Session(self.path).commit(move(word="east"))
        after = self.session.read()
        self.assertEqual(after.world, terra.step(scene, "a"))
        self.assertEqual(after.frames[-1]["action"], "a")
        self.assertEqual(after.frames[-1]["predicted"]["hx"], after.world.hand[0])

    def test_measurements_replay_with_move_and_deliberate_replacement(self):
        self.session.commit(move("a"))
        points = [[0, 1], [1, 3], [2, 5], [3, 7]]
        request = dict(kind="import", subjects=[dict(name="mass", points=points)])
        old = self.session.commit(request)["seq"]
        state = Session(self.path).read()
        raw = self.path.read_bytes()
        forecast = state.forecast("mass")
        self.assertEqual((forecast["input"], forecast["value"], forecast["evidence"]), (4, 9, [old]))
        self.assertEqual(self.path.read_bytes(), raw)
        with self.assertRaises(ValueError):
            self.session.commit(request)
        self.session.commit(dict(kind="forget", ref=old))
        with self.assertRaises(ValueError):
            Session(self.path).read().forecast("mass")
        request["subjects"][0]["points"] = [[0, 4], [1, 8], [2, 12], [3, 16]]
        new = self.session.commit(request)["seq"]
        with self.assertRaises(ValueError):
            self.session.commit(dict(kind="restore", ref=old))
        updated = Session(self.path).read().forecast("mass")
        self.assertEqual((updated["value"], updated["evidence"]), (20, [new]))
        self.session.commit(dict(kind="forget", ref=new))
        self.session.commit(dict(kind="restore", ref=old))
        restored = Session(self.path).read()
        self.assertEqual(restored.forecast("mass"), forecast)
        self.assertEqual(restored.frames, state.frames)
        self.assertEqual(restored.world, state.world)

    def test_snapshots_are_detached_and_other_writers_invalidate_cached_state(self):
        event = self.session.commit(move("a"))
        snapshot = self.session.read()
        event["result"]["after"]["hx"] = 999
        snapshot.frames.clear()
        self.assertEqual(self.session.read().frames[0]["after"]["hx"], 5)
        Session(self.path).commit(move("c"))
        self.session.commit(move("a"))
        current = self.session.read()
        self.assertEqual([f["action"] for f in current.frames], ["a", "c", "a"])
        self.assertEqual(current.frames, Session(self.path).read().frames)
        self.assertEqual(current.frames[-1]["before"], current.frames[-2]["after"])

    def test_forged_decision_with_valid_hash_chain_blocks_read_commit_and_retry(self):
        self.session.commit(move("a"))
        self.session.commit(move("a"), op="repeat")
        self.session.commit(move("c"))
        events = continuum.read(self.path)
        events[2]["result"]["predicted"]["hx"] -= 1
        for i in range(2, len(events)):
            event = events[i]
            event["prev"] = events[i - 1]["hash"]
            event["hash"] = continuum._digest(event)
        forged = continuum._encode(events)
        self.path.write_bytes(forged)
        self.assertEqual(continuum.read(self.path), events)
        with self.assertRaises(ValueError):
            Session(self.path).read()
        with self.assertRaises(ValueError):
            self.session.commit(move())
        with self.assertRaises(ValueError):
            self.session.commit(move("a"), op="repeat")
        self.assertEqual(self.path.read_bytes(), forged)

    def test_fabric_failure_cannot_publish_or_consume_operation_id(self):
        self.session.commit(move("a"))
        raw = self.path.read_bytes()

        def reject(cases):
            if cases:
                raise ValueError("backend disagreement")

        with patch.object(fabric, "verify", side_effect=reject):
            with self.assertRaisesRegex(ValueError, "backend disagreement"):
                self.session.commit(move("a"), op="step")
        self.assertEqual(self.path.read_bytes(), raw)
        self.assertEqual(self.session.commit(move("a"), op="step")["seq"], 3)
        with patch.object(fabric, "verify", side_effect=reject):
            with self.assertRaisesRegex(ValueError, "backend disagreement"):
                Session(self.path).read()

    def test_invalid_commands_leave_the_journal_unchanged(self):
        self.session.commit(move("a"))
        raw = self.path.read_bytes()
        for request in (
            dict(kind="move"), move("teleport"), move("a", "east"), move(word="unknown"),
            dict(move("a"), after={}), dict(kind="scene", seed=True),
            dict(kind="label", ref=1, word="east"), dict(kind="label", ref=2, word=""),
            dict(kind="forget", ref=1), dict(kind="forget", ref=999),
            dict(kind="restore", ref=2), dict(kind="rewrite"),
            dict(kind="import", subjects=[dict(name="mass", points=[[0, True]])]),
        ):
            with self.subTest(request=request):
                with self.assertRaises(ValueError):
                    self.session.commit(request)
                self.assertEqual(raw, self.path.read_bytes())


if __name__ == "__main__":
    unittest.main()
