# When an equation needs a different kind of memory

A rule can fail because it receives the same input twice and needs to
give two different answers. Adding more terms to the equation cannot
repair that loss of information.

CJ can now detect this conflict, try a different representation and
derive a small algebra from saved experience. He tests the proposal
before it can change a question. This is a Phase 1 experiment on
four competing solutions. Origin remains the programming language.

## The same six solutions, two different answers

In this [journal replay](../tests/profile_language.py), the letters
are four possible rules. Each letter records a solution established
on its own earlier task.

```text
prqqqqqpqqqqqprpssssrpsssrpr
```

The grouping CJ found puts `p` and `q` together and `r` and `s` together.
The six solutions `qqqqqp` precede `q` at position 9 and `r` at position 15.
Those outcomes belong to opposite groups. Even an unrestricted function
of the previous six **complete solution identities** cannot predict both
groups. The conflict is specific to this grouping.

CJ learned a different way to describe each solution. One bit tells
him which group supplied the solution. A second bit identifies the
member of that group. Observing the first member acts as event 0 and
observing the second as event 1. The next prediction depends on where
the events have taken the machine, starting at state 0.

| Current state | Predicted group | State after event 0 | State after event 1 |
|---|---|---:|---:|
| 0 | p or q | 1 | 2 |
| 1 | r or s | 0 | 1 |
| 2 | p or q | 2 | 0 |

States 0 and 2 predict the same group today. They disagree about what
happens after `p`. Merging them would destroy a distinction needed later.
On ten subsequent checks, the learned search used **13 questions**.
The rolling search and equal-weight search each used 20.

## What the learner constructs

[Origin](../cj/axiom.ori) tries the [two-input operation](representation.md)
and [wider equations](boundary.md) first. Only if neither fits the design
data can the following search begin. A failure on a later check cannot
reopen the choice.

1. Use the same 18 design solutions, with all four candidates present.
   Consider the three ways to make two groups of two, requiring at least
   two outcomes from each group among the last 12 design cases. Keep a
   grouping only if two identical six-group histories precede different
   groups. Some conflicts, including the one above, also have identical
   raw solutions.
2. For each eligible grouping, assign hidden states to prefixes in order
   of first visit. A state must always predict the same group. Applying
   the same event in the same state must always give the same successor.
   On a new transition, try each compatible state and, if necessary,
   a new one. The search explores both reusing and introducing states.
3. Require evidence for **every** transition in the 17 observed steps.
   The 18th event can be used to forecast the first check. Its successor
   output is still hidden. Accept only a unique smallest machine across
   all eligible groupings, searching sizes two through four. A tie
   means abstention. Renaming states or exchanging the two event names
   within a group never counts as another explanation.
4. Compose events into transformations of **all** the states. Start at
   the identity and append either event until no new transformation
   appears. Two event sequences are equivalent precisely when they send
   every starting state to the same destination. Origin uses these
   transformations to replay the history and predict the next group.

In the three-state example, event 0 swaps states 0 and 1. Event 1 swaps
0 and 2. Either event repeated twice has no net effect. Starting from
0, the sequence 01 ends at 1, while 10 ends at 2. Their order changes
the next prediction. Composing the two swaps generates all six
permutations of three states. CJ derived this table from the journal.
No list of named groups or arithmetic operations was used to select it.

Other [tested histories](../tests/language_limits.py) produce a counter
modulo three, an action with a six-event reset, or 176 distinct
transformations on four states. The latter test checks all 30,976
ordered products. These are discoveries within a human-specified
family of finite machines. They make no claim of new mathematics.

## How much of the past matters?

The [verifier](../cj/algebra.py) asks how many of the most recent
**complete solution identities** would suffice to reproduce the
machine's forecast on every sequence the machine permits.

It follows two copies starting in different reachable states. As long as
they predict the same group they can receive the same next solution.
Merging into one state makes future disagreement impossible. Reaching
different output groups gives a witness. A repeatable loop on the way
to a disagreement makes arbitrarily long shared endings possible.
Otherwise one plus the longest shared ending leading to disagreement
is the exact bound.

