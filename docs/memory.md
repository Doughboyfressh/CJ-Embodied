# CJ’s persistent memory

A profile holds CJ’s observations, predictions and actions. Each prediction
keeps a record of the evidence CJ used. When a report changes, CJ can show
what still supports the answer, whether the original rule held throughout
the change and which actions still have permission to run. With
[discovery](discovery.md) enabled, a saved lesson can change the answer
to another question even when its original observations stay the same.

Run the examples from the repository root on Linux with Python 3.9+, a C11
compiler, a POSIX shell and standard command-line utilities. The first command
that needs Origin builds it automatically. Each walkthrough uses a fresh
temporary directory. For long-term use, choose a permanent path.

## Keep an answer after losing the rule

Teach CJ the areas of three squares. Enable curved rules for `area` so CJ
can consider both `y = x` and `y = x*x`. Save predictions for side lengths
one and two. Then ask what would happen without the last measurement.

```sh
memory="$(mktemp -d)/squares.json"
profile=$(./cj.sh "$memory" init | python3 -c 'import json, sys; print(json.load(sys.stdin)["profile"])')
./cj.sh "$memory" catalog area v2 --op curves
./cj.sh "$memory" teach area 0 0 --op zero
./cj.sh "$memory" teach area 1 1 --op one
./cj.sh "$memory" teach area 2 4 --op two
./cj.sh "$memory" predict area 1 --op small
./cj.sh "$memory" predict area 2 --op large
./cj.sh "$memory" explain "$profile:5"
./cj.sh "$memory" probe "$profile:6" "$profile:4"
```

Prediction 5 needs just event 3 to establish `area(1) = 1`. Its
`support.lesson` lists events 2, 3 and 4 because all three are needed to
identify the square rule. For prediction 6, the probe shows the actual
`state.value` of 4 and a hypothetical `without.verdict` of `disputed`.
Removing event 4 would leave two rules that disagree at 2. The profile
still has six events.

Now withdraw the measurement in the same shell.

```sh
./cj.sh "$memory" withdraw "$profile:4" --op remove
./cj.sh "$memory" explain "$profile:5"
./cj.sh "$memory" explain "$profile:6"
./cj.sh "$memory" renew "$profile:5" --op recheck
./cj.sh "$memory" act "$profile:8" --op record
```

Both predictions are stale. For prediction 5, `permissions.answer` is
still true because both rules give 1 at side length one. Event 7 ended
support for its lesson and for the answer to prediction 6. The
`challenge` asks for a measurement at side length 2, where the rules
predict 2 and 4. Renewal gives the first answer a fresh prediction ID,
event 8. CJ can act on that ID but cannot learn a unique rule from it.

## Combine two named rules

Suppose a workshop needs one spare unit plus two units per order, and each
unit costs three credits. Give CJ two examples of each relationship. Use the
same shell for both blocks.

```sh
memory="$(mktemp -d)/workshop.json"
profile=$(./cj.sh "$memory" init | python3 -c 'import json, sys; print(json.load(sys.stdin)["profile"])')
./cj.sh "$memory" teach units 0 1 --op spare
./cj.sh "$memory" teach units 2 5 --op pair
./cj.sh "$memory" teach cost 1 3 --op single
./cj.sh "$memory" teach cost 4 12 --op four
./cj.sh "$memory" ask cost/units 4
./cj.sh "$memory" predict cost/units 4 --op estimate
./cj.sh "$memory" learn "$profile:5" --op lesson
./cj.sh "$memory" apply "$profile:6" 6 --op larger
./cj.sh "$memory" plan "$profile:7" --op combined
```

`cost/units 4` means `cost(units(4))`. CJ reports **9 units and 27 credits**.
The reply includes both steps. Event 5 saves the prediction, event 6 saves
the lesson, and event 7 applies it to six orders for **39 credits**.

Now make a separate plan for the cost of four units. Suppose the workshop
reports a mistake. Two orders actually need seven units. Correct event 2
and check both plans.

```sh
./cj.sh "$memory" predict cost 4 --op price
./cj.sh "$memory" plan "$profile:9" --op separate
./cj.sh "$memory" correct "$profile:2" 7 --op correction
./cj.sh "$memory" ask "$profile:7"
./cj.sh "$memory" ask "What about $profile:7?" --reply
./cj.sh "$memory" topics
./cj.sh "$memory" status
./cj.sh "$memory" execute "$profile:10" --op record
./cj.sh "$memory" predict cost/units 6 --op revised
./cj.sh "$memory" explain "$profile:13"
```

Both follow-ups revisit the six orders from event 7. The first preserves
the original `event.state.value` of 39 and gives the current `answer` of
**57** because six orders now need 19 units. The second flags the stale
prediction and shows that the input to `cost` changed from 13 to 19.
Neither saves a prediction. Plan 8 and lesson 6 disappear from `status`.
Plan 10 depends only on `cost`, so executing it still records 12 credits.
The final explanation traces the new prediction through correction 11 to
the original example at event 2.

## Try a correction

