# Fabric 1 · Reference virtual machine

Fabric runs a single verified Origin program in a typed stack machine. The
[Origin compiler](../origin/compiler) can produce C11 source for a native
build or a compact binary image for Fabric. Both targets share the
[Origin runtime](../origin/runtime/origin.h) for checked arithmetic, byte
strings, lists and I/O. The [reference interpreter](../fabric/vm.c) is
written in C11. A guest operating system, persistent devices, snapshots and
accelerated execution remain [design goals](architecture.md).

## Run a program

From the project root, use the [build prerequisites](../README.md#run-origin).

```sh
./origin.sh build
./origin.sh run-fabric examples/stream.ori --one-test
./origin.sh emit-fabric examples/stream.ori > build/stream.fab
FABRIC_STATS=1 ./origin.sh exec-fabric build/stream.fab
```

The first run gives the stream experiment one test and it withholds its
prediction. The saved image gets the default two tests and predicts that
the cube floats. Extra arguments after the source or image belong to the
guest. Standard input also belongs to the guest. Redirect `emit-fabric` to
a separate file because its output is binary.

Once built, `build/fabric IMAGE [ARG...]` takes just the image and guest
arguments. This also lets the compiler itself run as a guest.

```sh
build/fabric build/originc.fab --fabric < build/combined.ori > build/replay.fab
cmp build/originc.fab build/replay.fab
build/fabric build/replay.fab --fabric < examples/hello.ori > build/hello.fab
build/fabric build/hello.fab Terra
```

The comparison requires the guest compiler to regenerate its own image
byte for byte. The last line prints `Hello, Terra!`. This path needs the
host interpreter and a bootstrapped compiler image. It runs without
invoking the Python seed or a native C compiler again.

## Image format

The four bytes `FAB1` identify version 1. All integers in the image use
little-endian byte order with no alignment padding. All indices start at
zero. The [loader](../fabric/load.c) rejects truncation and extra bytes.

| Field | Encoding |
|---|---|
| Header | `46 41 42 31` in hexadecimal |
| Function count | `u32` |
| Entry function index | `u32` pointing to a function with no parameters and an `Int` result |
| Function records | One per function, in declaration order |

Each function stores its result type as one byte, its parameter count as
`u32`, one type byte per parameter, then its instructions and a single
zero byte at an instruction boundary. The type codes are 1 for `Int`,
2 for `Bool`, 3 for `Text` and 4 for `List`. There are no names or native
addresses in the image.

For example, `fn main() -> Int { return 0; }` has this 28-byte encoding.

```text
46 41 42 31  01 00 00 00  00 00 00 00
01  00 00 00 00
01  00 00 00 00 00 00 00 00  0a  00
```

The last line pushes zero, returns it and ends the record. The terminator
has no runtime cost. With `FABRIC_STATS=1` the report is
`fabric: steps=2 peak_slots=1 peak_frames=1`.

## Instruction reference

Each opcode occupies one byte. Codes below are decimal. All arithmetic,
comparisons and built-ins follow the [Origin language rules](origin.md).
Binary operators take the right operand from the top of the stack and the
left operand from immediately below it.

| Code | Operation | Immediate and effect |
|---|---|---|
| 0 | Terminator | Closes the function record. Never executed. |
| 1 | INT | Push an eight-byte nonnegative integer up to 2⁶³ − 1. Use NEG for negatives. |
| 2, 3 | FALSE, TRUE | Push a Boolean constant. |
| 4 | TEXT | Push `u32` length followed by that many raw bytes as one text value. Zero bytes are valid. |
| 5 | LOAD | Push a copy of the value in frame slot `u32`. |
| 6 | STORE | Pop a value and replace a remaining slot `u32` of the same type. |
| 7 | DROP | Discard the top value. |
| 8 | CALL | Call function `u32`. Its arguments occupy the top slots in parameter order. Replace them with its return value. |
| 9 | HOST | Invoke built-in `u8` using the signatures below. |
| 10 | RET | Return the top value and discard the frame. The entry result is the process status. |
| 11, 12 | NEG, NOT | Negate one integer or invert one Boolean. |
| 13–17 | ADD, SUB, MUL, DIV, MOD | Replace two integers with the checked arithmetic result. |
| 18, 19 | EQ, NE | Compare same-typed values. Text compares by content and lists by identity. Push a Boolean. |
| 20–23 | LT, LE, GT, GE | Compare two integers and push a Boolean. |
| 24 | IF | Pop a Boolean. On false, skip through ELSE if present, otherwise through END. |
| 25 | ELSE | Skip through the matching END. |
| 26 | END | Close an IF. |
| 27 | LOOP | Mark the start of a loop condition. |
| 28 | TEST | Pop the condition. On false, skip through REPEAT. |
| 29 | REPEAT | Return to the LOOP instruction itself. |
| 30, 31 | AND, OR | For false AND or true OR, keep the Boolean and skip through JOIN. Otherwise pop it and evaluate the right operand. |
| 32 | JOIN | Close AND or OR. The result is one Boolean. |

### Built-in calls

Signatures give the result type first, followed by the arguments. The
letters I, B, T and L represent `Int`, `Bool`, `Text` and `List`.
For instance, `TTII` means `slice(Text, Int, Int) -> Text`.

| IDs in order | Built-ins in order | Signatures in order |
|---|---|---|
| 0–2 | print, write, fail | IT, IT, IT |
| 3–5 | read, arg, argc | T, TI, I |
| 6–8 | len, at, slice | IT, ITI, TTII |
| 9–11 | cat, str, chr | TTT, TI, TI |
| 12–14 | list, push, get | L, ILI, ILI |
| 15–16 | set, size | ILII, IL |

## Verification and control flow

The [verifier](../fabric/verify.c) checks all functions, including unused
functions and instructions after an early return, before the guest can
produce output. It resolves structured branch targets within each function.
The image cannot supply arbitrary jump addresses.

Parameters, locals and temporary values share a frame. A declaration keeps
the initializer on the stack. The compiler emits DROP when a block's local
goes out of scope. Parameter slots remain available for the entire call.
A control construct protects the stack below its operands from being popped.
Existing slots may be updated with values of the same type.

Both IF arms must restore the stack shape present just after consuming the
condition. The loop condition adds exactly one Boolean to the incoming
stack and the loop body restores the original shape. The right operand
of AND or OR produces exactly one Boolean. A RET must match the function's
result type. Every function must end with RET.

## Limits and accounting

| Resource | Limit |
|---|---|
| Image, including header | 4 MiB |
| Functions per image | 4,096 |
| Executable instructions per image | 262,144 |
| Parameters per function | 255 |
| Slots per function | 4,096 |
| Nested control constructs per function | 128 |
| Live call frames, including entry | 1,024 |
| Live slots across all frames | 65,536 |
| Guest allocation arena | 128 MiB including block headers, alignment and reserved space |
| Cumulative guest output | 16 MiB including newlines from print and fail |

The process also allocates the image, decoded instructions and VM stacks
outside the guest arena. Reading input consumes arena space. The arena
retains allocations until the process exits.

`FABRIC_FUEL` sets the instruction budget in decimal digits, from 0 through
2⁶⁴ − 1. The default is 100,000,000. Entering the initial frame is free.
Each dispatched instruction consumes one step, including structural markers.
Skipped instructions cost nothing. Running out of fuel stops execution
before the next instruction. A HOST instruction counts as one step even
when copying or comparing large buffers costs more host time. Fuel does
not bound elapsed time or a blocking read.

Set `FABRIC_STATS=1` to report steps, maximum simultaneous occupied slots
and maximum live frames on standard error after a normal return, including
a nonzero exit code. Arguments passed in place count once. Peak slots
exclude unused capacity. A program can return a status from 0 to 255.

Image rejection and VM limit faults report a `fabric:` diagnostic and
exit 1. Origin runtime traps use `origin:`. A guest calling `fail` writes
its message and exits 1. A runtime failure can leave earlier output visible.
Fuel, verification and memory limits do not provide operating-system
isolation. Use the reference interpreter with trusted programs.

## Initial measurements

Run the [comparison script](../tools/compare.py) from the project root.

```sh
./origin.sh build
python3 tools/compare.py
```

In a first Linux x86-64 run with GCC 14.2.0 at `-O2` and Python 3.12,
each pair ran the same workload on both engines. After a warm-up per
engine, 21 timed pairs alternated which engine ran first. Each measurement
includes starting a process, I/O, exit and, for Fabric, loading and
verifying the image. The script checks byte output and exit status on
every run and collects guest counters in a separate run. The 95th
percentile is the nearest-rank sample.

| Workload | Native median / p95 | Fabric median / p95 | Guest steps |
|---|---:|---:|---:|
| Stream, two tests | 0.864 / 1.357 ms | 0.950 / 1.111 ms | 5,638 |
| Stream, one test | 1.035 / 2.514 ms | 1.238 / 3.573 ms | 3,720 |
| Compile Origin to its own FAB1 image | 2.545 / 4.193 ms | 43.997 / 48.139 ms | 9,678,758 |

The short examples are sensitive to process startup and scheduling. On
the larger workload the reference interpreter took about 17 times the
native median. Both produced the same 16,366 bytes. This is a baseline
on one host. It does not measure rendering, a full world or a future
accelerated backend. Regenerate the figures when compiler sources change.

## Phase 1 journal replay

The same four workshop observations can precede one prediction or 252.
Axiom indexes evidence changes, catalog switches and eligible lessons during replay.
Each subsequent question executes the most recent program for each
subject. Building those versions has an initial cost.

| History | Original (`67d1c02`) | Indexed (`68eb594`) | Discovery (`1b31a33`) | Nested (`d7e34f3`) | With conditionals |
|---|---:|---:|---:|---:|---:|
| Four observations and one composed prediction | 16,935 | 25,282 | 29,589 | 31,573 | 32,357 |
| Four observations and 252 composed predictions | 10,830,768 | 3,070,916 | 3,517,736 | 3,603,052 | 3,634,960 |

Adding conditional discovery increased guest steps by 2.5% on the short
example and 0.9% on the full journal compared with `d7e34f3`. The full
journal costs about 66% fewer guest steps than on `67d1c02`.
These counts cover one Fabric replay per row, including output
of every receipt. They exclude profile I/O, compilation, native verification
and process startup. All five versions produced byte-identical receipts on
these workloads. To reproduce the comparison in a checkout with history,
run the following after `./origin.sh build`.

```sh
(
    set -eu
    work=$(mktemp -d)
    trap 'rm -rf "$work"' EXIT
    git show 67d1c02:cj/axiom.ori | build/originc --fabric > "$work/before.fab"
    git show 68eb594:cj/axiom.ori | build/originc --fabric > "$work/indexed.fab"
    git show 1b31a33:cj/axiom.ori | build/originc --fabric > "$work/discovery.fab"
    git show d7e34f3:cj/axiom.ori | build/originc --fabric > "$work/nested.fab"
    build/originc --fabric < cj/axiom.ori > "$work/after.fab"
    for n in 1 252; do
        printf '%s\n' 'teach units 0 1' 'teach units 2 5' \
            'teach cost 1 3' 'teach cost 4 12' > "$work/commands"
        i=0
        while [ "$i" -lt "$n" ]; do
            echo 'predict cost/units 4' >> "$work/commands"
            i=$((i+1))
        done
        for version in before indexed discovery nested after; do
            echo "Prediction count $n, $version"
            FABRIC_STATS=1 build/fabric "$work/$version.fab" --engine \
                < "$work/commands" > "$work/$version.out"
        done
        cmp "$work/before.out" "$work/indexed.out"
        cmp "$work/before.out" "$work/discovery.out"
        cmp "$work/before.out" "$work/nested.out"
        cmp "$work/before.out" "$work/after.out"
    done
)
```

Three capacity tests replay and audit 256 events under the default
100 million guest steps. Each renews saved predictions after many updates.

| Test | Predictions renewed | Updates | Candidates per stage | Guest steps |
|---|---:|---:|---:|---:|
| [Two curve stages](../tests/reasoning_oracle.py) | 63 | 126 | 20 | 33,142,581 |
| [Two discovery stages](../tests/discovery_oracle.py) | 46 | 144 | 32 | 47,412,019 |
| [Two nested stages](../tests/recursive_oracle.py) | 32 | 140 | 12 eight-step procedures | 33,564,785 |

A [separate test](../tests/recursive_oracle.py) changes the last of 105
measurements 104 times, repeatedly losing and restoring 12 eight-step
procedures. A first implementation traversed the full lesson tree on every
comparison and needed 135,856,621 steps with a higher test budget. Expanding
each lesson once and reusing the last evaluation of each immutable lesson
reduced the same replay to 53,813,313 steps with identical receipts.

A [conditional search](../tests/induction_trials.py) starts with eight
lessons, records 221 measurements out of order and audits prediction 256.
Eight equally short three-region programs survive. They agree on 110
at input 100. CJ withholds both action and learning. This replay used
18,177,775 guest steps.

The [operator test](../tests/invention_trials.py) fills a journal with
six learned selectors, two other skills, a single exception and many
unmeasured inputs. Evaluating all combinations against each observation
separately used 161,180,822 steps in the first implementation, measured
with an increased budget. Grouping observations by the decisions of
all available selectors and caching those decisions reduced the same
replay to 24,371,330 steps. The receipts matched byte for byte. Four
candidates remain and CJ asks about input 2.

These measurements describe the specified histories. Other combinations
of evidence, omissions and queries can cost more.
