# CJ’s persistent memory

CJ can revisit one question in the [stream experiment](../examples/README.md#cj-at-the-stream).
**Will the wooden cube float?** A profile keeps the observations, predictions
and reasons for each decision across processes. You can withdraw an observation
and see exactly why CJ stopped trusting a prediction.

## Try a correction

Run both blocks in the same shell from the repository root on Linux. You need
Python 3.9+, a C11 compiler, a POSIX shell and standard command-line utilities.
The first command that needs Origin builds it automatically. This walkthrough
uses a temporary directory. For long-term use, choose a permanent path.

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

Use `./cj.sh PATH COMMAND [ARGUMENTS]`. Each successful command prints JSON.
`init` creates a profile at an unused path in an existing directory. To resume,
run `status` with the same path. Every profile request runs the same Origin
program on [Fabric](fabric.md) and as a native executable. The complete outputs
must agree. Fabric runs first by default. Add `--native` to reverse the order.

Each result contains the profile ID, revision (event count), `snapshot`
(`PROFILE:REVISION`) and current `state`. For an ID argument, copy the full
`event.id` from a write or `history`. The form is `PROFILE:N` with a positive
event number. The numbers inside `state.active` and stored command strings
are local to the profile. A rejected command exits with a nonzero status and
writes a diagnostic to standard error.

### Read without changing the profile

| Command | Result |
|---|---|
| `status` | Current state, unexecuted usable plans and reusable lessons. |
| `history` | Every saved event, including withdrawn observations and obsolete decisions. |
| `ask` | Answer the fixed cube question. The exact wording shown above is optional. A withheld answer is JSON `null` with an explanation in `reply`. |
| `recall PREDICTION` | Original decision in `event`, current state, freshness and whether the decision is usable. |
| `explain PREDICTION` | Recall plus source observations, withdrawals, later evidence or version changes, and the chain of prior lessons and predictions. |
| `simulate PREDICTION` | Preview a permitted action’s prediction and projected tick count without grading the trial. |

### Append one event

Every command below requires `--op NAME`. Choose a new name per operation
using 1–64 ASCII letters, digits, dots, underscores or hyphens. Add
`--at PROFILE:REVISION` to require an exact starting snapshot.

| Command | Effect |
|---|---|
| `observe OBJECT OUTCOME` | Report `floats` or `sinks` for `ball`, `wood`, `marble` or `metal`. The cube is held out. |
| `withdraw OBSERVATION` | Retire one active report by ID. Other reports about the same object remain. |
| `catalog VERSION` | Switch between the built-in rule sets `v1` and `v2`. |
| `recover` | Start a new recovery epoch. Keep the complete history and invalidate earlier decisions. |
| `predict` | Save the current verdict, including a disagreement or conflict. |
| `learn PREDICTION` | Save a lesson when exactly one rule survives. |
| `apply LESSON` | Recheck the lesson and issue a new prediction with its own ID. |
| `plan PREDICTION` | Save a plan for one trial. |
| `execute PLAN` | Recheck and score the trial, consuming only that plan. |
| `act PREDICTION` | Score one trial directly. Each new operation can score another trial. |

## What the evidence permits

Catalog `v1` starts with four proposed explanations for floating — red, round,
under 50 g, or less dense than water. Catalog `v2` adds a rival requiring both
red and under 50 g. This rival agrees with density on all four sample objects
and disagrees on the cube.

- `rules` lists candidates matching every active report. `floating` lists the
  survivors predicting that the cube floats.
- Unanimous survivors permit an answer and a trial. With `marble floats` as
  the only report, round and light both predict `sinks`. CJ can use that
  prediction and must withhold a lesson.
- `disputed` means surviving rules disagree. `conflict` means none survive.
  Both block answers, lessons, previews, plans and actions.
- Each observation, withdrawal, catalog switch or recovery sets `generation`
  to its event number. All older decisions and their dependent plans and
  lessons stay stale, even if the same verdict returns. Make a fresh prediction.
- Each scored trial adds one tick. A match with the fictional cube outcome
  adds one point. Only observations supply evidence.

## Where the work happens

[Origin](../examples/stream.ori) replays the journal, filters rules, computes
verdicts and permissions, checks references and freshness, tracks plan use,
and calculates previews, ticks and scores. The automatic demo and text
[replay](../examples/README.md#replay-a-correction) share its reasoning and
use temporary histories. Only the profile interface saves events.

The Python host [parses commands and presents results](../cj/cli.py),
including the fixed English reply and the links in an explanation.
[The runner](../cj/engine.py) compares both Origin outputs byte for byte and checks their format.
If either execution fails or they disagree, the request fails before publication.
Shared bugs in the source or compiler remain possible.
[The store](../cj/store.py) assigns identities, checks requests, locks the
parent directory and compares every stored decision with a fresh replay.
If Origin fails or any saved decision differs, the request stops before publication.
A write syncs a temporary file, replaces the profile atomically and syncs
the directory. Writers sharing one directory take turns.

If a write is interrupted, check `status` and retry with the **same command,
operation ID and original snapshot option**. A committed retry returns the
original event with `duplicate` set to `true` and the latest top-level state.
Changing the request under the same ID fails. A directory sync failure can
leave a visible write whose durability is uncertain.

## Limits

Each profile holds up to 256 events and 1 MiB. A full profile remains readable.
Use a trusted local directory and a regular file with one link. The SHA-256
checksum detects accidental damage. Anyone able to replace the file can
also replace its checksum or restore an older valid copy. Keep independent
backups. Use only one live copy of each profile. Diverging copies can reuse
the same event IDs for different histories. `recover` cannot repair a damaged file or restore a checkpoint.

Phase 1 covers this fixed question, handwritten rules and fictional trials.
A lesson records support within that catalog. Open-ended conversation,
autonomous perception, physical movement and general learning remain outside
this experiment.
