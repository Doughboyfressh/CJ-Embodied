#!/bin/sh
# Run from the project root. Publish the compiler only after reaching a
# fixed point. No compiler executable is checked into the repository.
set -eu
export LC_ALL=C
unset FABRIC_FUEL FABRIC_STATS
mkdir -p build
work=$(mktemp -d build/bootstrap.XXXXXXXX)
trap 'rm -rf "$work"' EXIT
trap 'exit 1' HUP INT TERM
for unit in cj/origin/compiler/*.ori; do
    cat "$unit"
    printf '\n'
done >"$work/combined.ori"

native() {
    # A common filename avoids incidental differences in the C file symbol.
    cp "$work/$1.c" "$work/compiler.c"
    "${CC:-cc}" -std=c11 -O2 -Icj/origin/runtime "$work/compiler.c" -o "$work/$1"
}

printf '%s\n' '1/5  Seed translates the Origin compiler'
python3 cj/origin/bootstrap/seed.py <"$work/combined.ori" >"$work/stage1.c"
native stage1
printf '%s\n' '2/5  Origin recompiles its source'
"$work/stage1" <"$work/combined.ori" >"$work/stage2.c"
native stage2
printf '%s\n' '3/5  Rebuild independently and compare'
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

printf '%s\n' '4/5  Build the Fabric interpreter and the compiler image'
"${CC:-cc}" -std=c11 -O2 -Icj/origin/runtime -Icj/fabric \
    cj/fabric/main.c cj/fabric/load.c cj/fabric/verify.c cj/fabric/vm.c -o "$work/fabric"
"$work/stage3" --fabric <"$work/combined.ori" >"$work/originc.fab"

# Run both backends inside Fabric. The guest must reproduce the native
# compiler's outputs for the same compiler source on both targets.
printf '%s\n' '5/5  Run the Origin compiler inside Fabric'
"$work/fabric" "$work/originc.fab" --fabric <"$work/combined.ori" >"$work/guest.fab"
cmp "$work/originc.fab" "$work/guest.fab"
"$work/fabric" "$work/guest.fab" <"$work/combined.ori" >"$work/guest.c"
cmp "$work/stage3.c" "$work/guest.c"
printf '%s\n' 'Guest compiler reproduced its own FAB1 image and the C11 translation.'
cp "$work/stage3" "$work/originc"
for name in combined.ori stage1.c stage1 stage2.c stage2 stage3.c stage3 fabric originc.fab originc; do
    mv -f "$work/$name" "build/$name"
done
