# How CJ chooses what to ask next

Six saved rules agree with the measurements. A single question can
eliminate several of them. But two questions that eliminate the same
number of rules can leave **very different problems** for the next step.

CJ constructs a decision tree for the present alternatives. Each node
names a measurement. Each possible result leads to a smaller search.
Earlier solved tasks can change the tree without changing the target's
evidence, eligible rules or permissions.

## Run a search

Run the blocks in order from the repository root in one POSIX shell.
Each call starts a new process. The helper saves the ID of the last
event, so the example also checks that the search survives restarts.

```sh
memory="$(mktemp -d)/search.json"
./cj.sh "$memory" init >/dev/null
n=0
cj_record() {
    n=$((n + 1))
    last=$(./cj.sh "$memory" "$@" --op "demo-$n" |
        python3 -c 'import json, sys; print(json.load(sys.stdin)["event"]["id"])')
}
cj_save() {
    cj_record predict "$1" 0
    cj_record learn "$last"
}
cj_record teach a 0 10
cj_record teach a 1 11
cj_save a
cj_record teach b 0 20
cj_record teach b 1 21
cj_save b
for subject in p q r s t u; do
    cj_record catalog "$subject" v3
    cj_record scope "$subject" induce
done
cut=2
for subject in p q r s t u; do
    for x in $((cut-2)) $((cut-1)) "$cut" $((cut+1)); do
        if [ "$x" -lt "$cut" ]; then offset=10; else offset=20; fi
        cj_record teach "$subject" "$x" "$((x+offset))"
    done
    cj_save "$subject"
    cut=$((cut + 1))
done
cj_record catalog w v3
cj_record scope w invent
cj_record teach w 0 20
cj_record teach w 8 18
cj_record predict w 5
prediction=$last
./cj.sh "$memory" ask "How would you search for $prediction?" --reply
```

The six lessons switch from adding 10 to adding 20 at inputs 2 through
7. The new task reverses the calculations. Any of the six switch points
fits both reports. This is the tree CJ generates before receiving a
third measurement.

```mermaid
flowchart TD
    A["Measure w(3)"] -->|13| B["Measure w(2)"]
    A -->|23| C["Measure w(5)"]
    B -->|12| P["Switch at 2"]
    B -->|22| Q["Switch at 3"]
    C -->|15| D["Measure w(4)"]
    C -->|25| E["Measure w(6)"]
    D -->|14| R["Switch at 4"]
    D -->|24| S["Switch at 5"]
    E -->|16| T["Switch at 6"]
    E -->|26| U["Switch at 7"]
```

The leaves describe which of the current hypotheses survives. They
cannot authorize a prediction or a plan. An unexpected report can
eliminate every current hypothesis.

## Change the experience, keep the evidence

Teach a separate task called `z`. Its solution uses the fifth test,
which switches at input 6. Leave `w` alone.

```sh
cj_record catalog z v3
cj_record scope z invent
cj_record teach z 0 20
cj_record teach z 8 18
cj_record teach z 5 25
cj_record teach z 6 16
support=$last
cj_save z
./cj.sh "$memory" ask "How would you search for $prediction?" --reply
```

CJ now starts at **5**. A result of 25 leaves just switches 6 and 7
to distinguish. The earlier solution counts in the cost of asking
questions. It contributes no observation to `w`. Withdraw the report
behind that solution and ask again.

```sh
cj_record withdraw "$support"
./cj.sh "$memory" ask "How would you search for $prediction?" --reply
```

The first question returns to **3**. Follow one path with real reports.
Recheck the saved question after each measurement. The two remaining
rules after the second measurement need just one ordinary question.

```sh
cj_record teach w 3 23
./cj.sh "$memory" ask "$prediction" --reply
cj_record teach w 5 15
./cj.sh "$memory" ask "$prediction" --reply
cj_record teach w 4 24
cj_record predict w 7
./cj.sh "$memory" ask "$last" --reply
cj_record learn "$last"
```

The switch is at 5. CJ predicts **17** at input 7. The original
prediction was disputed, so saving the lesson requires a fresh prediction.

## What the program optimizes

For three to eight tied [operators](invention.md) in a current
`scope NAME invent` search, [Axiom](../cj/axiom.ori) does the following.

1. Consider inputs 0 through 999, skipping intervals where the
   grouping provably stays the same. A question qualifies when all candidates
   give reportable values and at least two differ. Keep the first input
   for each distinct grouping of candidates by answer. Stop after 32
   groupings and flag any additional grouping.
