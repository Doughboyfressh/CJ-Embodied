"""Imported observations, a name and a motor demonstration jointly guide one step."""

import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))

from cj import continuum, experience, terra
from cj.life import Session


PROFILE = ROOT / "examples" / "legacy.json"
FOLLOW = dict(kind="follow", name="binary", x=None, source=None)


class CompositionTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "life.json"
        self.session = Session(self.path)

    def teach(self):
        self.session.commit(dict(kind="birth", seed=28, wiring="dcba"))
        self.session.commit(dict(kind="move", action="a", word=None))
        self.session.commit(dict(kind="label", ref=2, word="binary=2"))
        self.session.commit(dict(kind="import", subjects=experience.legacy(PROFILE)))

    def command(self, *args):
        proc = subprocess.run([ROOT / "cj.sh", self.path, *args], cwd=self.path.parent,
                              text=True, capture_output=True, timeout=120)
        self.assertEqual(proc.returncode, 0, (args, proc.stderr))
        return json.loads(proc.stdout)

    def test_follow_commits_forecast_and_grounded_action_together(self):
        self.command("init", "--seed", "28", "--wiring", "dcba")
        self.command("step", "a")
        self.command("label", "2", "binary=2")
        self.command("import", PROFILE)
        raw = self.path.read_bytes()
        prediction = self.command("predict", "binary")
        preview = self.command("anticipate", "binary")
        self.assertEqual(self.path.read_bytes(), raw)
        event = self.command("follow", "binary", "--op", "act", "--at", "4")
        self.assertEqual((event["seq"], event["request"]), (5, FOLLOW))
        frame = event["result"]
        self.assertEqual(frame["forecast"], prediction)
        self.assertEqual((prediction["value"], prediction["evidence"]), (2, [4]))
        self.assertEqual(frame["evidence"], [2, 3, 4])
        for key, value in preview.items():
            self.assertEqual(frame[key], value, key)
        self.assertEqual(frame["action"], "a")
        self.assertEqual(frame["after"]["hy"], frame["before"]["hy"] + 1)
        self.assertEqual(self.command("why", "5"), dict(frame, withdrawn=[]))
        self.assertEqual(self.session.commit(FOLLOW, op="act", expected=4), event)
        replay = Session(self.path).read()
        self.assertEqual(replay.revision, 5)
        self.assertEqual([f["seq"] for f in replay.frames], [2, 5])
        self.assertEqual(replay.frames[-1], frame)
        self.assertEqual(terra.sense(replay.world), frame["after"])

    def test_anticipate_uses_no_simulator_step(self):
        self.teach()
        life = self.session.read()
        raw, status = self.path.read_bytes(), life.status()
        with patch.object(terra, "step", side_effect=AssertionError("imagined a physical tick")) as step:
            preview = life.anticipate("binary")
            step.assert_not_called()
        self.assertEqual(preview["action"], "a")
        self.assertEqual(preview["forecast"]["value"], 2)
        self.assertEqual(preview["predicted"]["hy"], life.world.hand[1] + 1)
        self.assertEqual(life.status(), status)
        self.assertEqual(self.path.read_bytes(), raw)

    def test_each_required_link_can_be_withdrawn_independently(self):
        self.teach()
        self.session.commit(FOLLOW)
        prior = self.session.read()
        for ref in (4, 3, 2):
            with self.subTest(withdrawn=ref):
                self.session.commit(dict(kind="forget", ref=ref))
                raw = self.path.read_bytes()
                replay = Session(self.path).read()
                self.assertEqual(replay.world, prior.world)
                self.assertEqual(replay.frames, prior.frames)
                with self.assertRaises(ValueError):
                    replay.anticipate("binary")
                with self.assertRaises(ValueError):
                    self.session.commit(FOLLOW)
                self.assertEqual(self.path.read_bytes(), raw)
                self.session.commit(dict(kind="restore", ref=ref))
                self.assertEqual(Session(self.path).read().anticipate("binary")["action"], "a")
        self.assertEqual(self.session.commit(FOLLOW)["result"]["action"], "a")

    def test_same_forecast_can_be_taught_a_different_action(self):
        self.teach()
        first = self.session.commit(FOLLOW)["result"]
        self.session.commit(dict(kind="forget", ref=3))
        demo = self.session.commit(dict(kind="move", action="c", word=None))
        label = self.session.commit(dict(kind="label", ref=demo["seq"], word="binary=2"))
        second = Session(self.path).commit(FOLLOW)["result"]
        self.assertEqual(first["forecast"], second["forecast"])
        self.assertEqual((first["action"], second["action"]), ("a", "c"))
        self.assertEqual(second["after"]["hx"], second["before"]["hx"] + 1)
        self.assertIn(label["seq"], second["evidence"])
        self.assertNotIn(3, second["evidence"])

    def test_rehashing_a_changed_forecast_does_not_authorize_the_movement(self):
        self.teach()
        self.session.commit(FOLLOW)
        events = continuum.read(self.path)
        events[-1]["result"]["forecast"]["value"] += 1
        events[-1]["hash"] = continuum._digest(events[-1])
        self.path.write_bytes(continuum._encode(events))
        self.assertEqual(continuum.read(self.path), events)
        with self.assertRaises(ValueError):
            Session(self.path).read()
        with self.assertRaises(ValueError):
            self.session.commit(FOLLOW)


if __name__ == "__main__":
    unittest.main()
