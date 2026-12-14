# Can a discovery change what CJ searches for next?

A lesson can answer two questions. **What value does it give?** And
**when does it switch away from its first skill?** In `scope NAME invent`,
CJ can keep the second part, give it new output skills and learn a
relationship between two earlier switches. We call that reusable
yes-or-no test a *selector*.

The key comparison uses the **same four reports** before and after two
discoveries. With the initial skills CJ cannot choose between 120 and 225
at input 5. After he learns the switches he predicts 225. A later task
uses that relationship with the output skills reversed.

## Run the comparison

Run these blocks in order in one POSIX shell from the repository root.
Each call starts a separate process. The shell helpers pass measurements
to CJ and retrieve the IDs assigned by his journal.

```sh
memory="$(mktemp -d)/operators.json"
./cj.sh "$memory" init >/dev/null
cj_record() {
    ./cj.sh "$memory" "$@" >/dev/null
}
cj_examples() {
    subject=$1
    shift
    x=0
    for y in "$@"; do
        cj_record teach "$subject" "$x" "$y" --op "sample-$subject-$x"
        x=$((x + 1))
    done
}
cj_save() {
    prediction=$(./cj.sh "$memory" predict "$1" 5 --op "predict-$1" |
        python3 -c 'import json, sys; print(json.load(sys.stdin)["event"]["id"])')
    cj_record learn "$prediction" --op "save-$1"
}
cj_search() {
    cj_record catalog "$1" v3 --op "catalog-$1"
    cj_record scope "$1" invent --op "scope-$1"
}
cj_examples a 1 3
cj_save a
cj_examples b 20 23
cj_save b
cj_examples c 100 104
cj_save c
cj_examples d 200 205
cj_save d
cj_search r
cj_examples r 100 205 210 112
./cj.sh "$memory" ask "Which operator explains r of 5?" --reply
```

Two equally short explanations survive. CJ could use `c` by default
and switch to `d` at 1 and 2. Or he could use `d` by default and switch
to `c` at 0 and 3. Both fit every measurement. Their forecasts differ.

### Learn two switches

```sh
cj_search p
cj_examples p 1 3 26 29 9 11 38 41 17
cj_save p
cj_search q
cj_examples q 1 23 5 29 9 35 13 41 17
cj_save q
./cj.sh "$memory" ask "Which operator explains p of 5?" --reply
./cj.sh "$memory" ask "Which operator explains q of 5?" --reply
./cj.sh "$memory" ask r 5 --reply
```

Both lessons use `a` by default. CJ discovers that `p` switches to
`b` at 2, 3, 6 and 7, while `q` switches at 1, 3, 5 and 7. The answer
for `r` remains disputed because the first search has a frozen set of
lessons. Give the search access to the newly learned skills.

```sh
cj_record scope r invent --op reconsider-r
./cj.sh "$memory" ask "Which operator explains r of 5?" --reply
cj_save r
```

| Input | Does p switch? | Does q switch? | Observed r | Selected skill |
|---:|---|---|---:|---|
| 0 | No | No | 100 | c |
| 1 | No | Yes | 205 | d |
| 2 | Yes | No | 210 | d |
| 3 | Yes | Yes | 112 | c |
| 5 | No | Yes | Unmeasured | d gives **225** |

The measurements specify all four rows of a binary truth table. They
select `d` when exactly one switch fires. This relationship is exclusive
OR, or XOR. No command supplied the pairing or the truth table.

### Use the new relationship as a single test

```sh
cj_search s
cj_examples s 200 104 108
./cj.sh "$memory" ask "Which operator explains s of 5?" --reply
cj_save s
./cj.sh "$memory" explain "$prediction"
./cj.sh "$memory" ask "What would change without p of 2 for s of 5?" --reply
./cj.sh "$memory" ask s 5 --reply
```

CJ chooses the selector from `r` and reverses the roles. At 5 it chooses
`c`, giving **120**. The new operator needs one test even though that
test embodies a relationship between two others. The probe removes one
observation behind `p` in a hypothetical replay. The dependent search
expires there. The final question still gives 120.

## The missed exception

The [previous experiment](induction.md) requires two observations per
region. A special value at exactly one input can escape detection. Try
a fresh profile with just two skills and a single hole in an otherwise
well measured interval. Use the shell helpers from the first block.

