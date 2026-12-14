#!/usr/bin/env python3
"""Compare native and Fabric processes after ./origin.sh build."""

import argparse
import math
import os
import platform
import re
import statistics
import subprocess
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
COMPILER = BUILD / "originc"
IMAGE = BUILD / "originc.fab"
VM = BUILD / "fabric"
ENV = {k: v for k, v in os.environ.items() if k not in ("FABRIC_STATS", "FABRIC_FUEL")}


def run(command, data=b"", expected=None, stats=False):
    env = dict(ENV, FABRIC_STATS="1") if stats else ENV
    start = time.perf_counter_ns()
    result = subprocess.run(command, input=data, capture_output=True, env=env, timeout=60)
    ms = (time.perf_counter_ns() - start) / 1e6
    if result.returncode:
        raise SystemExit(f"{command} exited {result.returncode}: {result.stderr!r}")
    if stats:
        if not re.fullmatch(rb"fabric: steps=\d+ peak_slots=\d+ peak_frames=\d+\n", result.stderr):
            raise SystemExit(f"Invalid Fabric statistics: {result.stderr!r}")
    elif result.stderr:
        raise SystemExit(f"Unexpected diagnostic from {command}: {result.stderr!r}")
    if expected is not None and result.stdout != expected:
        raise SystemExit(f"Output mismatch from {command}")
    return result, ms


def measure(name, pairs, native, guest, data=b"", expected=None):
    # Each command gets one warm-up. For --one-test the native warm-up
    # supplies the exact bytes, with an independent check of the decision.
    baseline, _ = run(native, data, expected)
    if expected is None:
        if not baseline.stdout.endswith(b"Withhold prediction | rules disagree on the plain wooden cube.\n"):
            raise SystemExit("Missing one-test decision")
        expected = baseline.stdout
    run(guest, data, expected)

    times = [[], []]
    commands = [native, guest]
    for i in range(pairs):
        for index in (i % 2, 1 - i % 2):
            _, elapsed = run(commands[index], data, expected)
            times[index].append(elapsed)
    counters, _ = run(guest, data, expected, stats=True)
    print(f"\n{name} ({len(expected)} verified output bytes)")
    for engine, samples in zip(("native", "Fabric"), times):
        p95 = sorted(samples)[math.ceil(0.95 * pairs) - 1]
        print(f"  {engine}  median {statistics.median(samples):.3f} ms  p95 {p95:.3f} ms")
    print("  " + counters.stderr.decode("ascii").strip())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pairs", type=int, default=21, help="timed pairs per workload (default 21)")
    args = parser.parse_args()
    if args.pairs < 1:
        parser.error("--pairs must be positive")
    if not all(p.is_file() for p in (COMPILER, IMAGE, VM, BUILD / "combined.ori")):
        parser.error("run ./origin.sh build first")

    cc = os.environ.get("CC") or "cc"
    print(f"{platform.system()} {platform.release()} {platform.machine()}, "
          f"Python {platform.python_version()}, stream compiler {cc} -std=c11 -O2")
    print(f"{args.pairs} alternating pairs after one warm-up per engine per workload.")
    print("Wall time includes process launch, I/O, exit and Fabric loading and verification.")
    print("p95 uses nearest rank. Guest counters come from a separate untimed run.")

    with tempfile.TemporaryDirectory() as directory:
        binary = Path(directory) / "stream"
        image = Path(directory) / "stream.fab"
        source = (ROOT / "examples/stream.ori").read_bytes()
        c, _ = run([COMPILER], source)
        run([cc, "-std=c11", "-O2", "-I", ROOT / "origin/runtime", "-x", "c", "-",
             "-o", binary], c.stdout, b"")
        encoded, _ = run([COMPILER, "--fabric"], source)
        image.write_bytes(encoded.stdout)
        measure("Stream", args.pairs, [binary], [VM, image],
                expected=(ROOT / "examples/stream.out").read_bytes())
        measure("Stream --one-test", args.pairs, [binary, "--one-test"], [VM, image, "--one-test"])
        measure("Origin compiler to FAB1", args.pairs, [COMPILER, "--fabric"],
                [VM, IMAGE, "--fabric"], (BUILD / "combined.ori").read_bytes(), IMAGE.read_bytes())


if __name__ == "__main__":
    main()
