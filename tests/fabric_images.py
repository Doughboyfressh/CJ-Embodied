"""Black-box FAB1 tests. Build images directly so the compiler cannot mask VM errors."""

import os
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path

VM = Path(__file__).resolve().parents[1] / "build/fabric"
INT, BOOL, TEXT, LIST = 1, 2, 3, 4
(STOP, CONST, FALSE, TRUE, STRING, LOAD, STORE, DROP, CALL, HOST, RET, NEG, NOT,
 ADD, SUB, MUL, DIV, MOD, EQ, NE, LT, LE, GT, GE, IF, ELSE, END, LOOP, TEST,
 REPEAT, AND, OR, JOIN) = (bytes([i]) for i in range(33))


def u32(n):
    return struct.pack("<I", n)


def number(n):
    return CONST + struct.pack("<Q", n)


def string(data):
    return STRING + u32(len(data)) + data


def host(n):
    return HOST + bytes([n])


def function(code, params=(), result=INT):
    return bytes([result]) + u32(len(params)) + bytes(params) + code + STOP


def image(*functions, entry=0):
    return b"FAB1" + u32(len(functions)) + u32(entry) + b"".join(functions)


EXIT = number(0) + RET
MARKER = string(b"ran") + host(0) + DROP
VISIBLE = function(MARKER + EXIT)


