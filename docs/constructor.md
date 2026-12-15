# How CJ learns to build a family of machines

In one [saved history](../tests/profile_constructor.py), a four-state
machine failed. Simply continuing it would miss all ten of the next
groups. CJ kept its two event operations and learned a new way to
combine them. The resulting machine predicted all ten groups and used
**16 questions instead of 20**.

The same instruction can run on a different machine, even one it
generated itself. This is the part that makes the instruction useful
beyond its original example.

## What runs in a profile

[Origin](../cj/axiom.ori) makes the decision. The Python host checks it
independently. The profile stores the same observations and lessons as
before. Correcting or withdrawing one can change which instruction is
available. The [profile test](../tests/profile_constructor.py) checks
this across restarts.

Each of four candidate solutions belongs to a group and supplies an
event within its group. A [source machine](language.md) predicts a
group from its current state. Each event defines a map from **every**
state to a destination. Call the new event's map `X` and the effect of
the history so far `H`.

The ordinary update `HX` takes each state through `H`, then `X`.
In the example CJ learned `XHHXX`. He takes each state through the
event, twice through the old history and twice through the event.
The resulting map becomes the next history. The destination of state
zero determines the forecast. This recurrence can describe a very long
sequence with a small table. In [another replay](../tests/constructor_trials.py),
`HXHH` expanded from 17 events to 20,339,575,672 after 19 updates.
Three destinations suffice to store the map.

The first review needs 36 eligible solutions. The window moves forward
eight solutions at each subsequent scheduled review. Positions below
start at zero within a window.

| Positions | What CJ can use |
|---|---|
| 0–17 | Reconstruct the previous unique smallest machine of two to four states using the original design requirements. Replay its first 17 events to get the starting map. |
| 18–25 | Test updates on eight group forecasts using events 17–24. Both event values and both groups must occur. Ordinary composition must make a mistake. |
| 26–31 | Freeze the choice before consuming event 25. Check six forecasts and the cost of their question trees. |
| 32–35 | Validate on four more cases with the same frozen instruction. |
| 36 onward | Retire on a wrong group or a more expensive search than either control. |

The current design at positions 8–25 must have no fit under the
[two-input rule](representation.md), [wider equation](boundary.md)
or [small machine](language.md). A fit that failed its later tests still
blocks a retry on that evidence. The new method requires four candidates
and room to improve on a one-question search.

Origin considers 240 strings of length two through seven containing
both `H` and `X`. Only a **unique shortest** exact fit qualifies.
This depends on the source's event coding. In a [tie](../tests/constructor_trials.py),
`HXX` and `XHX` fit the same design evidence. They score 10 and 3
correct on later cases. CJ abstains because those cases were reserved
for testing. A [separate enumerator](../tests/constructor_trials.py)
evaluates all 240 programs together using bit sets.

Each test window requires every forecast correct and a strictly lower
total cost than both rolling and equal-weight searches. Earlier active
strategies have priority. A winner can only change question order.
It cannot rule out a candidate, answer, act or save a lesson by itself.
[Wire checks](../tests/constructor_wire.py) reject altered histories,
claims about unused entries of the map and forged promotions.

## How many states did CJ really discover?

The [compiler](../cj/constructor.py) follows the possible events from
the starting map. Each distinct reachable map is a potential state.
It keeps an event sequence as a test if the sequence separates states
previously predicting the same thing. It merges states only when they
predict identically on every possible continuation.

The number of states in this model is different from the minimum
required by the **actual observations**. The [evidence check](../cj/constructor_evidence.py)
looks for two recorded positions with different groups, immediately
or after the same string of events. No deterministic machine under
this coding can have been in the same state at both positions. CJ finds
a largest set of pairwise incompatible positions and records a witness
for every pair. This gives a lower bound even if the chosen model fails.

| Selected replay | Source states | Reachable maps | Distinguishable model states | Minimum proved from observations |
|---|---:|---:|---:|---:|
| `XHHXX` | 4 | 35 | 28 | 6 |
| `XXHX` | 4 | 64 | 64 | 4 |
| `HHXXHX` | 4 | 18 | 17 | 10 |
| `HXXHXX` | 4 | 9 | 9 | 9 |

