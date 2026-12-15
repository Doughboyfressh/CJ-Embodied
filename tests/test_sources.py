"""Check the public interfaces after organizing CJ's source tree."""

from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))

from cj.host import journal, life, runtime
from cj.host.sources import kernel_source, read_source


class Sources(unittest.TestCase):
    def test_existing_imports_share_one_implementation(self):
        from cj.journal import Journal
        from cj.life import State
        from cj.runtime import machine
        self.assertIs(Journal, journal.Journal)
        self.assertIs(State, life.State)
        self.assertIs(machine, runtime.machine)

    def test_development_driver_and_cj_compile_identical_programs(self):
        source = ROOT / "cj"
        binary = runtime.machine()
        for current, previous in (("kernel", "kernel.ori"), ("terra/world.ori", "terra.ori")):
            data = read_source(source / current)
            self.assertEqual(data, read_source(source / previous))
            image = subprocess.check_output([binary, "compile"], input=data)
            for path in (current, previous):
                with self.subTest(path=path), TemporaryDirectory() as folder:
                    cmd = [ROOT / "origin.sh", "emit-fabric", source / path]
                    self.assertEqual(subprocess.check_output(cmd, cwd=folder), image)

    def test_kernel_ignores_scratch_files_and_requires_each_unit(self):
        with TemporaryDirectory() as folder:
            folder = Path(folder)
            kernel = ROOT / "cj/kernel"
            for path in kernel.glob("*.ori"):
                (folder / path.name).write_bytes(path.read_bytes())
            (folder / "scratch.ori").write_bytes(b"unrelated")
            self.assertEqual(kernel_source(folder), kernel_source(kernel))
            (folder / "20_soma.ori").unlink()
            with self.assertRaises(FileNotFoundError):
                kernel_source(folder)


if __name__ == "__main__":
    unittest.main()
