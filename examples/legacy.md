# Carry a CJ experiment into a new life

[legacy.json](legacy.json) is a synthetic profile made with the archived CJ runtime.
It contains 96 measurements of a subject called `binary`, indexed from 0 through 95.
Each value counts the ways to write its index as a sum of powers of two, using each
power at most twice, then takes the remainder modulo three.

Run from the repository root with a new journal.

```sh
work=$(mktemp -d)
./cj.sh "$work/life.json" init
./cj.sh "$work/life.json" import examples/legacy.json
./cj.sh "$work/life.json" predict binary
```

Expect a provisional value of **2 at index 96**. The first 12 measurements supply
the initial history. CJ chooses inputs using the next 60 cases and checks the
frozen choice on the last 24. In this example it selects the previous symbol
(`lag1`), index parity (`mod2`) and the symbol at half the index rounded down
(`quotient2`). Native Origin and Fabric check the 24 validation cases and the
new query. They agree on how to evaluate the learned relationship. Future
observations can still contradict it.

We also ran this rule forward from the same prefix using its own outputs for
subsequent inputs. It matched the archived generator for all 4,000 positions
from 96 through 4095. To repeat the continuation test with an independent
calculation of the expected values, run `python3 tests/test_experience.py`.

## What crosses the boundary

The importer accepts canonical CJ v1 and v2 profiles up to 1 MiB and 256 events.
It checks the checksum and reconstructs active measurements from the commands.
Corrections replace earlier reports, withdrawals remove them and conflicting
current values at one position stop the import. Predictions, actions, traces,
permissions and stream reports do not become numeric observations. Keep the
source journal if you need its complete history. A checksum alone cannot establish
who produced a profile.

## Reproduce the source check

The measurements come from the first 96 outputs of
[`binary_partitions`](https://github.com/Doughboyfressh/CJ-Universe/blob/792b5ab04badd102e6be86726ffd4610273de078/tools/challenges/second.py)
on `archive/cj-v1`. The archived engine processed 96 `teach binary INDEX VALUE`
commands. The fixture stores the resulting v1 receipts and passes the original
runtime's history replay. It contains no measurements from index 96 onward.
This is a public regression example on one sequence family.

To repeat that replay with the archived commit available locally, run the
following from the repository root. The archive builds in a separate directory.

```sh
old=$(mktemp -d)
git archive 792b5ab04badd102e6be86726ffd4610273de078 cj cj.sh origin origin.sh fabric tools | tar -x -C "$old"
"$old/cj.sh" examples/legacy.json history > "$old/history.json"
```