For the example above, starting with an empty history leaves state 0.
Starting with `q` reaches state 2. Any number of copies of `qq` preserves
both states. A final `p` gives opposite predictions. **No fixed window
can implement this machine on every permitted history.** That is a
deduction about the learned machine. It does not establish how an
unknown source will behave. Actual journals still have a 256-event
limit and scheduled reviews.

A [second implementation](../tests/language_memory.py) tracks sets of
possible states after every ending of a given length. The two methods
agree on 6,240 small labelled machines with groupings and on selected
four-state machines. In a [35-solution replay](../tests/language_limits.py),
swapping solutions 22 and 23 preserves the counts, all the group labels
and the final 12 raw solutions. The first question changes from 3 to 1.

## A test CJ can propose

At the start of a monitoring period, CJ can search for two ways to
continue a history. He changes one solution, then requires the same
six solutions on both paths. He looks for opposite predictions at the
end. If no such continuation exists, he proposes no test. It is a
read-only proposal. Hypothetical solutions cannot enter the journal.

Here is a [working example](../tests/language_memory.py). After 28
solutions, CJ proposed the following pair.

| First new solution | Next six solutions | Forecast | First question after replay |
|---|---|---|---:|
| r | s s s s s r | p or q | 1 |
| s | s s s s s r | r or s | 3 |

Replaying a proposal shows what CJ would do. To test its truth we
also ran paired experiments against hidden processes, described below.

## Who decides whether the replacement helps?

The machine is frozen before the next six checks and four validation
cases. In **each** window it must predict every group correctly and
require strictly fewer total questions than both the rolling and
equal-weight searches. Previously active strategies retain priority.
While monitoring, one wrong group or an extra question against either
control retires the proposal. At the next review, eight solutions later,
the whole design and evaluation process runs again.

The [host](../cj/engine.py) independently enumerates rooted transition
graphs, reconstructs the group labels and scores the actual question
trees. A [third implementation](../tests/language_trials.py) compares
transition tables in parallel using bit sets. [Wire tests](../tests/language_wire.py)
reject altered states, missing evidence, invalid costs and choosing a
machine after seeing validation results.

Only the order of the questions can change. All four possibilities
stay available. The same evidence journal governs permission to answer,
learn and act. Corrections, withdrawals and restarts all reconstruct
the reasoning from that journal.

## Can CJ change how events update the machine?

At the next scheduled review, starting at 36 eligible solutions, a
machine that failed its checks can still supply the maps for a
[new update rule](constructor.md). If the current design has no fit
under any of the three earlier models, CJ can reuse the previous
machine and learn how to compose its maps. The new rule faces its own
ten subsequent trials. Ask `"How did you invent a rule maker for PROFILE:N?"`
to compare the size of the generated machine with a lower bound from
the observations under this encoding.

## Population comparison

