# What if one reading hides two processes?

An independent challenge supplied CJ with 96 integers. The numbers
represented the headings of a path with six possible directions. CJ saw
only the measurements. The solver had no description of the path,
turns, angles or generator.

CJ found two coordinates. One changes according to the binary digits
of the input. The other changes according to its base-four digits.
He reconstructed this table from observations 0 through 47.

| First coordinate | Second 0 | Second 1 | Second 2 |
|---|---:|---:|---:|
| 0 | 0 | 4 | 2 |
| 1 | 3 | 1 | 5 |

Both equations passed the next twelve checks and all subsequent
observations through 95. CJ predicted **all 32 hidden values** correctly.
The [earlier learners](study.md) and a single graph with at most five
states both withheld a continuation on this example.

Try the original problem using the same profile reader as the CLI.
The [runner](../tools/replay_unseen.py) creates a temporary journal,
records the prefix with Origin receipts and replays it before studying it.

```sh
python3 - <<'PY'
from tools.challenges.second import coastal_headings
from tools.replay_unseen import review
from cj.learning import rollout

values = list(coastal_headings())[:128]
record = review(values[:96])
rule = record["framework"]
print(rule["model"]["grid"])
print(rule["law"])
print(record["decision"])
assert rollout("framework", rule, values[:96], 32) == values[96:]
PY
```

## A check that goes beyond the held-out values

After scoring the challenge, we added a general [equation simplifier](../cj/equations.py)
and reran both sets of predictions. Every forecast and abstention stayed
identical. The simplifier receives only the learned graphs and table.

It looks for a common stride up to 16. Here two binary steps line up
with one base-four step. For each remainder the next vector of state
values is a rearrangement or selection of entries in the current
vector. Starting at input zero, CJ enumerates every reachable vector
until the set stops growing. Each vector represents an entire system
of hidden values at one input.

If vectors giving the same visible reading disagree about a successor,
CJ keeps the original representation. Otherwise a smaller table acting
on visible readings is exact. CJ also checks whether all its columns are
powers of a single cyclic permutation. He tries the columns themselves
as generators. The procedure gives up on simplification after 256 vectors
and leaves the original equations available.

In the heading problem there are six reachable vectors. CJ recovered
the cycle `[0, 1, 2, 3, 4, 5]` and four steps `[0, 1, 5, 0]`.
Five places forward equals one place backward on this cycle. With
initial heading zero, the learned equation becomes

```text
h(4n)     = h(n)
h(4n + 1) = h(n) + 1  mod 6
h(4n + 2) = h(n) - 1  mod 6
h(4n + 3) = h(n)
```

The [independent generator](../tools/challenges/second.py) replaces a
heading by four headings with exactly these turns. The [regression test](../tests/inquiry.py)
checks the initial heading and all 24 transitions, including after
renaming the six labels. Because every positive input reduces to a
smaller quotient, induction establishes equality for the entire
recursively defined path. Finite observations alone could never
establish that every possible source must continue this way.

## How CJ builds a framework

1. **Read the evidence once.** The [study](../cj/learning.py) uses
   active final measurements from a single revision. Duplicate inputs
   have one value or produce a conflict. A gap stops the design prefix.
   Corrections and withdrawals cause a new derivation on the next read.
2. **Try a small system of equations.** For state s, width d and
   remainder r, the rule is `q_s(d*n+r) = q_child(n)`. State zero is
   the observed sequence. Its child for remainder r must explain
   inputs r, d+r, 2d+r and so on. [Search](../cj/framework.py) folds
   matching subsequences together. It introduces a state only when
   measurements distinguish it from existing states. The child at
   remainder zero must start with its parent's label.
3. **Challenge assumptions.** Start with one width and one state per
   visible value. If that fails, try hidden states or different widths
   separately, then both. Within the first successful tier prefer fewer
   states, then fewer links. Keep equal minima. Each graph has up to
   five states with widths 2, 3 or 4. Each outgoing link needs at least
   two observations along the state's first measured path. A witness
   for a hidden distinction gives two real inputs whose states start
   alike but differ at a common quotient.
4. **Try different coordinates.** If no single graph fits, [partition](../cj/factor.py)
   the observed vocabulary into two balanced groupings. Search for a
   recurrence on each grouping. Only combine pairs that identify every
   label uniquely and fill every cell of a 2×2, 2×3 or 3×3 table.
   Minimize the combined number of states, then links. The grid, axes,
   widths, states and transitions come from the design data. The
   allowed operations and search limits are human choices.
5. **Separate design from evaluation.** Start at 48 observations.
   Competing candidates lose on the first contradiction. The last
   measurement needed to break a tie belongs to design. Require twelve
   further consecutive successes and a win against the best copy delay
   from 1 to 12 chosen on the design prefix. Later errors retire a
   proposal. Sparse observations up to eleven inputs past the gap can
   veto it. They cannot choose the winner or count towards validation.
6. **Use failure as evidence.** After a consecutive error the next
   multiple of twelve can start a new design. Every revision needs
   another fresh success against each earlier failed proposal. With
   missing contrasts CJ withholds the forecast and can request a
   distinguishing measurement. [One test](../tests/inquiry.py) retires
   a two-state rule at input 62, adds a state at 72 and distinguishes
   the revision at 78. It qualifies only after input 83. Another still
   withholds after twelve successes and asks for input 105.