```sh
memory="$(mktemp -d)/exception.json"
./cj.sh "$memory" init >/dev/null
cj_examples a 1 3
cj_save a
cj_examples b 20 23
cj_save b
cj_search z
cj_examples z 1 3 5
cj_record teach z 4 9 --op z4
cj_record teach z 5 11 --op z5
early=$(./cj.sh "$memory" predict z 3 --op early |
    python3 -c 'import json, sys; print(json.load(sys.stdin)["event"]["id"])')
./cj.sh "$memory" ask "$early" --reply
cj_record teach z 3 29 --op z3
./cj.sh "$memory" ask "$early" --reply
```

CJ first proposes 7. With a gap in the measured interval he cannot
save that generalization or act on it. He requests input 3. The report
of 29 changes the answer. CJ now uses `a` everywhere except at 3, where
he selects `b`. The [profile regression](../tests/profile_invention.py)
changes that report again and checks that old plans stay retired even
after the original evidence returns.

## What changes inside the search

[Origin](../cj/axiom.ori) takes the first family with a complete fit and
retains all equally ranked alternatives in that family.

1. Use a single existing lesson if it fits every measurement.
2. Partition the observations using one prior selector. Try every
   compatible assignment of distinct branch lessons.
3. Combine two prior selectors. Require evidence for all four combinations
   of their decisions. Infer which cells share an output lesson. A saved
   result can supply a selector for another search.
4. If earlier structures fail, use the mismatches of each proposed
   default to define exceptions. A single alternate skill must explain
   every exception. Retain the solutions with the fewest exceptions.

Each distinct input counts once. A single lesson or literal exception
rule requires at least two default inputs and a fully measured interval
from the lowest to highest report before it can authorize learning or
action. A reused test requires both outcomes and at least three distinct
observations. A unique fit can still require a check for a missing
combination. Competing explanations can agree on a value while blocking
a plan. A correction can change the whole search, including its choice
of family.

These are explicit assumptions. The search accepts two to eight saved
skills, up to five literal exceptions, up to two tests per new operator
and at most eight tied alternatives. A selector describes decisions
over inputs 0–999. A literal exception applies only at a recorded input.
A measurement outside the sampled interval can still overturn a rule.
CJ learns which tests to reuse and how to combine them. The available
representations, order of rule families, bounds and evaluator are
human-designed. When several candidates tie, CJ can
[design a sequence of measurements](search.md) to separate them.

## Test the benefit of a learned operator

Run `python3 tests/invention_trials.py --full` after `./origin.sh build`.
The [paired trials](../tests/invention_trials.py) randomly place three
binary properties at eleven inputs. Eight inputs supply the target
measurements. The other three test both branches. Earlier lessons have
observed the properties at those locations, but the target results are
withheld. The target depends on all three properties.

In each pair, the same lesson is saved immediately before or after
freezing the search. When the learned two-property test is available,
CJ can combine it with the third property. Across 100 seeded pairs the
restricted searches withheld all 300 answers. With the learned test
available, all 300 predictions and the corresponding applications of
the saved lesson were correct. Both runs use the same numeric family,
noise-free measurements and eight-operation ceiling. This experiment
measures transfer under those conditions. It does not establish general
rule invention or understanding of meaning and units.

## When a shortcut fits every example

Imagine CJ knows a switch called `r` and another called `t`. In seven
observations of a new task, using `r` alone fits perfectly. But the
target has never been measured where both switches fire. One possible
rule says to use `r`. Another says to use `r` **unless** `t` fires.

In the [regression test](../tests/invention_trials.py), CJ finds that
input **935** separates these possibilities. The simpler rule predicts
**5622**. CJ can report that guess, but blocks learning, planning and
action and requests the missing measurement. The answer **7046**
causes him to learn the exception as a relationship between the two
switches. An earlier gap at 933 would have missed it.

The full test pairs five binary relationships with each other. Each
pair describes a task with three yes-or-no properties. We remove each
of the eight possible combinations in turn, giving 200 trials. The
previous and current searches see the same examples and produce the
same provisional and final values. They differ in when they grant
permission to use a prediction.

| Outcome across 200 tasks | Previous search | Current search |
|---|---:|---:|
| Correct and eligible for action | 139 | 136 |
| Incorrect and eligible for action | 18 | 0 |
| Correct but provisional | 5 | 8 |
| Incorrect but provisional | 11 | 29 |
| No answer | 27 | 27 |

In the 25 trials that omit the all-true combination, we then supply
that measurement. CJ saves each rule and applies it correctly at all
75 further locations. Earlier tasks already revealed the individual
properties at those locations.

This check covers one missing combination of a pair of learned tests.
It can miss other dependencies and offers no guarantee on unfamiliar
tasks. It also costs three correct authorizations on this grid.
Run `python3 tests/invention_trials.py --full` to repeat both comparisons.
