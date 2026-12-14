# CJ Universe architecture

**Phase 1** gives the [stream experiment](../examples/README.md#cj-at-the-stream)
and [named calculations](memory.md#combine-two-named-rules) one decision
program and one persistent profile. The [example path](../examples/stream.ori)
links directly to [Axiom](../cj/axiom.ori). Standalone runs use an in-memory
journal. The profile command runs the same source on [Fabric](fabric.md)
and natively. The two executions must agree byte for byte.

## What is unified today

1. The [command line](../cj/cli.py) translates a fixed question form or a structured command into a request. The [profile store](../cj/store.py) checks the profile ID, event IDs and operation key under a lock.
2. Origin replays events in order. The same update function narrows the surviving stream rules or numeric formulas for one subject. A composed question evaluates the inner calculation first. The outer calculation can use the intermediate answer only when the inner step supports it.
3. Every question uses the same decision header with its verdict, result and whether a unique explanation survives. Origin checks the intended use against this decision. Answering one question needs agreement at that input. Generalization needs a unique rule at each step. Acting on a saved prediction also requires current evidence.
4. The [runner](../cj/engine.py) checks the output against the requested subjects and inputs. The store verifies every previous receipt and publishes at most one new record. A retry returns the original receipt alongside current evidence for its question. The most recent event may concern something else.

### Reasoning over the journal

An observation belongs to one subject. In memory, its journal row has room
for an executable version of that subject’s rules. A stream rule has an ID.
A numeric rule has a tag and an intercept. The tag encodes the slope and
whether the formula includes `x*x`. Axiom stores every surviving alternative
in the receipt, including alternatives that disagree.

A new observation filters the preceding version. A withdrawal, correction
or change of catalog can restore a rejected candidate, so Axiom rebuilds
that subject from active observations. A correction retires the previous
observation and supplies its replacement in the same event. A probe runs
the same calculation with one observation left out. Its result never
enters the journal.

When CJ recalls a prediction, Axiom looks up the versions in force when
it was made. It then examines each relevant change in order. As long as
the preceding steps still yield their original results, only the changed
step needs to be checked. A change in an intermediate result breaks
continuity even if the final answer stays the same. The first loss is
permanent for that prediction. A switch of either relevant catalog or
a recovery also breaks continuity.

| Question | What the journal must establish |
|---|---|
| Can CJ still justify this saved answer? | Every step kept giving the same supported result through every relevant revision. |
| Has the original lesson held throughout? | Every step kept exactly the same unique rule. |
| Can the old plan run? | Its source is current and usable and the plan is unspent. |
| What evidence would suffice today? | A smallest subset of active observations establishes the current answer or current rule under the current catalog. |

For example, if an extra example confirms the same rule, the answer
and rule can both survive while the plan expires. An explicit renewal can
issue a fresh prediction for the same question. It cannot revive an old
plan, alter the input or restore the authority of a stale lesson. The
[profile tests](../tests/profile_support.py) check this boundary through
the command line. The [independent oracle](../tests/reasoning_oracle.py)
enumerates rival rules and subsets of reports on small cases.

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
