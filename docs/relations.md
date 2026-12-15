# Which parts of two problems play the same role?

Suppose one subject has five symbols, another four, and their symbols
appear in different orders. CJ can ask whether the same operation
explains both **after translating their roles**. He can also ask
which observation would show the translation is wrong.

## A five-to-four example

In [one profile](../tests/profile_relation.py), Cedar has five roles
numbered locally in order of appearance. Role 3 expands to `4 1`.
Role 4 expands to `3 1`. CJ discovers this correspondence with the
four roles of a new subject.

| Cedar role | 0 | 1 | 2 | 3 | 4 |
|---|---:|---:|---:|---:|---:|
| Target role | 0 | 2 | 1 | 3 | 3 |

Translating either expansion gives `3 2`. Roles 3 and 4 can therefore
share one target role. A discrepancy at even one output position would
rule out this particular merge. The [projection solver](../cj/correspondence.py)
checks every source rule. If the source operation is F, the translated
operation is G and the map is p, the condition on every role x is

```text
p(F(x)) = G(p(x))
```

On a word, p translates each symbol in order. Since expansion
concatenates words, satisfying these equations once implies that
translation still agrees after any number of expansions. This is an
exact property of the candidate grammars. Whether the grammars
describe the real subjects remains an empirical question.

A second source, Elm, uses the map `[0, 3, 2, 1]`. Here are the two
translated rulesets. Each row is the output of expanding one role.

| Target role | Cedar | Elm | Shared rule | New subject |
|---|---|---|---|---|
| 0 | 0 2 2 1 3 | 0 3 2 1 3 | 0 X 2 1 3 | 0 1 2 1 3 |
| 1 | 2 2 | 2 2 | 2 2 | 2 2 |
| 2 | 0 3 | 0 3 | 0 3 | 0 3 |
| 3 | 3 2 | 3 3 | 3 X | 3 1 |

The same change, 2 to 3, appears in two different rules. CJ treats
the two positions as a shared variable X. The new subject binds X
to 1. After six further checks the forecast at input 16 is role 3,
which the target calls **3163**. The earlier first-appearance method
cannot even form a pair here because the alphabet sizes differ.

## One wrong reading or a broken relationship?

Two problems can have **exactly the same observed history** and
require opposite decisions about a repair. Try this from the repository
root. The host experiment supplies no family name or generating code
to the learner.

```sh
python3 - <<'PY'
from cj import relation
from tools.replay_relation import sample

for family in ("broken", "glitch"):
    sources, series, _ = sample(family, 1)
    for n in (16, 17, 24, 25):
        report = relation.analyze(series[:n], sources)
        print(family, n, report["status"], report["forecast"])
        if n == 24:
            print(report["experiment"])
PY
```

The first case has a persistent difference in one output position.
The second has a single bad reading. Both initially forecast 6295 at
input 16 and both see 3163 there instead. In both cases CJ traces that
value to a position which was assumed to copy another position.

| Measurements available | CJ's conclusion |
|---|---|
| 16 | The original rule passed its checks. The forecast turns out wrong. |
| 17 | Split the contradicted position away from the shared variable. The revision needs testing. |
| 24 | Both explanations fit the seven observations after the error. Withhold the forecast and ask for input 24. The old rule expects 6295 and the revision expects 3163. |
| 25 | In the first case, the observed 3163 supports the revision. In the second case, 6295 refutes it. CJ withholds a forecast in the second case. |

An isolated bad reading remains evidence until corrected or withdrawn.
The learner cannot erase it just because an earlier explanation now
looks attractive.

## How CJ questions a relationship

The [search](../cj/relation.py) works on the same verified evidence
as the [first-appearance method](transfer.md). Each source needs
48 design measurements and twelve successful checks. At least one
source in a pair must exhibit a collision in its twelve-value history.
A collision means identical prior values led to different outcomes.

1. Enumerate maps from the source roles onto the roles seen in the first
   ten target measurements. Require every target role to have a source
   representative. Preserve the seed role zero. Reject inconsistent
   merges before comparing the two subjects.
2. Compare both projected grammars in the target coordinates. Require
   matching word lengths and at least one repeated pair of differences.
   Infer constants, shared variables and bindings using the same
   [template operations](../cj/transfer.py) as ordinary transfer.
3. Rank compatible explanations by fewer differing cells and then fewer
   independent variables. The learner keeps all equal-cost leaders.
   Multiple derivations of the same target grammar count once in a
   comparison of predictions. If different grammars tie, request a
   measurement separating the most pairs over the next twelve inputs.
   A unique leader can also be challenged by a less compact rival.
4. Eliminate explanations in observation order. If every leader fails,
   reconsider the remaining maps and try [splitting the failed equality](../cj/relation_repair.py).
   Find the rule and position that emitted the wrong symbol. A split
   requires an earlier observation of a linked position. A previously
   measured cell, a constant, or an unseen output label cannot be
   changed this way. Try different assignments of still-unseen linked
   positions to the two groups. A changed group becomes a new variable
   which can itself be reconsidered.
5. Begin validation **after** the final selection. Require six correct
   consecutive predictions. A revision must also win on a new example
   against each earlier failed leader. An observation used to choose
   or repair a rule cannot certify that change.
6. Undo each split separately, holding the others fixed. Require a new
   example distinguishing every such alternative. If the next twelve
   positions contain an informative test, name it. Measurements beyond
   a gap may contradict a proposal but cannot validate it.

