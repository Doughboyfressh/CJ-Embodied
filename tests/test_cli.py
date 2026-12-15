"""Black-box tests. Each invocation starts in a fresh process outside the checkout."""

import json
from pathlib import Path
import re
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class CommandTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.cwd = Path(directory.name)
        self.journal = self.cwd / "my life.json"

    def command(self, *args, reject=False):
        proc = subprocess.run([ROOT / "cj.sh", self.journal.name, *args], cwd=self.cwd,
                              capture_output=True, text=True, timeout=120)
        if reject:
            self.assertNotEqual(proc.returncode, 0, args)
            self.assertNotIn("Traceback", proc.stderr)
            return
        self.assertEqual(proc.returncode, 0, (args, proc.stderr))
        return json.loads(proc.stdout)

    def snapshot(self):
        stat = self.journal.stat()
        return stat.st_ino, stat.st_mtime_ns, self.journal.read_bytes()

    def observe(self, *args, reject=False):
        before = self.snapshot()
        result = self.command(*args, reject=reject)
        self.assertEqual(self.snapshot(), before, args)
        return result

    def commit(self, *args):
        event = self.command(*args)
        stored = json.loads(self.journal.read_bytes())
        self.assertEqual(event, stored["events"][-1])
        self.assertEqual(event["seq"], len(stored["events"]))
        self.assertEqual(event["hash"], stored["head"])
        return event

    def start(self):
        return self.commit("init", "--seed", "28", "--wiring", "dcba")

    def test_restart_retry_and_revision_guard(self):
        birth = self.start()
        decision = self.observe("ask")
        self.assertEqual(decision["action"], "a")
        args = ("step", "--op", "first action", "--at", "1")
        event = self.commit(*args)
        self.assertEqual(event["op"], "first action")
        self.assertEqual(event["prev"], birth["hash"])
        for key, value in decision.items():
            self.assertEqual(event["result"][key], value)
        prediction = self.observe("imagine", "a")
        self.assertEqual(prediction["evidence"], [2])
        moved = self.commit("step", "a")["result"]
        self.assertEqual(moved["predicted"], prediction["predicted"])
        self.assertEqual(moved["after"]["hy"], moved["before"]["hy"] + 1)
        self.assertEqual(self.observe(*args), event)
        self.observe("step", "b", "--op", "first action", reject=True)
        self.observe("step", "b", "--at", "1", reject=True)
        self.assertEqual(self.observe("status")["moves"], 2)

    def test_word_reuses_active_movement_across_scenes(self):
        self.start()
        demo = self.commit("step", "d")["result"]  # In dcba the fourth port moves west.
        self.commit("label", "2", "west")
        scene = self.commit("scene", "--seed", "6")["result"]["senses"]
        self.commit("forget", "2")
        self.assertEqual(self.observe("why", "2"), dict(demo, withdrawn=[2]))
        self.observe("do", "west", reject=True)
        self.commit("restore", "2")
        frame = self.commit("do", "west")["result"]
        self.assertEqual(frame["action"], "d")
        self.assertEqual(frame["before"], scene)
        self.assertEqual(frame["after"]["hx"], scene["hx"] - 1)
        self.assertEqual(frame["evidence"], [2, 3])
        self.assertEqual(self.observe("why", "2"), dict(demo, withdrawn=[]))
        self.assertEqual(self.observe("status")["words"], ["west"])

    def test_relative_import_and_forecast_leave_source_intact(self):
        self.start()
        source = self.cwd / "old life.json"
        original = (ROOT / "examples" / "legacy.json").read_bytes()
        source.write_bytes(original)
        imported = self.commit("import", source.name)
        answer = self.observe("predict", "binary")
        self.assertEqual((answer["input"], answer["value"]), (96, 2))
        self.assertEqual(answer["evidence"], [imported["seq"]])
        self.assertIn("binary", self.observe("status")["subjects"])
        self.observe("import", source.name, reject=True)
        self.commit("forget", str(imported["seq"]))
        self.observe("predict", "binary", reject=True)
        self.commit("restore", str(imported["seq"]))
        self.assertEqual(self.observe("predict", "binary"), answer)
        self.assertEqual(source.read_bytes(), original)

    def test_run_and_replay_are_tied_to_the_same_history(self):
        self.start()
        summary = self.command("run", "--limit", "48")
        status = self.observe("status")
        self.assertEqual(status["senses"]["placed"], 1)
        self.assertTrue(0 < status["moves"] <= 48)
        self.assertTrue(summary["placed"])
        self.assertEqual(summary["moves"], status["moves"])
        self.assertEqual(summary["revision"], status["revision"])
        output = self.cwd / "my replay.html"
        self.assertEqual(self.observe("watch", output.name)["moves"], status["moves"])
        html = output.read_text(encoding="utf8")
        data, = re.findall(r'<script type="application/json" id="frames">(.*?)</script>', html, re.S)
        frames = json.loads(data)
        self.assertEqual(len(frames), status["moves"])
        events = json.loads(self.journal.read_bytes())["events"]
        self.assertEqual(len(events), len(frames) + 1)
        for frame, event in zip(frames, events[1:]):
            self.assertEqual(frame["seq"], event["seq"])
            for key in ("before", "action", "after", "predicted", "reason", "evidence", "plan"):
                self.assertEqual(frame[key], event["result"][key])
        self.assertEqual(frames[-1]["after"], status["senses"])
        output.write_text("keep this")
        self.observe("watch", output.name, reject=True)
        self.assertEqual(output.read_text(), "keep this")

    def test_rejections_do_not_create_or_repair_lives(self):
        self.command("status", reject=True)
        self.command("init", "--wiring", "aaaa", reject=True)
        self.assertFalse(self.journal.exists())
        self.start()
        for args in (("init",), ("step", "jump"), ("imagine", "jump"), ("label", "1", "west"),
                     ("predict", "unknown"), ("run", "--limit", "-1"), ("watch", self.journal.name)):
            with self.subTest(args=args):
                self.observe(*args, reject=True)
        self.journal.write_bytes(self.journal.read_bytes()[:-4])
        for args in (("status",), ("step",), ("watch", "broken.html")):
            self.observe(*args, reject=True)
        self.assertFalse((self.cwd / "broken.html").exists())


if __name__ == "__main__":
    unittest.main()
