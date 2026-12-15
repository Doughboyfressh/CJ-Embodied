# CJ Universe architecture

**Phase 1** gives the [stream experiment](../examples/README.md#cj-at-the-stream),
[named calculations](memory.md#combine-two-named-rules) and
[discovery](discovery.md) one decision program and one persistent profile.
The [example path](../examples/stream.ori) links directly to [Axiom](../cj/axiom.ori). Standalone runs use an in-memory
journal. The profile command runs the same source on [Fabric](fabric.md)
and natively. The two executions must agree byte for byte.

## What is unified today

1. The [command line](../cj/cli.py) translates a fixed question form or a structured command into a request. The [profile store](../cj/store.py) checks the profile ID, event IDs and operation key under a lock.
2. Origin replays events in order. Axiom updates the executable rules for the affected subject from the evidence available at that revision. A composed question evaluates the inner calculation first. The outer calculation can use the intermediate answer only when the inner step supports it.
3. Every question uses the same decision header with its verdict, result and whether a unique explanation survives. Origin checks the intended use against this decision. Answering one question needs agreement at that input. Generalization needs a unique rule at each step. Acting on a saved prediction also requires current evidence and a unique explanation at each discovery stage.
4. The [runner](../cj/engine.py) checks the output against the requested subjects and inputs. The store verifies every previous receipt and publishes at most one new record. A retry returns the original receipt alongside current evidence for its question. The most recent event may concern something else.

### One executable decision

The [profile contract](../tests/profile_contract.py) enumerates every command
and arity. If the common replay fails, a request must fail before publication.
The only persistent writer is [the store](../cj/store.py). An experiment
under `tools/` can generate candidates and measure errors. It cannot commit
an answer or change what a saved prediction permits.

1. **Rebuild the prefix.** [Axiom](../cj/axiom.ori) supplies a witness for
   each revision. Both targets must return the same bytes. The runner checks
   which observations, lessons and scopes were available then. The
   [replay](../cj/kernel.py) sees each change in that order before processing
   the next one. Its cache lasts one request and keys evidence by immutable
   event IDs, including donor IDs.
2. **Execute the alternatives.** [One interpreter](../cj/program.py) runs
   expressions built from integer operations, tables, tests, composition,
   earlier measurements and bounded iteration. A missing cell abstains.
   [Recipes](../cj/recipes.py) reconstruct even nested choices from earlier
   lessons. [Discoveries](../cj/learning.py) must reproduce the design,
   validation, monitoring and available future checks. A learned equation
   must agree with its graph. Saved files supply no executable code.
3. **Resolve each input.** Ordinary alternatives and independently tested
   forecasts contribute their values. Duplicate values carry no extra
   weight. Origin uses the same `offer` operation for the stream, numeric
   procedures and the combined vote. The host [checks agreement](../cj/evaluation.py)
   independently. A conflict at an inner stage stops the whole calculation.
   A provisional value can feed an executable outer rule, but the result
   remains provisional. Only an ordinary witness can supply permissions.
4. **Replay any proposed use.** Recheck original permissions, current
   results and the first loss of support before publishing. A new donor
   can retire a prediction even when none of the target's measurements
   changed. The loss propagates through frozen scopes, lessons and plans.
   A probe temporarily removes a report from the same decision. It never
   appends the resulting prediction. [Tests](../tests/decision_conflict.py)
   cover both composition orders, reuse at a different input, dissent,
   withdrawal, an edited receipt and a simulated evaluator mismatch.

The same interpreter runs [search tactics](../cj/tactics.py) on earlier
lesson roles and measured question costs. One form of [cross-task reuse](../cj/practice.py)
learns a coordinate from a different, already measured sequence. It tries
that coordinate on the history of roles in a search. Donor observations
must predate the first solved lesson. A late repair cannot retroactively
justify an earlier choice. The first ten or more solutions select a readout.
At least twelve subsequent solutions must confirm it. On the same frozen
question bank it must cost less than every fixed control and their rolling
winner. A truncated bank or another active learned strategy prevents deployment.
Every possible reply retains a branch. Only the order of measurement changes.

The proposal searches and their evidence requirements remain specialized.
Python performs the common expression execution, some discovery and search
evaluation. Origin independently computes catalog results, checks selected
mathematical witnesses and resolves votes on Fabric and the native runtime.
A standalone Origin demonstration has no persistent profile or Python
discovery search. Complete self-hosting of the learner remains open.

### Reasoning over the journal

An observation belongs to one subject. In memory, its journal row has room
for an executable version of that subject’s rules. A stream rule has an ID.
A numeric candidate occupies two integers. For a direct formula they
encode its shape, slope and intercept. For a cycle they hold the period
tag and up to four observed values. An ordered pair stores the negated
first lesson ID and the second lesson ID. A conditional stores up to three
lesson IDs in order, two cut intervals and flags for regions with just
one distinct observation. An invented operator stores up to two branch
IDs and two test IDs in one integer, and the table, exception inputs and
readiness in the other. The receipt records all alternatives in the
chosen family, including alternatives that disagree.

Automatic discovery indexes the earliest current primitive lesson for
each numeric name. Its revision and the revision of the target observations
together identify a discovery model. [Pinned discovery](recursive.md)
binds two to four current scalar lessons for ordered pairs.
[Conditional discovery](induction.md) and [operator search](invention.md)
bind two to eight. All pinned searches can include earlier discoveries.
Every source must predate its binding.
Axiom also checks that the proposed sources do not depend on the target name.

There are two different questions about a saved procedure.

- **How did it run?** Pairs record execution order. Conditionals select
  a lesson by input. Axiom counts a branch decision as one operation
  plus the cost of its most expensive branch. Each prior selector
  used as a test costs one additional operation. A pair adds both costs.
  A stage may use at most eight operations. Axiom checks every
  intermediate input during execution. Each immutable lesson
  can reuse its last computed value. This cache never grants permissions.
- **Why was it accepted?** Every considered lesson is a dependency, even
  one whose order failed. One chronological pass propagates a lost
  observation through shared ancestors and records the first retirement
  date of each affected lesson. An expired pinned set cannot shrink to
  make a different answer look certain.

A cycle candidate groups observations by input modulo its period. A
disagreement eliminates that period. An unknown position prompts a
measurement. A complete repeating pattern that duplicates a constant
or shorter cycle adds no independent alternative. Cycle values can
decrease, so separating experiments scan the common input domain.

The default discovery search starts from the first active final measurement. It tests all
20 direct formulas and both orders of each pair of eligible lessons.
The first four distinct names permit up to 12 pairs. A fifth signals an
incomplete search and blocks a decision. A first-step measurement filters
the same list, excluding direct formulas and procedures whose intermediate
result disagrees. Traces can arrive before the first final measurement.

In conditional discovery, each observed input has a set of lessons that
explain its output. Axiom caches those comparisons, sorts inputs and
merges exact duplicates. A lesson covering the whole sequence is a
one-region explanation. Otherwise a fitting prefix and suffix may meet
at a split. If even the longest prefix and suffix leave a gap, any
three-region solution must cover the entire gap with its middle lesson.
Axiom extends each such middle region in both directions and enumerates
all legal splits. This makes a return to a previous skill possible.

Only the shortest explanations compete. Every possible cut between
adjacent observations is preserved. Axiom withholds a decision if
the search needs more than three regions or eight tied assignments.
A unique program needs exact cuts and two distinct inputs per region
before it can authorize a lesson or action. An optional experiment
can question even a unique one-region fit. Its hypothetical rival
never becomes a measurement.

### Learning a test for another search

A learned multi-region conditional or two-branch operator exposes a
selector that says whether it leaves its first branch. Axiom can use
the selector with new output lessons. A single learned relation can
stand in for several earlier decisions, so a new search over two tests
can express a dependency on three or more earlier properties.

Axiom first checks for an existing lesson matching every report.
Otherwise it groups inputs by the decisions of all available selectors.
Within each group the chosen lesson must explain every observation.
Intersecting the matching lesson sets once avoids repeating work for
every proposed test. An empty intersection rules out every combination
of those tests. The original reports are retained for exception search.

Axiom tries one selector and then pairs. With two tests, the 00 case
defines the default role. Axiom assigns each remaining observed
combination to either role that still has a matching lesson. A branch
with no matching lessons ends immediately. Reversing both roles and complementing the table would
describe the same function. Constant and one-test assignments have
already competed. If the tests cannot explain the reports, each
possible default supplies an exception set of mismatches. A common
alternate must cover all its mismatches. CJ keeps the smallest such
sets, including ties.

Before accepting a unique whole lesson, Axiom checks pairs of available
selectors. For a unique transferred test, it checks that test against
each selector outside its own definition. If the reports cover three
of four combinations, Axiom searches inputs 0–999 for the fourth.
It checks pairs in lesson order and requests the lowest input for the
first reachable gap. An impossible combination cannot block a lesson.
This [additional experiment](invention.md#when-a-shortcut-fits-every-example)
can overturn a perfect fit. The request concerns the test decisions,
even if the tentative calculation fails at that input.

The later selector caches the first input for each combination,
keyed by the earlier lesson ID. Repeated searches can reuse the result.
The current observations determine which combinations are still missing
on every revision, including hypothetical removals.

On learning an operator, Axiom compiles its decision over the finite
input domain to twenty 50-bit words. This stores branch choices only.
The journal retains the original recipe, evidence and dependencies.
A new request rebuilds the table during replay. A probe or retirement
still follows every dependency, including earlier tests and rejected
alternatives. The [paired trials](../tests/invention_trials.py) compare
freezing the search immediately before and after a lesson is saved.

### Designing a sequence of experiments

When three to eight operators remain in a guarded search, Axiom can
[synthesize a tree of questions](search.md). Every candidate has an
initial weight of one. By default a matched operator saved on a
different task adds weight once per live subject. Axiom excludes the
target and tasks that depend on it. These references help choose questions
without changing the frozen pool of candidate programs.

The planner groups legal inputs by the partition they induce on the
candidates. When all leaves are parallel affine functions in range,
only changes of branch can alter that partition. Axiom follows the
references to find region boundaries, literal exceptions and their
successors. Otherwise it scans the input domain. In either case it
keeps the lowest input for each of the first 32 distinct partitions.

During one audit, Axiom shares the possible splits of each reachable
subset across all policies. The split depends only on the questions
and survivors. Dynamic programming solves each subset once per tree
with the chosen weights. Every branch strictly shrinks its subset.
By default the lowest weighted path cost wins, with ties broken by maximum depth
and then input. The audit includes a witness for each admitted partition and the first omitted
one if the limit was reached. The host checks the proposed tree against
these witnesses, earlier receipts and current lesson IDs. Only Axiom
chooses questions. Both targets must return the identical audit.
Replaying a profile reconstructs the tree from current evidence.

### Evaluating the search

Axiom derives [test cases](assessment.md) from live solutions in the
same journal. Each must identify exactly one of today's candidates
and be distinguishable using the admitted questions. The first
omitted partition cannot help. Axiom scores up to eight cases after
two initial solutions, building four trees per case from earlier votes.
For identical weight vectors it reuses the paths to all outcomes.
Only after building those paths does Axiom look up the withheld
candidate and count its questions.

Axiom refits the winning policy to current memory. It emits baseline
weights, trial paths and scores alongside the final search tree. The host checks eligibility and order,
reconstructs the votes and follows each path to a single candidate.
It checks that identical weighted subsets make consistent choices and
that the totals justify the winner. The [test oracle](../tests/assessment_trials.py)
independently enumerates complete trees for small cases to check
optimality. The policy comparison never participates in authorizing
a prediction, a lesson or an action. Replaying the journal requires
no additional persistent state.

### Revising the search

After 20 qualifying solutions, Axiom [synthesizes a search program](revision.md)
from the results of the earlier comparison. It records paths for
every candidate change before selecting a proposal. The same
optimizer and possible splits serve the original policies and every
proposed replacement. Only past solutions can supply votes.

For a conditional program, Axiom groups conditions that would trigger
on the same subset of six design cases. Each group keeps its preferred
representative. This avoids testing every equivalent threshold against
every replacement. A separate search finds the shortest interval that
reproduces all six outcomes. Axiom freezes one proposal before seeing
the validation paths and never substitutes another if it fails.

The host verifies all paths, rechecks the proposal against its rivals
and reconstructs the validation and retirement decisions. The
[wire tests](../tests/revision_wire.py) reject a proposal chosen
after seeing validation, even if it would produce the same final tree.
The optimizer, synthesis and deployment run in Origin. The profile
contains only the ordinary events. Retracting evidence removes its
influence on the reconstructed program.

### Learning how to revise a search

With 28 comparable solutions, the same replay can [compare methods of
growing a strategy](evolution.md). A pilot tests which failure signal
and training penalty produced shorter searches on later examples.
The selected method starts again on six new cases. Each added condition
asks whether the preceding program would have failed on an earlier case.
Both evaluating the condition and falling back to the parent reduce
the nesting depth. Two changes allow at most four cases of lookback
for evaluating conditions, plus four for selecting an earlier solution.

Axiom uses the existing path cache and revision witnesses. It compares
the final program with its ancestors and both earlier planners on
separate design and validation windows. A gain that depends on a
single favorable result stays provisional. Later cases can support
it or retire it. The [host checks](../tests/evolution_wire.py) include
a forged promotion with exactly the same tree and weights. A
[profile replay](../tests/profile_evolution.py) checks retirement,
promotion and withdrawal with one journal and unchanged permissions.

### Learning a value function for measurements

After 28 eligible lessons, Axiom [models the gain from an intervention](utility.md)
using the same solutions and questions. For each possible opening it
counts the questions on every candidate’s path through an optimal
uniform continuation. Subtracting these counts from the ordinary
uniform tree supplies signed observations. The uniform search already
visits every required child subset unless one question resolves the
entire search. In that case no opening can save a measurement.

The learner fits a two-input interaction from 14 historical outcomes,
then freezes it for two later comparisons. Its value can replace
the first question, leaving the uniform subtrees intact. The regular
tie order still applies to those subtrees. An active earlier revision
or lag program takes priority. The profile format stays unchanged.

The host independently reconstructs the uniform continuations, the
signed coefficients and the winning intervention from the question
bank. It also checks the selected weighted tree if the intervention
does not take effect. [Independent tests](../tests/utility_trials.py)
enumerate complete trees and exercise the difference between the
predicted cost and the cost of responding to real measurements.

### Learning how to represent solved tasks

[The representation learner](representation.md) uses exactly the eligible
lesson sequence from the search review. Origin tries partitions of
candidate identities and fits an ordered binary operation on each reduced
alphabet. The same code represents the two previous outcomes and the
predicted outcome. A missing result can be forced by row and column
constraints. An operation that breaks those constraints needs evidence
in every cell. The current model is a derived view of active lessons,
so correcting one observation can change the entire representation.

A prediction changes candidate weights in the existing search optimizer.
Every alternative remains available. The host enumerates admissible
completions independently, reconstructs the winning code and checks the
question tree for each predicted state. [The wire tests](../tests/representation_wire.py)
include a fitted alternative that would do better on validation. Rejecting
that substitution keeps the validation data out of the design step.

### Changing the number of inputs

When no two-input operation qualifies at fit time, [Axiom can infer a
larger set of inputs](boundary.md). It projects each grouping onto the
last six solutions. Two histories with opposite results rule out every
set of inputs on which they agree. Only minimum separating sets for
that grouping reach the polynomial learner.

Origin combines equations over the two-element field, tracking the
source rows of each equation. Dependencies between distinct rows supply
checks on the results. The host independently reduces columns, enumerates
the minimal checks and verifies the witnesses and search costs. The
[tests](../tests/boundary_trials.py) also try every coefficient assignment
and check which answers remain forced when an entire input is hidden.

Both kinds of representation use the same comparison windows, optimizer
and retirement path. No rule gets to try a larger model after seeing the
answers in the comparison windows. A later scheduled review may shrink
the rule as well as expand it. The journal format stays unchanged.

### Replacing fixed inputs with learned state

When neither earlier representation fits, [Axiom can learn a finite
action](language.md). It searches for a unique smallest machine by
merging prefixes with compatible outcomes and transitions. Origin
encodes each transformation as the destinations of every possible
initial state. Appending events until no new maps appear gives a closed
set of operations. The planner reads the image of state zero.

The host independently enumerates rooted graphs and checks the
emissions and transition counts. It compares direct replay with
[composition of the learned maps](../cj/algebra.py). A paired walk
calculates the exact length of recent history sufficient under the
model or exhibits a loop that defeats any fixed length. A proposed
experiment uses two hypothetical histories and cannot create lessons.
The profile still stores the original evidence alone.

### Learning how to update a machine

At 36 eligible solutions and every eight thereafter, Axiom can
[learn a rule for composing maps](constructor.md) if the current
design rules out both kinds of equations and the finite state model. Axiom
reconstructs the previous design's machine from 18 solutions. It uses
eight more to learn a unique shortest sequence of two to seven steps
using both the incoming map `H` and the event map `X`. The ordinary
update `HX` must miss at least one group. The rule freezes before
six checks and four validation trials. Earlier active strategies keep
priority.

The host verifies the rule and replays the forecasts. It then
[enumerates reachable maps](../cj/constructor.py) and merges maps
that agree on every future prediction. A separate [evidence
check](../cj/constructor_evidence.py) bounds how many states the
observations require under this event encoding. Further generations
and a [proposed test on a fresh table](../cj/constructor_probe.py)
stay outside the planner and the journal.

### Deriving operations from a named sequence

A [sequence study](study.md) can work with measured values even if
there are no saved solutions. Both Origin runtimes and the host check
the active observations against the same journal. A question about
the first missing input uses this evidence during the same replay,
even when an ordinary procedure already supplies a value.

The [search](../cj/study_search.py) proposes an order for reading
previous values. Given just the measurements and order, Axiom derives
sparse operation tables by grouping compatible observations. It uses
the same code for native and Fabric execution. A [separate implementation](../cj/study_primitives.py)
uses bit sets to reconstruct the tables. The [host](../cj/study.py)
requires exact agreement on every cell, the baseline delay, trial
forecasts, status, next forecast and first contradiction across a gap.
The search, ranking criterion and experiment selection run on the host.
No inferred table, suggestion or forecast becomes a journal event.

### Replacing a representation

The same study can [detect a pair of incompatible outcomes](transfer.md)
and reconstruct a recursive substitution. A single verified profile
replay supplies final measurements from the target and eligible peers.
The [search](../cj/rewrite.py) solves for the words assigned to symbols.
The [transfer procedure](../cj/transfer.py) compares the surviving
grammars and binds shared variables from the target's own measurements.
It keeps the measurements used to settle an ambiguity separate from
the six that must subsequently test a transferred rule.

Origin expands selected rules from the measurements and role indices,
checks the first contradiction and finds the earliest ambiguous
twelve-value history. Both runtimes must match the host. None of the
synthesized sequences or cross-subject hypotheses become receipts.
Corrections and withdrawals change the next reconstruction. They
leave the original authority checks in place.

The [role search](../cj/relation.py) uses the same active evidence
and retained source grammars. A [projection](../cj/correspondence.py)
can permute roles or combine roles with identical translated outputs.
The host compares proposed relationships in observation order and
may [split a variable](../cj/relation_repair.py) at a contradiction.
The live reader reconstructs the history with all evaluation checks
enabled. This prevents a comparison run with checks disabled from
being presented as a verified study.

Axiom's `--align` mode checks the selected projections from the original
grammars. Its `--contrast` mode expands a supplied sequence of parent
roles through a competing rule. Both executions must agree with the
host. Only earlier recorded symbols can influence a scored output.
Generated parents are allowed when proposing future experiments.
[Paired tests](relations.md) show why the distinction matters.

### Sharing a learning process across mathematical representations

The [study coordinator](../cj/learning.py) receives the verified journal
revision for a question, saved prediction review or explicit study.
A shared [evidence and evaluation module](../cj/evaluation.py) handles
input conflicts, validation, tie resolution and the provisional decision.
Each model supplies a proposal and an independently checkable witness.
The coordinator compares continuations across methods and asks for
a measurement when independently supported hypotheses diverge.

[State discovery](../cj/framework.py) and [coordinate discovery](../cj/factor.py)
use the same recursive equations. The [revision procedure](../cj/inquiry.py)
retains the earlier model as a rival and tests each change against
fresh observations. A [new subject](../cj/analogy.py) can reuse just
one reachable subsystem. Both Axiom runtimes evaluate the selected
graphs with `--framework` or `--product`. The [closure check](../cj/equations.py)
can derive an equivalent table or a cycle of operations for further
predictions. See [the evidence, bounds and evaluation](frameworks.md).
A supported dissent can veto an ordinary decision. Agreement with a
forecast can never increase the permission granted by the catalog.

### Revising a decision

A new observation can force a longer program or a different search
family. Axiom recomputes those choices. Other catalogs can filter the
preceding version.

Withdrawing or correcting a report can restore a candidate, as can
changing a catalog or the eligible lessons. Axiom rebuilds that subject
from active observations. A correction retires the previous observation
and supplies its replacement in the same event. A probe runs
the same calculation with one observation left out. This removes any
dependent source lesson from every stage of the hypothetical search.
Its result never enters the journal.

When CJ recalls a prediction, Axiom looks up the versions in force when
it was made. It then examines each relevant change in order. As long as
the preceding steps still yield their original results, only the changed
step needs to be checked. A changed intermediate result or the loss of a previously
identified pair, conditional or operator breaks continuity even if the
final answer stays the same. Changing a relevant catalog, the set of eligible lessons for a
discovery or the recovery epoch also breaks continuity. The first loss
is permanent for that prediction. Historical checks
use the lesson IDs and retirement dates in effect at the requested revision.

| Question | What the journal must establish |
|---|---|
| Can CJ still justify this saved answer? | Every step kept giving the same supported result through every relevant revision. |
| Has the original lesson held throughout? | Every step kept exactly the same unique rule. |
| Can the old plan run? | Its source is current and usable and the plan is unspent. |
| What evidence would suffice today? | Stream and ordinary numeric stages give a smallest supporting set. Discovery and cycle stages retain all target observations. Discovery identifies the source lessons separately. |

For example, if an extra example confirms the same rule, the answer
and rule can both survive while the plan expires. An explicit renewal can
issue a fresh prediction for the same question. It cannot revive an old
plan, alter the input or restore the authority of a stale lesson. The
[profile tests](../tests/profile_support.py) check this boundary through
the command line. The [independent oracle](../tests/reasoning_oracle.py)
enumerates rival rules and subsets of reports on small cases. The
[discovery tests](../tests/discovery_oracle.py) independently enumerate
ordered pairs and check revisions, omitted evidence and competing tests.
Separate checks cover [recursive procedures](../tests/recursive_oracle.py),
[cycle identification](../tests/cycle_oracle.py) and [conditional programs](../tests/induction_oracle.py).
The [closed-loop trials](../tests/induction_trials.py) let CJ choose
measurements before scoring the saved rule on the remaining inputs.

The durable profile contains the commands and their receipts. Each cold
request rebuilds the in-memory versions and checks every saved receipt.
The two backends share no mutable cache across requests. This bounds the
trust placed in stored computations and leaves full replay as a cost.

Each [profile](memory.md) holds up to 256 events. Actions either record a
numeric answer or score a cube trial. Both advance a shared tick counter.
Autonomous CJ, an embodied simulation and a guest OS remain proposals.
The sections below distinguish the existing toolchain from the longer-term
system design.

## Build the language once

The [Python seed](../origin/bootstrap/seed.py) translates the Origin compiler
source into C. The host C11 compiler builds the first executable with the
[runtime](../origin/runtime/origin.h). That executable can translate the same
Origin source again. Comparing successive generations checks that the build
stabilizes. Self-hosting applies to the Origin compiler. The native build still
depends on the C toolchain.

The second backend emits FAB1 bytecode. The host builds the C11 reference
interpreter. The native compiler emits its own guest image. That guest
compiles the same source inside Fabric, reproducing both the image and the
C11 translation. This tests both backends. They share one parser and the
same primitive runtime, so agreement cannot rule out a shared mistake.

The current VM executes one program at a time. The guest kernel, device
model and recovery path below describe future work.

## Where the work runs

| Layer | Responsibility |
|---|---|
| Host | Supply physical memory, processing, storage and permitted device access. |
| Fabric VM | Execute guest instructions, expose virtual devices and enforce resource limits. Keep a reference interpreter for checking optimized execution. |
| Fabric guest kernel | Schedule tasks, isolate memory, check permissions, manage virtual time and coordinate recovery. |
| Origin runtime | Implement language operations, allocation and checked access through the guest interface. |
| Applications | Run CJ, body control, world simulation and isolated experiments. |

The system has one **guest OS kernel**. A **compute kernel** is a specialized
routine such as collision detection, a visual filter or a tensor operation.
Origin could compile these routines independently. Acceleration must preserve
observable results, faults and guest work accounting.

## What CJ can see and change

```mermaid
flowchart TD
    T["Terra"] -->|contact and light| S["Soma"]
    S -->|public observations| C["CJ"]
    C -->|possible actions| H["Horizon"]
    H -->|forecasts| A["Axiom"]
    C -->|question and goal| A
    M["Continuum"] <-->|versioned rules and evidence| A
    A -->|checked alternatives| D["CJ decision"]
    D -->|authorized action| S
    S -->|movement| T
    D -->|committed record| M
```

- **Terra** owns physical state, collisions and environmental changes. Hidden
  causes, future events and scoring labels stay private to the simulator.
- **Soma** converts contact, light, sound and internal state into observations.
  Its motor controller converts requests into movement subject to joint,
  balance and energy limits.
- **CJ** connects perception and language to goals. A learned model can rank
  possible explanations. **Axiom** checks their implications, assumptions
  and disagreements against evidence.
- **Horizon** predicts outcomes using CJ's model of the world. Each branch
  has its own clock and changes. A forecast cannot become an observation.
- **Continuum** keeps one versioned history per profile. Conversations,
  episodes and reusable skills reference the same evidence.

## One decision contract

Every path that answers, explains, learns or acts follows four steps.

1. **Snapshot** the profile revision, recovery epoch, rule catalog, available
   observations and relevant body and world versions.
2. **Decide** what the evidence supports. Record a decision ID, dependencies,
   competing rules, missing sources, cost and permitted uses. Incomplete
   search leaves an explicit gap.
3. **Stage** a proposed change in isolation. Check permissions, budget and
   physical preconditions. Check that the action remains acceptable across
   the relevant alternatives.
4. **Commit** through a single writer per profile. Recheck dependencies and
   the operation ID. Publish the body, world, elapsed ticks, energy and new
   observations together. Reject stale proposals and ignore repeated commits.

Agreement about one input can justify an answer. Reusing a rule requires
evidence across its declared scope. Explaining an earlier answer reads its
record and any later corrections without replaying the action. New evidence
can withdraw dependent claims while preserving how CJ reached them.

## Resume and improve

On restart, boot the existing image and restore one complete checkpoint.
Match the world, body, memory and pending operations before enabling actions.
Rollbacks start a new epoch so an earlier worker cannot write into restored
state. A recovery test should interrupt a movement at commit and verify one
movement and one energy charge after restart.

**Genesis** would propose changes to skills, strategies or Origin programs
in isolated copies. An independent evaluator would compare candidates with
the current version under equal budgets on fresh tasks. Candidates cannot
change the evaluator, release policy or live history. Retain a known working
version for rollback.
