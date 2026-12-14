# Learning what a question is worth

CJ can now ask a question about the search itself. **If I change the
first measurement, how many questions will that save?** He estimates
a signed number from earlier solutions. The number can be negative.
It controls which experiment starts a new search.

The [previous learner](evolution.md) could favor earlier solutions
and test when those choices failed. A limitation showed up on four
possible schedules. Picking a favorite made some paths shorter and
others longer. CJ needed a way to predict **which situation he was in**.

## A rule that was absent from recent memory

In this [test](../tests/utility_trials.py), four possible schedules
agree at input 0. The balanced search starts at 2 and needs one more
measurement whichever answer arrives. Starting at 1 can identify the
first schedule immediately. It can also leave three alternatives.

CJ tried different first questions on earlier solutions and learned
to use two clues. Each compares an earlier solution's answer with
the answer the first candidate would give in the current problem.

- **A** uses the last solution at input 2.
- **B** uses the solution three places back at input 3.

Agreement is 1 and disagreement is 0. The following table records what
would have happened on 14 solved cases. Both searches plan their later
questions with equal weight for every remaining candidate.

| A | B | Cases | Questions saved by opening at 1 | Estimated saving per case |
|---:|---:|---:|---:|---:|
| 0 | 0 | 3 | −2 | −2/3 |
| 0 | 1 | 3 | 3 | 1 |
| 1 | 0 | 3 | 3 | 1 |
| 1 | 1 | 5 | −3 | −3/5 |

The expression CJ fitted to those four means was

$$
G(A,B) = \frac{-90 + 225A + 225B - 441AB}{135}.
$$

CJ runs the expression. A positive result selects input 1. Otherwise
he asks about 2. The two inputs act like an exclusive OR. If either
one is hidden, the other can mean either a gain or a loss.

The test kept the method fixed while replaying the next six cases,
then four further validation cases. It used 9 questions versus 12
for the balanced search on the first six, then 6 versus 8 on the next
four. After 32 solutions, the first schedule had **not appeared in
the last four**. A was 0 and B was 1. CJ asked about 1, and the
answer identified that schedule in one measurement.

A different [teacher](../tests/utility_trials.py) led to a different
program. CJ compared input 2 one lesson back with input 1 three
lessons back. He learned to start at 3 only when **both** clues were
positive. Its coefficients were `[-84, 60, 42, 66]` with denominator
84. The engine received observations and ordinary saved lessons.
It never received the names of the logical operations, the seed of
the test or which future schedule the teacher would choose.

## Try it

After `./origin.sh build`, run this from the project root.

```sh
PYTHONPATH=tests python3 - <<'PY'
from cj import engine
from evolution_trials import prepare
from utility_trials import schedules

for seed, both, count in [(16851, False, 32), (29, True, 28)]:
    past = schedules(seed, conjunction=both)[:count]
    log, _, _, _ = prepare(past)
    audit = engine.run(log, view=len(log), audit=True)[-1]
    report = audit["strategy"]["utility"]
    print(report["status"], report["program"])
    print(report["context"], report["score"], audit["challenge"]["input"])
PY
```

The first run should print `[0, 1] 135 1`. The second should print
`[1, 1] 84 3`. The score in this output is the numerator.

To inspect a saved prediction in your own profile, use the full ID
returned by the original write.

```sh
./cj.sh "$memory" ask "How did you invent the search for $prediction?" --reply
```

## How CJ constructs a program