class FabricImages(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "test image.fab"

    def execute(self, data, *args, fuel=None, stats=False, stdin=b""):
        env = os.environ.copy()
        for key in ("FABRIC_FUEL", "FABRIC_STATS"):
            env.pop(key, None)
        if fuel is not None:
            env["FABRIC_FUEL"] = str(fuel)
        if stats:
            env["FABRIC_STATS"] = "1"
        self.path.write_bytes(data)
        return subprocess.run([VM, self.path, *args], env=env, input=stdin,
                              capture_output=True, timeout=10)

    def succeeds(self, data, *args, status=0, output=b"", counts=None, **options):
        out = self.execute(data, *args, stats=counts is not None, **options)
        diagnostic = b""
        if counts is not None:
            diagnostic = b"fabric: steps=%d peak_slots=%d peak_frames=%d\n" % counts
        self.assertEqual((out.returncode, out.stdout, out.stderr), (status, output, diagnostic))

    def rejects(self, data, **options):
        out = self.execute(data, **options)
        self.assertEqual(out.returncode, 1, out.stderr)
        self.assertEqual(out.stdout, b"")
        self.assertRegex(out.stderr, rb"^fabric: .+\n$")

    def test_binary_input_output_and_guest_arguments(self):
        payload = bytes(range(256))
        code = (host(5) + host(10) + host(0) + DROP + number(0) + host(4) + host(0) +
                DROP + string(payload) + host(1) + DROP + host(3) + host(1) + RET)
        self.succeeds(image(function(code)), "two words", "x", stdin=payload[::-1],
                      output=b"2\ntwo words\n" + payload + payload[::-1])

    def test_call_layout_and_nonzero_entry(self):
        # Callee aliases the two argument slots, mutates one and returns x-y.
        helper = function(number(9) + STORE + u32(0) + LOAD + u32(0) + LOAD + u32(1) +
                          SUB + RET, params=[INT, INT])
        entry = function(number(10) + number(32) + number(2) + CALL + u32(0) + ADD + RET)
        self.succeeds(image(helper, entry, entry=1), status=17, counts=(12, 5, 2))

    def test_equality_dispatch(self):
        # Text compares all bytes, even after a NUL. List compares identity.
        cases = [
            string(b"x\0a") + string(b"x\0b") + NE,
            string(b"xy") + string(b"x") + string(b"y") + host(9) + EQ,
            host(12) + LOAD + u32(0) + EQ,
            host(12) + host(12) + NE,
            TRUE + FALSE + NOT + EQ,
            number(42) + number(6) + number(7) + MUL + EQ,
        ]
        for expr in cases:
            with self.subTest(expr=expr):
                self.succeeds(image(function(expr + IF + MARKER + END + EXIT)), output=b"ran\n")

    def test_branch_targets_and_dispatch_costs(self):
        # Parenthesized traps are valid bytecode but must never execute.
        trap = number(1) + number(0) + DIV + number(0) + EQ
        cases = [
            (FALSE + IF + MARKER + END, b"", 2),
            (TRUE + IF + MARKER + ELSE + END, b"ran\n", 6),
            (FALSE + IF + ELSE + MARKER + END, b"ran\n", 6),
            (FALSE + AND + trap + JOIN + DROP, b"", 3),
            (TRUE + OR + trap + JOIN + DROP, b"", 3),
            (TRUE + AND + FALSE + OR + TRUE + JOIN + JOIN + IF + MARKER + END,
             b"ran\n", 12),
        ]
        for code, output, steps in cases:
            with self.subTest(code=code):
                self.succeeds(image(function(code + EXIT)), output=output,
                              counts=(steps + 2, 1, 1))

        # Two trips at ten steps each, then five steps for the final test.
        loop = (number(2) + LOOP + LOAD + u32(0) + number(0) + GT + TEST +
                LOAD + u32(0) + number(1) + SUB + STORE + u32(0) + REPEAT +
                LOAD + u32(0) + RET)
        self.succeeds(image(function(loop)), counts=(28, 3, 1))

    def test_fuel(self):
        data = image(function(EXIT))
        for fuel in (2, 2**64 - 1):
            self.succeeds(data, fuel=fuel, counts=(2, 1, 1))
        for fuel in (0, 1, -1, "", "1.5", " 2", "+2", "2x", 2**64):
            with self.subTest(fuel=fuel):
                self.rejects(data, fuel=fuel)
        self.rejects(image(VISIBLE), fuel=1)  # stop before the write
        self.rejects(image(function(LOOP + TRUE + TEST + REPEAT + EXIT)), fuel=100)

    def test_wire_format(self):
        valid = image(VISIBLE)
        self.succeeds(valid, output=b"ran\n")
        for size in range(len(valid)):
            with self.subTest(truncated=size):
                self.rejects(valid[:size])
        for data in [
            b"FAB2" + valid[4:], valid + STOP, image(), image(VISIBLE, entry=1),
            image(function(EXIT, params=[INT])), image(function(TRUE + RET, result=BOOL)),
            image(VISIBLE, function(EXIT, result=0)), image(VISIBLE, function(EXIT, params=[5])),
            image(VISIBLE, function(number(2**63) + RET)), image(VISIBLE, function(b"\xff")),
            image(VISIBLE, function(STRING + u32(2**32 - 1))),
        ]:
            with self.subTest(data=data):
                self.rejects(data)

    def test_whole_program_verification(self):
        # Every case is a later, uncalled function. Even the first print in
        # main must be suppressed, including for errors after a return.
        for code in (b"", number(3), RET, TRUE + RET):
            with self.subTest(bad_return=code):
                self.rejects(image(VISIBLE, function(code)))
        cases = [
            EXIT + DROP,
            FALSE + NEG, number(0) + NOT, number(2) + TRUE + ADD, TRUE + FALSE + LT,
            TRUE + number(0) + EQ, host(12) + string(b"") + NE,
            CALL + u32(2), HOST + b"\x11", host(0), number(2) + host(0),
            LOAD + u32(0), number(2) + STORE + u32(0), TRUE + number(2) + STORE + u32(0),
            number(2) + IF + END, ELSE, END, TRUE + IF, TRUE + IF + ELSE + ELSE + END,
            TRUE + IF + TRUE + END, FALSE + IF + ELSE + FALSE + END,
            TRUE + FALSE + IF + DROP + TRUE + END,
            LOOP + TEST + REPEAT, LOOP + TRUE + TRUE + TEST + REPEAT,
            LOOP + TRUE + TEST + FALSE + REPEAT, LOOP + REPEAT, TEST, REPEAT,
            FALSE + OR + JOIN, TRUE + AND + number(0) + JOIN, TRUE + OR + TRUE + TRUE + JOIN,
            JOIN, TRUE + IF + JOIN, LOOP + TRUE + TEST + END, TRUE + OR + TRUE + END,
        ]
        for code in cases:
            with self.subTest(code=code):
                self.rejects(image(VISIBLE, function(code + EXIT)))
        helper = function(LOAD + u32(0) + RET, params=[INT])
        for call in [CALL + u32(1), TRUE + CALL + u32(1)]:
            self.rejects(image(function(MARKER + call + RET), helper))
        self.rejects(image(VISIBLE, function(DROP + EXIT, params=[INT])))

    def test_guest_traps(self):
        large = number(2**63 - 1)
        for expr, message in [
            (large + number(1) + ADD, b"integer overflow"),
            (large + NEG + number(1) + SUB + NEG, b"integer overflow"),
            (number(3) + number(0) + MOD, b"division by zero"),
            (string(b"x") + number(1) + host(7), b"text index out of bounds"),
            (host(12) + number(0) + host(14), b"list index out of bounds"),
            (number(256), b"exit status out of range"),
        ]:
            with self.subTest(expr=expr):
                out = self.execute(image(function(MARKER + expr + RET)))
                self.assertEqual((out.returncode, out.stdout, out.stderr),
                                 (1, b"ran\n", b"origin: " + message + b"\n"))

    def test_image_and_code_limits(self):
        def sized(length):
            overhead = len(image(function(string(b"") + DROP + EXIT)))
            return image(function(string(bytes(length - overhead)) + DROP + EXIT))

        self.succeeds(sized(4 * 1024**2))
        self.rejects(sized(4 * 1024**2 + 1))
        # Count executable instructions across functions, excluding terminators.
        prefix = (TRUE + DROP) * ((262144 - 4) // 2)
        self.succeeds(image(function(EXIT), function(prefix + EXIT)))
        self.rejects(image(function(EXIT), function(prefix + number(0) + NEG + RET)))

    def test_static_limits(self):
        simple = function(EXIT)
        self.succeeds(image(*([simple] * 4096)))
        self.rejects(image(*([simple] * 4097)))
        self.succeeds(image(simple, function(EXIT, params=[BOOL] * 255)))
        self.rejects(image(simple, function(EXIT, params=[BOOL] * 256)))
        self.succeeds(image(function(TRUE * 4095 + EXIT)), counts=(4097, 4096, 1))
        self.rejects(image(function(TRUE * 4096 + EXIT)))
        for n in (128, 129):
            nested = image(function((TRUE + IF) * n + END * n + EXIT))
            if n == 128:
                self.succeeds(nested)
            else:
                self.rejects(nested)

    def test_dynamic_limits(self):
        def chain(depth, retained=0, final=0):
            frames = [function(TRUE * retained + CALL + u32(i) + RET) for i in range(1, depth)]
            return image(*frames, function(TRUE * final + EXIT))

        self.succeeds(chain(1024), counts=(2048, 1, 1024))
        self.rejects(chain(1025))
        # 16 callers keep 4095 slots each, leaving exactly 16 for the leaf.
        self.succeeds(chain(17, 4095, 15), counts=(65569, 65536, 17))
        self.rejects(chain(17, 4095, 16))

    def test_output_budget_precedes_write(self):
        # Build exactly 16 MiB. The implicit LF puts print over budget.
        # A prior write also leaves too little space for the entire string.
        payload = string(b"x") + (LOAD + u32(0) + host(9)) * 24
        self.rejects(image(function(payload + host(0) + RET)))
        out = self.execute(image(function(MARKER + payload + host(1) + RET)))
        self.assertEqual((out.returncode, out.stdout), (1, b"ran\n"))
        self.assertRegex(out.stderr, rb"^fabric: .*output")


if __name__ == "__main__":
    unittest.main(verbosity=2)
