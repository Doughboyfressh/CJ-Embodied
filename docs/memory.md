# CJ’s persistent memory

A profile holds CJ’s stream observations and the numeric relationships you
teach him. Each prediction keeps its original evidence. If you correct one
example, CJ can explain which decisions changed and keep using unrelated ones.

Run the examples from the repository root on Linux with Python 3.9+, a C11
compiler, a POSIX shell and standard command-line utilities. The first command
that needs Origin builds it automatically. Each walkthrough uses a fresh
temporary directory. For long-term use, choose a permanent path.

## Combine two named rules

Suppose a workshop needs one spare unit plus two units per order, and each
unit costs three credits. Give CJ two examples of each relationship. Use the
same shell for both blocks.

```sh
memory="$(mktemp -d)/workshop.json"
profile=$(./cj.sh "$memory" init | python3 -c 'import json, sys; print(json.load(sys.stdin)["profile"])')
./cj.sh "$memory" teach units 0 1 --op spare
./cj.sh "$memory" teach units 2 5 --op pair
./cj.sh "$memory" teach cost 1 3 --op single
./cj.sh "$memory" teach cost 4 12 --op four
./cj.sh "$memory" ask cost/units 4
./cj.sh "$memory" predict cost/units 4 --op estimate
./cj.sh "$memory" learn "$profile:5" --op lesson
./cj.sh "$memory" apply "$profile:6" 6 --op larger
./cj.sh "$memory" plan "$profile:7" --op combined
```

`cost/units 4` means `cost(units(4))`. CJ reports **9 units and 27 credits**.
The reply includes both steps. Event 5 saves the prediction, event 6 saves
the lesson, and event 7 applies it to six orders for **39 credits**.

Now make a separate plan for the cost of four units. Suppose the workshop
reports a mistake. Two orders actually need seven units. Correct event 2
and check both plans.

```sh
./cj.sh "$memory" predict cost 4 --op price
./cj.sh "$memory" plan "$profile:9" --op separate
./cj.sh "$memory" correct "$profile:2" 7 --op correction
./cj.sh "$memory" explain "$profile:7"
./cj.sh "$memory" topics
./cj.sh "$memory" status
./cj.sh "$memory" execute "$profile:10" --op record
./cj.sh "$memory" predict cost/units 6 --op revised
./cj.sh "$memory" explain "$profile:13"
```

The first explanation preserves the original `event.state.value` of 39. The
current `state.value` is **57** because six orders now need 19 units. Plan 8
and lesson 6 disappear from `status`. Plan 10 depends only on `cost`, so
executing it still records 12 credits. The final explanation traces the new
prediction through correction 11 to the original example at event 2.

## Try a correction

