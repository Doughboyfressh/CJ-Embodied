# When the same history leads to different outcomes

A rule that reads the last twelve values must produce the same answer
whenever those twelve values repeat. What should CJ do when the
measurements prove that assumption wrong?

In [this example](../tests/profile_rewrite.py), each measurement is
the parity of the number of ones in the binary input, disguised by
the labels 901 and 7. Inputs 16 and 40 have identical twelve-value
histories. Their outcomes differ. That single pair rules out **every
deterministic function of those twelve values alone**, even if CJ
tries all subsets and every possible operation on them. It says
nothing about longer histories, access to position, or hidden state.

CJ finds a shorter description using two rules. Replace 901 with
`901 7` and replace 7 with `7 901`. Start with 901 and expand
each symbol in parallel. The first stages are `901`, `901 7`,
`901 7 7 901`. They reproduce the measured sequence. CJ infers
these rules from 48 measurements and checks them on the next twelve.
A study at input 60 forecasts 901. A single incompatible measurement
can leave the original contradiction intact while defeating every
proposed replacement.

The results below describe the first-appearance procedure. The same
journal now also supports an [independent search for correspondences](relations.md)
that can question the assumed role order and repair a failed link.

## What transfers between subjects?

The question is whether **relationships between parts of a rule**
survive a change of subject. CJ numbers each subject's symbols in
order of first appearance. The number 0 refers to a different observed
value for each subject. No dictionary linking their values is supplied.

Here are the learned rules for [one trial](../tests/transfer.py).
The source alphabets and the target alphabet are disjoint. Each cell
shows a sequence of roles, with spaces omitted.

| Role being expanded | First source | Second source | Shared pattern | Target |
|---|---|---|---|---|
| 0 | 0123 | 0123 | 0123 | 0123 |
| 1 | 131 | 331 | X31 | 231 |
| 2 | 31112 | 31112 | 31112 | 31112 |
| 3 | 31111 | 31113 | 3111X | 31112 |

In both places marked X the two sources give the pair (1, 3).
CJ makes them one variable. The new subject binds X to 2 at input 4.
The second occurrence has no observable effect until input 16, after
the six validation measurements. Both source grammars give a different
answer there. The target's role 2 means **8895**.

CJ also tries breaking the link by changing just its second occurrence.
The altered rule matches all sixteen values and predicts **137** next.
This is a concrete way to ask whether the transferred equality holds.
No method given only those observations can guarantee which continuation
will occur.

### Try it in a temporary profile

From the repository root, run `./origin.sh build` and then the following.
This replays 136 ordinary writes. It deliberately supplies the rival
value for input 16 to show the forecast being withdrawn.

```sh
python3 - <<'PY'
from pathlib import Path
from subprocess import check_output
from tempfile import TemporaryDirectory
from tools.replay_rewrite import sample

sources, target, _ = sample("late4", 318002)
with TemporaryDirectory() as folder:
    path = str(Path(folder) / "memory.json")

    def cj(*args):
        return check_output(["./cj.sh", path, *args], text=True).strip()

    cj("init")
    for name, values in {**sources, "reed": target[:16]}.items():
        for i, y in enumerate(values):
            cj("teach", name, str(i), str(y), "--op", f"{name}-{i}")
    print(cj("ask", "reed", "16", "--reply"))
    cj("teach", "reed", "16", "137", "--op", "challenge")
    print(cj("study", "reed", "--reply"))
PY
```

For a faster check run `python3 tests/transfer.py`. The
[profile tests](../tests/profile_transfer.py) use a different example,
make and undo corrections to both sources and target, and verify that
a forecast cannot authorize an action or save a lesson.

## What CJ searches

1. **Find a contradiction.** Scan the contiguous observations in order.
   Record the first two equal twelve-value contexts with different next
   values. A failed search alone is insufficient evidence for this claim.
2. **Solve for words.** For each distinct symbol, infer the word that
   replaces it. The concatenation of those words must reproduce the
   observed sequence itself. On the first encounter with a symbol, branch
   over word lengths. The output cursor fixes the contents of the word.
   Subsequent occurrences must agree, even across partial final words.
   Every rule must have a fully observed use in the design.
3. **Check the proposed replacement.** Fit only positions 0–47. Pick the
   smallest total word length, resolving ties in lexicographic order.
   Require exact agreement at 48–59 and on every later measurement in
   the contiguous sequence. A later observation across a gap can also
   refute a rule over the next twelve inputs. A failed first choice
   cannot be rescued by searching the validation cases.
4. **Keep ties visible.** For a qualifying source, retain the other
   equally small grammars passing those same tests. More than sixteen
   survivors, or disagreement on the very next value, blocks use of
   that source. Alternative word boundaries can make different
   predictions when transferred, even if they agree at home.
5. **Generalize across sources.** Look at all eligible source pairs of
   the same alphabet size. At least one must have a witnessed failure
   of the twelve-value representation. The other supplies an independent
   example of a rule. Compare all retained versions. Identical rules
   teach no changing relationship. Keep equal roles fixed and share one
   variable for each distinct ordered pair of differing roles.
6. **Learn variable-length differences.** When word lengths differ,
   keep their longest common prefix and then the common suffix of the
   remainders. Give the differing middle a word variable. Reuse it for
   the same pair of differences elsewhere. Try possible target widths
   from zero to six. An unresolved binding in a compatible layout
   disqualifies that template. An unseen variable cannot default to
   the empty word. In [one case](../tests/transfer.py) the sources
   supplied `0` and `23`. CJ learned `112` from the target and used it
   twice, predicting a width absent in both sources.
