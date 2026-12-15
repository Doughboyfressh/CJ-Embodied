# CJ Embodied

**CJ is the learner.** The goal is one embodied intelligence that develops through a continuous life in Terra. What CJ learns by moving his hand should change how he reasons about an unfamiliar problem. Eventually, he should be able to improve his own simulated biology, his surroundings and the way he learns.

**Phase 1 remains open.** Today CJ learns how to move a simulated arm to deliver a parcel on a 9 × 9 tabletop. Could a discovery about his grip help him figure out why a lamp takes time to light?

[Run CJ](#run-cj) · [What would prove unification?](#what-would-prove-unification) · [Phase 1 checklist](docs/goal.md#evidence-required-before-leaving-phase-1) · [Progress from CJ Universe](docs/continuity.md)

![CJ overlooking the stream, workshop, research dome and city of Terra after rain](docs/vision/embodied/terra.png)

*Terra as we imagine it. All illustrations here are concept art.*

## Architectural constitution

The project has four foundations. Every other name describes a property of CJ, a capability, an instrument or a feature of the world.

| Foundation | Role |
| --- | --- |
| [Origin](docs/origin.md) | The programming language for expressing executable ideas. |
| [Fabric](docs/fabric.md) | The computational substrate that runs Origin programs under resource limits. Today it is a software virtual machine. |
| CJ | One continuously evolving intelligence, including his body, experience and ability to learn. |
| Terra | The persistent universe CJ should be able to explore, study and change, with consequences that outlast a single experiment. |

**Continuum is CJ’s history.** [The journal](cj/continuum.py) records events and [Life](cj/life.py) reconstructs what happened and what evidence still holds. CJ [learns](cj/transform.py) and [decides](cj/mind.py) from that same history. The design calls for all four operations to act on one evolving computational structure. A correction can change what CJ does next while preserving why he acted yesterday.

In this design, **memory** is accumulated experience. **Reasoning** uses relationships learned from experience to predict or choose. **Learning** revises those relationships, and **discovery** expands what CJ can represent or do.

The long-term goal is for CJ to invent representations, mathematics, computational structures, search strategies and ways to evaluate ideas. **Recursive self-improvement** would require him to invent a better method of discovery and then use it to make a second, independently verified advance.

## Five permanent rules

1. **No new independent learning systems.**
2. **Every capability must emerge through the shared mechanism.**
3. **Every implementation must reduce or prevent architectural fragmentation.**
4. **Existing specialized solutions must progressively become reusable operations.**
5. **No advancement beyond Phase 1 until unification is demonstrated.**

## What would prove unification?

In the [shared learning test](tests/test_shared_learning.py), disabling rule learning leaves the journal and sensors intact. CJ loses a learned route, a motor prediction, a demonstrated word, a numerical forecast and the action that combines them. The [composition tests](tests/test_composition.py) also remove each supporting experience in turn. The past movement survives replay, but CJ can no longer justify repeating it.

Those results show that several abilities depend on the same operation. **To demonstrate transfer, a discovery in one domain must change how CJ solves a fresh problem in another.** We propose this experiment.

1. Give CJ two identical-looking parcels. One takes longer to grip. Can he discover that elapsed time matters and choose a measurement that separates delay from failure?
2. Give him an unfamiliar switch and a lamp that sometimes lights late. Can he use that discovery to decide when to check the lamp again, without a rule written for lamps?
3. Measure errors, time and energy with and without the discovery under equal budgets. Include cases where waiting wastes time. Withdraw the decisive evidence, restart and check that only dependent conclusions lose support.

The [experiment and controls](docs/goal.md#the-next-experiment) are part of the wider Phase 1 checklist. A human-supplied link between a number and a movement, as in the demo below, leaves this question open.

## CJ’s body and world

**Soma is CJ’s body.** Today his [simulated arm](cj/terra.py) has limited energy and senses position, contact and pressure. CJ also receives simplified stereo and sound signals. The goal is a living simulation in which muscles fatigue, tissues repair and changes to his body affect what he can sense and learn. If wet objects keep slipping, CJ could compare a new grip, more sensitive fingertips, a tool and a different work surface. He would need to measure effort, wear and failure on unfamiliar objects before keeping a change.

| CJ in Terra | Inside Soma |
| --- | --- |
| ![CJ examining a wet red ball at the stream](docs/vision/embodied/cj.png) | ![Synthetic anatomy with sensing, circulation and actuation connected throughout the body](docs/vision/embodied/soma.png) |

**Terra should have a history of its own.** Water, weather, materials, organisms and settlements should keep changing. A bridge CJ builds might redirect a stream and alter the next experiment downstream. CJ would have to discover those consequences through observations and instruments.

**Atlas is a proposed browser for Terra’s network.** A page about buoyancy could let CJ inspect the equations, visit the experiment site, replay the trial from another viewpoint and vary one condition in a simulation. CJ could then test the prediction in the stream. Atlas would show sources and conflicting accounts. CJ would judge the claim, keeping reports, simulations and his own measurements distinct. Any future gateway to the public internet would treat outside instructions as untrusted data.

## Run CJ

Use Linux, Python 3.10 or newer, a POSIX shell and a C11 compiler available as `cc`. No model download or external service is required. The first run builds the toolchain.

```sh
git clone https://github.com/Doughboyfressh/CJ-Embodied.git
cd CJ-Embodied
./origin.sh test
./cj.sh demo --html my-replay.html
```

Open `my-replay.html` locally to inspect the hand, parcel, predictions, actual outcomes and supporting events. The demo creates a temporary journal and reopens it between trials. A [recorded replay](examples/first-life.html) is also included. Download it and open it in a browser.

| Trial | Layout seed | Actions to deliver | Incorrect sensor predictions |
| --- | ---: | ---: | ---: |
| First encounter | 28 | 28 | 5 of 175 |
| Same layout with retained experience | 28 | 21 | 0 of 169 |
| Different layout with retained experience | 6 | 17 | 0 of 138 |

These results use the default motor wiring. Only the first two rows compare the same task. The counts cover predicted channels only. An unknown channel may be omitted. The [motor tests](tests/test_mind.py) also exercise all 24 permutations of the four directional controls. CJ learns the effect of each port from movement. The delivery goal, sensor vocabulary, energy reflex and distance heuristic are provided.

<details>
<summary>Keep a life between runs</summary>

```sh
mkdir -p lives
./cj.sh lives/cj.json init --seed 28 --wiring dcba
./cj.sh lives/cj.json ask
./cj.sh lives/cj.json run
./cj.sh lives/cj.json scene --seed 6
./cj.sh lives/cj.json run
./cj.sh lives/cj.json status
```

Use a fresh path for each life. A scene resets the tabletop and energy while retaining experience and wiring. Use a trusted local directory. Checksum and replay checks catch corruption and inconsistent receipts, but cannot authenticate a fully replaced history. Keep personal journals out of public commits.

</details>

<details>
<summary>Use earlier measurements to guide a movement</summary>

The [legacy fixture](examples/legacy.md) contains 96 measurements from a synthetic sequence processed by the earlier runtime. These commands use a second, fresh life.

```sh
mkdir -p lives
./cj.sh lives/transfer.json init --seed 28 --wiring dcba
./cj.sh lives/transfer.json step a
./cj.sh lives/transfer.json label 2 'binary=2'
./cj.sh lives/transfer.json import examples/legacy.json
./cj.sh lives/transfer.json predict binary
./cj.sh lives/transfer.json anticipate binary
./cj.sh lives/transfer.json follow binary --at 4 --op first
./cj.sh lives/transfer.json why 5
```

CJ forecasts **2 at index 96**. The demonstration at event 2 and label at event 3 give that value a movement. Event 4 supplies the measurements. The preview leaves the world untouched. Only the explicit `follow` command authorizes one simulated movement. The human supplies the association. CJ learns the effect and reconstructs the prediction.

Try `./cj.sh lives/transfer.json forget 4`. A new `follow binary` now fails. The original movement remains in history. Restore the evidence with `./cj.sh lives/transfer.json restore 4`. [Five integration tests](tests/test_composition.py) cover retraction, reassignment, replay and tampering.

</details>

## How the prototype works

CJ sees public sensor values and motor names. The simulator keeps the wiring hidden. From active observations CJ fits separate tables for motor effects, inverse movement, demonstrated words and numerical forecasts. Each fit uses the same operation to select up to three supplied integer inputs. If equally good rules disagree or one lacks a matching observation, CJ withholds the prediction.

People still design the inputs, search limits and scoring. CJ can compare two supplied ways of finding a movement by counting lookups. Inventing a better search method remains an open problem.

Python coordinates learning, simulation and persistence. Origin’s self-hosted compiler builds the [table lookup](cj/transform.ori) for native execution and Fabric. [Comparing the results](cj/fabric.py) checks that both runtimes agree. The underlying idea still needs testing against new observations.

![A concept for inspecting the Fabric virtual machine in Terra](docs/vision/embodied/fabric.png)

## What carries over from CJ Universe

This repository continues [CJ Universe](https://github.com/Doughboyfressh/CJ-Universe). Its original history, older experiments and eight original [illustrations](docs/vision) remain available. The [last release](https://github.com/Doughboyfressh/CJ-Embodied/tree/archive/last-release), [pre-rebuild work](https://github.com/Doughboyfressh/CJ-Embodied/tree/archive/cj-v1) and [early discovery experiment](https://github.com/Doughboyfressh/CJ-Embodied/tree/archive/discovery/research/CJ-Discovery) are preserved separately.

**Migration is partial.** CJ can [import](cj/experience.py) active numeric `teach` observations from supported journals after corrections and withdrawals. He learns from those measurements again. Keep the originals for past decisions, explanations and permissions. Earlier specialized solvers remain in the archives.

[Eight groups of earlier capabilities](docs/continuity.md#open-parity-checks) still need equivalent or stronger demonstrations through CJ’s shared learning process. These include nested procedures, hidden state, strategy revision and the discovery of hidden coordinates. Each claim needs independent tests, including what happens when supporting evidence disappears.
