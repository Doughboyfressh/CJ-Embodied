"""Black-box Origin conformance tests. Run python3 tests/suite.py after a build."""

import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMPILER = ROOT / "build" / "originc"
CLI = ROOT / "origin.sh"
CC = os.environ.get("CC") or "cc"


def invoke(*args, data=b""):
    return subprocess.run(args, cwd=ROOT, input=data, capture_output=True, timeout=30)


def main(body):
    return "fn main() -> Int {\n" + body + "\nreturn 0;\n}\n"


class Origin(unittest.TestCase):
    def setUp(self):
        sandbox = tempfile.TemporaryDirectory(prefix="origin test ")
        self.addCleanup(sandbox.cleanup)
        self.tmp = Path(sandbox.name)

    def success(self, *args, data=b""):
        result = invoke(*args, data=data)
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
        return result.stdout

    def native(self, source):
        code = self.success(COMPILER, data=source.encode("ascii"))
        exe = self.tmp / "native"
        self.success(CC, "-std=c11", "-O2", "-Iorigin/runtime", "-x", "c", "-",
                     "-o", exe, data=code)
        return exe

    def check_output(self, source, expected, *args, data=b""):
        result = invoke(self.native(source), *args, data=data)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, expected)
        self.assertEqual(result.stderr, b"")

    def rejected(self, data, position=None):
        result = invoke(COMPILER, data=data)
        self.assertGreater(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, b"", "partial C output after failure")
        location = re.search(rb"\b([1-9][0-9]*):([1-9][0-9]*)\b", result.stderr)
        self.assertIsNotNone(location, result.stderr)
        if position:
            self.assertEqual(tuple(map(int, location.groups())), position)

    def test_forward_calls_recursion_and_scope(self):
        self.check_output(main("""
            let n: Int = 6;
            let total: Int = 0;
            while n > 0 {
                if even(n) {
                    let delta: Int = fact(n);
                    total = total + delta;
                } else {
                    let delta: Int = 1;
                    total = total - delta;
                }
                n = n - 1;
            }
            let delta: Text = "total=";
            print(cat(delta, str(total)));
        """) + """
            fn even(n: Int) -> Bool { return n == 0 || odd(n - 1); }
            fn odd(n: Int) -> Bool { return n != 0 && even(n - 1); }
            fn fact(n: Int) -> Int {
                if n <= 1 { return 1; }
                return n * fact(n - 1);
            }
        """, b"total=743\n")

    def test_precedence_and_identifiers(self):
        # Local, user function, builtin and C names occupy different namespaces.
        self.check_output(main("""
            let int: Int = 00089;
            let add: Int = 9;
            let print: Int = 5;
            let _if2: Int = - -print + 2 * add - 5 - 1;
            if !false && _if2 == 17 && 24 / 4 / 2 == 3 && 2 < 3 == true {
                print(str(add(int) + _if2));
            }
            if false || true && !(2 >= 3) { print(str(17 % 4 * 5)); }
        """) + """
            fn add(add: Int) -> Int { add = add + 1; return add; }
        """, b"107\n5\n")

    def test_order_and_short_circuit(self):
        self.check_output(main("""
            let xs: List = list();
            print(str(pack(push(xs, 1), size(xs), push(xs, 3))));
            print(str(get(xs, 0) + set(xs, 0, 8)));
            if true || set(xs, 0, 77) == 77 { print(str(get(xs, 0))); }
            if false && get(xs, 99) == 99 { fail("unreachable"); }
            if false && true || false && true || true && true { print("OK"); }
            while size(xs) < 5 && push(xs, size(xs)) < 5 {
                write(str(size(xs)));
            }
        """) + """
            fn pack(a: Int, b: Int, c: Int) -> Int { return a*100 + b*10 + c; }
        """, b"113\n9\n8\nOK\n345")

    def test_list_alias_and_growth(self):
        self.check_output(main("""
            let xs: List = list();
            let ys: List = fill(xs, 4096);
            if xs != ys || xs == list() { fail("identity"); }
            print(str(set(ys, 2, 99)));
            print(str(get(xs, 2) + get(xs, 4095)));
        """) + """
            fn fill(xs: List, n: Int) -> List {
                while size(xs) < n { push(xs, size(xs)); }
                return xs;
            }
        """, b"99\n4194\n")

    def test_text_and_trigraphs(self):
        # Strict C11 can transform ??/ or ??= before interpreting string literals.
        markers = "??/n ??= ??' ??( ??) ??! ??< ??> ??-" + "".join(map(chr, range(32, 127)))
        escaped = markers.replace("\\", "\\\\").replace('"', '\\"')
        self.check_output(main(r'''
            let s: Text = "line\n\"quote\"\\\r\t";
            print(cat(s, "// text, not comment"));
            print("MARKERS");
            if "abcd" == cat("ab", "cd") && "a" != "ab" { write("yes"); }
            if slice("test", 4, 4) == "" { write("!"); }
        '''.replace("MARKERS", escaped)),
            b'line\n"quote"\\\r\t// text, not comment\n' + markers.encode() + b"\nyes!")

    def test_binary_io_and_args(self):
        self.check_output(main("""
            print(str(argc()));
            print(cat(arg(0), arg(1)));
            if arg(-1) != "" || arg(2) != "" { fail("missing arg"); }
            let raw: Text = read();
            if read() != "" { fail("expected EOF"); }
            print(str(len(raw)));
            print(str(at(raw, 2)));
            if slice(raw, 1, 3) != cat(chr(0), chr(255)) { fail("slice"); }
            if raw == "A" { fail("embedded zero"); }
            let n: Int = write(raw) + print(".");
            if n != 0 { fail("status"); }
        """), b"2\nCJ Universe\n4\n255\nA\0\xffB.\n",
            "CJ ", "Universe", data=b"A\0\xffB")

    def test_lexical_diagnostics(self):
        for newline in (b"\n", b"\r\n", b"\r"):
            with self.subTest(newline=newline):
                self.rejected(b"// hi" + newline + b"fn main() -> Int {" + newline +
                              b"\t @ return 0; }", (3, 3))
        for data in (b"", b"// no program", b"//\xff\n", b"//\x00\n", b"\x7f",
                     b'print("bad\\q");', b'print("raw\ttab");', b'print("hi\n");',
                     b'print("unterminated);', b"return 9223372036854775808;",
                     b"return 0009223372036854775808;", b"return 12abc;",
                     b"return 0 | 1;", b"return true & false;"):
            with self.subTest(data=data):
                if data in (b"", b"// no program"):
                    self.rejected(data)
                else:
                    self.rejected(b"fn main() -> Int {\n" + data + b"\nreturn 0; }")

    def test_nesting_limit(self):
        expr = "(" * 126 + "1" + ")" * 126
        self.check_output(main(f"let x: Int = {expr}; print(str(x));"), b"1\n")
        self.rejected(main(f"let x: Int = ({expr});").encode())

    def test_invalid_declarations(self):
        cases = [
            "fn other() -> Int { return 0; }",
            "fn main() -> Bool { return true; }",
            "fn main(x: Int) -> Int { return x; }",
            "fn main() -> Int {}",
            "fn main() -> Int { if true { return 1; } else { return 0; } }",
            'fn main() -> Int { return 1; print("late"); }',
            main("") * 2,
            main("") + "fn other() -> Int { return true; }",
            main("") + "fn print(s: Text) -> Int { return 0; }",
            main("") + "fn if() -> Int { return 1; }",
            main("") + "fn f(x: Int, x: Bool) -> Int { return 0; }",
            main("") + "fn f(x: Int,) -> Int { return x; }",
            main("") + "fn f(x: Int) -> Int { let x: Int = 2; return x; }",
            main("") + "fn f(x: Unknown) -> Int { return 0; }",
            main("") + "fn f() -> Unknown { return 0; }",
            main("") + "let global: Int = 1;",
            main("") + "}",
            main("") + "fn broken(",
        ]
        for code in cases:
            with self.subTest(code=code):
                self.rejected(code.encode())

    def test_invalid_statements_and_types(self):
        cases = [
            "let x: Int = 1; let x: Int = 2;",
            "let x: Int = 1; if true { let x: Int = 2; }",
            "if true { let x: Int = 1; } x = 2;",
            "while false { let z: Int = 1; } print(str(z));",
            "let x: Int = x;", "let x: Int;", "x = 1;", "let x: Foo = 3;",
            "let x: Int = true;", "let x: Int = 1; x = false;",
            "if 1 {}", 'while "" {}', "if true {} else if false {}",
            "let x: Int = 1", "return ;", "return (1 + 2;",
            "return true;", "return !1;", "return -true;", "return 1 + true;",
            'return "ab" + "cd";', "if false == 1 {}", "if 1 && true {}",
            'if "a" < "b" {}', "if true || 0 {}", "if 1 < 2 < 3 {}",
            "return unknown(1);", "print(4);", 'print("a",);', "len();",
            "list(1);", 'get("x", 0);', "set(list(), false, 8);",
            "consume(1);", "consume();", "consume(true, false);",
            "let x: Bool = consume(true);", "if true || noSuchFunction() {}",
            "fn nested() -> Int { return 1; }", "1 + 2;",
        ]
        for word in "fn let if else while return true false Int Bool Text List".split():
            cases.append(f"let {word}: Int = 1;")
        for body in cases:
            with self.subTest(body=body):
                self.rejected((main(body) + "fn consume(b: Bool) -> Int { return 0; }").encode())

    def test_runtime_traps(self):
        # Compile one dispatch program so every case exercises a fresh process.
        traps = [
            "hi + 1", "lo - 1", "-lo", "hi * 2", "lo * -1", "lo / -1", "lo % -1",
            "1 / 0", "1 % 0", "get(list(), 0)", "set(list(), -1, 0)",
            'at("", 0)', 'at("a", -1)', 'len(slice("a", 1, 0))',
            'len(slice("a", 0, 2))', "len(chr(256))", "len(chr(-1))",
        ]
        cases = [f"print(str({expr}));" for expr in traps] + ["return -1;", "return 256;"]
        body = "let hi: Int = 9223372036854775807; let lo: Int = -hi - 1;\n"
        for i, statement in enumerate(cases):
            body += f'if arg(0) == "{i}" {{ {statement} }}\n'
        exe = self.native(main(body + 'if argc() == 0 { fail("expected"); }'))
        for i, statement in enumerate(cases):
            with self.subTest(statement=statement):
                result = invoke(exe, str(i))
                self.assertEqual(result.returncode, 1, result)
                self.assertTrue(result.stderr)
                self.assertEqual(result.stdout, b"")
        failed = invoke(exe)
        self.assertEqual(failed.returncode, 1)
        self.assertEqual(failed.stderr, b"expected\n")

    def test_cli(self):
        src = self.tmp / "hello world.ori"
        exe = self.tmp / "hello world"
        src.write_bytes(b'fn main() -> Int { print(cat(arg(0), read())); return 23; }//EOF')
        self.success(CLI, "check", src)
        emitted = self.success(CLI, "emit-c", src)
        self.assertEqual(emitted, self.success(COMPILER, data=src.read_bytes()))
        self.success(CLI, "compile", src, exe)
        for command in ([exe], [CLI, "run", src]):
            with self.subTest(command=command):
                result = invoke(*command, "two words", data=b"!")
                self.assertEqual(result.returncode, 23, result.stderr)
                self.assertEqual(result.stdout, b"two words!\n")
        src.write_bytes(b"fn main() -> Int { return false; }")
        for command in (["check", src], ["emit-c", src], ["unknown"],
                        ["check", self.tmp / "missing.ori"]):
            with self.subTest(command=command):
                result = invoke(CLI, *command)
                self.assertGreater(result.returncode, 0)
                self.assertTrue(result.stderr)
                if command[0] == "emit-c":
                    self.assertEqual(result.stdout, b"")


if __name__ == "__main__":
    unittest.main(verbosity=2)
