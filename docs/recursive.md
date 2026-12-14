# Discover a procedure from another discovery

Can CJ learn a three-step procedure from examples of its final result?
In this experiment, CJ first learns how to scale a number and how to
square it. He discovers that `area` combines those two operations. He can
then use `area` as one step when investigating a new process called `z`.

The prediction is **`z(3) = 2401`**. Only inputs 0, 1 and 2 appear in the
observations for `z`. The saved prediction records the order of operations
and the evidence behind each lesson.

Run the blocks in order in one shell from the [repository root](../README.md).
Use the fresh temporary profile below so the event numbers match. Each
command starts a new process. Remove `>/dev/null` to see a write receipt.

## Teach two operations and discover a third

```sh
memory="$(mktemp -d)/nested.json"
profile=$(./cj.sh "$memory" init | python3 -c 'import json, sys; print(json.load(sys.stdin)["profile"])')
./cj.sh "$memory" teach scale 0 1 --op s0 >/dev/null
./cj.sh "$memory" teach scale 1 3 --op s1 >/dev/null
./cj.sh "$memory" predict scale 3 --op s3 >/dev/null
./cj.sh "$memory" learn "$profile:3" --op scale >/dev/null
./cj.sh "$memory" catalog square v2 --op curves >/dev/null
./cj.sh "$memory" teach square 0 0 --op q0 >/dev/null
./cj.sh "$memory" teach square 1 1 --op q1 >/dev/null
./cj.sh "$memory" teach square 2 4 --op q2 >/dev/null
./cj.sh "$memory" predict square 3 --op q3 >/dev/null
./cj.sh "$memory" learn "$profile:9" --op square >/dev/null
./cj.sh "$memory" catalog area v3 --op find-area >/dev/null
./cj.sh "$memory" teach area 0 1 --op a0 >/dev/null
./cj.sh "$memory" teach area 1 9 --op a1 >/dev/null
./cj.sh "$memory" teach area 2 25 --op a2 >/dev/null
./cj.sh "$memory" predict area 3 --op a3 >/dev/null
./cj.sh "$memory" ask "$profile:15" --reply
./cj.sh "$memory" learn "$profile:15" --op area >/dev/null
```

Lesson 4 scales `x` to `2*x + 1`. Lesson 10 squares its input. The automatic
[discovery search](discovery.md) for `area` compares direct formulas with
both orders of those lessons. Only scaling first and squaring second fits
all three observations. Prediction 15 gives **49** and event 16 saves that
procedure as a lesson.

## Pin the lessons available to z

By default, `v3` searches direct formulas and pairs of primitive lessons
from `v1`, `v2` and `v4`. Use `scope z saved` to include discoveries too.
This fixes the set of lessons CJ may consider. The measurements determine
which order works.

```sh
./cj.sh "$memory" catalog z v3 --op find-z >/dev/null
./cj.sh "$memory" scope z saved --op pin-z >/dev/null
./cj.sh "$memory" teach z 0 1 --op z0 >/dev/null
./cj.sh "$memory" teach z 1 81 --op z1 >/dev/null
./cj.sh "$memory" teach z 2 625 --op z2 >/dev/null
./cj.sh "$memory" predict z 3 --op z3 >/dev/null
./cj.sh "$memory" plan "$profile:22" --op plan-z >/dev/null
./cj.sh "$memory" ask "Why did you predict 2401 for z of 3?" --reply
./cj.sh "$memory" explain "$profile:22"
```

At input 1, doing `square` first and `area` second would give 9. The
measurement is 81. The only surviving order is `area` then `square`.

| Step at input 3 | Lesson | Result |
|---|---:|---:|
| Scale 3 | 4 | 7 |
| Square 7 to finish `area(3)` | 10 | 49 |
| Square 49 to finish `z(3)` | 10 | 2401 |

Look in `state.stages[0]` of the explanation. The `binding` is event 18
and `scope` is `[4, 10, 16]`. The surviving pair has `first: 16`,
`second: 10`, `intermediate: 49` and `path: [7, 49, 2401]`. A `trace`
records the output of the first **whole lesson**. Here CJ predicts that
measurement would be 49, at the end of `area`. Record a trace only after
an independent measurement.

The `ancestry` list shows all the lessons considered, including indirect
dependencies. Each entry gives the lesson's own observation IDs in
`evidence`, the lessons it considered in `scope` and its chosen order in
`steps`. A direct formula has no steps. Compare with `current_ancestry`
after changing the profile. The original prediction stays in `event.state`.

## Remove an observation in a hypothetical replay

```sh
./cj.sh "$memory" probe "$profile:22" "$profile:2"
./cj.sh "$memory" ask "What would change without scale of 1 for z of 3?" --reply
./cj.sh "$memory" ask "What is z of 3?" --reply
```

Both forms identify the same records. A name and input must select
exactly one eligible record. When several match, use the full IDs.

