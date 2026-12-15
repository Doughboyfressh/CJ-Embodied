# When a rule needs more information

CJ used to combine exactly two earlier states. He can now find evidence
that no pair will work, infer the smallest number of inputs needed for
a particular grouping of solutions, and learn an equation on them.
He can also derive checks on that equation from the combinations he has
observed.

The question is practical. When two histories look identical to a rule
and lead to different answers, **what distinction did the rule lose?**

## One lesson decides which comparison to make

In this [experiment](../tests/boundary_trials.py), four rules called
`p`, `q`, `r` and `s` agree on the initial measurement. The first 28
saved solutions, in order, are

```text
pspspqqprsprqrrrrqssspqqpqqs
```

CJ received the ordinary teaching records. The teacher kept its grouping
and equation private. CJ grouped `p` and `q` into state 0, and `r` and
`s` into state 1. For this grouping, all 15 ways to select two of the
last six positions give conflicting results on the twelve fitting
cases. All 20 ways to select three positions also fail.

CJ chose four inputs. A is the state one solution back, B two back,
C three back and D six back. The table shows pairs of cases where
removing the specified input would leave identical inputs predicting
different results. The bits are in ABCD order.

| Input removed | Earlier case | Other case | Their results |
|---|---|---|---|
| A | 0001 | 1001 | 0 and 1 |
| B | 0010 | 0110 | 0 and 1 |
| C | 0010 | 0000 | 0 and 1 |
| D | 0001 | 0000 | 0 and 1 |

These witnesses justify each input in this particular rule. Testing
all smaller subsets establishes the minimum for the grouping.

The learned equation is

$$
y = 1 \oplus A \oplus C \oplus AC \oplus BC \oplus D.
$$

Multiplication means both bits are 1. The XOR operation gives 1 when
an odd number of terms are 1. There is a shorter way to read the result.

- When C is 0, ask whether A and D are equal.
- When C is 1, ask whether B and D differ.

CJ learned which past states to compare and when to change the
comparison. The interpretation above follows by substituting the two
values of C into the equation.

On six checks and four separate validation cases, the proposed trees
used **14 questions**, compared with 20 for each control. The next
combination, 1000, had never appeared during fitting or evaluation.
The equation predicted state 0. CJ asked about input 1, identifying
the teacher's next rule `p` in one measurement. A different answer
would leave `q`, `r` and `s` in contention. Sharing a state preserves
each rule's separate identity.

## A check CJ can derive from the equation

In this example the outputs at the following eight combinations have
to XOR to zero.

| ABCD | 0000 | 0100 | 0010 | 0110 | 1001 | 1101 | 1011 | 1111 |
|---|---|---|---|---|---|---|---|---|
| Output | 1 | 1 | 0 | 1 | 1 | 1 | 1 | 0 |

Every possible term through degree two evaluates to 1 an even number
of times across these rows. That is true even for terms absent from the final
equation. Consequently any one of the eight answers is forced by the
other seven. The four remaining training combinations have no such
check. This is how CJ computes **8 recoverable inputs out of 12**.

For each test, all copies of the input are considered missing at once.
The grouping, selected delays and degree stay fixed. This measures
internal consistency. Only a later case can show whether the equation
continues to describe the world.

A [five-input example](../tests/boundary_wire.py) makes that distinction
visible. The fit contains only nine of 32 possible inputs. CJ derives
seven minimal parity checks covering eight inputs. The all-zero input
appears twice, but hiding both copies makes its answer ambiguous. All
ten subsequent checks use combinations absent during fitting. The
next case is new again. CJ predicts the correct group.

## What assumption forces a new prediction?

CJ can explain an extrapolation by giving both a deduction and a
competing equation. For the new input 1000 above, the [verifier](../cj/engine.py)
finds seven earlier lessons.

