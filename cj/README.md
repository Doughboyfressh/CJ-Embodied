# Inside CJ

[Run the demo](../README.md#run-cj) · [Read the design](../docs/goal.md) · [Find a test](../tests)

Start at [machine.c](machine.c). Its `step` function connects the learning kernel, CJ’s body and history, and Terra. All three stages share one Fabric instruction budget.

| Source | What lives here |
| --- | --- |
| [kernel/](kernel) | [Learning and decisions](kernel/40_learner.ori), [Soma](kernel/20_soma.ori) and [Continuum](kernel/30_continuum.ori) in one Origin program |
| [terra/](terra/world.ori) | The physical response to CJ’s action, including grip and lamp experiments |
| [origin/](origin) | The [compiler](origin/compiler), its [bootstrap](origin/bootstrap/seed.py) and the [native runtime](origin/runtime/origin.h) |
| [fabric/](fabric) | The virtual machine that [loads](fabric/load.c), [verifies](fabric/verify.c) and [executes](fabric/vm.c) Origin bytecode |
| [host/](host) | Python code for the [command line](host/cli.py), [build](host/runtime.py), [session](host/life.py) and [journal](host/journal.py) |

## Follow one action

1. The [session](host/life.py) submits a trial. The [machine](machine.c) holds back the private setup while the kernel plans.
2. [Continuum](kernel/30_continuum.ori) reconstructs the active evidence and energy spent. The [learner](kernel/40_learner.ori) chooses when to measure. [Soma](kernel/20_soma.ori) calculates the movement and checks its cost.
3. [Terra](terra/world.ori) receives the frozen command and returns a sensor reading. The kernel accepts the observation before the machine returns a receipt.
4. The host checks the receipt and writes the [journal](host/journal.py). On restart it reproduces earlier actions and compares the results.

The [grip comparison](../README.md#how-memory-changes-cjs-grip) shows how withdrawing a single reading changes the outcome. The [replay tests](../tests/test_life.py) walk through the same change.