In the [nine-state case](../tests/constructor_limits.py), the lower
bound meets the construction. In the 64-state case, most of the
distinctions depend on what the model says about unobserved futures.
A [rejected proposal](../tests/constructor_evidence.py) even generated
six states when the observed history required at least 14.

The compiler can use its own reduced table as the next input. Starting
each further generation with the identity, `XHHXX` yields **28, 67,
7, 7, 7** states. The third and fourth machines respond differently to
event sequence `010`. The fifth repeats the third table exactly. This
[two-cycle](../tests/constructor_build.py) was found by comparing outputs
and transitions. The default exploration stops after a repeat, six
generations or a budget of 256 reachable maps per generation. Only the
original tested update can affect the search.

## Can a successful forecast hide the wrong instruction?

Yes. The [journal benchmark](../tools/replay_constructor.py) compared
the native decision with the [previous release](https://github.com/Doughboyfressh/CJ-Universe/commit/727d9b7e8a14cfb8a779846731afeffccce6223a).
Two runs screened 2,969 and 2,893 three- and four-state sources using
only their first 18 solutions. Each kept the first 512 qualifying
prefixes, including cases where CJ inferred the wrong source. Each
prefix received five continuations. The structured continuations share
event draws. These are paired synthetic tests conditional on an earlier
machine fitting.

Both programs saw 36 solutions before the 37th was revealed. Each
active update also ran unchanged on two unfamiliar tables with three
events and three output labels. One has four states with arbitrary
transitions. The other has five states and permutation transitions.
A transfer counts only if the learned and hidden processes agree from
identity for **every event sequence**, checked by exhausting reachable
pairs of states. The challenge tables are shared across families for
a given source and size.

| Hidden continuation | Histories | Proposed | Active | Exact instruction | Successful transfers |
|---|---:|---:|---:|---:|---:|
| 2–4 letters, excluding `HX` | 1,024 | 60 | 25 | 19 | 39 / 50 |
| 5–7 letters | 1,024 | 75 | 25 | 0 | 12 / 50 |
| 8–12 letters | 1,024 | 67 | 26 | 0 | 7 / 52 |
| Ordinary `HX` | 1,024 | 9 | 0 | — | — |
| Independent draws | 1,024 | 6 | 0 | — | — |

All 76 active forecasts got the next **group** right. Only 19 had the
exact instruction. Only eight reused `H` more than once, passing 9 of 16
transfers. Eight generated more than four distinguishable states.
The observations alone ruled out four states on three. The most
common instruction was `HXX` in 40 cases. Always using that instruction
as a comparison chosen after the pilot gives 36 of 152 transfers.
Ordinary `HX` gives 2 and the learned instruction gives **58**.

| Measured work | Previous | New |
|---|---:|---:|
| Planned questions for all 5,120 held-out solutions | 9,836 | 9,812 |
| Questions through identification on the 76 active continuations | 145 | 132 |
| Questions through saving on those continuations | 187 | 176 |
| Questions through saving if all four next solutions are equally likely on the 76 active histories | 769 | 779 |

The last row runs all 304 branches. Every saved rule is applied at
three unobserved inputs. When the predicted group stops being a good
guide, concentrating questions on it can cost more.

## A test that isolates a fixed instruction

The [diagnostic](../cj/constructor_probe.py) builds a fresh table
specifically for a proposed instruction. Suppose the starting map is
the identity. Supply event 0 and then event 1. If the instruction
contains `k` copies of `X`, the first update acts like `k` zeros.
The second expands each `H` to those zeros and each `X` to a one.
For example, `HXX` becomes `0011` and `XHX` becomes `1001`.

This encoding is reversible. Count the ones to get `k`, then split
each run of zeros into blocks of that length. CJ builds a path that
accepts just the proposed expansion, with one rejecting state for all
other paths. The [tests](../tests/constructor_probe.py) check each
of the 240 instructions against every rival and also recover every
mixed eight-letter update.

A live profile can display the test. An external process that can run
on a chosen table is needed to answer it. In the simulator a failed
test lets CJ ask if the actual path starts with a particular prefix.
The answers reveal a new instruction without enumerating a list of
longer programs. This assumes a single fixed composition across tables.
With **1,504 extra binary observations**, CJ identified all 76 hidden
instructions and matched all 152 transfers. The 26 longer-than-seven
cases remained outside the live search. A process that changes its
rule can fool a single test.

## When the instruction itself changes

A stronger [laboratory experiment](../cj/constructor_control.py)
asks whether CJ can recover the machinery that **chooses** instructions.
The source can now change its update after every event. Its graph,
state count, edges and instructions are hidden.

In a [four-state example](../tests/constructor_control.py), a source
passes the single test for `XH`. On a new table, histories `010` and
`110` give the very same map `[1, 2, 3, 0]`. The next event is 1 in
both cases. One output is 1 and the other is 0. **Any update that
depends only on this map and the next event loses a distinction.**
The missing information is which instruction comes next.

The experiment needs one additional capability. The source must
accept a chosen starting map. CJ gives this map a separate column
in the diagnostic table, marking its use with symbol 2. Every copy
of the previous expansion contains that marker. A fresh event never
does. This makes it possible to recover how a new expansion used the
old one, even when the same event occurs repeatedly.

1. Try the instruction learned in the journal. If needed, use
   yes-or-no tests to recover the expansion for each event history.
   Factor it into copies of the previous expansion and the new event.
   Stop if the result cannot be expressed this way.
2. Group histories that give the same instructions on both next
   events. If they disagree about where those events lead, compare
   the instructions a step further ahead. Repeat as evidence permits.
3. Require observed successors for every node and event. Replay every
   observed branch. Freeze a consistent graph or abstain.
4. Challenge the frozen graph on every event sequence one level deeper.
   A failed test identifies a concrete counterexample. It cannot
   modify the graph. The [shared compiler](../cj/constructor.py) can
   apply the graph to other tables by tracking the graph node alongside
   the history map.

Here is the graph recovered in the four-state example. Each cell
gives the instruction and its next node.

| Node | Event 0 | Event 1 |
|---|---|---|
| 0 | `XH` → 1 | `XH` → 2 |
| 1 | `XH` → 3 | `XH` → 0 |
| 2 | `XXXHXXXX` → 0 | `HXX` → 3 |
| 3 | `HXH` → 2 | `HHX` → 0 |

Nodes 0 and 1 would merge if CJ looked ahead just one instruction.
Four levels of observations leave too little evidence. Five levels
suffice with 164 one-bit answers across 62 histories. The graph passes
all 64 tests at the next level. It compiles onto three unfamiliar
tables and matches the source on every event sequence on each.
The fixed `XH` proposal fails after five, four and five events
respectively. One instruction in the recovered graph is eight letters
long. It could never have appeared in the original 240 candidates.

### How often does graph discovery work?

The [population test](../tools/replay_control.py) starts with `XH`
from an active journal review. Each source starts with this instruction
on both events. We generate reachable directed graphs with two events
and three possible updates per source. These updates use the old map
once. One update has seven or eight copies of the event in addition
to the old map. The learner receives none of this vocabulary. The
separate four-state example above also tests reuse of the old map
more than once.

The first sample of 320 exposed two incorrect proposals. We added the
next-level challenge and repeated the experiment on 320 fresh sources.
Discovery uses histories through length six, with a 64-symbol limit
on expanded paths. The challenge uses length seven. We then check all
reachable pairs of hidden and recovered graph nodes, requiring the same
instruction for both events at each pair. This last comparison is an
external evaluation that can inspect the teacher. The learner cannot.

| Hidden nodes | Sources | Graphs proposed | Passed length seven | Exact on every event sequence |
|---:|---:|---:|---:|---:|
| 1 | 128 | 128 | 128 | 128 |
| 2 | 128 | 128 | 128 | 128 |
| 4 | 128 | 126 | 126 | 126 |
| 8 | 128 | 45 | 44 | 44 |
| 12 | 128 | 4 | 3 | 3 |
| **Total** | **640** | **431** | **429** | **429** |

The two samples used 149,726 one-bit answers for discovery and 54,933
more for checks. Of the 429 exact controllers, 238 used an instruction
longer than seven letters. The fixed instruction matched 140 sources
on every instruction. On a fresh five-state table with two permutation
events and three output labels per trial, the fixed instruction matched
174 sources on all future outputs. The inferred controllers matched
429. Equivalent outputs on one table can hide different instructions.

The challenge caught both errors in the first sample. All 214 proposals
in the fresh sample passed and matched the source. The other 106 fresh
cases gave no proposal. A later change can still defeat any finite
challenge. Performance falls sharply on larger graphs. These are
structured simulations with resets and chosen tables. Ordinary
observations do not give CJ those capabilities.

### When to ask for more evidence

The largest systems expose a problem with a fixed experimental budget.
At depth six, only 3 of 128 twelve-node systems passed. What happens
if CJ requests another layer of observations when he cannot construct
a consistent graph? The optional `--extend-to 8` reuses all previous
answers. The first consistent proposal ends discovery. A failed
challenge never reopens the search.

On the same 640 sources, 574 passed and matched all future instructions,
including 78 of the 128 twelve-node sources. We then ran both policies
on **320 fresh sources** with seeds starting at 680000.

| Result on fresh sources | Stop at six | Extend to eight if needed |
|---|---:|---:|
| One-bit observations during discovery | 74,995 | 128,816 |
| Additional bits during the challenge | 26,826 | 57,322 |
| No consistent proposal within budget | 109 | 21 |
| Rejected on the next level | 3 | 4 |
| Next level exceeded the 64-symbol limit | 0 | 4 |
| Passed and independently verified on all future instructions | 208 | 291 |
| Of those, verified twelve-node cases out of 64 | 0 | 48 |

The additional evidence cost 84,317 bits for 83 more verified results.
Four proposals in the extended run were correct on independent
inspection but exceeded the test budget. They remain unconfirmed.
The six-to-eight range and the decision to extend only on insufficient
evidence are human choices.

The human design supplies finite states, composition, two roles for
maps, binary events for switching and explicit budgets. The particular
operators, graph sizes, transition tables and recursive cycles emerge
within those limits. This work leaves open how to learn different
primitives or do comparable experiments from ordinary evidence.
Phase 1 remains open.

## Reproduce the results

After `./origin.sh build`, run from the repository root.

```sh
PYTHONPATH=tests python3 - <<'PY'
from cj import engine
from cj import constructor_control
from evolution_trials import prepare
from constructor_control import observe

def review(history):
    log = prepare(history)[0]
    return engine.run(log, view=len(log), audit=True)[-1]["strategy"]

plan = review("rrsqsrspqqqpppqssqppsspqqspqrsrrrrss")
print(plan["constructor"]["program"]["word"])
print(plan["construction"]["generations"])
print(plan["construction"]["evidence"]["positions"])

word = review("qrrpqrppsqrppsqsspspqpqpprqqqsprppqq")["constructor"]["program"]["word"]
graph = constructor_control.discover(word, observe, depth=5)
print(graph)
print(constructor_control.validate(graph, observe))
PY
```

For a saved profile ask `How did you invent a rule maker for PROFILE:N?`
and see the [audit fields](memory.md). To reproduce both benchmark
samples, keep the previous release in local Git history and run the
following commands.

```sh
python3 tests/constructor_trials.py --full
python3 tests/constructor_build.py
python3 tests/constructor_control.py
python3 tools/replay_constructor.py
python3 tools/replay_constructor.py --start 340000
for start in 480000 580000 680000; do
    python3 tools/replay_control.py --start "$start"
    python3 tools/replay_control.py --start "$start" --extend-to 8
done
```
