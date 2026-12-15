# How CJ studies an ordinary sequence

Suppose six explanations predict the same next two measurements.
What would you measure to tell them apart?

CJ can ask for a **later** input where they disagree. In this
[example](../tests/study_probe.py), four rules predict zero at input
50 and two predict one. The next two inputs, 48 and 49, would
distinguish none of them.

The only evidence is a series of ordinary `teach` observations.
No resettable process, transition table, arithmetic formula or
saved solution is required. The input number is the position in a
sequence, and the measured output is a symbol. Its magnitude has
no special meaning.

## Try the experiment

Run in one shell from the repository root. This deliberately selected
history illustrates disagreement. The population test below measures
how often it happens.

```sh
set -eu
memory="$(mktemp -d)/signal.json"
./cj.sh "$memory" init >/dev/null
samples=101011111001111101101111100100111100111111110110
i=0
while [ -n "$samples" ]; do
    rest=${samples#?}
    ./cj.sh "$memory" teach signal "$i" "${samples%"$rest"}" --op "sample-$i" >/dev/null
    samples=$rest
    i=$((i + 1))
done
./cj.sh "$memory" study signal --reply
./cj.sh "$memory" ask signal 48 --reply
```

The provisional forecast for `signal(48)` is 1. Measuring `signal(50)`
would distinguish eight pairs of explanations. The ordinary catalog
still withholds its answer. A study can suggest a measurement without
changing permission to answer, act or save a lesson.

Now try an observation that contradicts the chosen explanation.
Withdrawing it should restore the earlier study.

```sh
receipt=$(./cj.sh "$memory" teach signal 50 1 --op check-50 |
    python3 -c 'import json, sys; print(json.load(sys.stdin)["event"]["id"])')
./cj.sh "$memory" study signal --reply
./cj.sh "$memory" withdraw "$receipt" --op retract-50 >/dev/null
./cj.sh "$memory" study signal --reply
```

The first read withholds the provisional forecast. CJ has evidence
against the selected rule even though inputs 48 and 49 are missing.
The second read restores it. Neither read inserted imagined values in
those gaps. [Tests across restarts](../tests/profile_study.py) also
check corrections, duplicates, traces from the same subject, unrelated
subjects and changes to recorded proofs.

If two identical twelve-value histories lead to different outcomes,
the same command also checks a [different representation](transfer.md).
With two eligible source subjects, a transfer study can start with as
few as sixteen target observations. The following sections describe
the original recent-history search under `study.report`.

## Six parts of one experiment

| Part | What CJ learns or does | How to inspect it |
|---|---|---|
| Primitive discovery | Construct small tables combining an internal state and a measured symbol. | [Operations](../cj/study_primitives.py) |
| Representation | Find which earlier inputs explain different outcomes and which internal states can be shared. | [Lag search](../cj/study_representation.py) |
| Experiment design | Find a real input where the most pairs of competing predictions disagree. | [Probes](../cj/study_experiment.py) |
| Evaluation | Learn conditions under which a proposed explanation deserves a higher rank. | [Criteria](../cj/study_criteria.py) |
| Recursive redesign | Modify the search procedure, test the change and try to improve the modified procedure again. | [Search](../cj/study_search.py) |
| Persistent reasoning | Rebuild everything from active measurements and check the selected operations in Origin. | [Journal](memory.md), [Axiom](../cj/axiom.ori), [review](../cj/study.py) |

### Which distinctions are necessary?

Two observed positions with different outcomes need some difference
in the information supplied to a deterministic rule. CJ tests which
of the last twelve positions separate every such pair. A lag of 3
means looking three inputs back. The search returns every set of
up to five lags that separates all conflicts and loses that property
if any member is removed. Each retained lag has a witness pair where
it is the only selected difference. A long set can qualify even when
a shorter, unrelated set also works.

For cost control, CJ considers at most six sets, preferring fewer
lags, then a shorter span, then a smaller sum of lags, then
lexicographic order. A constant target or an unresolved contradiction
can leave no proposal.

### How an operation appears

Imagine combining three measured symbols. After seeing the first two,
which distinctions must survive until the third arrives?

1. Treat each observed pair of internal state and input symbol as a
   possible new state. The first operation starts at state zero.
2. Keep two pairs apart if any common remaining input sequence requires
   different final outputs. This produces a graph of incompatibilities.
3. Give compatible pairs a shared label by greedy graph coloring.
   Process higher-degree vertices first, with ties in observation order.
   Reassign colors in first-use order. There is no preset number of
   labels and no promise of a minimum coloring.
4. Feed these new labels into the next operation and repeat. The last
   operation returns a measured symbol. A missing cell withholds the
   prediction. Every training tuple must replay correctly.

