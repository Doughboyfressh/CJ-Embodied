#!/bin/sh
set -eu
unset FABRIC_FUEL FABRIC_STATS
work=$(mktemp -d build/test.XXXXXXXX)
trap 'rm -rf "$work"' EXIT
trap 'exit 1' HUP INT TERM

python3 tests/toolchain/suite.py
python3 tests/toolchain/fabric_images.py
python3 tests/toolchain/fabric_compiler.py
python3 tests/toolchain/arithmetic.py
for src in examples/*.ori; do
    # Also compare independently translated seed examples against the fixtures.
    python3 cj/origin/bootstrap/seed.py <"$src" >"$work/seed.c"
    "${CC:-cc}" -std=c11 -Icj/origin/runtime "$work/seed.c" -o "$work/seed"
    "$work/seed" >"$work/seed.out"
    cmp "$work/seed.out" "${src%.ori}.out"
    ./origin.sh run "$src" >"$work/self.out"
    cmp "$work/self.out" "$work/seed.out"
    build/originc --fabric <"$src" >"$work/host.fab"
    build/fabric build/originc.fab --fabric <"$src" >"$work/guest.fab"
    cmp "$work/host.fab" "$work/guest.fab"
    build/fabric "$work/guest.fab" >"$work/guest.out"
    cmp "$work/self.out" "$work/guest.out"
    printf 'PASS %s (seed, native, guest compiler, Fabric, fixture)\n' "$src"
done

python3 -m unittest discover -s tests -p 'test_*.py' -v
