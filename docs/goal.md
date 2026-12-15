# What CJ should become

**The goal is one embodied intelligence, capable of using what it discovers about the world to improve its own understanding, simulated body and surroundings.** A change in evidence should change every decision that depends on it. A successful discovery should become usable in another problem without adding a solver for that problem.

[Five permanent rules](../README.md#five-permanent-rules) · [What we already have](continuity.md) · [The next experiment](#the-next-experiment)

## One life, one learning process

An experience includes what CJ could sense, what he expected, the action he actually took, what changed and the resources consumed. A learned transformation is an executable relationship supported by some of those experiences. It has a scope and may give no answer. Remembering reconstructs the relationship from active evidence. Reasoning uses it to predict or choose. Discovery proposes a change to the relationship. Evaluation asks how well it survives new evidence.

The long-term hypothesis is that the same process can take an earlier transformation as input, form a better one and eventually improve how CJ discovers transformations. The current kernel tests a bounded family of integer expressions for response timing. We supply the inputs, clocks, candidate family and measurement policy. Whether broader learning can emerge is an open research question.

### Commitments

- A prediction stays distinct from an observation. Imagined outcomes, simulator internals and answer keys cannot become lived evidence.
- Keep a continuous history. Corrections withdraw support and trigger reconsideration. They cannot undo a past physical action or erase what CJ believed at the time.
- Explain a decision from its inputs, alternatives, evidence, limitations and cost. If equally supported alternatives disagree, abstain or seek a distinguishing observation.
- A successful change must improve independent outcomes on unfamiliar cases under a comparable budget. Keep failed trials and the last working version. No candidate may change its own test, reward, permissions or release decision.
- Keep one source of learned behavior. Sensor adapters, physics, storage, execution and independent scoring have separate jobs. They cannot supply hidden learned answers or develop their own competing histories.

## What each part contributes

The [architectural constitution](../README.md#architectural-constitution) puts the language, machine, learner, body, history and world inside CJ. A single [executable](../cj/machine.c) runs the trial from the initial choice to the accepted observation.

| Inside CJ | Responsibility | Current implementation |
| --- | --- | --- |
| [Origin](origin.md) | Express and compile computations | A self-hosted compiler running inside Fabric can regenerate the three embedded bytecode images. |
| [Fabric](fabric.md) | Verify and execute programs | Each trial gets a common instruction budget. Each stage has a private input stream and fresh guest memory. |
| [Learning kernel](../cj/kernel) | Sense, remember, reason, learn and act through one continuous life | Reconstruct Soma and Continuum, test timing rules, plan within budget, drive the gripper and learn from the result. |
| [Terra](../cj/terra/world.ori) | Simulate physical consequences | The action encounters hidden load conditions or lamp dynamics after the learner commits to a plan. |

**Soma** and **Continuum** are parts of CJ. The same Origin program reconstructs the energy he has spent and the readings he can still rely on. When he withdraws a reading, it can change the timing and travel of his next grip. When energy is low, he can choose an earlier measurement that still distinguishes competing rules. Terra receives the resulting action. It cannot select CJ’s memories or set his remaining energy.

The host keeps the [journal](../cj/host/journal.py) and [replays](../cj/host/life.py) decisions and consequences for verification. Only public events reach the learning kernel. His present body has one gripper, one binary observation per trial and a finite energy reserve. Each trial resets the external apparatus. Persistent objects, fatigue and biological adaptation remain future work.

Three names describe capabilities within CJ. **Axiom** concerns what evidence supports a claim. Current checks cover rule consistency, execution agreement and replay. The earlier Origin policy is archived and matching it remains an open task. **Horizon** concerns imagined consequences. Today CJ can preview a step without changing his history. **Genesis** concerns improving how CJ discovers things. The search policy in the new kernel is still supplied by the programmer.

**Atlas** is a [proposed instrument in Terra](../README.md#cjs-body-and-world) for exploring sources and reproducible experiments. CJ would use his existing senses and learning process to evaluate what he finds.

## What the first experiment isolates

The [grip and lamp trials](../README.md#what-runs-today) test active measurement and transfer in a deliberately shared representation. The kernel can eliminate the wrong clock when the same interval follows different idle periods. It can challenge a proposed onset with an earlier reading. Both clocks, the two input channels and the integer expression family are supplied. When a different circuit contradicts the learned relationship, the shared model can become inconsistent across the whole life. It cannot yet infer the missing context or separate a local exception from a bad measurement.

## The next experiment

**Can CJ discover when his senses omit something that matters?** Try two visually identical parcels. Give one a hidden delay between a grip command and a secure hold. Vary the delay, the layout and the motor wiring. The test harness knows the condition. CJ sees only public observations and his own prior commands.

1. Record where apparently identical situations lead to different consequences. Compare against the present timing kernel, with its supplied features and clocks.
2. Let CJ propose a distinction from his history. Time since contact is one possible explanation. Do not pass that explanation to the learner as the answer.
3. Measure whether he chooses a useful experiment, such as waiting or releasing and trying again. Charge for actions, elapsed time, energy and computation.
4. Freeze the learned representation before scoring. Test unseen combinations, a case where delay is irrelevant and a second task with delayed consequences. Compare with the same learner deprived of the proposed distinction.
5. Withdraw decisive evidence, restart and repeat the query. Unsupported confidence should disappear. Unrelated skills and the real trajectory should remain intact.

Report success rates, abstentions, errors, resources and regressions, including failed seeds. A result that depends on the name of a task, a special-case delay routine or access to hidden state does not pass. This experiment is proposed.

## Evidence required before leaving Phase 1

These boxes remain open until a reproducible test and independent review support the entire claim. Passing a smaller example is partial evidence.

- [ ] Every live learning and action path uses the same evidence, representation, evaluation and replay rules. Removing the shared learner breaks learned behavior everywhere.
- [ ] The [archived capabilities](continuity.md#open-parity-checks) have equivalent or stronger demonstrations through that mechanism. Old journals remain recoverable and their original meaning can be inspected.
- [ ] CJ discovers a missing representation or operation, uses it recursively and transfers it across unfamiliar tasks without a new domain solver.
- [ ] CJ identifies failed reasoning, asks a distinguishing question and revises only the dependent conclusions after a correction or restart.
- [ ] CJ discovers a better search or evaluation method and uses that improvement to obtain a second independently verified gain. Include comparable baselines and tests for negative transfer.
- [ ] In a small isolated simulation, CJ compares a learned behavior, a reversible body change and a world change against the same problem. Show costs, reversibility and persistence of identity and memory.
- [ ] Fresh tests outside CJ's control verify improvements, resource limits, abstention, recovery and the absence of hidden information. Publish the evidence and outstanding limitations in the README.

## The longer horizon

Consider a wet object that slips. A discovery about friction might improve CJ's grip, suggest a new fingertip texture, motivate a tool or change the work surface. To separate causes, compare the original and proposed body on both the original and changed surface. Test other objects, wear, energy use and unexpected failure modes before keeping any change.

CJ’s body could develop richer perception, muscles, fatigue, thermal regulation and repair. Terra could grow from a stream into a persistent environment with materials, water, weather, organisms, tools, settlements and shared scientific work. New instruments could make previously hidden phenomena observable. Simulate finer detail where an experiment needs it and test whether coarser simulation changes its conclusions.

CJ might eventually propose concepts, mathematical languages, scientific experiments and changes to Origin or Fabric. Sandbox such proposals, account for physical computing limits and compare against the last working system. Preserve the original world and the distinction between lived experience and alternative worlds. No claim of open-ended self-improvement or superintelligence follows from today's tests.

[Concept art](vision) · [Early studies](vision/early) · [Current studies](vision/embodied) · [Current demonstration](../README.md#run-cj)