A color can merge cases that have never been compared directly.
That is an assumption which can succeed or fail. It also allows
predictions on combinations absent from the observations. Under a
one-to-one renaming of all symbols, the learned internal labels remain
the same.

### A rule checked on every possible starting history

In [one generated example](../tests/study_search.py), the external
source used this recurrence. CJ received only its measurements.

```text
y(t) = y(t−7) XOR y(t−8) XOR y(t−2) XOR (y(t−10) AND y(t−1))
```

The first twelve values were `101010101110`. CJ found eleven
inclusion-minimal lag sets. The chosen search moved the fifth input
to the front twice, producing the order `[8, 10, 1, 2, 7]`.
The successive searches scored 2, 3 and 5 correct on six earlier
cases. The final five operations contain 22 entries and use up to
four internal states, even though all measurements are binary.

The design contained just **19 of the 32** relevant combinations.
The frozen operations correctly handled all 13 others. An external
test compared every one of the 4,096 binary twelve-value histories
with the source recurrence. Since each possible history gives the
same next bit, the two rules agree on all future steps from any
binary starting history. This conclusion applies to this example.
Removing either learned ranking or recursive edits picked another
rule that missed three of the twelve later cases.

### How CJ evaluates and revises the search

Inputs are numbered from zero. With 48 measurements the following
windows are available. At 60, 72 and subsequent multiples of twelve,
the design grows by twelve and the evaluation windows move forward.
The first twelve inputs always supply the initial context.

| Inputs at the first review | Purpose |
|---|---|
| 0–23 | Initial history and examples for the first calibration forecast. |
| 24–29 | Before revealing each value, fit alternative orders on its earlier prefix. Learn ranking criteria from their disagreements. |
| 30–35 | Evaluate the frozen ranking rule and propose up to three successive changes to the order search. |
| 0–35 | Rebuild the chosen operations on the full design history, then freeze them and choose a distinguishing input. |
| 36–41 and 42–47 | Two separate tests. Require six correct forecasts and a strict improvement over both controls in each. |
| 48–59 | Check subsequent measurements until the next scheduled design. A miss or an undefined forecast on a newly measured input retires the rule. |

The learner compares five observable properties of each proposed
explanation. They are the number of lags, largest lag, total table
entries, largest internal state count and smallest observed support
for a cell on the current path. Ranking considers only cases with
both a correct and an incorrect defined forecast. Each side receives
equal weight per case. A tree of depth at most two learns which
features to test, their thresholds, the direction of preference and
possible interactions by minimizing weighted squared error.
[Independent tests](../tests/study_criteria.py) include a case where
neither feature alone helps. With no contrast, the rank is neutral.

For each lag set, a search edit moves one position to the front. It
applies to every eligible set, including new sets that appear at later
prefixes. A position outside a particular set leaves its order alone.
CJ prefers a defined prediction, then a higher learned rank. Remaining
ties favor fewer lags, fewer cells, stronger support, shorter span and
finally lexicographic order. The fixed control uses the same tie rules
with neutral ranks and ascending lags.

For every round CJ compares moving positions two through five to the
front of the current order. Each correct forecast earns one, an error
loses one and silence scores zero. An edit must improve both the score
and the number correct. The largest gain wins, with ties resolved by
more hits and then earlier position. The winner becomes the parent of
the next search. These six cases are reused during redesign. They
cannot establish generalization. The revised procedure must also beat
the fixed control on both measures or the original procedure stays.

The independent controls in each later window are copying the last
measurement and copying the best single delay selected on the entire
design prefix. Ties for that delay prefer the smallest lag. Real prior
observations supply the history at each one-step check. A failed
proposal cannot be replaced by a better-looking rival using the same
test evidence.

### How to read a measurement proposal

Each rival follows its own forecast for up to twelve steps. CJ chooses
the earliest input maximizing the number of pairs predicting different
known values. An unknown prediction separates no pairs. When no pair
differs, CJ suggests filling the next gap.

`study.report.test` is frozen before the first test window.
`study.report.experiment` compares surviving models at today's gap.
If the suggested measurement arrives ahead of a gap, the next study
compares it with the predicted paths. Once the gap closes, CJ checks
actual measurements in order. Distinct models can predict identical
continuations, so pair counts measure disagreement among these models.
They cannot tell us the probability of any outcome. A hidden change
to the source can defeat all of them.

## What changed on fresh histories?

The [benchmark](../tools/replay_study.py) runs five synthetic families
with 128 histories each. The first twelve symbols are random. The
sources use binary parity, arbitrary binary tables, arbitrary ternary
tables, a binary table with an additional hidden memory bit, or
independent random bits. The table sources draw two to five input
positions for binary values and two or three for ternary ones. All
output labels are randomly renamed. The learner receives no family
identity, generating code or future observations.