The existing [guarded operator search](search.md) supplies a bank of
questions and three to eight tied explanations. [Comparable lessons](assessment.md#how-the-comparison-works)
come from the same versioned journal as the decision. Duplicate saves,
withdrawn solutions and descendants of the target cannot add votes.

1. **Measure alternatives.** Build the cheapest uniform tree. For each
   admitted question, force it to the front and reuse the optimal
   uniform continuations. For every possible solution, record the
   original number of questions minus the number after the change.
   This includes the cost of the first question in both trees.
2. **Find clues.** Take the first eight binary splits in input order,
   or all if fewer. For each one, look back one to four solved cases.
   Try pairs of distinct clues. The new first measurement can be any
   admitted question, including a split outside those eight.
3. **Fit a signed evaluator.** Each pair partitions the 14 design cases
   into four groups. Require at least two cases per group, a nonzero
   gain or loss in each group, no conflicting signs within a group
   and at least three cases of positive savings overall. Ties count
   toward the mean. Both clues must affect the decision.
4. **Compile the result.** Interpolate the four means as
   `(a + b*A + c*B + d*A*B) / denominator`. The denominator is the
   product of the four group sizes, so ordinary integers suffice.
   Require a nonzero interaction term. Rank proposals by total
   questions saved using the better opening in each group, then by
   support in the smallest group. Break ties by lag and input for
   each clue, then by the proposed input.
5. **Freeze and test.** Only the winner goes forward. No later solution
   can change its probes, coefficients or chosen alternative within
   the same review.

The following windows count solutions from one. They advance by eight
when a new block is available, starting at solution 36.

| Solutions | Purpose |
|---|---|
| 1–4 | Supply the first lookbacks. |
| 5–18 | Fit the evaluator. |
| 19–24 | Check it against the rolling baseline and uniform search. |
| 25–28 | Validate it against the same two comparisons. |
| 29–35 | Monitor a frozen proposal for failure. |

On **each** test window the proposed search must beat both comparisons
by total question count and never choose the longer of the two paths
it scores. An equal path length is a tie. Across all ten cases its
advantage must survive removing its single best saving against each
comparison separately. An active [revision](revision.md) or
[evolved strategy](evolution.md) keeps priority. During monitoring,
one wrong sign or a longer path than the rolling baseline retires the
proposal for the rest of the block.

[Axiom](../cj/axiom.ori) fits the expression and performs the change to
the first question in Origin. The [host](../cj/engine.py) independently
derives the costs and winning expression from the admitted questions.
It checks the actual first question and every continuation, including
when an earlier proposal still has priority. The [wire tests](../tests/utility_wire.py)
reject fabricated coefficients, redrawn choices and later answers
used to select a program.

A real report triggers a new search. A forecast can influence which
measurement CJ suggests, while the report itself must still arrive
before CJ can learn or act. [Withdrawing evidence](../tests/profile_utility.py)
rebuilds the program and its retirement decision. No separate history
of simulated observations is stored.

## Beyond four schedules

The [exception tests](../tests/utility_limits.py) use earlier skills
that overlap on some inputs. With seven alternatives, the learned
evaluator combined inputs 6 and 7 and changed the first measurement
from the uniform choice of 6 to 9. The real answer, 18, let CJ save
the rule. He then returned 22 at the unmeasured input 11 and correctly
handled both endpoints, 0 and 999. With eight alternatives, 18 left
two candidates. The tree requested input 1 to separate them.

## What happens after the first question?

The four-schedule tests above were selected to expose particular
behaviors. Each test starts at two different common observations
and tries every possible next answer. The two planners re-plan after
each new report and fill any remaining gaps before saving a rule.
Three unmeasured inputs check the result.

| Live comparisons | Previous questions to identify | New questions to identify | Previous through saving | New through saving |
|---|---:|---:|---:|---:|
| Four expected continuations | 8 | 4 | 10 | 8 |
| All 16 continuations, including the four above | 32 | 36 | 40 | 44 |

One of the frozen trees predicted a tie on the second schedule.
Replanning after the first answer instead cost an extra question.
The new evaluator still learns from frozen path lengths. It cannot
yet predict every cost of re-planning or satisfying the requirements
for saving a lesson.

## Population comparison

The [replay script](../tools/replay_utility.py) uses seeds 81100
through 82123 for each of four families. It builds 28 solved cases,
keeps the 29th hidden and checks the new formula and planned path
lengths against an independent enumeration. Every history counts,
including cases where CJ declines to intervene.

The first two families use the exclusive OR and conjunction patterns
above with new seeds. The mixed family draws two distinct lagged probes,
a binary decision table that needs both inputs, and one of the two
outer schedules to use when the table fires. The remaining solution
is a random draw among the other three. Some generated problems
have too little variation to identify the rule. The fourth family
draws independently from all four schedules.

| Family, 1,024 histories each | Fitted | Active | First question changed | Earlier planned questions | New planned questions |
|---|---:|---:|---:|---:|---:|
| Exclusive OR | 303 | 98 | 42 | 1,965 | 1,931 |
| Conjunction | 224 | 22 | 4 | 2,063 | 2,061 |
| Mixed relations | 219 | 68 | 26 | 1,583 | 1,563 |
| Independent draws | 76 | 0 | 0 | 2,073 | 2,073 |
| **Total** | **822** | **188** | **72** | **7,684** | **7,628** |

At the hidden solution the new planned paths were shorter 59 times
and longer three times. All other lengths tied. The 68 active mixed
programs collectively used all ten possible sign patterns in which
both clues affect the choice. This counts what the programs did.
It does not establish that CJ identified the teacher's underlying rule.

For **every activation**, including cases where CJ kept the same first
question, the script ran both the previous and current native executables.
It revealed one measurement at a time, waited for permission to save,
saved the result and tested it at three fresh inputs. Each possible
next solution got an independent copy of the journal.

| Live replay on the active subset | Previous to identify | New to identify | Previous through saving | New through saving |
|---|---:|---:|---:|---:|
| 188 generated continuations | 359 | 305 | 450 | 411 |
| All 752 possibilities, including those 188 | 1,572 | 1,584 | 1,899 | 1,890 |

The all-outcomes comparison gives every next solution equal weight.
It removes the advantage of knowing which solution tends to come next.
The additional 12 questions to identify rules disappear when the
measurement budget includes gaps filled before saving. The position
of the common observation matters here. This population always starts
with input 0.

The 188 cases are a selected subset. The full comparison of planned
questions saved **56 out of 7,684**. The synthetic teachers deliberately
test relations expressible by this learner. None of these results
establish an advantage on arbitrary tasks.

### Reproduce the comparison

The live comparison requires the [prior commit](https://github.com/Doughboyfressh/CJ-Universe/commit/240c18b6423843fb0f858b050785d29d3b194d03)
in local Git history. Use `--frozen` on the final command to check
only the fitted programs and planned paths with the current compiler.

```sh
./origin.sh build
python3 tests/utility_trials.py --full
python3 tests/utility_limits.py
python3 tests/utility_wire.py
python3 tests/profile_utility.py
python3 tools/replay_utility.py
```

### How the representation can change

A [second experiment](representation.md) lets CJ group earlier solutions
and learn a binary operation on those groups. It uses the same lesson
sequence. The formula described here keeps priority when active.

### Where invention stops

People still specify the two-bit representation, the mathematical
form, the outcome to measure, how much support to require, and the
allowed change to the tree. CJ discovers the clues, their interaction,
the coefficients, the alternative question and the conditions under
which to choose it. The formula cannot create a new measurement outside
the admitted bank, change the final test or modify its own runtime.

A useful next experiment would let CJ compare the value of shortening
a planned path with the value of avoiding later gaps in the evidence.
The test should count what it actually takes to reach a correct,
reusable lesson after every new answer.