Event 2 is a measurement of `scale`. Omitting it would invalidate lesson
4 and therefore lesson 16. The probe reports `without.verdict` of
`expired` and `without.stages[0].expired` of `[4, 16]`. The observations of
`z` remain intact. The last question still gives **2401** because the
probe wrote nothing.

## Rebuild after recovery

Use the temporary profile for this step. **`recover` invalidates all
earlier decisions in the profile.** It preserves observations, history
and pinned lesson IDs. Use it to start a new epoch with a readable
profile. See [memory limits](memory.md#limits) for backup guidance.

```sh
./cj.sh "$memory" recover --op reset >/dev/null
./cj.sh "$memory" status
./cj.sh "$memory" ask "$profile:22" --reply
```

Plan 23 and all lessons have disappeared from the usable lists. All three
IDs in the scope of `z` have expired. Relearn the primitive operations
first. Since `area` uses automatic discovery, it can see those new lessons.

```sh
./cj.sh "$memory" predict scale 3 --op new-s >/dev/null
./cj.sh "$memory" learn "$profile:25" --op new-scale >/dev/null
./cj.sh "$memory" predict square 3 --op new-q >/dev/null
./cj.sh "$memory" learn "$profile:27" --op new-square >/dev/null
./cj.sh "$memory" predict area 3 --op new-a >/dev/null
./cj.sh "$memory" learn "$profile:29" --op new-area >/dev/null
./cj.sh "$memory" ask z 3 --reply
./cj.sh "$memory" scope z "$profile:28" "$profile:30" --op rebind >/dev/null
./cj.sh "$memory" predict z 3 --op fresh >/dev/null
./cj.sh "$memory" ask "$profile:32" --reply
./cj.sh "$memory" explain "$profile:22"
```

The first question still reports expired lessons. Saving replacements
doesn't change the IDs pinned to `z`. Event 31 explicitly selects the new
`square` and `area` lessons. Prediction 32 gives **2401**. The old prediction
22 remains stale and plan 23 can never run. Use a fresh prediction for a
new plan. The same rebuilding order works after correcting a report.
Start with the affected lesson and rebind each dependent scope in turn.

## Try a repeating pattern

Continue with the same profile. The `v4` catalog compares direct
formulas with repeating patterns of length 2, 3 and 4.

```sh
./cj.sh "$memory" catalog lamp v4 --op cycles >/dev/null
./cj.sh "$memory" teach lamp 0 8 --op l0 >/dev/null
./cj.sh "$memory" ask lamp 0 --reply
./cj.sh "$memory" teach lamp 1 3 --op l1 >/dev/null
./cj.sh "$memory" teach lamp 2 5 --op l2 >/dev/null
./cj.sh "$memory" teach lamp 3 8 --op l3 >/dev/null
./cj.sh "$memory" teach lamp 4 3 --op l4 >/dev/null
./cj.sh "$memory" predict lamp 8 --op l8 >/dev/null
./cj.sh "$memory" ask "$profile:39" --reply
./cj.sh "$memory" probe "$profile:39" "$profile:38"
./cj.sh "$memory" learn "$profile:39" --op lamp >/dev/null
./cj.sh "$memory" ask "$profile:32" --reply
```

After one observation, CJ reports `partial` even for input 0 because
possible cycles have empty positions. Five observations identify
`[8, 3, 5]`. At input 8 the prediction is **5**. Without event 38 a
four-position cycle would still fit and predict 8 instead.

Learning `lamp` adds a primitive lesson to the automatic search for
`area`. This retires lesson 30 and leaves `z` with an expired dependency.
To keep an experiment independent of future additions, pin the sources
of its intermediate discoveries too.

## Search limits

- Only `v3` accepts `scope`. A pinned pair search needs two to four current numeric
  lessons with distinct names. `saved` takes the earliest current lesson
  per name, excluding the target. For an explicit set, pass complete
  `PROFILE:N` lesson IDs in increasing order. CJ rejects lessons for
  two-name questions, the target itself and any lesson that depends
  on the target, however indirectly.
- [Conditional discovery](induction.md) uses `scope NAME induce` to
  choose which of two to eight saved lessons belongs in each input
  region. A conditional lesson can itself become a step in a pair.
- Every possible pair must fit within **eight operations** after
  expanding nested lessons. Count a choice plus the most expensive
  branch of a conditional. An oversized set is rejected in full.
- Every source must stay current, including alternatives that lost.
  A single expired source blocks the entire pinned search. Rebinding,
  even to identical IDs, retires earlier decisions for that name.
  `scope NAME auto` releases a pin. Switching catalogs clears it too.
- Every input must be in 0–999. A final result may exceed 999. At
  `z(16)` the intermediate results would be 33 and 1089, so the last
  square cannot run. Even one surviving procedure with an invalid
  intermediate forces a `range` verdict.
