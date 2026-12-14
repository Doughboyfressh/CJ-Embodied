# When should CJ change his search?

Suppose a search keeps taking more questions than another way of
solving the same problems. How much worse is enough to change course?
Which comparison matters, and how far back should CJ look?

CJ can build a warning rule and a replacement strategy together.
One rule he found was to look at the **last four solutions**. If the
usual planner needed **at least three extra questions** compared with
the shortest of the four paths on each case, give extra weight to the
**last two solutions**. The comparison, window, threshold and two
references all came from trying possible rules on saved lessons.

The outcome he optimizes is fixed. He tries to reduce the number of
measurements needed to distinguish the surviving explanations. A
separate check decides whether his proposed change earns a trial on
new tasks. No search strategy can give itself a better score, insert
evidence or grant permission to act.

## Run the example

In a fresh POSIX shell, run just the **first** block in the
[assessment walkthrough](assessment.md#try-it-in-a-new-profile).
That initializes a temporary profile, defines `cj_record` and `cj_save`,
and teaches four switches. Then run the following blocks in order.

Pin the same skills for every subject. Two common observations leave
four possible switches. Keep the target `w` unresolved throughout.

```sh
subjects="ma mb mc md me mf mg mh mi mj mk ml mm mn mo mp mq mr ms mt"
for subject in w $subjects mu; do
    cj_record catalog "$subject" v3
    cj_record scope "$subject" invent
    cj_record teach "$subject" 0 20
    cj_record teach "$subject" 6 16
done
cj_record predict w 3
prediction=$last
cj_revision() {
    ./cj.sh "$memory" ask "How did you revise the search for $prediction?" --reply
}
```

Each letter below chooses a real observation that distinguishes the
first switch (`p`) or the last switch (`s`). CJ sees only the observations.
He never receives the string or a scoring rule from the example.

```sh
sequence=ppssppsspssppsppspss
for subject in $subjects; do
    case "$sequence" in
        p*) cj_record teach "$subject" 2 12 ;;
        s*) cj_record teach "$subject" 4 24 ;;
    esac
    sequence=${sequence#?}
    cj_save "$subject"
done
cj_revision
```

The usual planner gives the first and last switches equal weight.
CJ's proposed change favors the last switch because both of the most
recent solutions used it. He asks for **w(4)** first.

| Questions on the replay | Usual planner | Always favor the last two | Use the learned condition |
|---|---:|---:|---:|
| Six examples used to design the rule | 10 | 10 | 9 |
| Four separate examples used to validate it | 8 | 8 | 7 |

Now let the next task use the first switch. Then withdraw the new
evidence and replay the same target.

```sh
cj_record teach mu 2 12
support=$last
cj_save mu
cj_revision
cj_record withdraw "$support"
cj_revision
```

CJ retires the proposed change after the first new solution makes it
costlier than the usual search. Withdrawing the report removes that
counterexample, restoring the earlier decision. Every read reconstructs
the comparison from the same profile.

## What CJ builds

A search must have three to eight tied operators and at least 20
[comparable solutions](assessment.md#how-the-comparison-works). Each
outcome must identify a single candidate using the current questions.
A duplicate save, retired lesson or descendant of the target cannot
supply another example. CJ uses the order in which lessons were saved.

For each trial, CJ reconstructs the [previous planner](assessment.md).
It chooses among four policies using only the preceding eight scored
cases, or fewer near the beginning. This choice can vary from one trial
to the next. Each policy builds a complete tree before the trial
reveals which branch to score.

| First review | Use of these solutions |
|---|---|
| 1–2 | Start the history. |
| 3–10 | Establish prior costs for the four policies. |
| 11–16 | Design a warning rule and a response. Also look for a recurring solution. |
| 17–20 | Test the single frozen proposal. A failed proposal cannot be exchanged for a runner-up. |
| 21–27 | Monitor a validated proposal for failure. |
| 28 | Start a new review. The design cases are now 19–24 and the validation cases are 25–28. |

Every eight additional eligible solutions advance the review. Removing
evidence can move the boundary back. These are reconstructed comparisons
using today's candidates and questions. They do not claim that these
questions were historically asked.

### A learned warning and response

CJ compares what the usual planner would have spent over the preceding
one to four trials with a reference. The reference can be any one of
the four policies or the shortest path on each **already solved**
trial. He tries the positive differences he observed as thresholds.

For each condition CJ can assemble two references to solutions one to
six cases back. Each reference adds two votes to the corresponding
candidate, starting from one vote for every alternative. Either
reference can be omitted. Repeating a reference adds four votes. This
gives 28 distinct pairs of offsets before accounting for coincident
outcomes.

A rule must trigger on two to four of the six design cases. It must
cost fewer questions than both the usual planner and using that
replacement everywhere. Ties favor fewer interventions, fewer
references, a shorter comparison window, the earlier reference in
policy order, a lower threshold, then smaller offsets. Validation
requires at least two interventions, a strict saving over the usual
planner and no increase over always using the replacement.

### A recurring solution

The condition above would exclude a replacement that works best on
every case. CJ also finds the shortest interval that reproduces all
six design solutions from prior ones. The maximum interval is the
number of earlier eligible lessons available at the start of design.
The proposed search gives that earlier solution weight three and each
other alternative weight one.

To win, the repeat must beat the usual planner and any qualifying
conditional rule on the six design cases. To pass validation, it must
match all four further solutions and save questions. In one
[longer test](../tests/revision_limits.py), CJ noticed that the last
ten of 36 eligible solutions reproduced the first ten. He proposed a
period of 26 and retired it on the next mismatch.

### What counts as a failure?

Once validated, either proposal retires on the first later case
where applying it would have required more questions. A repeat also
retires if its predicted alternative was wrong, **even if it saved a
question**. The [profile test](../tests/profile_revision.py) covers
both a cheaper mismatch and an equal-cost mismatch. This distinguishes
an accurate prediction of the next solution from a lucky first question.

Only new solved lessons can supply these checks. They cannot prevent
the first mistake when a pattern breaks. The comparison uses the
original tree for each trial. Live searches can re-plan after each
measurement, so the real cost can differ from the replay estimate.

### Beyond the first revision

At 28 comparable solutions CJ also [compares six ways to train a
strategy](evolution.md). The revision remains visible as a control.
When the new strategy qualifies, the tree uses its weights. The
comparisons below end at 27 solutions.

## Results on new tasks

The [native comparison](../tools/replay_search.py) tested every string
of length six or nine made of the two outer switches, including strings
that repeat at shorter intervals. Each string supplied eight histories
of 20 through 27 solved subjects. The nine-position family informed the
design. The six-position family was added as a separate check.

For each history, we kept all four possible next solutions. Each
planner started from the same two measurements, requested a new input,
received the corresponding real output from the test function and
re-planned until it could learn the rule. We then checked the saved
rule on two unused inputs on opposite sides of the switch. Each
version passed all **36,864 application checks**.

| Histories | Next solution | Previous questions | Revised questions | Change |
|---|---|---:|---:|---:|
| 512 from six positions | Pattern continues | 525 | 518 | −7 |
| 512 from six positions | Opposite outer switch | 1,019 | 1,026 | +7 |
| 512 from six positions | All four equally represented | 4,608 | 4,608 | 0 |
| 4,096 from nine positions | Pattern continues | 5,166 | 4,289 | −877 |
| 4,096 from nine positions | Opposite outer switch | 7,140 | 8,011 | +871 |
| 4,096 from nine positions | All four equally represented | 36,854 | 36,860 | +6 |

The last row in each group already includes the other two rows.
In the [independent simulation](../tests/revision_trials.py), an
early design that could learn only conditional changes took 5,168
questions on the continuing nine-position patterns. That result
prompted the separate test for a recurring solution.

On the nine-position family the revised search saved about 17% when
the pattern continued. It spent about 12% more when the next switch
was the opposite. With all four possibilities equally represented,
the simpler equal-weight policy took 32,768 questions on this family.
These exact synthetic tasks provide no evidence of a general advantage
on unfamiliar problems.

Evaluation itself also costs computation. The [eight-way case](../tests/revision_limits.py)
with 256 events, 25 eligible solutions and 19 question partitions
took 18,049,945 Fabric steps for the previous planner and 31,646,965
for the revised planner when auditing prediction 110.

### Reproduce the comparison

Use a checkout with the previous commit available locally. The first
test independently enumerates trees and runs selected cases through
both Origin targets. The two runs of `replay_search.py` test every
continuation using the compiled native programs. Each prints results separately
for lengths six and nine.

```console
./origin.sh build
python3 tests/revision_trials.py --full
git show b7077a620f4f11578eaf22b8c1732f5f9b06f05b:cj/axiom.ori > build/before-revision.ori
python3 tools/replay_search.py --source build/before-revision.ori
python3 tools/replay_search.py
```

CJ learns a criterion for changing his search and a program for
assigning weights. People still define the available operations,
the cost of a question, the qualification rules and the conditions
for retiring a proposal. Learning how much weight to give a fragile
pattern under uncertain conditions remains an open Phase 1 problem.