| Lesson in the example journal | 111 | 119 | 127 | 131 | 135 | 139 | 151 |
|---|---|---|---|---|---|---|---|
| ABCD | 0010 | 0000 | 1100 | 0110 | 1010 | 0100 | 1110 |
| Output | 0 | 1 | 0 | 1 | 0 | 1 | 1 |

Add 1000 and these are all eight settings of A, B and C with D fixed
at zero. Every term of degree two or less is 1 an even number of times
over the eight settings. So the missing output must equal the XOR of
the seven known ones, which is 0. This holds for **every** quadratic
or simpler rule with these states and positions.

How much more freedom would a competing rule need? The verifier
constructs the following cubic.

$$
y' = 1 \oplus AB \oplus C \oplus BC \oplus ABC \oplus D \oplus AD \oplus ABD \oplus CD \oplus BCD.
$$

It agrees on all 12 fit cases and all ten subsequent outcomes. At
1000 it gives 1. The deduction rules out every lower degree, and the
competing equation shows degree three is enough to disagree.

For an active wider rule facing an unseen input, the verifier puts
the new input last and adds product terms in order of increasing
degree. Each term gives a column of bits, one per distinct input.
As long as the last row depends on earlier rows, they supply the
deduction and the IDs of the lessons supporting it. At the first
degree that separates the last row, a combination of columns is
zero everywhere except that row. Adding it to the original equation
reverses exactly the forecast among those inputs.

This explanation runs after the search decision. It can use the
comparison and monitoring cases because the competing equation
cannot enter the search. The [tests](../tests/boundary_trials.py)
also cover a case where all 15 other inputs have been seen. There
the first disagreement needs degree four.

## How the boundary changes

The [Origin learner](../cj/axiom.ori) and the [host verifier](../cj/engine.py)
read the same eligible solutions from [persistent memory](memory.md).

1. At 28 eligible solutions, try the [two-input model](representation.md)
   first. If it fits, keep that choice through evaluation. A poor
   validation result cannot reopen design. A search already solvable
   in one question skips the fit.
2. Otherwise try binary groupings of the candidates. Each group needs
   at least two fit outcomes. For every pair of opposite outcomes,
   mark the positions among the previous six solutions where their
   states agree. No subset of those positions can distinguish the pair.
3. Find the smallest sets of positions that distinguish every such
   pair. Skip groupings where two inputs suffice or even six cannot
   separate the cases. Every candidate must occur as an input or output
   of a fit case for the selected lags.
4. For each minimum set, begin with the constant and the individual
   bits. Add higher-order products only when needed. Solve the equations
   over the two-element field. Require a unique coefficient vector and
   more distinct observations than coefficients. A rule that needs one
   free choice per observed combination leaves no independent test.
5. Prefer fewer inputs, then lower degree, then more recoverable
   combinations and more distinct observations. Break remaining ties
   by the numeric lag mask and then the binary grouping in candidate
   order. The nearest position uses the low bit of the mask.
6. Freeze the proposal. [The usual planner](search.md) favors every
   member of the predicted group but retains all candidates. Require
   every state to be correct and strictly fewer total questions than
   both the rolling and uniform searches in each of the two windows.
   Earlier active strategies keep priority. A later wrong state or
   extra question against either control retires the proposal.

Origin tracks which observations participate in each equation as it
reduces the rows. The verifier reduces columns independently. It
enumerates minimal sets of observations that must agree in parity.
[The test oracle](../tests/boundary_trials.py) also tries all coefficient
assignments and flips individual outputs to see which are forced.

The same review advances by eight solutions at a time. In one open
task, the first fit used positions 1, 2, 3 and 5. At 36 eligible
solutions the new fit used just 2, 4 and 5. A [profile replay](../tests/profile_boundary.py)
also checks a contradictory observation, a correction that invalidates
a saved lesson, explicit relearning and withdrawal. The new rule has
no authority to answer, act or create evidence on its own.

## Limits that remain