A pilot starting at seed 720000 found that using learned ranks and
edits unconditionally yielded 169 correct forecasts across 640
histories. The fixed search gave 185. We added the comparison with
the fixed search on inputs 30–35. It recovered 182 correct forecasts
on the pilot. We then ran a fresh sample starting at 830000.

Each search sees inputs 0–47. We freeze all proposals before revealing
48 and any requested later measurements. Four histories per family
also passed through the real journal with native and Fabric checks
on each run. The rest use the same host analysis directly for speed.

| Fresh sample of 640 | Forecasts offered | Correct | Wrong | Withheld |
|---|---:|---:|---:|---:|
| Fixed ordering and neutral ranks | 172 | 169 | 3 | 468 |
| Learned ranks only | 171 | 168 | 3 | 469 |
| Recursive edits only | 172 | 170 | 2 | 468 |
| Both without the comparison to the fixed search | 153 | 152 | 1 | 487 |
| Both with the comparison | 171 | 170 | 1 | 469 |

The combined method gained three correct forecasts over the fixed
control and lost two. Two correct forecasts required both learned
components. Across the twelve earlier checks for the 592 histories
with a fitted proposal, the fixed control scored **4,118** and the
combined method **4,042**, counting a miss as −1 and silence as zero.
There is **no clear overall predictive advantage**. On the 171
histories where the combined method offered a forecast, copying the
previous value got 73 right and the best design delay got 96 right.

| Fresh family | Offered | Correct | Live experiments | Predictions contradicted by chosen input | By next input |
|---|---:|---:|---:|---:|---:|
| Parity | 107 | 107 | 13 | 28 | 8 |
| Arbitrary binary table | 26 | 26 | 4 | 8 | 0 |
| Arbitrary ternary table | 29 | 28 | 3 | 7 | 7 |
| Hidden memory | 9 | 9 | 3 | 16 | 8 |
| Independent draws | 0 | 0 | 0 | 0 | 0 |
| Total | 171 | 170 | 23 | 59 | 23 |

Seventeen of the 23 proposed experiments asked for a later input.
These numbers compare one measurement on each side against the same
surviving rules. They assume a later input is as accessible as the
next one. Waiting for an event or paying for an intervention could
make a later test less useful. Ten forecasts concerned lag combinations
absent from fitting and nine of these were right.

In the independent family, 66 of the 128 histories passed the early
comparison with the fixed search. None earned a provisional forecast.
This illustrates why selection and validation need separate evidence.

## Inspect a study

The JSON response preserves the subject and every active final
measurement with its profile-qualified ID. Inputs are positions,
not event IDs. Repeated identical values at a position count once.
A disagreement at any position blocks the study until corrected or
withdrawn. Extra reports after a gap cannot train a rule. Within
the next twelve positions they can contradict an extrapolation.

| Field under `study.report` | Interpretation |
|---|---|
| `length`, `end` | First missing input and exclusive design boundary. |
| `available`, `orders` | Number of minimal lag sets found and actual candidate orders for the frozen experiment. |
| `model` | Chosen lag order, operation tables, feature values, first design forecast and witnesses. Each witness gives a lag and two input positions. Each table row gives an incoming state, a measured symbol and a result. |
| `criterion` | Contested calibration count and learned ranking tree. The five feature numbers start at zero in the order given above. |
| `baseline`, `generations`, `accepted` | Original procedure, proposed revisions and whether the revised procedure won the earlier comparison. Moves are zero-based positions. |
| `copy_lag`, `trials` | Best copying delay and every later prediction, actual value and control prediction. |
| `survivors`, `experiment`, `next_input` | Orders compared in the live experiment, their possible paths and which input to measure. The optional outcome preserves the original comparison when the requested input has arrived. |
| `status`, `forecast`, `challenge` | Only `supported` permits a provisional forecast. A contradictory observation beyond a gap produces `challenged` and identifies the first conflict. |

Other statuses are `insufficient`, `conflict`, `none` for no usable
representation, `rejected` during validation, `retired` after a later
miss and `unknown` for a missing next operation. Fields unavailable
at an early stop can be absent.

The human design still specifies a sequence, finite sparse tables,
lag and search budgets, graph coloring, a family of ranking trees and
permitted edits. The implementation has no general method of inventing
arbitrary mathematics. Learned tables are rebuilt from evidence and
cannot become permanent facts by predicting themselves. The same
restriction applies to the [ordinary profile commands](memory.md).

## Reproduce the comparison

```sh
./origin.sh build
python3 tests/study_search.py
python3 tests/study_origin.py
python3 tests/profile_study.py
python3 tools/replay_study.py --start 720000 --journal 4
python3 tools/replay_study.py --start 830000 --journal 4
```

Use `--journal 128` to replay every history in a sample through both
runtimes. `./origin.sh test` also includes the independent tests of
each part, malformed certificates and restart behavior.
