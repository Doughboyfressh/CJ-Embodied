# CJ Universe architecture

**Phase 1** gives the [stream experiment](../examples/README.md#cj-at-the-stream)
and [named calculations](memory.md#combine-two-named-rules) one decision
program and one persistent profile. The [example path](../examples/stream.ori)
links directly to [Axiom](../cj/axiom.ori). Standalone runs use an in-memory
journal. The profile command runs the same source on [Fabric](fabric.md)
and natively. The two executions must agree byte for byte.

## What is unified today

1. The [command line](../cj/cli.py) translates a fixed question form or a structured command into a request. The [profile store](../cj/store.py) checks the profile ID, event IDs and operation key under a lock.
2. Origin replays each event in order. A cube question filters a small set of physical hypotheses. A numeric question fits integer slopes and intercepts to named examples. A composed question evaluates the inner calculation first. The outer calculation can use the intermediate answer only when the inner step supports it.
3. Both evaluators return the same decision header with the verdict, result and whether a unique explanation survives. Origin applies one permission check to predictions, lessons, plans, previews and actions. It uses the same dependency test when reporting why an answer went stale and when authorizing a saved plan.
4. The [runner](../cj/engine.py) checks the output against the requested subjects and inputs. The store verifies every previous receipt and publishes at most one new record. A retry returns the original receipt alongside current evidence for its question. The most recent event may concern something else.

An observation belongs to one subject. A correction supplies a new value for
that same observation and retires its predecessor in one commit. A composition
depends on both names, including a step the program could not reach. A cube
catalog change affects only the cube. A recovery event invalidates all earlier
decisions. Even a matching answer needs a new prediction after a relevant
change. Earlier decisions remain available for explanation.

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
    M["Continuum"] -->|versioned evidence| A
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
