# Origin examples

Run these commands from the project root. The [Origin compiler](../docs/origin.md)
builds automatically on first use.

```sh
./origin.sh run examples/hello.ori
./origin.sh run examples/hello.ori Terra
./origin.sh run-fabric examples/clock.ori
```

- [Hello](hello.ori) prints `Hello, CJ!` by default. The second command passes a name and prints `Hello, Terra!`.
- [Clock](clock.ori) uses recursion to find the next time three sensors with periods of 40, 15 and 10 milliseconds sample together. It prints `Next shared sample at 120 ms.`.

Each `.out` file gives the exact expected output without arguments.
`./origin.sh test` checks both examples against these files via the seed
compiler, the native compiler and [Fabric](../docs/fabric.md).

[Run Terra and CJ’s kernel](../docs/fabric.md#run-terra-and-the-kernel)
to sample two grips, predict a later reading and compare Fabric with
native execution.

The [stream experiment and its recorded observations](https://github.com/Doughboyfressh/CJ-Embodied/blob/archive/cj-v1/examples/README.md#cj-at-the-stream)
are preserved on `archive/cj-v1`.
