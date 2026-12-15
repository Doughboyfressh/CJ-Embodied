# Working on CJ Embodied

Read the [five permanent rules](README.md#five-permanent-rules), [goal](docs/goal.md) and [continuity checklist](docs/continuity.md) before changing learning behavior. Keep work in Phase 1.

- Trace a change from observations through the shared learner to the resulting decision and its replay. Extend reusable operations. Keep task-specific solvers and helper models out of the active path.
- Exercise both positive and negative cases. Show what breaks when the evidence is withdrawn, contradicted or unavailable. Reopen the journal and verify prior actions remain explainable.
- Keep private simulator state and test answers outside the controller. Previewing a prediction must leave the lived world and journal unchanged.
- Preserve the older branches as recoverable baselines. Port behavior through independent comparisons. Keep personal journals and generated local builds out of Git.
- Run `./origin.sh test` and `./cj.sh demo` from the repository root. Record measured outcomes, limitations and regressions. Update the README and continuity checklist when a capability changes.
- Leave the Phase 1 checklist open wherever evidence is incomplete. Do not claim generality from a single example.
