# Learning which experiences belong together

Suppose CJ solves a series of tasks using four possible rules. Two of
them give different answers to the same question. Could they still play
the same role in predicting which rule he will need next?

CJ can now discover that distinction from the saved lessons. He searches
for a way to group the rules and an operation that combines two earlier
groups to predict the next one. A prediction guides the next experiment.
CJ still needs the result of that experiment to decide which rule fits.

## A question about a pair CJ has never seen

In this [four-rule experiment](../tests/representation_trials.py), rules
`p`, `q`, `r` and `s` agree at input 0. Asking about 2 separates them
into two pairs. Asking about 1 can identify `p` immediately but leaves
three possibilities if the answer goes the other way.

The teacher privately chooses a sequence of states and draws a rule from
each state. CJ sees ordinary measurements and saved solutions. He receives
neither the grouping nor the operation. The first 28 solutions are

```text
pqsqsqqpsssqqqrprprssrpspqsp
```

CJ grouped `p` into state 0, `q` and `r` into state 1, and `s` into state
2. He used the state one solution back as the row and the state four
solutions back as the column. The table shows the resulting state. The
number in parentheses counts observations from the twelve fitting cases.

| Row | Column 0 | Column 1 | Column 2 |
|---|---|---|---|
| 0 | **0 (0)** | 1 (1) | 2 (1) |
| 1 | **2 (0)** | 0 (3) | 1 (4) |
| 2 | 1 (1) | 2 (2) | **0 (0)** |

The bold results were inferred. Under the assumption that each state
appears once in every row and column, row 0 already contains 1 and 2,
so the missing value must be 0. The other two holes are forced as well.
This assumption is called **cancellation**. Holding one operand fixed,
different values of the other operand produce different answers.

The resulting operation happens to be column minus row modulo three.
Swapping the inputs can change its result. The engine built the table
from evidence and constraints. No modular subtraction formula was supplied
to the learner.

The six checks and four validation cases used two of the inferred entries.
They never used **(0, 0)**. Across those ten cases the proposed searches
needed **13 questions**, compared with **20** for the rolling planner
and **20** for uniform search. All ten state predictions were right.

Now both operands are 0 for the first time. CJ predicts state 0, asks
about 1 and identifies the hidden rule `p` in a single measurement.
On a separate copy of the journal the opposite answer eliminates `p`.
All three other rules remain available.

We replayed this history with [all 24 orders of the four rules](../tests/representation_trials.py)
and fresh numeric values. The state numbers and table entries changed
with the ordering. Converting them back recovered the same operation
and the same first question in all 24 cases. Each journal supplied the
full training history again.

The [profile test](../tests/profile_representation.py) takes the experiment
further. A later saved solution of `q` instead of `p` costs the proposal
and both controls two questions each. The incorrect state prediction
alone retires the operation. Withdrawing the contradictory evidence
restores the previous search, even after a restart. Supplying `p` instead
leads CJ to favor both `q` and `r` on the next task.

## When different inputs give the same result

A [second teacher](../tests/representation_trials.py) led to the same
classes and lags but an operation that breaks cancellation.

| Row | Column 0 | Column 1 | Column 2 |
|---|---|---|---|
| 0 | 1 | 0 | 1 |
| 1 | 1 | 2 | 0 |
| 2 | 2 | 2 | 1 |

In row 0, columns 0 and 2 give the same result. In row 1 they give
different results. No affine expression modulo three can do this. An
affine expression would have the same difference between those two
columns in every row. This table also depends on operand order.

All nine pairs had witnesses during fitting. CJ used 13 questions
against 22 for the rolling planner and 20 for uniform search. In a
matched example the fit contained only eight distinct pairs. The
missing pair appeared during evaluation, too late to justify an entry.
CJ declined to use a table. The [eight-candidate test](../tests/representation_limits.py)
repeats this comparison with all twelve fit outcomes unchanged.

These are selected examples. A table can fit by coincidence, and more
than one way of grouping the lessons can fit equally well.

