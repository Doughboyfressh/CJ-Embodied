# Testing CJ

Run the [full suite](../tools/test.sh) from the repository root. The second command prints the transfer scores and checks that Fabric and native execution agree.

```sh
./origin.sh test
python3 tests/transfer.py --backend check
```

| What to check | Tests and data |
| --- | --- |
| Origin and Fabric | [Language conformance](toolchain/suite.py), [arithmetic](toolchain/arithmetic.py), [image verification](toolchain/fabric_images.py) and [compiler output](toolchain/fabric_compiler.py) |
| One executable | [Source layout](test_sources.py), [build and cache](test_runtime.py), [machine isolation and budgets](test_machine.py) and [command line](test_cli.py) |
| Learning and action | [Kernel, Soma and Continuum](test_kernel.py), [Terra](test_terra.py) and [live decisions](test_life.py) |
| Recovery | [Journal integrity](test_journal.py), [compatibility](test_compatibility.py) and the [synthetic timing journal](fixtures/timing-v1.json) |
| Transfer | [Experiment](transfer.py) and [regression tests](test_transfer.py) for matching and misleading lamp behavior |
