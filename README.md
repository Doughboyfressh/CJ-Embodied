# CJ Embodied

**Build CJ as one embodied intelligence that learns from a continuous life in Terra.** The same process that remembers an experience should let CJ reason about it, test an idea, discover a skill and improve how he learns. Eventually, CJ should be able to use that process to advance his own simulated biology, tools, world and computation.

**Phase 1 is open.** We stay here until the entire learning path is unified and the capabilities we brought forward are accounted for. [The goal and evidence required](docs/goal.md) · [What carries over from CJ Universe](docs/continuity.md) · [Run CJ](#run-cj)

![CJ overlooking the stream, workshop, research dome and city of Terra after rain](docs/vision/embodied/terra.png)

*Terra is the long-term vision. The working experiment is a simulated arm, a parcel and a dock on a 9 × 9 tabletop. The illustrations are concept art.*

## Five permanent rules

1. **No new independent learning systems.**
2. **Every capability must emerge through the shared mechanism.**
3. **Every implementation must reduce or prevent architectural fragmentation.**
4. **Existing specialized solutions must progressively become reusable operations.**
5. **No advancement beyond Phase 1 until unification is demonstrated.**

A new ability must name the evidence it uses, run through the same learning and replay path, and include a test that fails when its support disappears. The [shared learning test](tests/test_shared_learning.py) disables induction while leaving memories and sensors intact. It checks that learned motion, a word, a forecast and their combined action all lose support.

## The experiment

Suppose CJ repeatedly drops wet objects. Should he change his grip, grow more sensitive fingertips, build a tool or redesign the work surface? The research goal is for CJ to discover those alternatives, estimate the costs, try them in isolated simulations and transfer a successful discovery to unfamiliar conditions. An independent test must be able to reject the improvement. His original experiences must survive the change.

| CJ in Terra | Inside Soma |
| --- | --- |
| ![CJ examining a wet red ball at the stream](docs/vision/embodied/cj.png) | ![Synthetic anatomy with sensing, circulation and actuation connected throughout the body](docs/vision/embodied/soma.png) |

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

### Keep a life between runs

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

### Let an earlier discovery guide a movement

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

## How the prototype works

1. [Terra and Soma](cj/terra.py) expose observations. The controller sees public sensor values and motor names. The simulator retains the hidden wiring.
2. [Continuum](cj/continuum.py) orders events. [Life](cj/life.py) reconstructs the world, active evidence and decisions from that history. Replays recompute earlier decisions before accepting them.
3. [The learner](cj/transform.py) searches for a small set of input columns that explains observed outcomes. Equally cheap explanations can veto a prediction. Held-out observations can reject a frozen rule.
4. [CJ](cj/mind.py) uses this operation for motor effects, inverse movement, demonstrated words and numerical forecasts. He can compare two supplied search methods by their lookup costs and replan after each step.
5. [Origin](docs/origin.md) executes the proposed [projection](cj/transform.ori) both natively and on [Fabric](docs/fabric.md). [The verifier](cj/fabric.py) checks agreement before publishing a learned result. Agreement checks execution, not the truth of a hypothesis.

Python currently coordinates learning, simulation and persistence. Origin's compiler is self-hosted. Fabric is a software virtual machine. The cabinet below imagines how CJ might inspect it inside Terra.

![A concept for inspecting the Fabric virtual machine in Terra](docs/vision/embodied/fabric.png)

## Preserve what CJ already learned

This repository continues [CJ Universe](https://github.com/Doughboyfressh/CJ-Universe). Its original history, older experiments and eight original [illustrations](docs/vision) remain available. The [last release](https://github.com/Doughboyfressh/CJ-Embodied/tree/archive/last-release), [pre-rebuild work](https://github.com/Doughboyfressh/CJ-Embodied/tree/archive/cj-v1) and [early discovery experiment](https://github.com/Doughboyfressh/CJ-Embodied/tree/archive/discovery/research/CJ-Discovery) are preserved separately.

The new runtime can re-learn from supported active numeric observations. Earlier decision policies, special-purpose solvers and permissions stay in the archived versions. [The continuity checklist](docs/continuity.md) tracks what still needs to work here. General language, open-ended mathematical invention, autonomous biological redesign and recursive self-improvement remain research objectives.

**Next Phase 1 test** — Can CJ discover a missing variable from conflicting experiences, choose a measurement that separates rival explanations and reuse that discovery in an unfamiliar task? [Success criteria and controls](docs/goal.md#the-next-experiment)