## How the fit works

[Axiom](../cj/axiom.ori) uses the [existing search review](assessment.md)
for numeric `invent` tasks. An episode must identify one candidate that
the current questions can distinguish. A one-question search skips the
fit. With 28 eligible solutions the first comparison begins at index
18, counting from zero. That index advances eight places for every
eight further solutions.

| Cases relative to the comparison | What they can influence |
|---|---|
| −18 through −13 | Supply earlier inputs when a lag reaches them |
| −12 through −1 | Select the groups, lag pair and operation |
| 0 through 5 | Check the single frozen proposal |
| 6 through 9 | Validate that same proposal separately |
| 10 onward | Retire it on the first wrong prediction or extra question against either control |

1. Partition the current candidates into two or three nonempty groups.
   Number the states by first appearance in candidate order, so renaming
   them never creates a second hypothesis. Nonadjacent candidates can
   share a state. Each state must occur at least twice as a fit output.
2. For each pair of distinct lags from one through six, map the earlier
   two solutions and the resulting one through the same grouping. Every
   candidate must occur as an operand or output of a fitting example.
   Reject a pair of operands that would require two different results.
3. Try cancellation with at least three of four or six of nine entries
   witnessed. With at most three holes there is always a row or column
   with just one hole. Fill only forced entries and reject any conflict.
   An alternative operation without cancellation must have every entry
   witnessed and every row distinct from other rows, likewise for columns.
4. Prefer a cancellative operation, then fewer states, more observed
   entries, the lexicographically earliest lag pair and finally the
   earliest assignment of states. Freeze the winner before checking it.
   A [test of tied proposals](../tests/representation_wire.py) makes the
   runner-up look better on future cases. It stays ineligible.
5. Give each candidate in the predicted state weight one plus the total
   number of candidates. Give every other candidate weight one.
   Recompute the [entire question tree](search.md) with those weights.
   Count the questions on the path to the actual solution.
6. In **each** comparison window, require every state prediction to be
   correct and total questions to beat both the rolling baseline and
   uniform search. An active [revision](revision.md), [evolved strategy](evolution.md)
   or [opening formula](utility.md) keeps priority. There is no second
   attempt using a different fit after a failure.

The [host](../cj/engine.py) independently checks every claim against the
same journal and answer matrix. It enumerates valid square completions
while Origin deduces forced entries. In either implementation zero fit
count continues to mean inferred, even after a successful check.
[Read the audit fields](memory.md) or ask
`How did you represent experience for PROFILE:N?` in a profile.
No additional model file, journal event or permission is created.

## Try the two teachers

From the project root after `./origin.sh build`, run

```sh
PYTHONPATH=tests python3 - <<'PY'
from cj import engine
from evolution_trials import prepare

for past in ("pqsqsqqpsssqqqrprprssrpspqsp", "qsrpspprpqrssssqpqpprssssqpr"):
    log, _, value, _ = prepare(past)
    view = len(log)
    state, audit = engine.run(log, view=view, audit=True)[-2:]
    report = audit["strategy"]["representation"]
    print(report["status"], report["program"])
    print(report["operands"], report["predicted"], report["members"])
    print([sum(t[key] for t in report["trials"]) for key in ("cost", "baseline", "uniform")])
    x = audit["challenge"]["input"]
    print("First question", x)
    solved = engine.run(log + [f"teach w {x} {value('p', x)}"], view=view, audit=True)[-2]
    print("Remaining rules", len(solved["stages"][0]["operators"]))
PY
```

## Population comparison

The [replay program](../tools/replay_representation.py) generates 1,024
histories per family, using seeds 93500 through 94523. Each includes 28
earlier solutions and one hidden continuation. Every history counts,
including short cycles, groups with only one rule, histories that omit
a rule and histories with no qualified proposal.

