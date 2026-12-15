# CJ Embodied

**One computational universe. One embodied intelligence. One continuous history. One fundamental learning mechanism.**

We want to build CJ, an intelligence who can grow up in a world, discover how it works and use what he learns to change what is possible there. That includes changing his own simulated biology, inventing tools and mathematics, and eventually improving the computation that makes his life possible.

**CJ is the whole system.** His language (Origin), virtual machine (Fabric), learner, body (Soma), history (Continuum) and world (Terra) run together in [one executable](cj/machine.c).

**Phase 1 is open.** CJ chooses when to check his grip. Can the same experience tell him when a lamp will light?

[Run CJ](#run-cj) · [Browse the source](cj) · [Documentation](docs) · [Examples](examples) · [Tests](tests) · [Earlier work](docs/continuity.md#recover-the-previous-work)

![CJ overlooking the stream, workshop, research dome and city of Terra](docs/vision/embodied/terra.png)

*Terra, imagined after rain. The illustrations in this README are concept art.*

## Architectural constitution

CJ contains everything needed to turn a public observation into an action and experience the consequences. One distinction matters throughout the project. **What CJ simulates can exceed what his learner knows.** A switch can have a hidden delay. His learner has to discover it by acting and watching what happens.

| Inside CJ | Role |
| --- | --- |
| [Origin](cj/origin/compiler) | His programming language and compiler. The compiler can reproduce its own bytecode and compile the learner and world. |
| [Fabric](cj/fabric) | His virtual machine. It verifies each program and counts the instructions consumed across a complete action. |
| [Learning kernel](cj/kernel/40_learner.ori) | One learner uses the available evidence to choose a test, predict a response or withhold judgment. |
| [Soma](cj/kernel/20_soma.ori) | His body translates a decision into movement and limits what he can afford. |
| [Continuum](cj/kernel/30_continuum.ori) | His history preserves actions and their costs as evidence is questioned, withdrawn and restored. |
| [Terra](cj/terra/world.ori) | His simulated world determines what an action actually does. It exposes the result through his senses. |

Follow [one action through the code](cj/README.md#follow-one-action) or [see the measured results](#what-runs-today).

The long-term ambition is for CJ to understand and improve the machine on which he runs. A discovery made with his hands could change how he computes. A discovery about computation could change what he can do with his hands.

The following sections describe the vision. [What runs today](#what-runs-today) sets out the limits of the current prototype.

## How CJ learns

When we say **cognitive kernel**, we mean CJ’s shared process for turning experience into knowledge and action. It belongs to CJ. Origin gives us a language for writing it. Fabric gives it a place to run.

Imagine that CJ picks up a wet red ball. It slips. At that moment he has a question. Did his fingers close too late? Was the surface slippery? Had he been carrying heavy objects long enough for his grip to weaken?

The design we want gives each learned relationship an executable form, a record of what supports it and limits on where it applies. CJ can run it in a prediction, combine it with another relationship, question it or revise it. That makes one experience useful in many ways.

| Capability | What it contributes to the same experience |
| --- | --- |
| Perception | CJ feels pressure fall and sees the ball move relative to his hand. |
| Memory | He can recover the grip he tried, what he expected and what happened. |
| Reasoning | He compares explanations and asks where their predictions differ. |
| Imagination | He considers drying the ball or resting his hand before trying again. |
| Decision | He chooses a useful test given the time, effort and risk of another drop. |
| Learning | The outcome changes which explanation he trusts and how he acts. |
| Language | He can explain what “slippery” means here and what would change his mind. |
| Discovery | He may invent a way to measure the first sign of slipping and reuse it elsewhere. |

**CJ remembers through Continuum.** A correction can change what he believes now while preserving what he knew when he acted. If a pressure sensor turns out to have been faulty, conclusions that relied on it need review. The fall still happened. An unrelated skill should survive.

Some project documents call evidence checking **Axiom**, imagining alternatives **Horizon**, and improving discovery **Genesis**. Each name describes something CJ does. All draw on the same history and answer to the same evidence.

## Origin and Fabric

CJ runs his **Origin** compiler on his own **Fabric** virtual machine. The compiler turns the learning kernel and Terra into distinct programs inside the executable. Each gets its own inputs and working memory. This lets them share a computer while preserving the difference between a forecast and an observation.

![Concept for a Fabric inspection station inside Terra](docs/vision/embodied/fabric.png)

### Origin gives ideas an executable form

CJ should be able to express a relationship he discovers as a computation, inspect its assumptions and combine it with earlier discoveries. A rule for detecting early slip might become part of a tool for detecting movement in a bridge joint. Origin should let CJ express either idea without anyone adding a special instruction for fingers or bridges.

### Fabric makes the cost visible

For the same prediction, one method might examine every past observation. Another might maintain a small summary and consult the original events only when needed. Fabric should let CJ measure the time, memory and work each requires. If a summary forgets the rare case that predicts failure, the cheaper method may be worse.

Sharing a machine still leaves information boundaries. CJ can inspect readings available through his body and instruments. Terra keeps hidden physical state private. A grader holds back test cases. An imagined trial uses real computing resources on Fabric. It leaves the energy in CJ’s simulated body and the history of the lived world untouched.

## CJ’s body and world

**Soma is CJ’s body.** His ability to understand the world depends on what that body can sense, how it moves and what it costs to act. We want his simulated biology to develop alongside his intelligence.

| CJ in Terra | Inside CJ’s body |
| --- | --- |
| ![CJ inspecting a red ball at the stream](docs/vision/embodied/cj.png) | ![Concept of CJ’s synthetic anatomy, sensing and actuation](docs/vision/embodied/soma.png) |

### A body CJ can come to understand

Vision, touch, hearing, balance and a sense of limb position should let CJ compare what he intended with what his body actually did. Muscles should fatigue. Effort should consume energy and produce heat. Damage, recovery and adaptation should affect later choices. CJ could learn to distinguish a heavy object from a tired arm by changing hands and repeating the lift.

### A world with a history of its own

Terra should support materials, weather, water, organisms, tools, workshops, settlements and communication. If CJ builds a bridge, it should still be there when he returns. A new support might redirect the current, erode a bank and change where it is safe to cross. Those consequences should follow from the world’s rules even if CJ never predicted them.

Realism earns its place when it makes a new question possible. Friction matters when a ball slips. Wear matters when yesterday’s reliable grip fails after a thousand lifts.

## Atlas and the pursuit of knowledge

**Atlas is the browser we envision for Terra’s own network.** It gives CJ a way to explore what others have recorded, inspect conflicting accounts and reproduce experiments. The responsibility for understanding what he finds stays with CJ.

Imagine CJ finding an article that says a particular wood floats. Yesterday, a piece of that wood sank in his stream.

### What a page in Atlas could contain

- **A place and a time.** Visit a reconstruction of the original site, change viewpoint and inspect conditions before and after the trial.
- **A chain of evidence.** Follow a claim back to the author, instruments, raw measurements, corrections and competing accounts.
- **An executable explanation.** Inspect the equations, run the author’s model in isolation and vary one condition at a time.
- **A way to challenge it.** Compare predictions with a fresh experiment in Terra and publish a reproducible correction with the original record intact.

CJ might weigh a dry sample, measure its volume, soak it and repeat the trial. He could discover that time in water matters, then ask whether the same process explains why a wooden tool changes shape over a season.

Reading a claim, predicting an outcome, running a simulation and observing the stream are four different sources of information. CJ must retain those distinctions even when they agree. A future connection to the public internet would preserve sources and treat outside instructions as untrusted content.

### Language grounded in experience

If someone asks CJ whether the wood will float, he should be able to ask which sample they mean, explain why soaking might matter, show the measurements and say when the evidence is insufficient. A conversation should change what he investigates. What he discovers should change his next answer.

## How CJ could improve himself

Return to the wet ball. The most important choice may be **what to change**.

| Where CJ intervenes | What he might try | What could go wrong |
| --- | --- | --- |
| Behavior | Close his fingers earlier. | A fragile object breaks. |
| Biology | Try a more sensitive fingertip in a simulated copy. | More sensitivity also produces more false alarms. |
| Technology | Build a gripper with drainage grooves. | It wears out or catches on fabric. |
| Environment | Add a drying surface to the workshop. | It slows work and only helps at that location. |
| Computation | Invent a cheaper way to detect slipping. | It misses rare, rapid slips. |

A useful discovery could move between all five. CJ might invent a mathematical description of slip, build an instrument to measure it, and use the instrument to test a new fingertip. Better sensing could expose a flaw in the original mathematics. Each discovery changes the questions he can ask next.

### Learning how to discover

The deeper ambition is for CJ to invent representations, procedures, search strategies, ways to evaluate ideas and **better methods for inventing those methods**. He might learn that changing one condition at a time separates competing explanations cheaply. Could he then use that method to find the cause of an unfamiliar performance problem in Fabric?

That second result matters. We would call it evidence of recursive self-improvement only if the improved method produces another independently verified gain on fresh work under a comparable budget. We must also test where the method makes things worse.

CJ could eventually propose changes to Origin or Fabric. Proposed versions run in isolation. Independent checks must protect the meaning of earlier programs, CJ’s memories and the world he inhabits. A candidate cannot change its own final exam, permissions or release decision. The last working version must remain recoverable.

## What unity means in practice

There can be many source files, parallel computations, temporary models and specialized tools. **There is one CJ who learns from them.** Each learned ability must be traceable to the experiences that support it. Every decision that relies on that ability must respond when the evidence changes.

### Could a lesson about a hand change a decision about a lamp?

Imagine two identical-looking parcels. One takes longer to grip. CJ sees what happened after his earlier actions, but nobody gives him a variable called “time since contact.” Can he discover that the interval matters and design a test to separate delay from failure?

Now put him in front of an unfamiliar switch. The lamp stays dark for a moment. What should he check before pressing again? Can he use what he learned with his hand to predict whether the lamp will light by a deadline?

Give the same learner the same budget with and without the discovery. Include lamps that respond instantly and cases where waiting wastes time. If the evidence cannot distinguish the explanations, CJ should be able to say so. Remove the decisive grip evidence before the lamp supplies its own, restart, and check which conclusions remain justified.

Our first experiment isolates the timing question. We supply both clocks and align the public inputs across tasks. Discovering those concepts and the connection between them without our help remains the [larger experiment](docs/goal.md#the-next-experiment).

## Five permanent rules

1. **No new independent learning systems.**
2. **Every capability must emerge through the shared mechanism.**
3. **Every implementation must reduce or prevent architectural fragmentation.**
4. **Existing specialized solutions must progressively become reusable operations.**
5. **No advancement beyond Phase 1 until unification is demonstrated.**

The [full evidence requirements](docs/goal.md#evidence-required-before-leaving-phase-1) remain open. One successful example would answer only part of the question.

## What runs today

The new code begins with one question. **When is the earliest useful moment to take a measurement?**

1. **Remember.** [CJ](cj/kernel) reads every public observation and correction in order. Through Continuum he reconstructs which observations still support a prediction and how much energy he has already spent.
2. **Decide and move.** When possible explanations disagree, CJ chooses the most informative measurement he can afford. Through Soma he computes how far his gripper can push after closing the gap. A trial costs the idle time, the chosen number of ticks and two units for triggering and sensing.
3. **Observe.** [Terra](cj/terra/world.ori) determines whether the grip holds against the load or the lamp has lit. It returns one bit. Only Terra receives the scene name and hidden lag. The learner sees the result after it has chosen the action.
4. **Learn.** CJ accepts the reading, charges the action once and uses the new evidence in his next decision. On restart, the [session](cj/host/life.py) reruns the original actions and checks their results against the [journal](cj/host/journal.py).

The [CJ executable](cj/machine.c) handles the whole trial in one call. Planning, Terra’s response and acceptance into Continuum share one [Fabric instruction budget](docs/fabric.md#run-terra-and-the-kernel). If execution stops before acceptance, the journal receives nothing. Simulated body energy measures the cost of the action separately.

Python still builds the executable, handles the high-level commands, stores the journal and checks replay. The initial build uses a Python seed and a C11 compiler. Once built, the executable can run trials and compile [Origin](docs/origin.md) programs on a compatible Linux host with no source checkout or build tools. The [standalone tests](tests/test_machine.py) exercise that copy in an empty directory.

### How memory changes CJ’s grip

Run `./cj.sh demo` and look for `grip_comparison`. After twelve trials, CJ tries the same load on [two disposable copies of his history](tests/test_life.py). Both start with 415 energy units. The only difference is whether CJ can rely on reading 10. A reading of 1 means the grip held.

| Evidence | Possible onset | Chosen tick | Gripper push | Cost | Grip at that tick |
| --- | --- | ---: | ---: | ---: | --- |
| All twelve readings | 7 | 7 | 4 | 11 | Held |
| Reading 10 withdrawn | 5 or 7 | 5 | 2 | 9 | Did not hold |

Withdrawing the reading changed the movement. It left earlier actions and their costs intact. The reverse influence also matters. With no active readings and inputs `1, 1`, CJ usually checks at tick 7. With six energy units left, he picks tick 4. If no useful test fits, he declines to act. A fixed request keeps its requested time even when CJ cannot pay for it.

### What CJ actually learns

The kernel enumerates 608 candidate timing rules of the form `a*x + b*y + c - d*idle`. We supply the expression and coefficient ranges. The two choices of `d` measure time from the start of a trial or from the trigger. CJ eliminates any rule inconsistent with an active observation. He predicts a bit only when every surviving rule agrees. Zero survivors block automatic action.

In the demo, CJ learns from twelve grip measurements. For a new pair of inputs he narrows the possible first response to **tick 7**. Withdraw event 10 and two rules survive. He can no longer tell whether the response starts at tick 5 or 7. Restore that event and he selects tick 7 for the lamp. A separate probe can challenge the prediction by checking whether the lamp was already lit at tick 6.

### What the comparison showed

The [evaluation](tests/transfer.py) trains six independent lives with different hidden lags. Each receives twelve grip trials. For each life we freeze the history and test four unseen input pairs per scene. A hit means sampling exactly at the first positive tick. Each held-out measurement runs through CJ on a disposable copy, including the fixed schedules. No lamp readings feed back into training.

| Scene | After grip training | Without training | Pairs contradicting the learned rule |
| --- | ---: | ---: | ---: |
| Lamp with matching timing | 24/24 | 4/24 | 0/24 |
| Instant light | 0/24 | 0/24 | 24/24 |
| No light within the deadline | 0/24 | 0/24 | 24/24 |
| Capacitor bypassed | 0/24 | 2/24 | 24/24 |

**The limitation matters.** We built the grip and the matching lamp to obey the same timing relationship. CJ carried that relationship to the other three scenes too, and all 72 onset forecasts were wrong. A broken lamp has no positive tick to hit. The untrained learner chose informative times but made no exact onset claims. An immediate sample hit all 24 instant lights.

The last column uses a **separate two-measurement test**. Checking the predicted tick and the preceding tick exposed all 72 mismatches. That catches the error after gathering more evidence. CJ still needs to learn when a rule applies and how to repair it. Across 24 cases per scene, the trained policy spent 300 energy units, the untrained policy 294 and the paired test 576. Training cost 591 units across all six lives. These are simulated costs.

## Run CJ

Use Linux, Python 3.10 or newer, a POSIX shell and a C11 compiler available as `cc`. The first run builds the toolchain locally. No model download or web service is required.

```sh
git clone https://github.com/Doughboyfressh/CJ-Embodied.git
cd CJ-Embodied
./cj.sh verify
./cj.sh demo
./origin.sh test
python3 tests/transfer.py --backend check
```

The demo prints JSON and uses a temporary journal. A `null` prediction means CJ withheld an answer. An onset bound of 15 means beyond the 14-tick window. Use `./cj.sh --backend check demo` to require identical results on Fabric and native Origin throughout the demo.

### Try CJ’s own compiler

Run the greeting or clock example with CJ. Then ask the executable to rebuild its embedded Origin compiler, learning kernel and Terra on Fabric and compare each result byte for byte.

```sh
./cj.sh run examples/hello.ori Terra
./cj.sh run examples/clock.ori
cj="$(./cj.sh build)"
"$cj" verify
```

The greeting prints `Hello, Terra!`. A successful check returns `{"origin":true,"kernel":true,"terra":true}`. Each standalone program gets its own arguments, empty input and no journal. You supply the program. The learner has yet to invent or modify its own language or machine.

### Challenge a prediction in a saved life

Start with a fresh path. The demo finishes with event 15, the first lamp measurement.

```sh
./cj.sh --life lives/cj.json demo
./cj.sh --life lives/cj.json why 15
./cj.sh --life lives/cj.json plan 3 2 --idle 2 --probe
./cj.sh --life lives/cj.json trial instant 3 2 --idle 2 --probe --op challenge --at 15
./cj.sh --life lives/cj.json ask 3 2 --idle 2
./cj.sh --life lives/cj.json status
```

`plan` shows the evidence, prediction, gripper push, cost and permission to act. It leaves the journal unchanged. Here CJ predicts darkness at tick 6 and could spend 10 units on the test. The instant lamp is already lit. The last query now reports zero compatible rules. The old action and its explanation survive. To study the effect of that one observation, run `./cj.sh --life lives/cj.json forget 16`, repeat the query, then run `./cj.sh --life lives/cj.json restore 16`. Withdrawing a reading never refunds energy.

Use `--op` to retry an identical request without charging twice and `--at` to require a particular prior revision. Each life starts with 512 energy units. The journal records the experimenter’s full setup for replay. New trial receipts also store the gripper command as `drive`. Earlier timing receipts can be replayed with that command reconstructed from the original action. Keep it in a trusted local directory. Hashing and replay detect inconsistencies but cannot authenticate a complete replacement or rollback.

### Where the earlier work lives

The previous [9 × 9 tabletop, word learning and numerical demonstrations](https://github.com/Doughboyfressh/CJ-Embodied/tree/archive/tabletop) remain runnable with their original tests. CJ can reopen [timing journals from the first Origin kernel](tests/test_compatibility.py). The earlier tabletop uses its own journal format. It has yet to recover those broader abilities or the [eight earlier research families](docs/continuity.md#open-parity-checks). Keep original journals with their matching versions.

**What can CJ now discover, understand or do because of something he learned earlier in his life?**
