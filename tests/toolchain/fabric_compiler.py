"""Check FAB1 emission, the guest compiler and rejection before any image bytes."""
import subprocess
import unittest
from pathlib import Path

BUILD = Path(__file__).resolve().parents[2] / "build"
NATIVE = [BUILD / "originc", "--fabric"]
GUEST = [BUILD / "fabric", BUILD / "originc.fab", "--fabric"]
SIMPLE = b"fn main() -> Int { return 0; }"


def run(command, source):
    return subprocess.run(command, input=source, capture_output=True, timeout=30)


class FabricCompiler(unittest.TestCase):
    def rejected(self, source, diagnostic):
        result = run(NATIVE, source)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(len(result.stdout), 0)
        self.assertIn(diagnostic, result.stderr)

    def test_known_image(self):
        expected = bytes.fromhex(
            "46 41 42 31 01 00 00 00 00 00 00 00 01 00 00 00 00 "
            "01 00 00 00 00 00 00 00 00 0a 00"
        )
        for command in (NATIVE, GUEST):
            out = run(command, SIMPLE)
            self.assertEqual((out.returncode, out.stdout, out.stderr), (0, expected, b""))

    def test_guest_diagnostics(self):
        for bad in (b'', b'fn main() -> Int { return false; }', SIMPLE + b'\n@',
                    SIMPLE + b'\nfn bad() -> Bool { return 2; }'):
            ref = run(NATIVE, bad)
            out = run(GUEST, bad)
            self.assertEqual(ref.returncode, 1)
            self.assertIn(b":", ref.stderr)
            self.assertEqual((out.returncode, out.stdout, out.stderr), (1, b"", ref.stderr))

    def test_image_limits(self):
        params = b",".join(b"x%d: Int" % n for n in range(256))
        self.rejected(SIMPLE + b"fn large(" + params + b") -> Int { return 1; }", b"parameter limit")
        # One byte beyond the image limit. The text literal body is not
        # part of the 36 bytes of headers, opcodes, length and integer.
        def program(n):
            return b'fn main() -> Int { write("' + b'x' * n + b'"); return 0; }'

        limit = 4 * 1024**2
        overhead = len(run(NATIVE, program(0)).stdout)
        self.assertEqual(overhead, 36)
        full = run(NATIVE, program(limit - overhead))
        self.assertEqual((full.returncode, len(full.stdout)), (0, limit))
        self.rejected(program(limit - overhead + 1), b"4 MiB")
        # Two instructions per expression statement, plus INT and RET.
        self.rejected(b"fn main() -> Int {" + b"argc();" * 131072 + b"return 0;}", b"instruction limit")

    def test_slot_limit_counts_temporary_values(self):
        locals_ = b"".join(b"let x%d: Int = 0;" % n for n in range(4096))
        self.rejected(b"fn main() -> Int {" + locals_ + b"return 0;}", b"4096 slots")


if __name__ == "__main__":
    unittest.main(verbosity=2)
