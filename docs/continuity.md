# Phase 1 continuity

The [archived README][archive] records the last version of CJ before the embodied rebuild. The branch `archive/cj-v1` preserves its source, experiments and tests. The archived evidence in the comparison table points to commit `792b5ab`. The archive supplies comparison cases. The current learner never calls its solvers.

## What carries forward

- The [Origin compiler](../origin/compiler) and [Fabric VM](../fabric) still run. Both execute the same [projection](../cj/transform.ori) from observations and queries. [Tests](../tests/test_origin_transform.py) cover disagreements and contradictions outside the query.
- The new [journal](../cj/continuum.py) records requests and outcomes in order. [Recovery tests](../tests/test_continuum.py) check replay, competing updates and retries after an interrupted write.
- [CJ’s learner](../cj/transform.py) selects up to three supplied inputs. It withholds a value if equally ranked rules disagree or lack a matching observation. [The embodied task](../cj/mind.py) uses that operation for motor effects, movement words and choosing a motor from a desired movement. The delivery goal, candidate inputs and comparison against a fixed search order are supplied.
- [Import](../cj/experience.py) extracts active numeric `teach` measurements from supported legacy profiles after corrections and withdrawals. Keep the originals for the old history, stream reports, traces, decisions and plans. [One sequence test](../tests/test_experience.py) predicts 4,000 further symbols from 96 readings and reuses the chosen inputs on a relabeled sequence. CJ learns the new output values afresh. This test uses supplied features and one generated family.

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
| [Embodied starting point](https://github.com/Doughboyfressh/CJ-Embodied/tree/1e469c26ef90c9e44ef4a17fbae25f346bfe8c30) | Exact working files of the early embodied rebuild, including five then-pending integration tests. The current main branch implements those requests. |

Use the [example import](../examples/legacy.md) to test supported numeric evidence. The new runtime can use its forecast to select a demonstrated movement. [The integration tests](../tests/test_composition.py) check that withdrawing the forecast's inputs, the label or the original movement stops reuse. This demonstration still requires an explicit association between a value and a movement.

Keep the original journal before any conversion. Each new life has its own file. The active importer reconstructs supported observations and deliberately leaves historical actions, explanations and permissions in the original profile. Archiving all source code preserves the ability to run old experiments. It does not automatically migrate every learned capability into the new runtime.
