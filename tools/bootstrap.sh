#!/bin/sh
# Run from the project root. Publish the compiler only after reaching a
# fixed point. No compiler executable is checked into the repository.
set -eu
export LC_ALL=C
mkdir -p build
work=$(mktemp -d build/bootstrap.XXXXXXXX)
trap 'rm -rf "$work"' EXIT
trap 'exit 1' HUP INT TERM
for unit in origin/compiler/*.ori; do
    cat "$unit"
    printf '\n'
done >"$work/combined.ori"

native() {
    # A common filename avoids incidental differences in the C file symbol.
    cp "$work/$1.c" "$work/compiler.c"
    "${CC:-cc}" -std=c11 -O2 -Iorigin/runtime "$work/compiler.c" -o "$work/$1"
}

printf '%s\n' '1/3  Seed translates the Origin compiler'
python3 origin/bootstrap/seed.py <"$work/combined.ori" >"$work/stage1.c"
native stage1
printf '%s\n' '2/3  Origin recompiles its source'
"$work/stage1" <"$work/combined.ori" >"$work/stage2.c"
native stage2
printf '%s\n' '3/3  Rebuild independently and compare'
"$work/stage2" <"$work/combined.ori" >"$work/stage3.c"
cmp "$work/stage2.c" "$work/stage3.c"
native stage3
"$work/stage3" <"$work/combined.ori" >"$work/replay.c"
cmp "$work/stage3.c" "$work/replay.c"
printf '%s\n' 'Fixed point verified for emitted C, including a stage 3 replay.'
if cmp -s "$work/stage2" "$work/stage3"; then
    printf '%s\n' 'Native stage 2 and 3 binaries are byte-identical on this host.'
else
    printf '%s\n' 'Host compiler produced different binary bytes, inspect build/stage{2,3}.' >&2
fi
cp "$work/stage3" "$work/originc"
for name in combined.ori stage1.c stage1 stage2.c stage2 stage3.c stage3 originc; do
    mv -f "$work/$name" "build/$name"
done
