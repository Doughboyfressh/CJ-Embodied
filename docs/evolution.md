# Can CJ improve the way he invents a search?

A wrong guess can still lead to a good first question. If the goal is
to identify a rule cheaply, should a learner react to guessing wrong or
to spending too many questions? Should it pay attention to both?

In one [profile with three possible rules](../tests/profile_evolution.py),
CJ tried six answers to those questions. The winning method favored
accurate guesses during training and used **extra questions** to detect
trouble. CJ then used that method to grow a new rule, twice.

1. Start by favoring the last solution.
2. If that starting rule would have been slow two cases ago, favor the
   solution two cases back instead.
3. If **the rule from step 2** would have been slow on the preceding
   case, favor the solution three cases back. Otherwise use step 2.

The distinction mattered. On the next-to-last validation case, the
starting rule needed one question and the first change needed two.
The starting rule gave no warning. The first change’s failure let the second
change solve the last validation case in one question.

| Replay | Starting rule | First change | Second change | Rolling baseline | Proposed revision |
|---|---:|---:|---:|---:|---:|
| Six design cases, questions | 10 | 9 | 8 | 11 | 10 |
| Four validation cases, questions | 7 | 7 | 6 | 8 | 8 |
| First later case, questions | 1 | 1 | 2 | 1 | 2 |

CJ changed his recommendation from `z(2)` to `z(1)`. The loss on the
next case retired the strategy. Withdrawing the report behind that
loss restored it. The target remained disputed the whole time.

## Try the replay

From the project root, run the following after `./origin.sh build`.
This example asks about the **same prediction** after successive
lessons. The sequence is a selected demonstration with four possible
schedules. The engine receives measurements and saved lessons.
Only the test program knows the letters naming the schedules.

```sh
PYTHONPATH=tests python3 - <<'PY'
from evolution_trials import SEQUENCE, prepare
from cj import engine

log, _, _, examples = prepare(SEQUENCE, ask_first=True)
target = log.index("predict w 2") + 1
for n in (28, 29, 31, 32, 35, 36):
    prefix = log[:examples[n - 1][0]]
    audit = engine.run(prefix, view=target, audit=True)[-1]
    report = audit["strategy"]["evolution"]
    print(n, report["status"], report["program"], audit["challenge"]["input"])
PY
```

After 29 solutions the second change asks about input 3. Its parent
would have asked about 1. The next rule is identified in one question
instead of two. After 31 the same choice costs an extra question.
Lesson 32 retires the program. It stays retired until a new review at 36.

Identification and permission to save are different. With the common
measurement at input 4, the first win also reduces the number of
questions needed to save the solution from three to one. Move the
common measurement to input 0 and both searches need three. The
[full test](../tests/evolution_trials.py) tries all four possible
answers at both checkpoints, fills gaps, saves each solution and
checks it on three unmeasured inputs.

For a prediction in an existing profile, ask
`How did you improve the search for PROFILE:N?` with the saved
prediction ID. The [profile guide](memory.md) describes the reply.

## How CJ compares methods