2. Start each candidate with weight one. By default, each distinct
   current subject with a matching saved operator adds one. With at
   least three comparable solutions, CJ [evaluates four policies](assessment.md)
   for assigning these weights. At 20 comparable solutions CJ can
   [revise the baseline](revision.md) after a separate validation.
   At 28 he can [compare methods of training a strategy](evolution.md)
   and compose a new one from the failures of its predecessors.
   A transferred test must use the same earlier test IDs and truth
   table. Its output roles may change.
   Whole lessons and literal exceptions require the same branches and
   exception inputs. A target and its descendants cannot vote for it.
3. For each question that separates the surviving candidates, solve the
   smaller search for every possible reply. Cache each subset's solution.
   The cost is the sum of the remaining candidates' weights, plus the
   costs of all child searches. A group that cannot be separated by the
   available questions costs zero and stays together.
4. Choose the lowest cost at each subset. Break ties by shorter worst
   path, then smaller input. Show the first question as the ordinary
   challenge. Show the tree and its supporting lessons in `strategy`.

The ordinary planner minimizes the weighted total number of questions for identifying
the current candidates as far as the admitted questions permit. The
weights encode preferences. They are uncalibrated. Rechecking
after a real report can produce a different tree. The tree is derived
from the same persistent journal and has no write access.

At 28 eligible solutions, a [learned estimate of savings](utility.md)
can replace the first split. In this case the first question can differ
from the cheapest equal-weight choice. Each remaining subtree still
minimizes uniform path cost. The reported cost counts the full tree
including the chosen opening.

At the same threshold, CJ can [group solutions into states and learn
how they combine](representation.md). If the proposal passes both
comparisons and no earlier program is active, the optimizer gives
each member of the predicted group weight one plus the total number
of candidates. Every other candidate keeps weight one. The entire
tree can change. The audit preserves the previous recommendation
in `strategy.utility.weights` and the result of this stage in
`strategy.representation.weights`.

If no two-input program fits, CJ can [find the minimum set of earlier
states needed to separate conflicting outcomes](boundary.md) and learn
an equation on those inputs. A passing equation uses the same weight
rule and the same optimizer. The result is in `strategy.boundary.weights`.

If neither kind of equation fits and identical six-group histories
give opposite results, CJ can [learn how events act on hidden states](language.md).
The same planner tests the predicted group. From 28 through 35 eligible
solutions, `strategy.language.weights` gives the final weights.
The optional paired test changes no evidence or permissions.

From 36 eligible solutions onward, `strategy.constructor.weights`
gives the final weights. If all three current models lack a fit, CJ can
[learn a new update for an earlier machine](constructor.md) from eight
further solutions. Six checks and four validation cases test the update.
An active update gives each member of the predicted group weight five
and each remaining candidate weight one. Otherwise CJ keeps
`strategy.language.weights`. Experiments on the generated machine
leave the question tree unchanged.

## Results and limits

Run `python3 tests/strategy_trials.py --full` after `./origin.sh build`.
Across 25 sets of six boundaries, [the trials](../tests/strategy_trials.py)
reveal the correct measurement only after each request. An independent
enumerator checks the tree against all possible separating trees on
these small tasks. The two searches start from the same measurements
and six candidates.

| Result over 150 tasks | First disagreement | Synthesized tree |
|---|---:|---:|
| Identified within three more measurements | 75 | 150 |
| Measurements to resolve all tasks | 500 | 400 |
| Longest path | 5 | 3 |

After identification both searches saved the rule and answered all
300 application checks correctly. Each task had two new target inputs,
one on either side of the true boundary. At least one distinguished a
rival rule.

The budget counts measurements. When the tree was introduced,
the first audit on the 61-event example above used 857,108 Fabric
steps with the previous implementation and 940,437 with the tree.
Scanning all 1,000 inputs for the tree used
2,934,706 steps before [skipping equivalent intervals](architecture.md#designing-a-sequence-of-experiments).
The two tree implementations produced identical output.

These results cover synthetic, noise-free tasks whose
true rule is represented among the candidates. A separate case gives
three questions the same immediate split. Looking ahead reduces the
longest path from four to three.

### When memory costs more

The [restart test](../tests/profile_strategy.py) gives CJ four possible
rules. Without earlier successes each takes two questions. Two saved
tasks favor the first rule. The new costs are 1, 2, 3 and 3 questions.
Across six tasks where the first rule occurs three times, that costs
**11 instead of 12**. If the last rule occurs three times, it costs
**15 instead of 12**. Withdrawal restores the earlier tree.

With more solved tasks, CJ can [compare this voting rule](assessment.md)
with three alternatives. A policy that did well on earlier
solutions can still be misled by a change in the next task. CJ can also [evaluate the benefit of a different first question](utility.md).
The available experiments and the final cost per measurement remain fixed.
