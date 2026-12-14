# Discovering a procedure from saved lessons

How can CJ know that an answer is **84** and still need another measurement?
A pair of operations can give the same result in either order. A measurement
halfway through can reveal which operation came first.

Use `catalog NAME v3` to enable discovery for one numeric relationship.
CJ tries the direct formulas from `v2` and both orders of every pair of
eligible lessons. Each candidate must explain every active observation for
that relationship. You supply the observations. CJ proposes the tests.

Run the examples from the [repository root](../README.md#run-origin). Each
walkthrough starts a new temporary profile. Use one shell throughout each
walkthrough so the variables keep their values. Every command runs in a
fresh process. Remove `>/dev/null` to inspect individual write receipts.

## When a new lesson changes an old answer

Teach CJ how to triple a number. Then show him two measurements of a
mystery process called `z`. With one lesson available, CJ can only fit a
direct formula. Save his prediction for input 7 and plan an action.

```sh
memory="$(mktemp -d)/order.json"
profile=$(./cj.sh "$memory" init | python3 -c 'import json, sys; print(json.load(sys.stdin)["profile"])')
./cj.sh "$memory" teach triple 0 0 --op t0 >/dev/null
./cj.sh "$memory" teach triple 1 3 --op t1 >/dev/null
./cj.sh "$memory" predict triple 7 --op t7 >/dev/null
./cj.sh "$memory" learn "$profile:3" --op triple >/dev/null
./cj.sh "$memory" catalog z v3 --op discovery >/dev/null
./cj.sh "$memory" teach z 1 12 --op z1 >/dev/null
./cj.sh "$memory" teach z 2 24 --op z2 >/dev/null
./cj.sh "$memory" predict z 7 --op initial >/dev/null
./cj.sh "$memory" plan "$profile:8" --op plan >/dev/null
./cj.sh "$memory" ask "$profile:8" --reply
```

The only matching direct formula is `x*x + 9*x + 2`. It predicts **114**.
Now teach CJ to multiply by four. Leave both measurements of `z` alone.

```sh
./cj.sh "$memory" teach four 0 0 --op f0 >/dev/null
./cj.sh "$memory" teach four 1 4 --op f1 >/dev/null
./cj.sh "$memory" predict four 7 --op f7 >/dev/null
./cj.sh "$memory" learn "$profile:12" --op four >/dev/null
./cj.sh "$memory" ask "$profile:8" --reply
./cj.sh "$memory" explain "$profile:8"
./cj.sh "$memory" probe "$profile:8" "$profile:11"
./cj.sh "$memory" status
```

Lesson 13 makes two more explanations possible. The original 114 remains
in `event.state.value`. The current `state.verdict` is `disputed`, and plan 9
has disappeared from the list of usable plans.

The probe omits event 11, an observation behind lesson 13. Its
hypothetical `without.value` returns to 114. The
actual prediction stays disputed. CJ suggests measuring `z(0)` because
the direct formula predicts 2 and both procedures predict 0.

| Explanation | First result at 7 | Final result at 7 | Final result at 0 |
|---|---:|---:|---:|
| Direct formula | — | 114 | 2 |
| Triple, then multiply by four | 21 | 84 | 0 |
| Multiply by four, then triple | 28 | 84 | 0 |

Suppose the measured result at zero is 0. Record it and save a fresh
prediction for input 7.

```sh
./cj.sh "$memory" teach z 0 0 --op z0 >/dev/null
./cj.sh "$memory" predict z 7 --op agreement >/dev/null
./cj.sh "$memory" ask "$profile:15" --reply
```

Both procedures give **84**. They agree on all 250 inputs from 0 through
249 where both first steps fit the allowed range. CJ can answer the
question. He still needs to identify the procedure before acting or
saving a lesson. His next test asks for the first result at input 1.

Suppose an independent observation shows that the first step produced 3.
Use `trace` for that measurement. The answer stayed at 84, so CJ can renew
prediction 15 under a fresh ID. Then check what losing the trace would do.

```sh
./cj.sh "$memory" trace z 1 3 --op first >/dev/null
./cj.sh "$memory" renew "$profile:15" --op recheck >/dev/null
./cj.sh "$memory" ask "$profile:17" --reply
./cj.sh "$memory" probe "$profile:17" "$profile:16"
./cj.sh "$memory" withdraw "$profile:16" --op remove >/dev/null
./cj.sh "$memory" ask "$profile:17" --reply
```

The trace selects tripling first. The probe preserves the profile and
shows `without.value` of 84 with `without.act` and `without.learn` both false.
The withdrawal then makes that uncertainty real. Prediction 17 is stale.

## Predict an unseen result

Start a new profile. Teach `scale(x) = 2*x + 1` and `square(x) = x*x`.
Give CJ two examples of a new process called `area` without telling him
whether the lessons apply or which should run first.

```sh
memory="$(mktemp -d)/area.json"
profile=$(./cj.sh "$memory" init | python3 -c 'import json, sys; print(json.load(sys.stdin)["profile"])')
./cj.sh "$memory" teach scale 0 1 --op s0 >/dev/null
./cj.sh "$memory" teach scale 1 3 --op s1 >/dev/null
./cj.sh "$memory" predict scale 2 --op s2 >/dev/null
./cj.sh "$memory" learn "$profile:3" --op scale >/dev/null
./cj.sh "$memory" catalog square v2 --op curves >/dev/null
./cj.sh "$memory" teach square 0 0 --op q0 >/dev/null
./cj.sh "$memory" teach square 1 1 --op q1 >/dev/null
./cj.sh "$memory" teach square 2 4 --op q2 >/dev/null
./cj.sh "$memory" predict square 2 --op test >/dev/null
./cj.sh "$memory" learn "$profile:9" --op square >/dev/null
./cj.sh "$memory" catalog area v3 --op discovery >/dev/null
./cj.sh "$memory" teach area 0 1 --op a0 >/dev/null
./cj.sh "$memory" teach area 1 9 --op a1 >/dev/null
./cj.sh "$memory" predict area 2 --op alternatives >/dev/null
./cj.sh "$memory" explain "$profile:14"
```

At input 2 the direct formulas predict 17 and 19. Scaling and then
squaring predicts 25. Squaring first would have given 3 at input 1,
contradicting the observed 9. The suggested test lists two distinct
outcomes. The full set of candidates is in `state.stages[0]`.

Suppose the measurement at input 2 is 25. Test the result on input 3,
which CJ has never seen for `area`. Then save the lesson and apply it to 4.

```sh
./cj.sh "$memory" teach area 2 25 --op a2 >/dev/null
./cj.sh "$memory" predict area 3 --op unseen >/dev/null
./cj.sh "$memory" ask "$profile:16" --reply
./cj.sh "$memory" learn "$profile:16" --op procedure >/dev/null
./cj.sh "$memory" apply "$profile:17" 4 --op reuse >/dev/null
./cj.sh "$memory" ask "$profile:18" --reply
```

CJ scales 3 to 7 and squares 7 to get **49**. At input 4, the same
procedure gives **81**. These are predictions under the current search
rules. Only an independent measurement can confirm them.

## Reading the evidence

- `rules` and `pairs` in a discovery stage give the surviving formulas and
  procedures. Each pair records the two local lesson IDs in execution
  order, the intermediate result and the final value.
- `scope` lists the source lessons considered, including those whose pairs
  failed. When the search exceeds its limit, only the first five IDs
  are shown and no candidates are evaluated. For saved predictions, `explain` and `ask PROFILE:N` give the
  original `sources` and `current_sources` with full lesson and evidence IDs.
- `state.active` lists observations of the relationships in the question.
  A discovery stage keeps all its active observations in its support when
  that use is allowed. To test a source lesson, probe an active observation
  behind a lesson in the current scope. The hypothetical search drops
  that lesson. The source observation stays out of the target’s own list.
- A `challenge` gives a test input and two predicted results. Use `teach`
  for a measured final result or `trace` when `kind` is `first`. CJ favors
  final measurements over internal ones. A suggestion never adds evidence.

## When different skills apply to different inputs

In the [hidden switch experiment](induction.md), `scope NAME induce`
asks a different question. CJ can select one skill at low inputs, a
different one in the middle and the original one again at high inputs.
He can search up to eight lessons using final observations alone.
A conditional saved this way is also available to a pinned pair search.

## Boundaries of the pair search

The default search uses current, saved `v1`, `v2` and `v4` lessons for a
single numeric name. Repeated lessons for one name count once. Use
[`scope NAME saved`](recursive.md) to include previous discoveries and
pin the exact set of available lesson IDs. With four
eligible names CJ can test 12 ordered pairs. A fifth triggers `limit` and
CJ withholds the answer. Use a dedicated profile for skills whose inputs
and outputs make sense together. CJ has no model of physical units.

A change in the eligible names makes earlier decisions using automatic
discovery stale, even if a fresh answer would agree. A pinned search
requires all its saved sources to remain current, including indirect
dependencies. An expired source blocks the search until you select a
new scope. Use `predict` to start again
after such a change. Changes to the observations behind a source lesson
retire it until you save a new lesson. Other relationships keep their original behavior.

A trace asserts that the process has a first step, ruling out every direct
formula. Both trace numbers must be in 0–999. Use `correct` or `withdraw`
to revise the evidence. Withdraw active traces before switching the target
away from `v3`. CJ needs at least one final observation for a prediction.
If any surviving first step would fall outside 0–999, CJ reports `range`.

See the [memory guide](memory.md) for operation IDs, profiles and retries.
The [Origin source](../cj/axiom.ori) implements discovery in the same
program that replays and authorizes saved decisions.