Revisit the [stream experiment](../examples/README.md#cj-at-the-stream).
Run these two blocks in the same shell.

```sh
memory="$(mktemp -d)/stream.json"
profile=$(./cj.sh "$memory" init | python3 -c 'import json, sys; print(json.load(sys.stdin)["profile"])')
echo "$memory"
./cj.sh "$memory" observe marble sinks --op marble
./cj.sh "$memory" observe metal sinks --op metal
./cj.sh "$memory" ask "Will the cube float?"
./cj.sh "$memory" predict --op first
./cj.sh "$memory" simulate "$profile:3"
```

Only the density rule fits both reports. CJ answers `floats`. The prediction
is event 3 because asking a question costs no events. The preview projects one
tick and leaves the clock and score at zero.

```sh
./cj.sh "$memory" learn "$profile:3" --op lesson
./cj.sh "$memory" apply "$profile:4" --op reuse --native
./cj.sh "$memory" plan "$profile:5" --op trial
./cj.sh "$memory" execute "$profile:6" --op run --at "$profile:6"
./cj.sh "$memory" withdraw "$profile:2" --op correction
./cj.sh "$memory" explain "$profile:5"
./cj.sh "$memory" status
```

Execution scores one correct trial. With the metal report withdrawn, red and
density both fit the marble report and disagree on the cube. Look for
`event.state.verdict` of `floats`, a current `state.verdict` of `disputed`,
`freshness` of `stale` and `usable` of `false`. The explanation traces prediction
5 through lesson 4 to prediction 3. Its dependencies show that event 8 withdrew
event 2. The score stays at one and the lesson is now unavailable.

## Command reference

Use `./cj.sh PATH COMMAND [ARGUMENTS]`. The default output is JSON. Use
`ask` with `--reply` to print only CJ’s short reply.
`init` creates a profile at an unused path in an existing directory. To resume,
run `status` with that path. Existing stream profiles accept numeric examples
without conversion. A rejected request exits with a nonzero status and
writes a diagnostic to standard error.

Each result includes the profile ID, revision (event count) and
`snapshot` (`PROFILE:REVISION`). A sequence study returns its own
`study` record. Other commands include the current `state`. Copy the full `event.id` from a write
or `history` when a command needs an ID. The form is `PROFILE:N`. Numbers in
`state.active` and stored command strings are local to this profile.

Every command returns a joint `decision`. The `stages` list runs from the
inner input to the final result. Each stage shows the ordinary value,
eligible forecasts and permissions. Each stage also carries a `basis` digest of active observation IDs and
executable choices. A participating discovery adds its measurements,
donor evidence and program to that digest. The top-level status governs the entire question.

| Status | Meaning |
|---|---|
| `accepted` | The ordinary rules supply a result and no supported proposal contradicts it. Check `permissions` separately for each use. |
| `provisional` | A tested program supplies a value for investigation. `answer` stays empty and no action or lesson is authorized. |
| `withheld` | No executable proposal resolves the complete question. |
| `conflict` | Observations, procedures or supported predictions disagree, or a required lesson has lost authority. |

New events record this decision and the corresponding state together. Version
1 journals remain readable. On the next append, version 2 records the index
of the first joint receipt in `first`. Earlier events retain their original
shape and verify against the earlier Origin witness. Each subsequent event
must reproduce its full decision as well. Replaying a saved prediction
returns `original_decision` alongside today's result. A probe also returns
`without_decision` for its private branch.

### Read without changing the profile

| Command | Result |
|---|---|
| `status` | All usable pending plans and lessons across topics. |
| `topics` | Active observation IDs by name, including `cube`. A previously taught name with no active examples has an empty list. |
| `history` | All saved events, including withdrawn reports and stale decisions. |
| `ask` | Ask whether the cube floats. The wording shown above is optional. |
| `study NAME [--reply]` | [Learn a provisional sequence rule](study.md) and propose the next measurement. |
| `ask NAME X` | Calculate a value. Use `OUTER/INNER` to evaluate `INNER` first, then `OUTER`. |
| `ask PROFILE:N` | Revisit a saved prediction using current evidence and include its full explanation. |
| `recall PREDICTION` | Compare the saved answer with current evidence and check which permissions survived. |
| `explain PREDICTION` | Include the recall fields and trace original evidence, relevant changes, lessons and renewals. |
| `probe PREDICTION OBSERVATION` | Compare the current result with the result after omitting one active report relevant to that question. |
| `simulate PREDICTION` | Preview a permitted result and projected tick count. |

The fixed question forms `ask "What is cost(4)?"` and
`ask "What is cost(units(4))?"` resolve to the same requests as
`ask cost 4` and `ask cost/units 4`. You can substitute other names and inputs.
The same questions can use “What is cost of 4?” and “What is cost of units of 4?”

After the [nested discovery](recursive.md) example, try these forms.

| Question following `ask` | What CJ checks |
|---|---|
| `"Which operator explains r of 5?"` | Show the saved tests, the relationship between them and the branch used for the current [operator search](invention.md). |
| `"Which lessons explain z of 6?"` | Evaluate the current rule and describe the choices and boundaries in the [hidden switch experiment](induction.md). |
| `"Why did you predict 2401 for z of 3?"` | Find one saved prediction matching the name, input and actual saved value. Explain the calculation then and its status now. |
| `"What would change without scale of 1 for z of 3?"` | Find one saved prediction for z(3) and one active final measurement of scale(1), following any corrections. Compare the actual and hypothetical outcomes. |
| `"Why did you predict PROFILE:N?"` | Explain the exact saved prediction. |
| `"How would you search for PROFILE:N?"` | Show the [measurement tree](search.md) for the alternatives that remain today, including matching saved lessons. |
| `"How did you evaluate the search for PROFILE:N?"` | Compare [search policies](assessment.md), see their paths on the last trial or find out why CJ cannot score them yet. |
| `"How did you revise the search for PROFILE:N?"` | Show the [proposed change](revision.md), the separate validation results and the lesson that retired it, if any. |
| `"How did you improve the search for PROFILE:N?"` | Show [how CJ trained the strategy](evolution.md), each generation’s scores and whether one result accounts for the gain. |
| `"How did you invent the search for PROFILE:N?"` | Explain the [estimated saving from a different first question](utility.md), the equation and the evidence for each term. |
| `"How did you represent experience for PROFILE:N?"` | Explain [which solutions share a state](representation.md), how two states combine, the evidence for each result and the effect on the search. |
| `"How did you change your learning limits for PROFILE:N?"` | Show [why CJ needed more inputs](boundary.md), the lessons justifying each input, an equation and a consistency check. |
| `"How did you replace the math for PROFILE:N?"` | Explain [the conflicting histories, learned transitions and memory requirement](language.md). Show the proposed paired test when one exists. |
| `"How did you invent a rule maker for PROFILE:N?"` | Trace [how CJ learned to update a whole map](constructor.md), compare the generated states with the evidence and inspect the proposed test. |
| `"What would change without PROFILE:M for PROFILE:N?"` | Probe prediction N without report M. |

Named lookups require exactly one match for each reference. Use IDs if
there are multiple records. A hypothetical question returns the actual
`state` and `actual_answer` alongside `without` and its hypothetical
`answer`. The lookup and replay happen under one lock. These questions
cannot change a profile.

For `ask`, the `answer` field contains an integer, `floats` or `sinks`. If CJ
withholds an answer, the field is JSON `null` and `reply` explains why. For
`status`, `topics` and `history`, the top-level `state` describes the cube.

### Reading a sequence study

`study.observations` lists the profile-qualified ID, input and value
of every active final measurement of the named subject, including
independent duplicates. The sequence starts at zero and stops at
the first missing coordinate. Conflicting observations block that
subject. Traces, generated continuations, predictions and lessons
cannot supply values.

| Field under `study` | Evidence and meaning |
|---|---|
| `report` | The [recent-history model](study.md) needs at least 48 consecutive values. |
| `replacement` | At or after 48 measurements, identical twelve-value histories with different next values trigger a [recursive rewrite study](transfer.md). The `collision` pair names the two output positions. The proposed `grammar` needs twelve further checks. |
| `sources` | Other subjects in this same revision with at least 60 consecutive values. When the target has at least 16 values and two such peers exist, each peer's active final measurements are shown with their own IDs. A conflict disqualifies that peer. |
| `transfer` | A [shared pattern](transfer.md#what-transfers-between-subjects) can be tested even when the target is too short for a regular study. Only the status `supported` permits a provisional forecast. |
| `relation` | An optional [comparison of role mappings](relations.md) reuses those source reports. A proposal can be tested even when first-appearance transfer found no compatible pair. |
| `framework` | [Equations on the input index](frameworks.md) including design attempts, distinguishing inputs, earlier failures and fresh comparisons. A supported rule can include an equivalent visible `law`. |
| `donors` and `analogy` | A target of 22 or more measurements can also consult a single source with 60 measurements and a demonstrated twelve-value collision. When transfer fits, `sources` includes the source event IDs. The selected `root` and optional `axis` identify which part transferred. |
| `decision` | One provisional value, its supporting procedures and their individual forecasts. A conflict withholds the value. |
| `experiment` | First unmeasured input within the next twelve where supported procedures predict different outcomes. |

In `transfer.sources`, each report lists the role labels, chosen
grammar, other equally short explanations still consistent with
the evidence and validation results. `pair` and `versions` identify
the sources of a proposed transfer. Version zero is the initial
choice. Other versions index `alternatives` starting at one.
In `template.words`, negative integers refer to variables in order
starting with −1. `bindings` shows their target values. `end` is the
first index reserved for validation. `baseline` measures a target-only
comparison and has no vote on the forecast.

`links` describes alternatives made by changing a repeated variable
in just one place. An optional `probe` suggests where a future
observation would distinguish one. For unresolved ties, `experiment`
can instead name a coordinate separating the rival grammars.
`remaining` counts proposals still fitting the contiguous history.
`viable` also accounts for measurements across a gap. A `challenge`
identifies the first contrary observation for a selected rule.

In `relation`, the two lists in `maps` translate each source's roles
into the target numbering. Each `merges` entry shows roles with the
same translated expansion. `interpretations` counts equal-cost
derivations of the selected target grammar. `revisions` records failed
leaders. Each entry in `edits` identifies a contradicted position and
the earlier evidence for leaving other positions unchanged.

For a role mapping, a `pending` proposal needs six fresh checks after selection. An
`untested` revision passed six checks but still lacks a distinguishing
measurement. `contrasts` compares earlier rules on common inputs.
`interventions` undoes one change at a time, and `split_checks` records
the measurements that test these individual changes. `experiment`
can suggest a specific measurement. Only `supported` results vote.
If supported procedures disagree, the reply withholds the forecast.

When any stage reaches the first missing input, the same eligible proposals
participate in questions, saved predictions and proposed uses, including
when the catalog can already answer. The nested `study.decision` describes
only the sequence proposals. Read the top-level `decision` for the result
after comparison with ordinary procedures. A contradiction can revoke
support. A study can never grant an action or a lesson.

A new observation of another subject can make a transferred proposal
eligible and retire an earlier plan. A probe can omit that donor report.
A real withdrawal can restore agreement for a fresh question. It cannot
revive a retired plan. See [the executable example](../tests/decision_conflict.py).

### Read a prediction across revisions

Use `ask PROFILE:N` or the fixed wording `ask "What about PROFILE:N?"`.
Supply the full ID of a prediction saved by `predict`, `apply` or `renew`.
The ID fixes the question, including the order of the names and the input.
To try a different input, use `ask NAME X`. A follow-up never appends an
event or renews permission to act.

The JSON fields `question`, `answer` and `reply` match a direct question
asked now. The follow-up also returns all the fields from `explain`, such
as the original `event`, its `lineage`, `freshness` and `permissions`. If
the prediction is stale, `--reply` says so and gives the current answer or
explains why CJ withheld it.

Follow-ups, `recall` and `explain` distinguish the saved prediction
(`event.state`) from the same question evaluated now (`state`). The
following fields show what happened in between.

| Field | Meaning |
|---|---|
| `permissions.answer` | Every relevant revision still justified the original answer, including each intermediate value. |
| `permissions.lesson` | Each stage kept its original unique rule through the current revision. |
| `permissions.act` | The original prediction is usable for an action now. This equals `usable`. |
| `lost.answer`, `lost.lesson` | First event ID at which support failed, the prediction’s own ID if absent at creation, or `null` if uninterrupted. |
| `support.answer`, `support.lesson` | Reports supporting the **current** answer or unique rules. Stream, affine and curve stages give a smallest set. Discovery and cycle stages retain all active target reports. An empty list means that use is unsupported. |
| `sources`, `current_sources` | For discovery, `explain` and saved `ask` show the original and current lessons considered and their evidence IDs, including alternatives that failed. |
| `ancestry`, `current_ancestry` | For pinned discovery, follow the original and current lessons through all earlier dependencies. Each entry lists its evidence, the alternatives considered and the chosen steps. |
| `challenge` | A suggested numeric test with a `name` and an `input`, or `null` when none is available. Separating tests include two possible `outputs`. A missing cycle position has `kind` set to `fill`. |

The reports in `support` can change completely while an answer stays
justified. Likewise, `state.learn` can become true even when the original
prediction has lost `permissions.lesson`.

Several equally small sets may work. To check whether one
particular report is necessary, use `probe`. It returns the original
`event`, the current `state`, the `omitted` ID and the hypothetical state
in `without`. You can omit an observation of the named relationship or
an active observation behind a lesson in the current discovery scope.
An omitted report disappears from every use, including any lesson it
supports. The probe leaves the journal, clock, score and permissions unchanged.

For a challenge, CJ checks numeric stages in evaluation order and usually suggests
the smallest input at the first stage where two surviving rules predict
different reportable outputs. At a discovery stage, every surviving
procedure must also have valid intermediate inputs. For an incomplete
cycle, CJ asks for the smallest input with an unobserved position. If no such
final measurement separates the candidates, CJ can suggest a first-step
measurement instead. A suggestion records no evidence. Record the actual
result with `teach`, or with `trace` when `challenge.kind` is `first`.

With `scope NAME induce`, CJ tries the middle of the widest uncertain
cut before scanning for a separating measurement. A `fill` request seeks a
second distinct input for a region. When ordinary challenges run out,
a `check` request can test for a hidden switch. Its `outputs` give the
current prediction and one hypothetical result from the local lesson
ID in `rival`. The suggestion leaves the current permissions intact.

### Append one event

Each command below requires `--op KEY`. Choose a unique key per operation
using 1–64 ASCII letters, digits, dots, underscores or hyphens. Add
`--at PROFILE:REVISION` to require an exact starting snapshot.

| Command | Effect |
|---|---|
| `teach NAME X Y` | Record one example of a named relationship mapping input X to output Y. |
| `trace NAME X Y` | Record the observed first result Y at input X for a `v3` process. Both numbers must be in 0–999. |
| `observe OBJECT OUTCOME` | Report `floats` or `sinks` for `ball`, `wood`, `marble` or `metal`. The cube is held out. |
| `correct OBSERVATION RESULT` | Replace one active report in a single event. Supply a new numeric Y for a named example or trace or `floats` or `sinks` for a stream report. |
| `withdraw OBSERVATION` | Retire one active example, trace or stream report by ID. |
| `catalog VERSION` | Switch the cube between rule sets `v1` and `v2`. |
| `catalog NAME VERSION` | Choose `v1`, `v2`, `v3` or `v4` for one numeric name. Withdraw active traces before leaving `v3`. |
| `scope NAME invent` | Freeze two to eight current lessons for a `v3` target. Learn exceptions or reuse earlier decisions as tests. Withdraw active traces first. |
| `scope NAME induce` | Freeze two to eight current lessons for a `v3` target and [discover where to switch skills](induction.md). Withdraw active traces first. |
| `scope NAME saved` | Pin the current set of two to four eligible lessons, including previous discoveries, for a `v3` target. |
| `scope NAME ID ID [ID [ID]]` | Choose two to four specific current single-name lessons by increasing, profile-qualified IDs. Each needs a different name. CJ searches both orders. |
| `scope NAME auto` | Release the pin and resume automatic discovery from current primitive lessons. |
| `recover` | Start a new epoch. Retain the history and invalidate all earlier decisions. |
| `predict [NAME X]` | Save a numeric or composed verdict, even if withheld. Omit both arguments for the cube. |
| `renew PREDICTION` | Save a new prediction for the same question and input when `permissions.answer` remains true. |
| `learn PREDICTION` | Save a lesson when every stage has one fully supported rule. |
| `apply LESSON [X]` | Recheck a lesson and save a fresh prediction. A numeric lesson accepts a new input and stays bound to its original names and order. |
| `plan PREDICTION` | Save a plan for one action. |
| `execute PLAN` | Recheck and perform the action once, consuming only that plan. |
| `act PREDICTION` | Perform an action directly. Each new operation can repeat the action. |

Corrections retain the original name and input or stream object. The new
result must differ. Use the replacement’s ID to correct or withdraw it later.
Earlier reports remain retired. In `explain`, a dependency’s `withdrawn_by`
identifies the event that replaced or withdrew it. A corrected dependency’s
`source_chain` traces its predecessors back to the original report.

### What the evidence permits

**Numeric questions.** Use 1–8 lowercase ASCII letters per name. The name
`cube` is reserved. Teach one name at a time and combine at most two distinct
names. Inputs range from 0 to 999 and example outputs from 0 to 9999. Use
decimal integers without leading zeros. A final answer may be negative.

Each name starts in `v1` (`affine-v1`), with rules of the form `y = m*x + b`.
Switching to `v2` (`curve-v1`) also allows `y = x*x + m*x + b`. In both
families, `m` is an integer from 0 to 9. The first active example fixes
an intercept for each candidate. CJ keeps only rules that match every
active example for that name. A curved rule includes `"square": 1`.

By default in `v3` (`discovery-v1`), CJ tests the same direct formulas alongside
ordered pairs of saved lessons. Automatic discovery takes the earliest
current single-name lesson for each `v1`, `v2` or `v4` name. A fifth name
causes `limit` and withholds the answer.

[Pin a set of lessons](recursive.md) to include a discovery as a step.
The `binding` identifies the scope event. Nested pairs include a `path`
of results in execution order. A conditional appears as one result in a
path. A failed internal step can leave that result `null`. Each candidate
can use up to eight operations per discovery stage, counting each choice
plus its most expensive branch. CJ rejects circular dependencies
and oversized sets. A lost source, including a rejected alternative,
blocks that scope with `expired` until you choose a new one. The stage
lists the affected immediate IDs in `expired`. Later lessons cannot
silently take their place. Changing the catalog clears the binding.
Recovery leaves the binding in place and invalidates its sources.

Each discovery stage lists the lesson IDs in `scope`. Pair searches give surviving
procedures in `pairs`. Each pair records `first`, `second`, `intermediate`
and `value`. If the intermediate falls outside 0–999, the final value
is `null`. A trace rules out direct formulas and requires the first step
to match. A final observation is still required. Use a profile whose
relationships can sensibly be combined. CJ cannot check units.

In `induce` mode, `rules` and `pairs` are empty. The `routes` list
gives every shortest program. Each has ordered `lessons`, inclusive
`cuts` intervals, `thin` flags and the possible `outputs` at the
queried input. Each cut is the last input of the earlier region.
A flag is true for a region with only one distinct measured input.
All alternatives must agree for an answer. Learning or acting also
requires one program, exact cuts and no thin region. More than three
regions or eight tied programs gives `limit`. Only final measurements
are accepted. Use `scope NAME auto` to resume the default search.

In [`invent` mode](invention.md), each candidate in `operators` records
the following fields. `rules` and `pairs` are empty. A first-step trace
is incompatible with this mode.

| Field | Meaning |
|---|---|
| `branches` | Local lesson IDs for the default and optional alternate outputs. |
| `tests` | Zero, one or two earlier lesson IDs supplying yes-or-no decisions. A switch means the source chose a different lesson from its first. |
| `table` | With two tests, read bits 0 to 3 for 00, 01, 10 and 11. One selects the alternate. A transfer uses 2 and a rule with no tests uses 0. |
| `exceptions` | Sorted input values where a literal rule chooses the alternate. At most five inputs. |
| `ready` | This candidate has enough evidence. Learning and acting also require uniqueness. |
| `selected`, `output` | The selected lesson ID and its result at the query. An invalid internal step gives `null`. |

Before learning a default or literal exception rule, CJ requires two
distinct default observations and every integer input between the
lowest and highest reports. A `fill` request seeks a missing measurement.
A transferred test needs both outcomes and at least three distinct
inputs. For a unique whole lesson or transferred test, CJ can also
request a [missing combination](invention.md#when-a-shortcut-fits-every-example)
of two selectors. A two-test rule needs all four combinations. More than eight
tied candidates or a minimum of more than five literal exceptions gives
`limit`. If no branch pair covers the measurements, CJ reports `conflict`.
In `ancestry`, operator `steps` list branches followed by tests. A
lesson can appear in both roles.

New `scope NAME invent` requests record `invent2` in the journal.
Earlier `invent` entries retain their original permissions and replay
without the additional check. A retry with the original operation ID
keeps that receipt. To apply the check to an older search, run
`scope NAME invent` with a fresh operation ID. This freezes the
currently available skills and retires plans tied to the previous scope.

When three to eight operators tie and a question can separate them
with all results reportable, `ask ID`, `explain ID` and `recall ID`
include a `strategy` alongside the ordinary `challenge`. It names the
stage, gives each alternative's supporting search examples in `sources`
and reports weighted `cost`, maximum `depth`, `partitions` considered
and whether the search was `truncated`. The `tree` uses one-based
positions in the current stage's `operators`. Each branch pairs a
hypothetical `output` with the `next` subtree. A leaf lists the remaining
candidates, which may still tie.

With at least three comparable solutions, `strategy.evaluation` gives
the winning baseline `policy`, its `weights` in candidate order and
question totals in `scores`. For the weights used in `strategy.cost`,
look first in `strategy.constructor`, then in `language`, `boundary`,
`representation`, `utility`, `evolution`, `revision` and `evaluation`
under `strategy`. Use `weights` from the first section present.
Each method can ignore some or all of the matches in `sources`.

- `episodes` lists qualifying `lesson` IDs and one-based `candidate`
  numbers in save order.
- `trials` lists up to eight withheld lesson IDs, each with `paths`
  giving the ordered inputs each policy would have tested.
- `context` gives the longest current ending with two earlier known
  successors, even when another policy wins. It is empty if none qualifies.

At 20 eligible solutions, `strategy.revision` records a comparison with
the baseline. Only an `active` revision replaces the baseline weights.

| Field | Meaning |
|---|---|
| `status` | `none` if nothing qualified, `rejected` if validation failed, `retired` on later failure, `ready` for a validated condition that is currently false, or `active`. |
| `program` | A learned `period`, a condition with `span`, `reference`, `threshold` and two `lags`, or `null`. A zero lag omits a vote. |
| `margin` | Current excess questions over the reference for a condition, otherwise `null`. The reference `best` means the shortest path on each earlier trial. |
| `weights` | Recommendation after revision. An active evolved strategy can replace it. |
| `fit`, `validation` | Total questions for the usual planner (`incumbent`), the replacement (`repair`), and the proposed rule (`conditional`), plus `triggers`. A repeat applies on every trial. These totals are `null` without a proposal. |
| `trials` | The saved `lesson`, `phase`, baseline `incumbent` and its `path`, candidate `repair` path, previous `margin` and whether the rule `triggered`. These hypothetical paths remain visible after retirement. |
| `retired` | First monitoring lesson that invalidated the proposal, or `null`. |

At 28 eligible solutions, `strategy.evolution` records how CJ
[compared training methods and grew a strategy](evolution.md).

| Field | Meaning |
|---|---|
| `pilots`, `chosen` | Six methods in order of increasing miss penalty (0, 1, 2), then signal (`miss`, `slow`). Each records its `program`, penalized `fit` totals and four later question counts in `costs`. The winner's index starts at zero. |
| `program`, `fit` | A fresh starting lag followed by up to two delay and replacement lag pairs. Each generation has one training total including penalties. |
| `trials` | Each `lesson`, its `phase`, every generation's `lags` and raw question `costs`, plus the `baseline` and hypothetical `revision` counts. |
| `status` | `none` for a starting rule alone, `outscored` for a failed design comparison, `rejected` for failed validation, `provisional` for a gain that depends on one case, `active` for a deployed rule or `retired` after a monitoring loss. |
| `lag`, `weights`, `retired` | The proposed lag even when unused, the recommendation before utility evaluation and the first retiring lesson ID or `null`. Only `active` replaces the revision's recommendation. |

At the same threshold, `strategy.utility` reports a second kind of
proposal. CJ can [learn a formula](utility.md) that selects a different
first input. Only the first split is changed. A real reply can trigger
fresh planning.

| Field | Meaning |
|---|---|
| `status` | `none` when no formula fits, `outscored` for a failed initial or single-case comparison, `rejected` for failed validation, `retired` after a later loss, `superseded` when an active earlier program keeps priority or `active` for a deployed formula. |
| `uniform`, `weights` | Opening input of the ordinary equal-weight search and the weights before considering the learned representation. Only an active formula can override the first question chosen by those weights. |
| `program` | Two `probes` with a lag and input, an `alternative` opening, four case `counts`, four signed `savings` totals, four `coefficients` in constant, A, B, A×B order and their common `denominator`. Groups are ordered 00, 01, 10, 11. |
| `context`, `score`, `input` | The two current bits, the signed numerator of estimated savings and the proposed opening. These and `program` are null when no formula fits. Read `challenge.input` for the actual first question. |
| `trials`, `retired` | Each withheld `lesson`, its `phase`, `context` and `score`, the observed `gain` of forcing the alternative, the rolling `baseline` and `uniform` question counts and the evaluator’s `cost`. Retirement identifies the first disqualifying monitoring lesson, otherwise null. |

The same 28 solutions also open `strategy.representation`. CJ can
[learn a grouping and an operation](representation.md) from the sequence
of earlier solutions. The program and trials remain visible after a failed
comparison. A search requiring only one question skips the fit.

| Field | Meaning |
|---|---|
| `status` | `none` when no grouping qualifies, `outscored` on a failed first check, `rejected` on failed validation, `retired` after a subsequent failure, `superseded` when an earlier active program takes priority or `active` when deployed. |
| `program` | `classes` assigns each candidate a state numbered from zero. The two `lags` select a row and column in `table`. The corresponding entry in `counts` is the number of fit examples. Zero indicates a deduction. The program is `null` when no fit qualifies. |
| `operands`, `predicted`, `members` | The two states used today, the proposed next state and the one-based candidate numbers that belong to it. Without a program the lists are empty and the prediction is `null`. |
| `weights` | Weights after the two-input fit. Only an active representation replaces the previous recommendation. |
| `trials` | The `lesson`, its `phase` (check, validation or monitor), `operands`, `predicted` and `actual` states, whether the entry was `inferred`, the proposal's `cost` and the `baseline` and `uniform` question counts. |
| `retired` | First monitoring lesson with the wrong state or a higher cost than either control, otherwise `null`. |

With the same 28 eligible solutions, `strategy.boundary` reports
[the search for a wider rule](boundary.md). CJ tries it only if the
two-input learner found no program. It uses the same status codes,
trial fields and retirement rule. Its `weights` give the recommendation
after checking wider equations. Without a proposal `program` is `null`.

| Program field | Meaning |
|---|---|
| `classes`, `lags` | A binary state for each candidate and the selected earlier positions in increasing order, with one denoting the last eligible solution. |
| `witnesses` | One pair of lesson IDs per lag. Each pair has different results but the same remaining inputs if that lag is removed. |
| `degree`, `terms` | Maximum product size and a list of products to combine by XOR. Bit zero selects the first lag, bit one the second, and so on. Zero denotes the constant one. |
| `counts` | Occurrences of each input combination in fitting, indexed with the first lag in the low bit. A zero marks a combination absent during fitting. |
| `checks` | Each list gives a minimal set of distinct input indices whose output bits must XOR to zero. The sets can overlap. |
| `recoverable` | Number of distinct indices covered by at least one check. Hiding every copy of any such input still leaves its output determined for this grouping, lag set and degree. |

The `operands` in the current proposal and in each trial follow the
same order as `lags`. A trial is `inferred` if those operands had
zero fit count. In all cases `challenge.input` identifies the actual
next question.

When an active wider rule encounters an input absent throughout fitting
and all subsequent trials, `strategy.boundary.extrapolation` explains
[how far its prediction follows from those examples](boundary.md#what-assumption-forces-a-new-prediction).
The `lessons` give output states whose XOR forces this answer through
all degrees below `degree`. The alternative `terms` describe an equation
of that degree agreeing on the observed inputs and reversing the new
answer. The grouping and lags stay fixed. This read-only explanation
is absent for known inputs and inactive proposals.

With at least 28 eligible solutions, `strategy.language` records the
[finite state experiment](language.md) and the `weights` after that review. The
previous two methods must have no fit. The same status codes, phases,
question counts and retirement rule apply. `state` gives the hidden
state before a solution and `predicted` the group it predicts. Each
trial records both fields, the observed group in `actual` and the
lesson ID. `members` lists the one-based candidate numbers in today's
proposed group. A missing program gives null state and prediction.

| Program field | Meaning |
|---|---|
| `classes`, `events` | Group and event for each of the four alternatives in candidate order. |
| `outputs`, `transitions` | Predicted group and two successors per state, indexed from zero. |
| `counts` | Observed transitions by state and event over the 17 design steps. |
| `conflict` | Two lesson IDs with identical preceding six groups and different outcomes. |
| `distinctions` | For each state pair, the shortest sequence of events that separates the predictions. An empty sequence means the predictions already differ. |

When a machine fits, `strategy.algebra` describes the transformations
it generates, even if the search later rejects it.

| Algebra field | Meaning |
|---|---|
| `maps`, `words` | For each transformation, the destination of every starting state and a shortest event sequence producing it. The empty word is the identity. |
| `append`, `current` | Transformation indices after appending each event, and the index for all observed events since the design window began. |
| `commute`, `reset` | Whether reversing 01 to 10 preserves every destination, and a shortest event sequence erasing the initial state, if any. |
| `memory` | Minimum sufficient number of recent candidate identities in `limit`, or null when unbounded. Two `prefixes` reach `starts`. Repeating `loop` and following `suffix` gives opposite `predictions`. The loop is empty for a finite limit. These sequences contain one-based candidate numbers. |
| `experiment` | Optional test immediately after promotion. Try each of two `choices` separately followed by the same six solutions in `suffix`. The proposed next groups are in `predictions`. Neither branch supplies evidence. |

With at least 36 eligible solutions, `strategy.constructor` records the
[rule maker review](constructor.md). Its `status`, `retired` and trial
phases follow the same rules as `language`. Only an active proposal
changes the inherited `weights`.

| Constructor field | Meaning |
|---|---|
| `program` | The earlier machine in `source`, the update `word` and eight `design` rows. Each row gives the preceding `event`, resulting `map`, outcome `lesson`, `actual` group and `ordinary` forecast under continued `HX`. The program is `null` if no update qualifies. |
| `map`, `predicted`, `members` | Current destination of each source state, the group predicted from the destination of state zero and its one-based candidate numbers. |
| `trials` | Each `lesson`, `phase`, prior `map`, `predicted`, `actual` and `ordinary` groups, plus question counts in `cost`, `baseline` and `uniform`. |

When an update fits, `strategy.construction` describes the resulting
machine even if the proposal fails a later check.

| Construction field | Meaning |
|---|---|
| `seed`, `maps`, `blocks` | Starting map after 17 events, all reachable maps and the generated state assigned to each map. |
| `outputs`, `transitions`, `current` | Group and successors for each generated state, and today's zero-based state number. |
| `probes`, `signatures` | Event sequences that distinguish states and each state's predictions in probe order. The empty sequence gives the immediate prediction. |
| `design_evidence`, `evidence` | Lower bounds on state count for this encoding, from positions 17–25 and from position 17 through today. Count the mutually distinguishable `positions`, numbered from zero within the review. Each entry `[i, j, n]` in `splits` shows that positions i and j give different groups after the same sequence of n events. |
| `generations` | Machine `sizes` after successive applications of the same word. The `stop` reason is `repeat`, `depth` or `budget`. A repeat identifies the earlier zero-based generation in `repeat`. |
| `experiment` | A fresh diagnostic table with `outputs`, `transitions` and `events` set to `[0, 1]`. Starting from the identity, the proposed update predicts 1 after event 0 followed by event 1. |

These are read-time suggestions. A later lesson can influence their
order even when the target's scope is frozen. It cannot add a new
candidate, supply an observation, or reinstate a lost permission.

With `v4` (`cycle-v1`), CJ compares the direct formulas from `v2` with
repeating sequences of length two, three and four. The readings supply
each sequence's values. If any surviving sequence still has an unknown
position, `partial` withholds the answer, even for a previously measured
input. Use `teach` to fill the position. Once learned, a cycle is an
ordinary numeric step eligible for discovery.

For a composition, `state.catalog` lists the outer and inner catalogs in
that order, for example `affine-v1/curve-v1` for `cost/area` when only
`area` uses `v2`. Two default catalogs share the label `affine-v1`.
`state.stages` lists each attempted step, its input and surviving rules.
An unsupported intermediate step stops a calculation even if the outer
rule always returns the same value.

**Stream questions.** Catalog `v1` tests whether being red, round, under 50 g
or less dense than water explains floating. Catalog `v2` adds a rule requiring
both red and under 50 g. It agrees with density on the four samples and
disagrees on the cube. `rules` lists survivors and `floating` lists those
predicting that the cube floats.

**Shared checks.** Agreement at one input permits an answer. A fresh
prediction of that answer permits an action only if every discovery
stage has a unique explanation. Learning requires a unique explanation
at every stage. Several rules can agree at one input and leave the lesson
unresolved.
CJ withholds an answer when a named step has no examples (`missing`), no rule fits
(`conflict`), predictions disagree (`disputed`) or an intermediate result
exceeds the next input’s bounds (`range`). An incomplete discovery search
also withholds the answer (`limit`).

Each question’s `generation` tracks the latest relevant change. Adding,
correcting or withdrawing a report makes previous predictions using that
topic stale. For a composition, this includes changes to either name.
Earlier plans and lessons tied to those predictions stay stale.

Renewal checks the entire interval since the prediction. A change to an
intermediate value breaks continuity even if the final value is unchanged.
A previously identified pair must retain both lessons in order.
A settled conditional must retain its chosen lessons, exact cuts and
support in every region. An identified operator must keep the same
branches, tests, table and exceptions and stay ready. Changing the
available primitive lessons breaks continuity
for automatic discovery. A pinned search depends on the chosen IDs and
their own dependencies. Every rebinding breaks continuity. A relevant
catalog switch also breaks continuity. Recovery does the same for all topics.
Switching back or restoring lost evidence cannot restore permission.
If CJ originally withheld the answer or lost it even briefly, use `predict` to evaluate it anew.

`renew` leaves the old prediction and any plans or lessons untouched.
The new prediction gets its own permissions based on current evidence.
Use its ID to make a new plan or, if a unique rule now exists at every
stage, save a new lesson. `explain` follows the renewal through `lineage`.

Each action advances the shared clock by one tick. A numeric action records
the computed value. A matching cube prediction adds one point to the score.
Evidence comes from `teach`, `trace`, `observe` and their active corrections.

## Where the work happens

[Axiom in Origin](../cj/axiom.ori) replays the journal, filters rules,
checks permissions, tracks dependencies and computes results. The
[standalone demo](../examples/stream.ori) links to the same source and
uses a temporary history. Every profile request runs on [Fabric](fabric.md)
and as a native executable. Add `--native` to run the native target first.

During replay, each event row has space in memory for a snapshot of the
rules for the relation it changed. Axiom builds that snapshot on first
use. For ordinary calculations a new example filters the previous
snapshot. For a conditional or operator search a new example can require a
different program. Axiom reuses comparisons between lessons and previous reports
and searches again for the shortest fit. Corrections, withdrawals,
catalog switches and changes to eligible lessons can bring rules back,
so Axiom rebuilds the affected model from active evidence. A probe
builds a temporary model with the selected report omitted.

To answer a question at a given revision, Axiom looks up the latest
applicable model for each stage and evaluates it at the requested input.
Follow-ups, `recall` and `explain` use the same Origin audit to check
continuity across relevant revisions. The snapshots last only for that
replay. Each new host request still reads and verifies the journal from
the beginning.

The Python host [parses commands and presents results](../cj/cli.py).
It [executes proposals and resolves their combined effects](../cj/kernel.py)
under the same profile lock before the CLI formats any reply.
[The runner](../cj/engine.py) checks output formats and requires byte-for-byte
agreement. [The store](../cj/store.py) assigns identities, locks the parent
directory and checks each saved decision against replay. A fault or mismatch
stops publication. Both targets share source and compiler, so a common bug
can still affect both. A write syncs a temporary file, replaces the profile
atomically and syncs the directory. Writers in the same directory take turns.

If a write is interrupted, check `status` and retry with the **same command,
operation ID and original snapshot option**. A committed retry returns the
original event with `duplicate` set to `true` and the current state for
that event’s question. Changing the request under the same ID fails. A
directory sync failure can leave a visible write whose durability is uncertain.

## Limits

Each profile holds up to 256 events and 1 MiB. A full profile remains readable.
Use a trusted local directory and a regular file with one link. The SHA-256
checksum detects accidental damage. Anyone able to replace the file can
also replace its checksum or restore an older valid copy. Keep independent
backups. Use only one live copy of each profile. Diverging copies can reuse
the same event IDs for different histories. `recover` cannot repair a damaged
file or restore a checkpoint.

Phase 1 uses bounded numeric rules and fictional stream trials. Open-ended
conversation, autonomous perception and physical movement remain future work.