Revisit the [stream experiment](../examples/README.md#cj-at-the-stream).
Run these two blocks in the same shell.

```sh
memory="$(mktemp -d)/stream.json"
profile=$(./cj.sh "$memory" init | python3 -c 'import json, sys; print(json.load(sys.stdin)["profile"])')
echo "$memory"
./cj.sh "$memory" observe marble sinks --op marble
./cj.sh "$memory" observe metal sinks --op metal
./cj.sh "$memory" ask "Will the cube float?"
./cj.sh "$memory" predict --op first
./cj.sh "$memory" simulate "$profile:3"
```

Only the density rule fits both reports. CJ answers `floats`. The prediction
is event 3 because asking a question costs no events. The preview projects one
tick and leaves the clock and score at zero.

```sh
./cj.sh "$memory" learn "$profile:3" --op lesson
./cj.sh "$memory" apply "$profile:4" --op reuse --native
./cj.sh "$memory" plan "$profile:5" --op trial
./cj.sh "$memory" execute "$profile:6" --op run --at "$profile:6"
./cj.sh "$memory" withdraw "$profile:2" --op correction
./cj.sh "$memory" explain "$profile:5"
./cj.sh "$memory" status
```

Execution scores one correct trial. With the metal report withdrawn, red and
density both fit the marble report and disagree on the cube. Look for
`event.state.verdict` of `floats`, a current `state.verdict` of `disputed`,
`freshness` of `stale` and `usable` of `false`. The explanation traces prediction
5 through lesson 4 to prediction 3. Its dependencies show that event 8 withdrew
event 2. The score stays at one and the lesson is now unavailable.

## Command reference

Use `./cj.sh PATH COMMAND [ARGUMENTS]`. The default output is JSON. Use `ask` with `--reply` to print only the answer or the reason it was withheld.
`init` creates a profile at an unused path in an existing directory. To resume,
run `status` with that path. Existing stream profiles accept numeric examples
without conversion. A rejected request exits with a nonzero status and
writes a diagnostic to standard error.

Each result includes the profile ID, revision (event count), `snapshot`
(`PROFILE:REVISION`) and current `state`. Copy the full `event.id` from a write
or `history` when a command needs an ID. The form is `PROFILE:N`. Numbers in
`state.active` and stored command strings are local to this profile.

### Read without changing the profile

| Command | Result |
|---|---|
| `status` | All usable pending plans and lessons across topics. |
| `topics` | Active observation IDs by name, including `cube`. A previously taught name with no active examples has an empty list. |
| `history` | All saved events, including withdrawn reports and stale decisions. |
| `ask` | Ask whether the cube floats. The wording shown above is optional. |
| `ask NAME X` | Calculate a value. Use `OUTER/INNER` to evaluate `INNER` first, then `OUTER`. |
| `recall PREDICTION` | Retrieve the original event, current state for that question, freshness and usability. |
| `explain PREDICTION` | Trace original evidence, withdrawals, relevant changes and the chain of lessons and predictions. |
| `simulate PREDICTION` | Preview a permitted result and projected tick count. |

The fixed question forms `ask "What is cost(4)?"` and
`ask "What is cost(units(4))?"` resolve to the same requests as
`ask cost 4` and `ask cost/units 4`. You can substitute other names and inputs.

For `ask`, the `answer` field contains an integer, `floats` or `sinks`. If CJ
withholds an answer, the field is JSON `null` and `reply` explains why. For
`status`, `topics` and `history`, the top-level `state` describes the cube.

### Append one event

Each command below requires `--op KEY`. Choose a unique key per operation
using 1–64 ASCII letters, digits, dots, underscores or hyphens. Add
`--at PROFILE:REVISION` to require an exact starting snapshot.

| Command | Effect |
|---|---|
| `teach NAME X Y` | Record one example of a named relationship mapping input X to output Y. |
| `observe OBJECT OUTCOME` | Report `floats` or `sinks` for `ball`, `wood`, `marble` or `metal`. The cube is held out. |
| `correct OBSERVATION RESULT` | Replace one active report in a single event. Supply a new numeric Y for a named example or `floats` or `sinks` for a stream report. |
| `withdraw OBSERVATION` | Retire one active example or stream report by ID. |
| `catalog VERSION` | Switch the cube between rule sets `v1` and `v2`. |
| `recover` | Start a new epoch. Retain the history and invalidate all earlier decisions. |
| `predict [NAME X]` | Save a numeric or composed verdict, even if withheld. Omit both arguments for the cube. |
| `learn PREDICTION` | Save a lesson when exactly one rule survives at every stage. |
| `apply LESSON [X]` | Recheck a lesson and save a fresh prediction. A numeric lesson accepts a new input and stays bound to its original names and order. |
| `plan PREDICTION` | Save a plan for one action. |
| `execute PLAN` | Recheck and perform the action once, consuming only that plan. |
| `act PREDICTION` | Perform an action directly. Each new operation can repeat the action. |

Corrections retain the original name and input or stream object. The new
result must differ. Use the replacement’s ID to correct or withdraw it later.
Earlier reports remain retired. In `explain`, a dependency’s `withdrawn_by`
identifies the event that replaced or withdrew it. A corrected dependency’s
`source_chain` traces its predecessors back to the original report.

### What the evidence permits

**Numeric questions.** Use 1–8 lowercase ASCII letters per name. The name
`cube` is reserved. Teach one name at a time and combine at most two distinct
names. Inputs range from 0 to 999 and example outputs from 0 to 9999. Use
decimal integers without leading zeros. A final answer may be negative.

The `affine-v1` catalog considers rules of the form `y = m*x + b` with integer
slopes from 0 to 9. The first active example fixes an intercept for each
slope. CJ keeps the rules that match every active example for that name.
`state.stages` lists each attempted step, its input and surviving rules.
An unsupported intermediate step stops a calculation even if the outer
rule always returns the same value.

**Stream questions.** Catalog `v1` tests whether being red, round, under 50 g
or less dense than water explains floating. Catalog `v2` adds a rule requiring
both red and under 50 g. It agrees with density on the four samples and
disagrees on the cube. `rules` lists survivors and `floating` lists those
predicting that the cube floats.

**Shared checks.** Agreement at one input permits an answer and an action.
Several rules can agree at that input and leave the lesson unresolved.
CJ withholds an answer when a named step has no examples (`missing`), no rule fits
(`conflict`), predictions disagree (`disputed`) or an intermediate result
exceeds the next input’s bounds (`range`).

Each question’s `generation` tracks the latest relevant change. Adding,
correcting or withdrawing an example affects every question using its name,
including either stage of a composition. Stream evidence and catalog changes
affect the cube.
Recovery affects all questions. Earlier decisions and their dependent plans
and lessons stay stale even if the same answer returns.

Each action advances the shared clock by one tick. A numeric action records
the computed value. A matching cube prediction adds one point to the score.
Evidence comes from `teach`, `observe` and their active corrections.

## Where the work happens

[Axiom in Origin](../cj/axiom.ori) replays the journal, filters rules,
checks permissions, tracks dependencies and computes results. The
[standalone demo](../examples/stream.ori) links to the same source and
uses a temporary history. Every profile request runs on [Fabric](fabric.md)
and as a native executable. Add `--native` to run the native target first.

The Python host [parses commands and presents results](../cj/cli.py).
[The runner](../cj/engine.py) checks output formats and requires byte-for-byte
agreement. [The store](../cj/store.py) assigns identities, locks the parent
directory and checks each saved decision against replay. A fault or mismatch
stops publication. Both targets share source and compiler, so a common bug
can still affect both. A write syncs a temporary file, replaces the profile
atomically and syncs the directory. Writers in the same directory take turns.

If a write is interrupted, check `status` and retry with the **same command,
operation ID and original snapshot option**. A committed retry returns the
original event with `duplicate` set to `true` and the current state for
that event’s question. Changing the request under the same ID fails. A
directory sync failure can leave a visible write whose durability is uncertain.

## Limits

Each profile holds up to 256 events and 1 MiB. A full profile remains readable.
Use a trusted local directory and a regular file with one link. The SHA-256
checksum detects accidental damage. Anyone able to replace the file can
also replace its checksum or restore an older valid copy. Keep independent
backups. Use only one live copy of each profile. Diverging copies can reuse
the same event IDs for different histories. `recover` cannot repair a damaged
file or restore a checkpoint.

Phase 1 uses bounded numeric rules and fictional stream trials. Open-ended
conversation, autonomous perception and physical movement remain future work.