For the structured families the teacher chooses a grouping of four
rules, two lags and an operation. It generates six initial states, then
uses the operation to produce the remaining states. Each state emits a
random rule from its group. The binary and ternary families use random
cancellative operations. The irregular family draws three-state tables
with distinct rows and distinct columns that violate cancellation. The
control draws each rule independently and uniformly.

A fit is any program chosen before the checks. Active counts the programs
that took effect. Exact recovery requires an active program to match
**the grouping, both lags and the entire table** of the teacher, after
canonical labeling. Short histories can have equivalent explanations.
A correct state prediction means the next rule belonged to the predicted
group. The final columns count planned questions for the hidden continuation
across the entire family.

| Family | Fits | Active | Exact recovery | Correct state when active | Previous questions | New questions |
|---|---:|---:|---:|---:|---:|---:|
| Two states | 885 | 326 | 314 | 326 | 2,007 | 1,871 |
| Three states | 807 | 463 | 426 | 463 | 1,999 | 1,800 |
| Irregular | 328 | 49 | 11 | 49 | 1,807 | 1,794 |
| Independent | 120 | 0 | — | 0 | 2,069 | 2,069 |
| Total | 2,140 | 838 | 751 | 838 | 7,882 | 7,534 |

The new plan was shorter on 346 histories and longer on one.
The other 3,749 lengths tied. On 22 activations the next pair
had never appeared during fitting or evaluation. CJ predicted
the correct group in all 22. All of these cases came from the
three-state cancellative family.

The irregular family illustrates why predicting a group and recovering
the underlying structure deserve separate scores. Only 11 of the 49
activated programs matched the teacher exactly. The others found
a different description that still predicted a group containing the
next rule. Multiple rules may share that group. The independent
control produced 120 fits, all of which stayed inactive.

### What happens after real answers

For every activation, the replay program runs the previous and current
native executables on four separate copies of the journal, one per
possible continuation. Each receives only the measurement it asks
for. The script records when the rule is uniquely identified, then
continues until permission to save. It saves the rule and checks
application at three new inputs. The first row below uses only the
generated continuation. The second gives all four next rules equal
weight, including the generated continuation.

| Activations only | Previous to identify | New to identify | Previous through saving | New through saving |
|---|---:|---:|---:|---:|
| 838 generated continuations | 1,657 | 1,391 | 2,074 | 1,903 |
| All 3,352 continuations | 6,894 | 7,198 | 8,495 | 8,630 |

On the generated continuations CJ used 171 fewer measurements than
the prior planner to reach a saved rule. With equal weight on
all possible next rules he used 135 more. The learned groups
help when a pattern persists and can be costly when it breaks. These
are measurements on four synthetic schedules, with the same initial
observation in each search.

### Reproduce the checks

The live comparison requires the [preceding release](https://github.com/Doughboyfressh/CJ-Universe/commit/1078e0552cb788fe0d2e69e6f9b77c3dbc31d274)
in local Git history. Add `--frozen` to the last command to check just
the fits and planned costs with the current executable.

```sh
./origin.sh build
python3 tests/representation_trials.py --full
python3 tests/representation_limits.py
python3 tests/representation_wire.py
python3 tests/profile_representation.py
python3 tools/replay_representation.py
```

## What happens when no table fits

When the fit fails, a [wider search](boundary.md) can infer how many
earlier states a rule needs. It shares the same planner and evidence.
The comparison above isolates the two-input method. The replay program
checks any wider intervention separately and keeps its effect out of
the earlier scores.

## What the result means

CJ can invent a finite binary operation for the current search and
discover a useful distinction between solutions. People still choose
the representation family, allowed sizes, lag range, evidence rules
and deployment test. A group describes a predictive relationship
within this history. Two members can produce different measurements
and have different meanings. There is no evidence here of unrestricted
mathematical invention or transfer across arbitrary domains.

A next experiment could keep a learned operation fixed and introduce
an unfamiliar set of rules. CJ would have to infer how the new rules
map to the old states from fewer examples than it would take to learn
a fresh table. A comparison with shuffled assignments would test whether
the learned structure actually transferred.