People still specify the six candidate positions, binary groupings,
polynomial language, ranking preferences and promotion test. The
twelve fitting cases permit at most eleven coefficients. They also
impose a less obvious limit on the number of inputs.

A quadratic in six bits requires 22 coefficients. A linear rule needing
all six bits has to XOR all six with an optional constant. Comparing
two consecutive equations forces the state sequence to repeat after
seven positions. That gives at most seven distinct inputs for seven
coefficients. The [six-input test](../tests/boundary_limits.py) shows
why CJ abstains even with a perfect continuation. **Five inputs are
attainable** under these constraints. The mathematical machinery is
established. CJ discovers an equation and its checks for this task.

When neither the two-input learner nor the wider equation fits,
CJ can [learn a state machine and derive its operations](language.md).
This next experiment keeps the same evidence and planner. The comparison
below continues to measure the wider equations in isolation.

## Population comparison

The [replay](../tools/replay_boundary.py) uses 512 histories per family,
with seeds 107500 through 108011. The first 28 solutions go to CJ. The
29th is reserved to measure the selected plan. A structured teacher
chooses a binary grouping of four rules, six initial bits and a subset
of earlier positions. It generates later states and draws a rule from
each state. Linear teachers XOR three to five inputs with an optional
constant. Quadratic teachers mix three or four inputs with at least
one interaction. Random tables assign an independent bit to each
combination of three to five inputs. The independent control draws
the rule directly on every step.

| Family | Wider fits | Active | Exact recovery when active | Previous planned questions | New planned questions |
|---|---:|---:|---:|---:|---:|
| Linear | 274 | 115 | 84 | 993 | 949 |
| Quadratic | 83 | 9 | 8 | 954 | 950 |
| Random table | 83 | 5 | 1 | 962 | 961 |
| Independent | 146 | 0 | — | 1,021 | 1,021 |
| **Total** | **586** | **129** | **93** | **3,930** | **3,881** |

All 129 active programs predicted a group containing the next rule.
Only 93 matched the teacher's grouping, delays and complete operation.
Of the active programs, 84 had three inputs, 38 had four and seven
had five. Ten encountered a previously unseen input combination on
the hidden continuation. All ten came from linear teachers. With CJ's
groupings and lags held fixed, reversing the forecast without changing
any observed result required a minimum degree of three in nine cases
and four in one case.

Chance fits are possible. In the older [strategy experiment](../tools/replay_evolution.py),
the independent sequence at seed 763 activated a four-input rule. The
next solution happened to belong to the predicted group. The generator
still drew those solutions independently.

For every activation, both native releases also received one requested
measurement at a time. Each tried every possible next rule on its own
copy of the journal, saved the solution when permitted and applied it
at three fresh inputs.

| Activations only | Earlier to identify | New to identify | Earlier through saving | New through saving |
|---|---:|---:|---:|---:|
| 129 generated continuations | 256 | 230 | 317 | 289 |
| All 516 continuations, equally weighted | 1,080 | 1,106 | 1,315 | 1,316 |

The search gained 28 measurements through saving on the generated
continuations. It cost one extra across all possibilities. Most of
the observed benefit came from the linear family.

## When the checks disagree

Removing the recoverability preference changed **zero choices** in
the 2,048 histories above. The measured savings therefore give no
evidence that the preference itself helped.

In a [selected comparison](../tests/boundary_trials.py), two linear
rules each fit seven distinct inputs using four earlier states. One
could reconstruct seven of the seven, the other six. Choosing the
former predicted all ten later states and took 16 questions. Without
the recovery preference, the competing rule predicted seven correctly
and took 20. It stayed inactive.

Does that advantage survive if either rule could be right? A
[paired replay](../tools/replay_boundary_pairs.py) combines two streams
of bits into four possible solutions. It varies the first six bits,
the constant in each equation and all 24 assignments of names to
solutions. It keeps the 72 distinct histories of length 18 where the
old learner cannot fit and the recovery preference changes the choice.
Selection uses only those first 18 solutions.

