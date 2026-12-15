# Phase 1 continuity

The [archived README][archive] records the last version of CJ before the embodied rebuild. The branch `archive/cj-v1` preserves its source, experiments and tests. The archived evidence in the comparison table points to commit `792b5ab`. The archive supplies comparison cases. The current learner never calls its solvers.

## What carries forward

- [CJ’s Origin kernel](../cj/kernel.ori) includes Soma and Continuum. It reads the whole public event sequence, accepts corrections, reconstructs CJ’s energy, chooses a measurement and computes gripper drive. The [external world](../cj/terra.ori) returns a single sensor bit. Both programs run on the [Fabric VM](../fabric) and support native comparison.
- The [journal](../cj/journal.py) stores trials and changes to evidence. On restart the [session](../cj/life.py) asks CJ and Terra to reproduce each result before accepting the next event. [Storage tests](../tests/test_journal.py) and [life tests](../tests/test_life.py) cover recovery, retries, conflicts, withdrawal and replay.
- The [timing comparison](../tests/transfer.py) tests a rule from one physical process on another with aligned public inputs. It also measures incorrect transfer. The [results](../README.md#what-the-comparison-showed) leave general transfer and autonomous representation discovery open.
- The previous tabletop task, motor wiring, demonstrated words, synthetic sequences and legacy importer are preserved together on `archive/tabletop`. Their behavior still needs independent demonstrations through the new kernel. Keep tabletop journals on the matching archive branch.

## Checks for CJ’s body and history

- [x] [Kernel tests](../tests/test_kernel.py) verify correction order, trial references above 255, unchanged energy after withdrawal, affordable alternatives and refusal when no informative test fits. Both execution targets match the independent calculation.
- [x] [Life tests](../tests/test_life.py) withdraw observation 10 after twelve grips. With 415 units remaining in both cases, CJ’s chosen tick changes from 7 to 5. Gripper drive drops from 4 to 2 and the same load no longer holds. Restoring the observation recovers the original decision.
- [x] [Compatibility tests](../tests/test_compatibility.py) reopen a synthetic seven-event timing journal from `f93d381`. A retry leaves the file and the 27 spent units intact. A new trial extends the same chain to eight events and 34 units spent. Old trials have no recorded gripper command. From the first explicit `drive` onward, replay rejects missing or changed commands even if the observed bit stays the same.
- [ ] Carry a changing physical state across trials beyond the current energy balance. Show that CJ can learn about that change, separate it from a change in the world and recover the distinction after a restart.

## Open parity checks

Each row describes an archived capability that still needs a matching demonstration in the embodied learner.

| Archived evidence | What to demonstrate through the shared learner |
|---|---|
| [Stream reports][stream] and [workshop rules][workshop] | Track the evidence used at every step. After a correction and restart, preserve the original explanation, block a dependent plan and allow an unrelated one. |
| [Cycles][cycles] and [nested procedures][procedures] | Reuse learned transformations as inputs to further fits. Recover the unseen value 2,401 in the nested example and withhold it when an intermediate step loses support. |
| [Skill switching][switches] and [exceptions][exceptions] | Learn which context selects a skill. Request a measurement in the gap, revise the rule and predict 38 at the unmeasured input 6. |
| [Search][search], [revision][revision], [evaluation][evaluation] and [strategy evolution][evolution] | Fit question choices and their measured costs from earlier trials. Compare with a frozen baseline on fresh tasks, including cases where old experience increases cost. |
| [Grouping][groups] and [input limits][boundary] | Find a pair of identical inputs with different outcomes. Learn a grouping or composition that resolves the conflict and test the four-input case. |
| [Hidden state][state] and [machine construction][machines] | Learn transitions that distinguish identical recent histories. Reapply the learned construction to an unfamiliar table and check predictions on unseen event orders. |
| [Recursive substitutions][rewrite] and [relationship repair][repair] | Transfer across unequal vocabularies. Distinguish a broken relationship from one noisy reading using a fresh probe. |
| [Hidden coordinates][coordinates], [counterexamples][inquiry] and [reuse][practice] | Recover two coordinates from the six-direction signal, predict 32 hidden directions and test whether one coordinate improves search elsewhere. |

For each check, port the observations and independent scoring tests first. Extend the common representation only where it fails. Replay from the journal, check the result on both runtimes and show that bypassing the shared learner breaks the test. Report withheld answers, errors and measurement cost alongside successes.

[archive]: https://github.com/Doughboyfressh/CJ-Embodied/blob/792b5ab04badd102e6be86726ffd4610273de078/README.md
[stream]: https://github.com/Doughboyfressh/CJ-Embodied/blob/792b5ab04badd102e6be86726ffd4610273de078/tests/profile_support.py
[workshop]: https://github.com/Doughboyfressh/CJ-Embodied/blob/792b5ab04badd102e6be86726ffd4610273de078/tests/profile_domains.py
[cycles]: https://github.com/Doughboyfressh/CJ-Embodied/blob/792b5ab04badd102e6be86726ffd4610273de078/tests/cycle_oracle.py
[procedures]: https://github.com/Doughboyfressh/CJ-Embodied/blob/792b5ab04badd102e6be86726ffd4610273de078/tests/profile_recursive.py
[switches]: https://github.com/Doughboyfressh/CJ-Embodied/blob/792b5ab04badd102e6be86726ffd4610273de078/docs/induction.md
[exceptions]: https://github.com/Doughboyfressh/CJ-Embodied/blob/792b5ab04badd102e6be86726ffd4610273de078/tests/invention_trials.py
[search]: https://github.com/Doughboyfressh/CJ-Embodied/blob/792b5ab04badd102e6be86726ffd4610273de078/docs/search.md
[revision]: https://github.com/Doughboyfressh/CJ-Embodied/blob/792b5ab04badd102e6be86726ffd4610273de078/tests/revision_trials.py
[evaluation]: https://github.com/Doughboyfressh/CJ-Embodied/blob/792b5ab04badd102e6be86726ffd4610273de078/tests/utility_trials.py
[evolution]: https://github.com/Doughboyfressh/CJ-Embodied/blob/792b5ab04badd102e6be86726ffd4610273de078/tests/evolution_trials.py
[groups]: https://github.com/Doughboyfressh/CJ-Embodied/blob/792b5ab04badd102e6be86726ffd4610273de078/tests/representation_limits.py
[boundary]: https://github.com/Doughboyfressh/CJ-Embodied/blob/792b5ab04badd102e6be86726ffd4610273de078/docs/boundary.md
[state]: https://github.com/Doughboyfressh/CJ-Embodied/blob/792b5ab04badd102e6be86726ffd4610273de078/tests/language_memory.py
[machines]: https://github.com/Doughboyfressh/CJ-Embodied/blob/792b5ab04badd102e6be86726ffd4610273de078/tests/constructor_build.py
[rewrite]: https://github.com/Doughboyfressh/CJ-Embodied/blob/792b5ab04badd102e6be86726ffd4610273de078/tests/profile_transfer.py
[repair]: https://github.com/Doughboyfressh/CJ-Embodied/blob/792b5ab04badd102e6be86726ffd4610273de078/tests/relation.py
[coordinates]: https://github.com/Doughboyfressh/CJ-Embodied/blob/792b5ab04badd102e6be86726ffd4610273de078/docs/frameworks.md
[inquiry]: https://github.com/Doughboyfressh/CJ-Embodied/blob/792b5ab04badd102e6be86726ffd4610273de078/tests/inquiry.py
[practice]: https://github.com/Doughboyfressh/CJ-Embodied/blob/792b5ab04badd102e6be86726ffd4610273de078/tests/profile_practice.py

## Recover the previous work

The public [CJ Universe](https://github.com/Doughboyfressh/CJ-Universe) project remains in place. This repository also includes its full source history. Use separate worktrees to compare versions without switching the active code.

```sh
git fetch origin
git worktree add --detach ../cj-tabletop origin/archive/tabletop
git worktree add --detach ../cj-release origin/archive/last-release
git worktree add --detach ../cj-before-rebuild origin/archive/cj-v1
git worktree add --detach ../cj-discovery origin/archive/discovery
(cd ../cj-discovery && python3 research/CJ-Discovery/run.py "$PWD")
```

| Reference | Meaning |
| --- | --- |
| [archive/last-release](https://github.com/Doughboyfressh/CJ-Embodied/tree/archive/last-release) | Original main at `f60be23`. Run the earlier CLI, skills and tests with that revision's README. |
| [archive/cj-v1](https://github.com/Doughboyfressh/CJ-Embodied/tree/archive/cj-v1) | `792b5ab` includes the unfinished work that followed the release. This is a checkpoint, with no promise that every experiment passes. |
| [archive/discovery](https://github.com/Doughboyfressh/CJ-Embodied/tree/archive/discovery/research/CJ-Discovery) | The original independent discovery experiment, its checker and expected results alongside the matching compiler and evaluator. |
| [archive/tabletop](https://github.com/Doughboyfressh/CJ-Embodied/tree/archive/tabletop) | The complete previous embodied runtime, including the 9 × 9 tabletop, legacy import, replay, numerical forecasting, concept art and tests. |

To repeat the previous experiment, run `(cd ../cj-tabletop && ./origin.sh test && ./cj.sh demo)`. For supported numeric profiles, use the [archived import instructions](https://github.com/Doughboyfressh/CJ-Embodied/blob/archive/tabletop/examples/legacy.md) there. Keep original journals. No archived solver runs in the new kernel.

### Repository recovery

GitHub imported the CJ Universe release and CJ v1 history. The discovery branch and three subsequent embodied snapshots were reconstructed from the previous repository. These four commits have new commit IDs, with identical Git trees, including file modes. The original commit IDs appear in the recovery messages.

| Previous commit | Recovered snapshot |
| --- | --- |
| `ec4e660` | [Discovery](https://github.com/Doughboyfressh/CJ-Embodied/tree/cd47b31caf33ac02194239b315a6ea540976bf7d) |
| `1e469c2` | [Early tabletop](https://github.com/Doughboyfressh/CJ-Embodied/tree/269ada0ce7c1d1f3f00ae2ac8df27d865ea26367) |
| `1e4dfee` | [Tabletop integration](https://github.com/Doughboyfressh/CJ-Embodied/tree/8f206d376ae179160a023d646edf3bdb148375f2) |
| `98a1cd6` | [Previous main](https://github.com/Doughboyfressh/CJ-Embodied/tree/c59aded3bda87ab00697a2e65d40b84085dd11e2) |