7. **Reuse parts in other subjects.** A [transfer](../cj/analogy.py)
   may start at any reachable state, including a state inside a learned
   coordinate. CJ discards unreachable states and infers a new output
   map from ten target measurements. Equal source labels may split,
   distinct ones may merge. Every output must be determined by these
   measurements and the zero-remainder equalities. After resolving
   ambiguity the target needs twelve fresh checks.
8. **Make one provisional decision.** The [shared evaluator](../cj/evaluation.py)
   compares the supported recent-history, rewrite, transfer, role,
   framework and analogy proposals. A single dissent blocks the
   forecast. Even with agreement now, CJ can ask for the first input
   in the next twelve where their continuations differ. In a [profile
   test](../tests/profile_learning.py) two methods agree at inputs 60
   and 61, disagree at 62 and exchange support when the measurement
   is corrected.

Each graph search stops at 65,536 visits. The coordinate search allows
131,072 work units including projection searches and combinations.
Each solver allows 256 tied minima. Exhaustion returns no winner.
Python performs the bounded searches, evidence comparisons and algebraic
simplification. For a selected graph or product, native Origin and Fabric
independently execute [Axiom](../cj/axiom.ori) and check every predicted
value through the twelve-input horizon and the first mismatch. The
study cannot issue an authoritative answer, authorize an action or
create a lesson. The journal stores the evidence, never a forecast as
an observation.

## Two independently prepared challenges

Two agents wrote generators without access to the solver or each
other's cases. Each supplied opaque IDs and 96 measurements per case.
Predictions were frozen before opening that set's answers. Scoring
compares the entire next 32 values without feedback. The second set
was designed after the first run to avoid several familiar families.
The coordinate search was available on the second run. Replaying the
first with it produced identical predictions.

| Challenge | Method | All 32 correct | Wrong continuation | Withheld |
|---|---|---:|---:|---:|
| First | Earlier methods | 6 | 1 | 9 |
| First | Combined | 7 | 1 | 8 |
| Second | Earlier methods | 1 | 2 | 13 |
| Second | Combined | 2 | 2 | 12 |

The earlier methods use the same observations with framework forecasts
omitted. Only single subjects were supplied. No cross-subject transfer
was possible. The combined forecast stops at any disagreement or
undefined step. Neither run produced a partial correct path.

One growing-run problem appears in both sets and was withheld twice.
Across **31 distinct problems**, nine continuations were exact, three
were wrong and nineteen were withheld. The first gain, parity of
overlapping bit pairs, also appeared in our development tests. The
second gain was the heading problem. The three misses involved
permutation inversions, two combined pulse trains and lattice path
counts. Each missed after at least one correct prediction. The
generators are public now, so future runs are regression tests.
These are small agent-authored challenges with some overlap, without
external independent replication.

Run from the repository root. Use the new temporary directory because
the generators and the freeze command refuse to overwrite files.

```sh
root="$PWD"
work="$(mktemp -d)"
(
    cd "$work" || exit 1
    python3 "$root/tools/challenges/first.py"
    python3 "$root/tools/challenges/second.py"
    for name in blind second; do
        python3 "$root/tools/replay_unseen.py" freeze "${name}_prefix.json" "${name}_predictions.json"
        python3 "$root/tools/replay_unseen.py" score "${name}_keys.json" "${name}_predictions.json"
    done
)
```

The recorded SHA-256 digests allow a byte-level comparison.

| Set | File | SHA-256 |
|---|---|---|
| First | Key | `8eb344fb0f6f7dc5ef03ef0fd6769620f79ee68af5910dd8c4464342bd041e89` |
| First | Predictions | `67950611e11ef2d06c105b93d45f1ec6d559f2bb4e9a470986b61961ae2c75db` |
| Second | Key | `e4afb6d9dcd7274196be1c21704be90d2d201d37c89db518e91b6cfeef17098b` |
| Second | Predictions | `551e9740fd31d9a28263963bf8ce639490db5aa1f9594e84cfad056649f26841` |

## Matched synthetic controls

The [benchmark](../tools/replay_framework.py) uses an independent
forward tabulation to generate observations. These trials exercise
the framework learner alone on the host. They skip Origin verification.
Each row contains 250 cases with 96 observed and 32 withheld values.

```sh
python3 tools/replay_framework.py --start 718000 --count 250
```

| Generator | Single graph exact | Wrong | Withheld | Exact with one width required | Exact with no hidden states allowed |
|---|---:|---:|---:|---:|---:|
| Mixed widths, hidden roles | 157 | 4 | 89 | 16 | 3 |
| Mixed widths, distinct labels | 146 | 1 | 103 | 19 | 145 |
| Shared width, hidden roles | 154 | 8 | 88 | 157 | 9 |
| Shared width, distinct labels | 149 | 6 | 95 | 152 | 152 |

The broader search made more errors on the two shared-width families.
A restriction can prevent an appealing but incorrect shortcut. All
methods withheld all 250 noise and 250 corrupted histories.

On 250 additional signals generated from two coordinates, the learner
issued 218 forecasts. It recovered the generating grid up to coordinate
renaming in 217 cases. **211** continuations were exact, **7** wrong
and **32** withheld. A single graph withheld all 250. It has at most
five states, so cannot emit six distinct labels. This comparison
measures an increase in representational capacity. On 250 matched
corruptions and 250 shuffles the learner withheld every forecast.
All 218 initial next values were correct, showing why checking only
the next prediction misses real failures.