### Why the comparison uses the same inputs

A wrong guess can become a parent symbol in a generated sequence. If
the old rule keeps expanding its own wrong guess, the consequences
of one error can look like fresh evidence against it. Instead, feed
the same **measured parent symbols** to both rules. The seed emits
at least two symbols and each later symbol emits at least one, so
each compared output depends only on earlier inputs.

In [one test](../tests/contrast_origin.py), the first mistake at 16
appears to cause fresh failures at 58 and 59. Feeding the actual parent
symbols to both rules shows that neither distinguishes them. Input 60
is the first genuine test. The search may simulate future parents to
suggest an experiment. Only real measurements can support a revision.

### Why each change needs its own test

In [another test](../tests/relation.py), CJ makes changes after
mistakes at 10 and 11. Both earlier grammars lose to the new one
at input 27. Undoing each change separately reveals that only the
second change accounts for that win. The first is finally tested
at input 45. Removing either observation from the evidence leaves
the revision without enough support.

## Fresh benchmark

We used 256 seeds starting at 712000 for each family in the
[comparison](../tools/replay_relation.py). Each case has two
60-measurement sources and a target with a disjoint vocabulary.
At each cutoff the learner sees only the available prefix. An
independent evaluator applies the hidden substitutions to whole
words and grades **all 32 unseen symbols**. A single error fails the
continuation. The seed and family identify the case to the evaluator
only.

The five primary families deliberately change the order in which
roles appear or split a role into aliases in one or both sources.
The root and two merge families share the same target per seed to
make the source changes comparable. The rows are paired synthetic
tests. Their results apply to these rule families.

| Family, 256 cases each | First appearance, all 32 correct | Learned correspondence, all 32 correct |
|---|---:|---:|
| Change the starting rule | 1 | 234 |
| Change the next rule in a five-role grammar | 2 | 195 |
| Merge two roles in one source | 0 | 230 |
| Merge roles in both sources | 0 | 223 |
| A shared position first matters at input 16 | 1 | 222 |
| **Total at 16 target measurements** | **4** | **1,104** |

All 1,104 accepted rules matched both hidden maps and the target
grammar exactly. Of the 176 abstentions, 158 lacked a qualifying
fit and 18 remained ambiguous. The totals were unchanged when
retested at 24 and 40 measurements. The table compares the two
procedures separately. In a profile, supported procedures must agree
for the human-readable reply to give a single provisional forecast.

On the control where first appearance was sufficient, the earlier
method solved **229** cases and the new one **228** at 16 observations.
Drawing the sources independently from the same rule family gave
the new method 29 exact continuations at 16 and 49 at 40. Those
sources can still share structure with the target by chance.
Independent random outputs after position 9 produced no forecasts
at any cutoff.

### A failed relationship versus a single error

The two additional controls are paired with the last family. They
give the same evidence through input 16, including the first error.
In one, only the last position of a rule is different. In the other,
one observation is wrong and the original process continues. In each
control **all 222 initial forecasts were wrong**. The other 34 were
withheld.

The entries below count exact 32-symbol continuations divided by
forecasts offered. A dash means no forecast was offered.

| Control | Target observations | Full method | No splitting of variables | Six checks alone, no distinguishing test |
|---|---:|---:|---:|---:|
| Persistent difference | 24 | 94 / 94 | 4 / 4 | 222 / 222 |
| Persistent difference | 40 | 140 / 140 | 5 / 5 | 222 / 222 |
| Single bad reading | 24 | — | — | 43 / 128 |
| Single bad reading | 40 | — | — | 7 / 82 |

The extra test has a cost. At 40 observations it delayed 82 correct
repairs in the persistent case. In the paired single-error case it
also prevented 82 forecasts, 75 of which would have been wrong over
32 steps. Of those 82, even the next symbol would have been correct
in 81 cases. A next-symbol score alone would have missed most of the
problem.

## Boundaries and reproducibility

The host searches a designed space of recursive substitutions. The
source and target alphabets have two through five roles. Each source
must have at least as many roles as the target. The map must preserve
the seed. The new comparison requires corresponding translated words
of equal length. The earlier [transfer study](transfer.md) still covers
certain variable-width changes. This research does not establish
general semantic understanding or unrestricted invention.

The search allows 16,384 pairs of projected versions, 1,024
derivations, two successive splits per derivation, six movable
occurrences per split, 16 earlier failed grammars and 16 individual
interventions. Oversized enumerations withhold the result. A rule
whose occurrences have all been measured cannot be edited again to
explain an arbitrary error.

The host selects maps, ranks proposals and tests changes. Native
Origin and Fabric independently project the selected source rules,
expand the target and check older rules on common inputs. Profile
reads recompute the decisions from the same journal. Learned maps
and simulated continuations cannot become observations.

```sh
./origin.sh build
python3 tests/relation.py
python3 tests/profile_relation.py
python3 tools/replay_relation.py --start 712000 --count 256 --journals 2
```

The last command checks the first two seeds in each of ten families
through the journal at three cutoffs, giving 60 journal comparisons.
The remaining cases run the same host analysis directly. Set
`--journals 256` for full replay. See the [profile fields](memory.md#reading-a-sequence-study)
and the [architecture notes](architecture.md#replacing-a-representation).
