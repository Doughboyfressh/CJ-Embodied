"""Exercise a copy of CJ with no checkout, helper programs or cached images nearby."""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cj.life import Session, trial
from cj.runtime import machine, run


EMPTY_PROGRAM = b"fn main() -> Int { return 0; }"
# The two readings agree on an onset at tick 4 for x = y = 1.
HISTORY = bytes((1, 1, 0, 3, 0, 1, 1, 0, 4, 1))
GRIP = bytes((0, 2, 1, 1, 0, 0)) + HISTORY


class MachineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.folder = Path(temp.name)
        cls.exe = cls.folder / "CJ alone"
        shutil.copy2(machine(), cls.exe)

    def invoke(self, *args, data=b"", reject=False, **env):
        result = subprocess.run([self.exe, *args], cwd=self.folder, env={"PATH": "", **env},
                                input=data, capture_output=True, timeout=30)
        if reject:
            self.assertGreater(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, b"")
            self.assertTrue(result.stderr)
        else:
            self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def test_rebuild_compile_and_execute_with_just_the_binary(self):
        report = json.loads(self.invoke("verify").stdout)
        for component in ("origin", "kernel", "terra"):
            self.assertIs(report[component], True)
        # A one-function FAB1 image with INT 0, RET and the end marker.
        image = bytes.fromhex("46414231 01000000 00000000 01 00000000 01 0000000000000000 0a 00")
        self.assertEqual(self.invoke("compile", data=EMPTY_PROGRAM).stdout, image)
        # The second program sees only its own arguments and an empty stream.
        source = b'fn main() -> Int { print(arg(0)); print(str(len(read()))); return 0; }'
        self.assertEqual(self.invoke("run", "CJ", data=source).stdout, b"CJ\n0\n")
        self.assertEqual(list(self.folder.iterdir()), [self.exe])

    def test_hidden_settings_change_the_reading_after_the_same_plan(self):
        public = GRIP[2:]
        plan = self.invoke("kernel", data=public).stdout
        self.assertEqual(plan.splitlines()[-1], b"3 6 1")
        for scene, bias, reading in ((0, 2, 1), (0, 3, 0), (1, 2, 1), (3, 2, 0)):
            with self.subTest(scene=scene, bias=bias):
                packet = bytes((scene, bias)) + public
                world = bytes((scene, bias, 1, 1, 4, 3))
                self.assertEqual(self.invoke("terra", data=world).stdout, bytes([reading]))
                event = bytes((1, 1, 0, 4, reading))
                after = self.invoke("kernel", data=bytes(4) + HISTORY + event).stdout
                expected = plan + after + event
                self.assertEqual(self.invoke("step", data=packet).stdout, expected)
                self.assertEqual(self.invoke("--native", "step", data=packet).stdout, expected)
        self.assertEqual(self.invoke("kernel", data=public).stdout, plan)

    def test_probe_and_fixed_tick_have_an_unambiguous_binary_event(self):
        # 255 requests a probe. Tick 10 is a literal LF in the binary event.
        for requested, selected, reading in ((255, 3, 0), (10, 10, 1)):
            packet = GRIP[:5] + bytes([requested]) + HISTORY
            reply = run("step", packet, backend="check")
            self.assertEqual(reply, self.invoke("step", data=packet).stdout)
            self.assertEqual(reply[-5:], bytes([1, 1, 0, selected, reading]))
            self.assertEqual(len(reply[:-5].splitlines()), 8)

    def test_fuel_covers_the_whole_operation(self):
        for command, data, stages in (("step", GRIP, 3), ("run", EMPTY_PROGRAM, 2)):
            with self.subTest(command=command):
                full = self.invoke(command, data=data, FABRIC_STATS="1")
                counts = list(map(int, re.findall(rb"fabric: steps=(\d+)", full.stderr)))
                self.assertEqual(len(counts), stages, full.stderr)
                total = sum(counts)
                exact = self.invoke(command, data=data, FABRIC_FUEL=str(total))
                self.assertEqual(exact.stdout, full.stdout)
                # Every stage would fit on its own. The last one must still trap.
                self.assertGreater(total - 1, max(counts))
                low = self.invoke(command, data=data, reject=True, FABRIC_FUEL=str(total - 1))
                self.assertIn(b"fuel exhausted", low.stderr)

    def test_failed_acceptance_leaves_no_event_and_retry_costs_once(self):
        packet = GRIP[:6]
        full = self.invoke("step", data=packet, FABRIC_STATS="1")
        fuel = sum(map(int, re.findall(rb"fabric: steps=(\d+)", full.stderr)))
        request = trial("grip", 1, 1)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "life.json"
            with patch.dict(os.environ, FABRIC_FUEL=str(fuel-1)):
                with self.assertRaisesRegex(RuntimeError, "fuel exhausted"):
                    Session(path).commit(request, op="first")
            self.assertFalse(path.exists())
            with patch.dict(os.environ, FABRIC_FUEL=str(fuel)):
                first = Session(path).commit(request, op="first")
                self.assertEqual(Session(path).commit(request, op="first"), first)
            status = Session(path).read().status()
            self.assertEqual((status["revision"], status["spent"]), (1, first["result"]["cost"]))

    def test_rejections_never_publish_a_partial_step(self):
        conflict = GRIP + bytes((1, 1, 0, 4, 0))
        depleted = GRIP[:6] + bytes((1, 1, 4, 14, 1)) * 25 + bytes((1, 1, 0, 10, 1))
        for packet in (b"", bytes(6), GRIP[:-1], bytes([5]) + GRIP[1:], conflict, depleted):
            with self.subTest(packet=packet[:10]):
                self.invoke("step", data=packet, reject=True)
                self.invoke("--native", "step", data=packet, reject=True)
        self.invoke("compile", data=b"fn main() -> Int { return false; }", reject=True)
        self.invoke("run", data=b"fn main() -> Int { return 1 / 0; }", reject=True)


if __name__ == "__main__":
    unittest.main()
