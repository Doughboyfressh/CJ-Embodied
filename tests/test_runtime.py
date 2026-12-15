"""Check atomic CJ builds and execution without editing the actual sources."""

from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cj import runtime
from cj.host.sources import KERNEL_FILES


class RuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.source = Path(temp.name)
        cls.original = runtime._SOURCE
        paths = patch.multiple(runtime, _SOURCE=cls.source, _CACHE=cls.source / "cache")
        paths.start()
        cls.addClassCleanup(paths.stop)

    def setUp(self):
        kernel = ["kernel/" + part for part in KERNEL_FILES]
        for name in (*kernel, "terra/world.ori", "machine.c"):
            dest = self.source / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes((self.original / name).read_bytes())

    def write(self, name, body):
        if name == "kernel":
            # Replace the entire test kernel with a tiny standalone guest.
            for part in (self.source / "kernel").glob("*.ori"):
                part.write_bytes(b"")
            path = self.source / "kernel/40_learner.ori"
        else:
            path = self.source / "terra/world.ori"
        path.write_text("fn main() -> Int { " + body + " return 0; }")
        return path

    def test_reject_invalid_inputs_before_build(self):
        with patch.object(runtime, "machine", side_effect=AssertionError):
            with self.assertRaises(ValueError):
                runtime.run("../kernel", b"")
            with self.assertRaises(ValueError):
                runtime.run("kernel", b"", backend="auto")
            with self.assertRaises(TypeError):
                runtime.run("terra", "not bytes")

    def test_concurrent_callers_share_code_and_never_share_results(self):
        self.write("kernel", 'write(cat("k", read()));')
        inputs = [bytes([n, 0, 255]) for n in range(8)]
        with patch.object(runtime, "_build", wraps=runtime._build) as build:
            with ThreadPoolExecutor(max_workers=4) as pool:
                results = list(pool.map(lambda x: runtime.run("kernel", x, backend="check"),
                                        inputs))
        self.assertEqual(results, [b"k" + data for data in inputs])
        self.assertEqual(build.call_count, 1)

    def test_content_changes_and_compile_errors_never_reuse_old_code(self):
        path = self.write("terra", 'print("a");')
        old = path.stat()
        first = runtime.machine()
        self.assertEqual(runtime.run("terra", b"", backend="check"), b"a\n")
        self.write("terra", 'print("b");')
        os.utime(path, ns=(old.st_atime_ns, old.st_mtime_ns))
        for backend in ("fabric", "native", "check"):
            self.assertEqual(runtime.run("terra", b"", backend=backend), b"b\n")
        self.assertNotEqual(runtime.machine(), first)
        self.assertEqual(runtime.invoke([first, "terra"]), b"a\n")
        path.write_text("bad origin")
        with self.assertRaises(RuntimeError):
            runtime.run("terra", b"")
        # Even the learner cannot run with a stale or broken world.
        with self.assertRaises(RuntimeError):
            runtime.run("kernel", bytes(4))

    def test_failed_and_timed_out_guests_have_no_result(self):
        self.write("kernel", 'print("partial"); fail("invalid observation");')
        for backend in ("fabric", "native", "check"):
            with self.assertRaisesRegex(RuntimeError, "invalid observation"):
                runtime.run("kernel", b"", backend=backend)
        self.write("kernel", 'write(read());')
        self.assertEqual(runtime.run("kernel", b"abc"), b"abc")
        with patch.dict(os.environ, FABRIC_FUEL="0"):
            with self.assertRaisesRegex(RuntimeError, "fabric:"):
                runtime.run("kernel", b"abc")
        with patch.object(runtime, "_TIMEOUT", 0):
            with self.assertRaisesRegex(RuntimeError, "timed out"):
                runtime.run("kernel", b"abc")

    def test_checked_execution_rejects_disagreement(self):
        runtime.machine()
        with patch.object(runtime, "invoke", side_effect=[b"one", b"two"]) as invoke:
            with self.assertRaisesRegex(RuntimeError, "disagree"):
                runtime.run("step", bytes(6), backend="check")
        fabric, native = (call.args[0] for call in invoke.call_args_list)
        self.assertEqual(fabric[0], native[0])
        self.assertEqual(fabric[1:], ["step"])
        self.assertEqual(native[1:], ["--native", "step"])


if __name__ == "__main__":
    unittest.main()