The search uses the same three to eight tied operators, current
question bank and [eligible lessons](assessment.md#how-the-comparison-works)
as the previous planner. A **lag** is a count back through these
solutions. Lag 1 gives the last solution weight three and all others
weight one. The [tree optimizer](search.md) plans questions using
those weights. Four possible lags supply four paths for each solved
case. The cost is the number of questions along a path.

Each method combines one signal with one penalty.

- **Miss** means the favored candidate differed from the solution.
- **Slow** means the chosen path was longer than the shortest of
  the four lag paths for that case.
- **Penalty** adds zero, one or two to the training cost per miss.
  A method can penalize misses while using slowness to trigger a change.

The first review needs 28 comparable solutions. Numbers below count
from one. Each additional block of eight advances all windows by eight.

| Solutions | What CJ can do with them |
|---|---|
| 1–8 | Supply lag references and earlier results for nested conditions. |
| 9–14 | Train one pilot program for each of the six methods. |
| 15–18 | Score each frozen pilot by questions alone. Choose one method. |
| 19–24 | Discard the pilot programs and start again with the winning method. |
| 25–28 | Assess the new frozen program against both earlier planners and every ancestor. |
| 29–35 | Look for corroboration or retire the program on its first loss to either earlier planner. |

In the three-rule example the six pilots took **6, 6, 6, 5, 6, 5**
questions. Ties favor the lower penalty, then the miss signal.
The winner used the slow signal and a penalty of one. Its pilot
was simply lag 2. The fresh program was `[1, 2, 2, 1, 3]`.

### What gets invented

The first number is the cheapest starting lag on six training cases,
breaking ties toward the smallest lag. Each subsequent pair gives
a delay of one or two and a replacement lag from one to four.
CJ tries every pair against the frozen parent. A condition must fire
on two to four of the six cases. Among strict improvements in training
cost he takes the lowest cost, then the smaller delay, then the smaller
lag. He stops on the first failed generation or after two changes.

The new building block is the parent program's failure on an earlier
case. To evaluate it CJ runs that program as of the earlier case,
including its own conditions. When the condition is false, CJ runs
the parent for the current case. Each call decreases the depth.
An earlier case can supply a signal only after it has been solved.

### When a win is too fragile

The finished program must save **actual questions** on both the six
design cases and the four validation cases, totaled separately.
The controls are its starting rule and any intermediate change,
the [rolling baseline](assessment.md) and the proposed
[revision](revision.md) wherever its condition fires. The revision
remains a comparison even if it failed its own test. No other method
gets a second try on these validation cases.

CJ then checks how much the result depends on one example. For each
earlier planner he adds up the savings on validation and later cases,
then subtracts the largest single saving. Both remainders must be
positive. This omits a score while keeping all past choices fixed.
Withdrawing actual evidence does more work because it rebuilds the
entire history.

In a [second profile](../tests/profile_evolution.py) the savings
after omission were **0 and −1**. CJ kept the previous search and
tracked the proposed program as **provisional**. One later win
brought the remainders to 1 and 0. A second win qualified it.
A loss to either planner during monitoring would have retired it
even before it took over. A tie leaves the comparison open.

These are hypothetical searches reconstructed from the journal.
[Axiom in Origin](../cj/axiom.ori) designs and selects the programs.
The [host](../cj/engine.py) verifies path witnesses and independently
reconstructs the choices and scores. The four lag paths on the later
cases already exist in the revision evidence. Only the 14 earlier
rows need extra paths. No fitted program, imagined observation or
second learning history is written into the profile.

## Measuring the effect

A [four-schedule example](../tests/evolution_trials.py) isolates the
effect of choosing a training method. Using only the miss signal and
no penalty produced lag 3 with no further edits. Selecting a method
produced `[3, 2, 4]`, reducing validation questions from eight to six.
But the cost of identifying each possible next schedule went from
**2, 2, 2, 2** to **2, 3, 3, 1**. If the four schedules are equally
likely, the earlier tree is cheaper on average. In a second example
a better pilot produced exactly the same new program as the fixed
method.

### Does the validation advantage carry over?

The [comparison script](../tools/replay_evolution.py) builds independent
journals of 28 solved subjects. Every journal has four possible next
schedules. The compiled native planner sees the same starting observation
for all four. It receives no information about the 29th solution.
The script verifies the chosen method, all seven programs, deployment
status, weights and all four planned paths against an independent
enumeration. It then scores the hidden solution using the frozen tree.
This measures identification cost. Replanning after an observation and
obtaining permission to save can change the operational cost.

The first sample used every binary pattern of length ten, 1,024 sequences
of independent four-way draws and two groups of 1,024 noisy sequences.
Each noisy sequence followed a rule that switched lags after a miss, with
a one-in-four chance of drawing a random solution instead. One group
used two possible outcomes and the other used four.

On these **4,096 histories**, the pilot comparison chose a nondefault
method 315 times. The resulting program differed from the fixed method
107 times. Including every proposal, even failed ones, saved 56 questions
on the four validation cases per history (28,784 versus 28,840). Yet
using every accepted proposal on the next case cost **6,368 questions**
against **6,359** for the prior planner. That failure motivated the
single-case check. It held 19 of the 38 proposals back and brought the
cost down to **6,364**. These counts informed the design.

We then kept the code fixed and ran **16,384 additional trials**.
These used all 4,096 binary patterns of length 12 and 4,096 seeds
starting at 20261214 for each of the other three families. The
pattern lengths and random seeds changed. Some short cycles and
randomly generated histories can occur in both samples.

| Family | Previous planner | Fixed method | Selected method without the single-case check | Selected method with the check |
|---|---:|---:|---:|---:|
| Twelve-position patterns | 4,474 | 4,474 | 4,474 | 4,474 |
| Independent four-way draws | 8,260 | 8,261 | 8,268 | 8,261 |
| Two-way noisy rule | 5,393 | 5,393 | 5,391 | 5,393 |
| Four-way noisy rule | 7,483 | 7,471 | 7,463 | 7,470 |
| **Questions on the next case** | **25,610** | **25,599** | **25,596** | **25,598** |

The fixed method always used the miss signal with zero penalty and
the same single-case check. The selected method chose a different
training method 1,232 times and built a different program 307 times.
Its raw validation total improved by five questions across all
proposals (113,785 versus 113,790). After the deployment checks, it
saved **one** question over the fixed method. The single-case check
reduced losses on independent draws but cost two questions in aggregate
compared with omitting the check.

Relative to the previous planner, the final version saved a question
in 20 trials and spent an extra one in eight. It activated 49 proposals
and kept 48 provisional. Only **one** active program had two changes
in this sample. On that trial (four-way noisy rule, seed 20265215),
the program `[1, 2, 4, 1, 3]` gave the same tree as the prior planner.
Both identified the hidden answer in one question.

The targeted examples establish that a second change *can* alter a
decision. The larger sample gives little evidence that the added
depth improves decisions in general. Most of the measured gain came
from allowing a single change. A strategy can improve its validation
score and still be worse on the next problem.

### Cost of evaluating the search

These Fabric step counts compare [the prior planner](https://github.com/Doughboyfressh/CJ-Universe/commit/3b937e66b3e0ac8392f63bf7ba18b152f42cf9f4)
and the current implementation on identical audits. Replaying early
cases changes which trees the shared cache builds first. The step
difference can go either way.

| Audit | Events | Prediction | Earlier steps | Current steps |
|---|---:|---:|---:|---:|
| [Four schedules](../tests/evolution_trials.py) with 29 solutions, starting at input 0 | 203 | 203 | 8,784,055 | 8,793,879 |
| [Four choices](../tests/evolution_limits.py) with 38 solutions | 256 | 28 | 13,436,604 | 13,366,820 |
| [Eight choices](../tests/evolution_limits.py) with 32 solutions and four duplicate saves | 256 | 60 | 19,141,276 | 18,783,290 |

Use `FABRIC_STATS=1 ./origin.sh run-fabric cj/axiom.ori --engine --view N --audit`
with a journal on standard input to measure an audit. These counts are
specific to the inputs above. They do not predict wall time.

### Reproduce the tests

```sh
./origin.sh build
python3 tests/evolution_trials.py --full
python3 tests/evolution_limits.py
python3 tests/evolution_wire.py
python3 tests/profile_evolution.py
python3 tools/replay_evolution.py
python3 tools/replay_evolution.py --fresh
```

### Limits

CJ composes new tests of earlier programs and chooses how to train
them. People still supply the failure signals, penalties, maximum
depth, lag ranges, cost of a question and acceptance rules. The
tests concern short synthetic histories and numeric operators. A
successful strategy can direct the next measurement. It cannot add
an observation, approve an answer, save a lesson or authorize an action.

The [next experiment](utility.md) estimates the cost of changing
the first question before taking that risk. Its report keeps the lag
recommendation visible. The comparison script on this page still
scores that earlier recommendation when the newer evaluator takes
over. The new experiment separately measures what happens after
each real reply.