For each history we let each rival generate ten more solutions in turn.
We reuse four sets of random draws to choose between members of a group
(seeds 14810–14813). We then price both possible next solutions in the
teacher's predicted group. The native planner is checked against an
independent enumeration. The comparison uses that enumeration with
just the recovery preference removed.

| Process that continues | Histories | Active with preference | Active without | Questions with | Questions without |
|---|---:|---:|---:|---:|---:|
| Higher recovery | 288 | 112 | 0 | 1,063 | 1,159 |
| Lower recovery | 288 | 0 | 130 | 1,141 | 1,037 |
| **Total** | **576** | **112** | **130** | **2,204** | **2,196** |

Each approach predicted a group containing the next solution in 864
of 1,152 cases, counting proposals even when inactive. Preferring the
rule that could reconstruct more of the past **cost eight extra
questions** on this constructed comparison. A deduction can be valid
within one model while the choice of model remains uncertain.

### Can two observations settle a disagreement?

An offline experiment gives the same two proposals two fresh observations.
If exactly one proposal fits both, the experiment selects it. Otherwise
it abstains. Eight later outcomes test the choice. A final hidden outcome
measures whether a perfect run of eight continues. These observations
play no part in the live planner's design or validation.

The replay uses 16 new sets of draws (seeds 16200–16215) shared across
the 72 histories. Each rival takes a turn generating the first two
observations. In the independent control the draws select solutions
directly. This gives matched comparisons with repeated draws.

| Process | Histories | Selected | Passed all eight | Final hits / passes | Higher recovery alone, final hits / passes |
|---|---:|---:|---:|---:|---:|
| Same rule throughout | 2,304 | 1,764 | 1,764 | 1,764 / 1,764 | 1,152 / 1,152 |
| Switch after two | 2,304 | 1,764 | 6 | 6 / 6 | 1,157 / 1,157 |
| Switch after ten | 2,304 | 1,764 | 1,764 | 894 / 1,764 | 576 / 1,152 |
| Independent | 1,152 | 408 | 0 | — | — |

When the process stayed stable, the two observations helped select
more rules that kept predicting correctly. When it changed immediately
after selection, the eight checks caught all but six of those choices.
When it changed just before the final outcome, both approaches fell
to about half correct. These are group predictions in a controlled
experiment. They do not measure question costs or confer permission
to use a proposal.

## Try it

After `./origin.sh build`, run this at the repository root.

```sh
PYTHONPATH=tests python3 - <<'PY'
from cj import engine
from evolution_trials import prepare

past = "pspspqqprsprqrrrrqssspqqpqqs"
log, _, value, _ = prepare(past)
view = len(log)
state, audit = engine.run(log, view=view, audit=True)[-2:]
report = audit["strategy"]["boundary"]
print(report["status"], report["program"])
print(report["operands"], report["predicted"], report["members"])
print(report["extrapolation"])
print([sum(t[k] for t in report["trials"]) for k in ("cost", "baseline", "uniform")])
x = audit["challenge"]["input"]
solved = engine.run(log + [f"teach w {x} {value('p', x)}"], view=view, audit=True)[-2]
print("Question", x, "remaining rules", len(solved["stages"][0]["operators"]))
PY
```

For a saved prediction ask `How did you change your learning limits for PROFILE:N?`
to inspect the [audit fields](memory.md). The live replay needs the
[previous release](https://github.com/Doughboyfressh/CJ-Universe/commit/22eaab6cb9938de80084d5a03a93dd0b8f4dfa8e)
in local Git history. Add `--frozen` to the main replay to skip follow-up
measurements.

```sh
python3 tests/boundary_trials.py --full
python3 tests/boundary_limits.py
python3 tests/boundary_wire.py
python3 tests/profile_boundary.py
python3 tools/replay_boundary.py
python3 tools/replay_boundary_pairs.py
python3 tools/replay_boundary_pairs.py --pilot
```
