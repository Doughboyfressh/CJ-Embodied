#!/usr/bin/env python3
"""Check native and Fabric arithmetic against exact Python integers."""
import os
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MIN, MAX = -(2**63), 2**63 - 1
SMALL = range(-12, 13)
VALUES = [*SMALL, MIN, MIN + 1, -(2**53 + 1), 2**53 + 1, MAX - 1, MAX]


def quotient(x, y):
    # Origin rounds towards zero. Python // floors negative results.
    magnitude = abs(x) // abs(y)
    return -magnitude if (x < 0) != (y < 0) else magnitude


def remainder(x, y):
    return x - quotient(x, y) * y


# The cross-product includes all signs, zeroes and non-exact divisions.
# Bound the intermediate products of the compound expressions separately.
SMALL_OPS = {
    "x + y": lambda x, y: x + y,
    "x - y": lambda x, y: x - y,
    "x * y": lambda x, y: x * y,
    "-x + 3 * y - 5": lambda x, y: -x + 3 * y - 5,
    "-(x - y) * (x + y)": lambda x, y: y * y - x * x,
    "x - y - x": lambda x, y: -y,
    "x * y / -5 % 3": lambda x, y: remainder(quotient(x * y, -5), 3),
    "x % 5 * 2 + y / 3": lambda x, y: 2 * remainder(x, 5) + quotient(y, 3),
}
DIV_OPS = {"x / y": quotient, "x % y": remainder}


def cases():
    for x in VALUES:
        for y in VALUES:
            if x in SMALL and y in SMALL:
                for expr, evaluate in SMALL_OPS.items():
                    yield x, y, expr, evaluate(x, y)
            if y and (x, y) != (MIN, -1):
                for expr, evaluate in DIV_OPS.items():
                    yield x, y, expr, evaluate(x, y)


def source():
    # Keep the input small and exercise generated loop and list operations.
    yield "fn main() -> Int {"
    yield "let values: List = list();"
    for x in VALUES:
        literal = "-9223372036854775807 - 1" if x == MIN else str(x)
        yield f"push(values, {literal});"
    for i, name in [("i", "x"), ("j", "y")]:
        yield f"let {i}: Int = 0;"
        yield f"while {i} < size(values) {{"
        yield f"let {name}: Int = get(values, {i});"
    yield f"if i < {len(SMALL)} && j < {len(SMALL)} {{"
    for expr in SMALL_OPS:
        yield f"print(str({expr}));"
    yield "}"
    yield "if y != 0 && !(x == -9223372036854775807 - 1 && y == -1) {"
    for expr in DIV_OPS:
        yield f"print(str({expr}));"
    yield "}"
    yield "j = j + 1; } i = i + 1; } return 0; }"


def check(target, actual, expected):
    if len(actual) != len(expected):
        raise AssertionError(f"{target}: expected {len(expected)} values, received {len(actual)}")
    for (x, y, expr, value), got in zip(expected, actual):
        if got != str(value).encode("ascii"):
            raise AssertionError(f"{target}: {expr} with x={x}, y={y}: expected {value}, got {got!r}")


def main():
    program = "\n".join(source()).encode("ascii")
    cc = os.environ.get("CC") or "cc"
    compiler = ROOT / "build/originc"
    expected = list(cases())
    with tempfile.TemporaryDirectory() as directory:
        binary = Path(directory) / "check"
        image = Path(directory) / "check.fab"
        c = subprocess.check_output([compiler], input=program, timeout=20)
        subprocess.run([cc, "-std=c11", "-O2", "-Icj/origin/runtime", "-x", "c", "-",
                        "-o", binary], input=c, cwd=ROOT, check=True, timeout=30)
        image.write_bytes(subprocess.check_output([compiler, "--fabric"], input=program, timeout=20))
        native = subprocess.check_output([binary], timeout=10)
        env = {k: v for k, v in os.environ.items() if k not in ("FABRIC_STATS", "FABRIC_FUEL")}
        guest = subprocess.check_output([ROOT / "build/fabric", image], timeout=10, env=env)
        check("native", native.splitlines(), expected)
        check("Fabric", guest.splitlines(), expected)
        if native != guest:
            raise AssertionError("Arithmetic results differ in their output formatting")
    print(f"Arithmetic: {len(expected)} checks passed on each of native and Fabric")


if __name__ == "__main__":
    main()
