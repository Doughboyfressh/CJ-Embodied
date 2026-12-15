# CJ’s learning kernel

These four files compile into **one program** with one `main` function. The [source loader](../host/sources.py) assembles them in the order below.

| File | Where to look |
| --- | --- |
| [10_input.ori](10_input.ori) | Public readings, clock values and valid query ranges |
| [20_soma.ori](20_soma.ori) | Movement, energy cost and permission to act |
| [30_continuum.ori](30_continuum.ori) | Replay, memory corrections, energy already spent and evidence still available |
| [40_learner.ori](40_learner.ori) | The entry point, candidate timing rules, votes, sample choice and prediction |

From the repository root, check the kernel and verify CJ’s embedded programs.

```sh
./origin.sh check cj/kernel
./cj.sh verify
```

[Follow an action](../README.md#follow-one-action) · [Inspect the input and reply format](../../docs/fabric.md#run-terra-and-the-kernel) · [Read the independent tests](../../tests/test_kernel.py)
