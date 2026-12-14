# Origin examples

Run from the project root. Each `.out` file is the exact expected stdout for its example without arguments.

```sh
./origin.sh run examples/hello.ori
./origin.sh run examples/hello.ori Terra
./origin.sh run examples/clock.ori
./origin.sh run examples/stream.ori
./origin.sh run examples/stream.ori --one-test
```

- **Hello** reads an optional name from the command line.
- **Clock** uses recursion to find the next shared sampling time of three sensors with periods of 40, 15 and 10 milliseconds.
- **Stream** chooses between experiments, drops rules contradicted by observations and tests the remaining prediction on a fresh object.

## CJ at the stream

A red ball floats. Is it because the ball is red, round, light or less dense than water? All four candidate rules agree on the first observation. Each rule predicts that an object floats exactly when the named condition holds.

| Object | Mass in grams | Volume in cm³ | Role | Recorded outcome |
|---|---:|---:|---|---|
| Red ball | 30 | 90 | Starting observation | Floats |
| Small red wooden block | 20 | 32 | Available test | Floats |
| Blue glass marble | 20 | 8 | Available test | Sinks |
| Red metal block | 160 | 20 | Available test | Sinks |
| Plain wooden cube | 75 | 125 | Held out | Floats |

For each available test, `choose` multiplies the number of rules predicting a float by the number predicting a sink. The product counts disagreeing pairs. The blue marble gets four pairs, while each block gets three. Observing the marble sink leaves two explanations. The red metal block separates those two. The program introduces the plain wooden cube only after choosing tests.

Try `--one-test`. The two surviving rules disagree on the cube, so the program withholds the prediction and never looks up the outcome.

The four rules and observations are hand-authored fixtures. The program computes the test order and filters the rules. It has no physics engine, sensors or general learning system. The density comparison assumes water at 1 g/cm³ and uses average object density. These examples exclude neutral buoyancy. A match on one held-out cube provides a single check of the chosen rule.

## Replay a correction

The stream demo can also use observations you supply. Compare the native
and Fabric runs of the [same journal](stream.log).

```sh
./origin.sh run examples/stream.ori --replay < examples/stream.log
./origin.sh run-fabric examples/stream.ori --replay < examples/stream.log
```

The journal is the input to an experiment. The program rebuilds its
in-memory history from the beginning each run. It does not update files or
look up recorded answers in this mode. Save your input to repeat a run.

Every line has an ID starting at 1. The first three lines support the
density rule. The fourth asks for a prediction. Line 5 says that the very
same metal block floated after an earlier report said it sank. The rule
set cannot explain both observations. Withdrawing the report at line 5
restores the earlier evidence. Compare these lines from the output.

```text
4 predict | floats | rules=1
6 predict | conflict | rules=0
7 recall 4 | then=floats | now=conflict | stale
9 predict | floats | rules=1
10 recall 4 | then=floats | now=floats | stale
11 recall 9 | then=floats | now=floats | current
13 predict | disputed | rules=2
14 recall 9 | then=floats | now=disputed | stale
```

In the last two lines the original report about the metal block has also
been withdrawn. Two rules remain and their predictions differ. This is
different from a conflict where no rule survives.

| Input | Meaning |
|---|---|
| `ball floats`, `wood floats`, `marble sinks`, `metal sinks` | Record an observation. Each object accepts either outcome. The small red block is `wood`. The held-out cube is never valid input. |
| `predict` | Compare all surviving rules on the cube. A unanimous answer can be valid even with several surviving rules. |
| `withdraw N` | Withdraw just the active observation on line N. Other reports about that object remain. |
| `recall N` | Print the outcome of prediction N and re-evaluate against current evidence. A recall cannot change evidence. |

The format accepts at most 256 lines of ASCII commands, single spaces and
LF or CRLF endings. The last newline is optional. References use positive
decimal numbers without leading zeros. An invalid command stops the program
with status 1. Output for earlier valid lines may already be visible.

Any observation or withdrawal makes prior decisions stale, even if a later
decision agrees. Here "current" means the evidence is unchanged. It does
not imply that a prediction is certain or a rule is valid in general.
Line IDs are local to one journal. Standalone replay uses a fixed rule
catalog and a static object tray.

## Keep a decision across runs

The [profile commands](../docs/memory.md) run the same Origin program
and save the history on the host. Each command below starts a new process.

```sh
profile="$(mktemp -d)/stream.json"
./cj.sh "$profile" init
./cj.sh "$profile" observe marble sinks --op marble
./cj.sh "$profile" observe metal sinks --op metal
./cj.sh "$profile" predict --op cube
./cj.sh "$profile" ask --native
./cj.sh "$profile" catalog v2 --op rival
./cj.sh "$profile" ask
```

The next process reopens the saved prediction. Both targets check each request. Density alone
survives the first two reports, so CJ answers that the cube floats.
Catalog v2 adds a rule that predicts floating only for red objects under
50 g. Both rules fit the reports but disagree on the cube. CJ now
withholds the answer. The saved prediction keeps its original ID.
