"""Exercise the Origin bridge without editing either real guest program."""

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


class RuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.source = Path(temp.name)
        paths = patch.multiple(runtime, _SOURCE=cls.source, _CACHE=cls.source / "cache")
        paths.start()
        cls.addClassCleanup(paths.stop)

    def write(self, name, body):
        path = self.source / (name + ".ori")
        path.write_text("fn main() -> Int { " + body + " return 0; }")
        return path

    def test_reject_invalid_inputs_before_build(self):
        with patch.object(runtime, "_commands", side_effect=AssertionError):
            with self.assertRaises(ValueError):
                runtime.run("../kernel", b"")
            with self.assertRaises(ValueError):
                runtime.run("kernel", b"", backend="auto")
            with self.assertRaises(TypeError):
                runtime.run("terra", "not bytes")

    def test_concurrent_callers_share_code_and_never_share_results(self):
        self.write("kernel", 'write(cat("k", read()));')
        inputs = [bytes([n, 0, 255]) for n in range(8)]
        with patch.object(runtime, "_invoke", wraps=runtime._invoke) as invoke:
            with ThreadPoolExecutor(max_workers=4) as pool:
                results = list(pool.map(lambda x: runtime.run("kernel", x, backend="check"),
                                        inputs))
        self.assertEqual(results, [b"k" + data for data in inputs])
        calls = [call.args[0] for call in invoke.call_args_list]
        self.assertEqual(sum("emit-fabric" in cmd for cmd in calls), 1)
        self.assertEqual(sum("compile" in cmd for cmd in calls), 1)

    def test_content_changes_and_compile_errors_never_reuse_old_code(self):
        path = self.write("terra", 'print("a");')
        old = path.stat()
        self.assertEqual(runtime.run("terra", b"", backend="check"), b"a\n")
        self.write("terra", 'print("b");')
        os.utime(path, ns=(old.st_atime_ns, old.st_mtime_ns))
        for backend in ("fabric", "native", "check"):
            self.assertEqual(runtime.run("terra", b"", backend=backend), b"b\n")
        path.write_text("bad origin")
        with self.assertRaises(RuntimeError):
            runtime.run("terra", b"")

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
        self.write("kernel", 'print("one");')
        self.write("terra", 'print("two");')
        fabric, _ = runtime._commands("kernel", "fabric")
        _, native = runtime._commands("terra", "native")
        with patch.object(runtime, "_commands", return_value=(fabric, native)):
            with self.assertRaisesRegex(RuntimeError, "disagree"):
                runtime.run("kernel", b"", backend="check")


if __name__ == "__main__":
    unittest.main()
