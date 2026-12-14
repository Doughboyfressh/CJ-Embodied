# Can CJ discover a rule he has reason to doubt?

Four measurements agree with the same saved skill, twice at low inputs and
twice at high inputs. Would that skill work in the middle? Here CJ chooses
a measurement that could overturn his own prediction. The observation
changes **which skills belong in the rule** and the plan he can use.

Run the blocks in order from the repository root, in one shell. The
numbers below stand in for measurements from a device. Only the commands
that record them give CJ evidence.

## Give CJ six skills

Each row supplies a name and two examples. We save the resulting lesson
after predicting a third value. The numbers in the last column are the
IDs of those predictions in this fresh profile.

```sh
memory="$(mktemp -d)/switch.json"
profile=$(./cj.sh "$memory" init | python3 -c 'import json, sys; print(json.load(sys.stdin)["profile"])')
while read -r name zero one prediction; do
    ./cj.sh "$memory" teach "$name" 0 "$zero" --op "$name-0" >/dev/null
    ./cj.sh "$memory" teach "$name" 1 "$one" --op "$name-1" >/dev/null
    ./cj.sh "$memory" predict "$name" 3 --op "$name-test" >/dev/null
    ./cj.sh "$memory" learn "$profile:$prediction" --op "$name-save" >/dev/null
done <<'SKILLS'
a 1 3 3
b 20 23 7
c 60 65 11
d 100 104 15
e 200 206 19
f 300 308 23
SKILLS
./cj.sh "$memory" catalog z v3 --op discovery >/dev/null
./cj.sh "$memory" scope z induce --op pool >/dev/null
```

The scope freezes all six lessons. No command names a winner, a number
of regions or a switching point. This mode asks CJ to find the fewest
contiguous input regions that explain the observations using those lessons.
Other modes search [ordered pairs](discovery.md) or [cycles](recursive.md#try-a-repeating-pattern).

## Challenge the simplest explanation

```sh
./cj.sh "$memory" teach z 0 1 --op z0 >/dev/null
./cj.sh "$memory" teach z 1 3 --op z1 >/dev/null
./cj.sh "$memory" teach z 10 21 --op z10 >/dev/null
./cj.sh "$memory" teach z 11 23 --op z11 >/dev/null
./cj.sh "$memory" predict z 5 --op initial >/dev/null
./cj.sh "$memory" plan "$profile:31" --op use-initial >/dev/null
./cj.sh "$memory" ask "$profile:31" --reply
```

The shortest explanation is one lesson, `a(x) = 2*x + 1`. The saved
answer is **11**. CJ suggests testing input **5**. A switch to lesson
`b(x) = 3*x + 20` there would give **35**. This hypothetical rival is
one possible explanation of a gap. It has no votes in the current answer.
Read the JSON without `--reply` to see `challenge.kind` set to `check`.

```sh
./cj.sh "$memory" teach z 5 35 --op z5 >/dev/null
./cj.sh "$memory" ask "$profile:31" --reply
./cj.sh "$memory" explain "$profile:31"
./cj.sh "$memory" status
```

The measurement rules out every single lesson. CJ now needs **a, b, a**.
The first cut could be anywhere from 1 through 4 and the second from 5
through 9. The current answer at 5 is 35. The old answer remains in the
record, and plan 32 is no longer available. Input 7 can distinguish two
possible locations for the second cut.

## Follow the measurements CJ requests

After each report the same saved question gives the next experiment.
In this example the device returns the values below.

```sh
while read -r x y; do
    ./cj.sh "$memory" teach z "$x" "$y" --op "z$x" >/dev/null
    ./cj.sh "$memory" ask "$profile:31" --reply
done <<'REPORTS'
7 41
3 7
8 44
4 32
9 19
REPORTS
./cj.sh "$memory" ask "Which lessons explain z of 6?" --reply
./cj.sh "$memory" predict z 6 --op test >/dev/null
./cj.sh "$memory" learn "$profile:39" --op save >/dev/null
./cj.sh "$memory" apply "$profile:40" 12 --op transfer >/dev/null
./cj.sh "$memory" ask "$profile:41" --reply
```

| Inputs | Selected lesson | Unmeasured input |
|---|---|---|
| 0–3 | a | z(2) = 5 |
| 4–8 | b | z(6) = **38** |
| 9–999 | a | z(12) = **25** |

Each cut is the last input of the preceding region. In the JSON the
route gives lesson IDs `[4,8,4]` and cuts `[[3,3],[8,8]]`. The learned
rule can compete with its own parts in another search. A future
[probe](memory.md) can temporarily remove even a measurement behind
a rejected rival. If the comparison is no longer reproducible, the
pinned scope expires for that probe.

## When a single exception matters

The region search can miss a switch at one isolated input. The
[operator experiment](invention.md#the-missed-exception) uses
`scope NAME invent` to check holes in the measured interval before
learning a literal exception rule. It can also reuse a saved
multi-region decision with different output skills.

## What the search assumes

- CJ compares the numeric behavior of two to eight current lessons.
  The user selects this family of rules with `scope NAME induce`. CJ
  assumes compatible inputs and outputs. He cannot infer physical units.
- Each distinct input counts once. Inconsistent reports or an input no
  lesson can explain give `conflict`. The search keeps every assignment
  with the fewest regions. More than three regions or eight tied shortest
  assignments gives `limit`. Search limits never select a winner.
- Gaps preserve all possible integer cuts. All eligible branches must
  agree for a point answer. A lesson or action requires a single program,
  exact cuts and at least two distinct observed inputs in **each** region.
  The old prediction cannot be renewed after that program is lost.
- An unresolved cut gets a separating experiment when possible. A region
  with one observed input can prompt a request for a second. Only after
  those questions have been checked can a one-region fit prompt a
  `check`. A gap must have room for two new measurements and two
  distinct observations on each side. CJ favors the widest gap where
  two skills can give different reportable results. Within that gap
  he prefers the input closest to the midpoint, choosing the lower
  input on a tie. For example, `x` and `4` agree at the center of the
  gap from 1 to 7. CJ asks about 3, where the answers differ.
- A short explanation can still be wrong. A check can miss a narrow
  exception or a switch beyond the observed range. It leaves current
  permissions intact. Only supplied measurements can change the evidence.

Run `python3 tests/induction_trials.py --full` after `./origin.sh build`
to repeat the [100 generated trials](../tests/induction_trials.py).
Each starts with the same four input positions, 0, 1, 30 and 31. CJ
chooses the remaining measurements. The test then applies his saved rule
at every unmeasured input in 0–31. The generator uses six skills with
distinct outputs and one to three regions of at least two inputs each.
Separate [exhaustive checks](../tests/induction_oracle.py) cover small
cases with overlapping outputs, tied programs and conflicting reports.

In the 100 seeded trials CJ recovered the selected lessons and exact
cuts in all 100 cases. He requested 907 measurements after the initial
400, including 423 checks for hidden switches. He then answered all
1,893 remaining inputs correctly. In the 25 cases where the first skill
returned after a different middle region, the initial four measurements
supported an incorrect one-region rule. Each of those rules changed
after CJ followed up. These results apply to this generator and its
assumptions. They do not establish performance on noisy or unrestricted
tasks.
