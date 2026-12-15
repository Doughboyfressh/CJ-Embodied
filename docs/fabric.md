# Fabric 1 · Reference virtual machine

Fabric executes verified Origin programs on a typed stack machine. The
[Origin compiler](../cj/origin/compiler) can produce C11 source for a native
build or a compact binary image for Fabric. Both targets share the
[Origin runtime](../cj/origin/runtime/origin.h) for checked arithmetic, byte
strings, lists and I/O. The [reference interpreter](../cj/fabric/vm.c) is
written in C11.

## Inside CJ

[The CJ executable](../cj/machine.c) includes this interpreter, the Origin
compiler, the learner with Soma and Continuum, and Terra. The build
compiles the three images with Origin running on Fabric, compares them to
native compiler output and verifies them again inside the new executable.
Only a successful build enters the [cache](../cj/host/runtime.py).

```sh
cj="$(./cj.sh build)"
"$cj" verify
"$cj" compile < examples/clock.ori > build/clock-from-cj.fab
"$cj" run Terra < examples/hello.ori
```

`verify` recompiles the embedded Origin sources and checks each image byte
for byte. `compile` emits FAB1. `run` shares a single instruction budget
between compilation and execution. The compiler consumes the source on
standard input. The guest then receives empty input and its own arguments.
A normal return preserves its output and exit code. A trap discards buffered
output. These operations leave a saved life untouched.

## Standalone development tools

From the project root, use a POSIX shell, Python 3 and a C11 compiler.

```sh
./origin.sh build
./origin.sh run-fabric examples/hello.ori Terra
./origin.sh emit-fabric examples/clock.ori > build/clock.fab
FABRIC_STATS=1 ./origin.sh exec-fabric build/clock.fab
```

The greeting prints `Hello, Terra!`. The saved image prints
`Next shared sample at 120 ms.` and reports execution counts on standard
error. Extra arguments after the source or image belong to the guest.
Standard input also belongs to the guest. Redirect `emit-fabric` to a
separate file because its output is binary.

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

## Run Terra and the kernel

[CJ’s kernel](../cj/kernel) chooses a sample tick, computes gripper
drive and checks the energy budget. [Terra](../cj/terra/world.ori) receives
`scene bias x y tick drive` and returns one signal byte. Scene (0–4)
and bias (0–5) stay private to Terra. Soma supplies the drive (0–13).

For a complete trial, send `scene bias x y idle tick` followed by the public
history to `step`. The following example compares Fabric and native
execution on five grips, then previews a reading at tick 7.

```sh
python3 - <<'PYTHON'
from cj.runtime import run

history = b""
for _ in range(5):
    packet = bytes([0, 1, 2, 3, 0, 0]) + history
    result = run("step", packet, backend="check")
    lines, event = result[:-5].splitlines(), result[-5:]
    drive, cost, allowed = map(int, lines[4].split())
    assert allowed
    print(event[3], drive, cost, event[4])
    history += event

query = bytes([2, 3, 0, 7])
print(run("kernel", query + history, backend="check").decode(), end="")
PYTHON
```

A `step` reply contains the five plan lines below, then three updated
history lines and one binary five-byte event. Read the final five bytes
before splitting lines. A tick of 10 is itself a newline byte. Internally,
the learner appends tick and drive to the plan in action mode. Terra takes
those values as given. The learner accepts a new public event containing
the returned bit. The machine publishes its reply only after that succeeds.
The raw `kernel` and `terra` commands remain available to test each part
independently. Prefix `step`, `kernel` or `terra` with `--native` on the bare
executable to use the C11 translations for comparison.

The trials print `tick drive cost signal`. CJ chooses ticks 9, 4, 7, 6 and 5.
All 30 surviving models agree the grip becomes secure at tick 6. The final
prediction leaves 471 of 512 energy units available.

| Kernel reply line | Fields | Final query |
|---|---|---|
| 1 | Events, trials, spent, remaining, last cost, last reading or edit result | `5 5 41 471 7 0` |
| 2 | Event numbers of withdrawn trials | Empty |
| 3 | Event numbers of active trials | `1 2 3 4 5` |
| 4 | Models, tick, prediction, onset bounds, positive votes, coefficients | `30 7 1 6 6 30 0 0 0 0` |
| 5 | Soma’s drive, cost and permission to act | `5 9 1` |

Use 1–4 for `x` and `y`, 0–4 for idle time and 1–14 for measured ticks.
Query tick 0 lets CJ choose. Tick 255 requests a probe one tick before an
agreed onset of 2–14, falling back to automatic choice otherwise. Both
automatic modes return tick 0 if no model survives. A prediction of
`-1` means abstention. Only a unique model reports coefficients
for `a*x + b*y + c - d*idle`. Onsets are clamped to 1–15, with 15 beyond
the observation window.

Continuum replays five-byte events after the query. A trial contains
`x y idle tick signal`. To withdraw or restore a trial, use byte 0 or 255
respectively followed by its one-based event number as a little-endian
`u32`. Corrections preserve energy spent. A four-byte zero header requests
only the first three reply lines.

## Image format

The four bytes `FAB1` identify version 1. All integers in the image use
little-endian byte order with no alignment padding. All indices start at
zero. The [loader](../cj/fabric/load.c) rejects truncation and extra bytes.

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

The [verifier](../cj/fabric/verify.c) checks all functions, including unused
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
outside the guest arena. Reading input consumes arena space. Each stage gets
a fresh guest arena and output allowance. A normal return releases the
arena. Decoded programs and VM stacks live until process exit.

`FABRIC_FUEL` sets the instruction budget in decimal digits, from 0 through
2⁶⁴ − 1. The default is 100,000,000. Entering the initial frame is free.
Each dispatched instruction consumes one step, including structural markers.
Skipped instructions cost nothing. Running out of fuel stops execution
before the next instruction. A HOST instruction counts as one step even
when copying or comparing large buffers costs more host time. Fuel does
not bound elapsed time or a blocking read.

A CJ step shares the budget across prediction, world response and acceptance.
Running out at any stage discards the entire reply. This budget counts
Fabric instructions separately from the simulated energy in Soma.
The native comparison executes without a Fabric instruction meter.

On the bare executable, set `FABRIC_STATS=1` to report steps per stage,
maximum simultaneous occupied slots
and maximum live frames on standard error after a normal return, including
a nonzero exit code. Arguments passed in place count once. Peak slots
exclude unused capacity. A program can return a status from 0 to 255.

Image rejection and VM limit faults report a `fabric:` diagnostic and
exit 1. Origin runtime traps use `origin:`. A guest calling `fail` writes
its message and exits 1. A failure in the standalone `build/fabric` driver can leave earlier output visible.
Fuel, verification and memory limits do not provide operating-system
isolation. Use the reference interpreter with trusted programs.

## Earlier measurements

The [stream benchmarks](https://github.com/Doughboyfressh/CJ-Embodied/blob/archive/cj-v1/docs/fabric.md#initial-measurements)
and [journal replay measurements](https://github.com/Doughboyfressh/CJ-Embodied/blob/archive/cj-v1/docs/fabric.md#phase-1-journal-replay)
describe the programs on `archive/cj-v1`. Use `FABRIC_STATS=1` with the
current program and input to measure its execution.
