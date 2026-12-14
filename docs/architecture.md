# CJ Universe architecture

**Phase 1** tests one question about a wooden cube. The standalone
[stream experiment](../examples/README.md#cj-at-the-stream) chooses tests
that distinguish four handwritten rules. [Journal replay](../examples/README.md#replay-a-correction)
lets you correct observations in a single input history.

[Persistent profiles](memory.md) use the same [Origin](origin.md) program
on the [Fabric reference VM](fabric.md) and as a native executable. Both
results must match before a profile request can succeed. Origin
checks which answers, lessons, plans, previews and scored trials the
evidence supports. The [Python host](../cj/store.py) locks the profile,
replays its history through Origin and verifies each saved decision
before publishing a change. An old prediction remains available for
explanation after a correction, a catalog change or a recovery.

Each profile holds up to 256 events. An action scores a prediction about
the cube. Autonomous CJ, the embodied simulation and the guest operating
system remain proposals.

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