7. **Bind, distinguish, then validate.** Bind variables with inputs
   0–9 of the target. Distinct resulting grammars compete. If several
   fit, eliminate them as contiguous measurements arrive. A suggested
   experiment maximizes the number of pairs predicting different labels
   over the next twelve inputs. Evidence beyond a gap can disprove a
   forecast or make a test redundant. It cannot select the winner.
   After the last tie, require **six fresh consecutive checks** before
   offering any forecast. A subsequent miss retires the rule.

For example, with `elastic4` seed 318038 one ordering of two equally
short source grammars led to a wrong forecast at 18. Keeping the
alternatives produces two target grammars. They agree at 16 and 17.
CJ asks for 18. Once 16–18 arrive, 19–24 are reserved exclusively for
testing. Input 25 is the first eligible forecast.

## Which parts are designed?

The [solver](../cj/rewrite.py) has a human-specified family of
recursive word substitutions. It allows two through five roles,
one through six symbols per rule, and a starting rule of at least two
symbols beginning with role zero. This guarantees that repeated
substitution keeps growing. The [transfer search](../cj/transfer.py)
allows up to two variable-width differences per template. The learner
discovers the boundaries, words, reused variables and bindings inside
those limits. The entire alphabet must appear in the relevant design
prefix. The method assumes that first appearance aligns roles. Discovering
semantic equivalence in general remains open.

Python proposes and compares the grammars. For live proposals, native
Origin and Fabric independently expand the selected rules, reconstruct
the symbol mapping and contradiction witness, and locate the first
miss. Both must agree with each other and with the host. Origin
executes a supplied grammar. It does not search the grammar space.
The [wire tests](../tests/rewrite_origin.py) also exercise malformed
inputs and the profile size limit.

## Fresh comparison

The [experiment](../tools/replay_rewrite.py) uses five families of
randomly generated rules. Each case supplies 60 values from each of two
sources plus 16 from a target. The learner sees only the sequences.
It receives no family label, generating grammar or shared symbol names.
All 32 further target values stay hidden until the proposals are frozen.
The evaluator expands the underlying grammar by whole generations,
independently of CJ's queue implementation.

We used seeds starting at 318000 to diagnose arbitrary tie breaking
and missing variable bindings. The table uses **fresh seeds 946000
through 946255**. Every seed contributes to every family. Rows are
paired across families, so these counts should not be treated as
independent trials. Four cases per row also ran through the Origin
journal on both backends. The rest used the same host analysis.

| Family, 256 cases each | Offered | All 32 correct | Target-only fit on those same cases, all 32 correct |
|---|---:|---:|---:|
| One repeated variable | 214 | 214 | 48 |
| Two repeated variables and five roles | 151 | 151 | 7 |
| Roles first appear across two rounds | 230 | 230 | 100 |
| Target segment longer than either example | 225 | 225 | 0 |
| Second occurrence first affects input 16 | 170 | 170 | 1 |
| Total | 990 | 990 | 156 |

All 990 proposed grammars exactly matched their hidden target grammar
and differed from the source versions. CJ withheld 290 forecasts.
Of those, 240 lacked an eligible pair, 24 lacked a compatible
template, 14 were ambiguous, 11 needed more validation and one failed
validation. In 194 accepted cases CJ identified a future test of a
repeated variable.

| Method on 1,280 structured cases | Offered | Next correct | All 32 correct |
|---|---:|---:|---:|
| Copy a source after renaming its symbols | 0 | 0 | 0 |
| Fit only the first ten target values and check six | 28 | 28 | 20 |
| Fit all sixteen target values and always guess | 1,280 | 752 | 178 |
| Transfer using one spelling per source and refuse target ties | 842 | 841 | 835 |
| Transfer with alternative boundaries and fresh checks | 990 | 990 | 990 |

The all-sixteen baseline gets the same target history but no source
evidence. These counts measure the value of related examples under
the stated assumptions. Transfer consumes **120 additional source
observations** and searches more candidates. There is no equal-cost
or real-world advantage established by this comparison.

### When transfer fails

| Paired control, 256 cases each | Offered | Next correct | Retired on first miss |
|---|---:|---:|---:|
| Replace the source pair with an unrelated pair | 0 | 0 | 0 |
| Generate independent random values after input 9 | 1 | 0 | 1 |
| Rotate the output vocabulary from input 16 onward | 214 | 0 | 214 |
| Break just the second occurrence in a fixed target rule | 170 | 0 | 170 |

The last control is especially important. No change over time is
needed to defeat the learner. A different fixed grammar can produce
the same first sixteen observations. Every one of these 170 forecasts
had a proposed measurement testing the shared relationship. The
first real contradiction retired the proposal. That ability to
recover offers no guarantee that the first forecast is correct.

### Reproduce the results

```sh
./origin.sh build
python3 tests/rewrite.py
python3 tests/transfer.py
python3 tests/profile_rewrite.py
python3 tests/profile_transfer.py
python3 tools/replay_rewrite.py --start 946000 --count 256 --journal 4
```

Set `--journal 256` to check every case through the journal. The
[profile command reference](memory.md#reading-a-sequence-study)
describes the returned fields and the evidence used for each review.
