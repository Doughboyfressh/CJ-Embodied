# Origin examples

Run from the project root. Each `.out` file is the exact expected stdout for its example without arguments.

```sh
./origin.sh run examples/hello.ori
./origin.sh run examples/hello.ori Terra
./origin.sh run examples/clock.ori
./origin.sh run examples/stream.ori
./origin.sh run examples/stream.ori --one-test
```

- **Hello** reads an optional name from the command line.
- **Clock** uses recursion to find the next shared sampling time of three sensors with periods of 40, 15 and 10 milliseconds.
- **Stream** chooses between experiments, drops rules contradicted by observations and tests the remaining prediction on a fresh object.

## CJ at the stream

A red ball floats. Is it because the ball is red, round, light or less dense than water? All four candidate rules agree on the first observation. Each rule predicts that an object floats exactly when the named condition holds.

| Object | Mass in grams | Volume in cm³ | Role | Recorded outcome |
|---|---:|---:|---|---|
| Red ball | 30 | 90 | Starting observation | Floats |
| Small red wooden block | 20 | 32 | Available test | Floats |
| Blue glass marble | 20 | 8 | Available test | Sinks |
| Red metal block | 160 | 20 | Available test | Sinks |
| Plain wooden cube | 75 | 125 | Held out | Floats |

For each available test, `choose` multiplies the number of rules predicting a float by the number predicting a sink. The product counts disagreeing pairs. The blue marble gets four pairs, while each block gets three. Observing the marble sink leaves two explanations. The red metal block separates those two. The program introduces the plain wooden cube only after choosing tests.

Try `--one-test`. The two surviving rules disagree on the cube, so the program withholds the prediction and never looks up the outcome.

The four rules and observations are hand-authored fixtures. The program computes the test order and filters the rules. It has no physics engine, sensors or general learning system. The density comparison assumes water at 1 g/cm³ and uses average object density. These examples exclude neutral buoyancy. A match on one held-out cube provides a single check of the chosen rule.