The [benchmark](../tools/replay_language.py) compares the new native
program with the [preceding release](https://github.com/Doughboyfressh/CJ-Universe/commit/eb1bb0875e1353b4f37bf96575c88752fdb858a1).
For each size it draws a strongly connected machine with distinguishable
states, a grouping and random events. A fifth family draws solutions
independently. Seeds 121000 through 122023 are reused across families.
Each program receives 28 solutions. Both plans are frozen before the
29th solution is revealed. All histories count, including those with
missing coverage, prior fits and rejected proposals.

| Source | Histories | Unique fits | Active | Correct next group when active | Exact source machine when active | Previous questions | New questions |
|---|---:|---:|---:|---:|---:|---:|---:|
| Two states | 1,024 | 365 | 136 | 136 | 136 | 1,966 | 1,924 |
| Three states | 1,024 | 230 | 75 | 75 | 70 | 2,003 | 1,968 |
| Four states | 1,024 | 157 | 34 | 33 | 10 | 1,949 | 1,939 |
| Five states | 1,024 | 101 | 8 | 7 | 0 | 2,016 | 2,015 |
| Independent | 1,024 | 9 | 0 | — | — | 2,071 | 2,071 |
| **Total** | **5,120** | **862** | **253** | **251** | **216** | **10,005** | **9,917** |

Exact recovery requires the same grouping, state outputs and transitions
up to renaming states. The five-state teacher exceeds the learner's
capacity. Across the full sample, 91 plans became cheaper and five
became more expensive. The other plans had the same cost. A correct
group forecast can still lead to a more expensive question tree.

On the 253 activations we supplied each requested measurement, let
the system replan, saved the resulting solution and applied it at three
fresh inputs. Each possible continuation used its own journal copy.

| Continuation | Previous planned | New planned | Previous through saving | New through saving |
|---|---:|---:|---:|---:|
| Generated outcome | 473 | 385 | 621 | 576 |
| Opposite group at the last step, same member index | 583 | 727 | 664 | 736 |
| All 1,012 possible outcomes, equally weighted | 2,118 | 2,246 | 2,582 | 2,647 |

The gain depended on the source continuing to behave as before.
The 88-question reduction in planned cost became 45 fewer measurements
through saving. An abrupt reversal cost 72 extra measurements through
saving. The monitor can react only after evidence arrives.

### Did the extra memory make the difference?

Of the active machines, 227 had events whose order could matter and 41
had no finite bound on the suffix needed in general. We gave a control
the **same learned machine**, withholding its earlier state and letting
it see only the last one, six or twelve raw solutions. When the possible
states disagreed on the next group it used the previous search.

One solution left 46 forecasts ambiguous and cost 411 planned questions
across the 253 activations. Six and twelve solutions each matched the
full machine on every forecast and cost 385 questions. The ordinary
sample alone therefore provides no evidence that retaining more than
six raw solutions saved questions.

CJ proposed 15 paired tests. The hidden source received the chosen
member indices, generated its own seven solutions per branch and
independently supplied the next group. Confirmation required both
complete continuations and both opposite forecasts to match. **13 of
15** pairs passed. In 12 pairs both searches survived the cost checks
and chose different first questions. These selected tests demonstrate
a case where the earlier distinction matters. They do not estimate
how common such cases are.

### Fresh sample

With seeds 194000 through 195023, the same design produced 240
activations in another 5,120 histories. CJ predicted 237 next groups
correctly and recovered 212 source machines exactly. Planned questions
fell from 10,011 to 9,938. Reversing the group on the active cases raised
the cost from 546 to 677. This repeat measured frozen plans only.

The six-solution control again matched every ordinary forecast. The
hidden processes confirmed seven of ten new paired tests. Six pairs
kept both searches active and produced different first questions.
The two runs use the same kinds of teachers, with fresh seeds. Transfer
to other types of problems remains open.

## Reproduce it

Run `./origin.sh build` first. This example uses the same journal
constructor as the tests. The two predicted continuations are printed
before any new lessons are supplied.

```sh
PYTHONPATH=tests python3 - <<'PY'
from cj import engine
from evolution_trials import prepare

history = "pqrrrssrrrsrppppppppqsrqrssr"
log = prepare(history)[0]
audit = engine.run(log, view=len(log), audit=True)[-1]
plan = audit["strategy"]
print(plan["language"]["program"])
print(plan["algebra"]["memory"])
print(plan["algebra"]["experiment"])
print(audit["permissions"])
PY
```

With a saved profile, ask `How did you replace the math for PROFILE:N?`
for the full explanation. See the [audit fields](memory.md).

```sh
python3 tests/language_trials.py --full
python3 tests/language_memory.py
python3 tests/language_limits.py
python3 tests/language_wire.py
python3 tests/profile_language.py
python3 tools/replay_language.py
python3 tools/replay_language.py --start 194000 --jobs 2 --frozen
```

The benchmark needs the preceding release in local Git history.
`--frozen` skips the follow-up measurements through saving.
