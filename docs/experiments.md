# How we would test CJ

Can CJ choose an observation that changes a decision, then reuse that strategy in an unfamiliar setting? The [stream example](../examples/README.md) runs today with hand-authored rules and outcomes. The experiments below are research proposals. Each hypothesis needs independent evidence.

## Choosing a test at the stream

**Hypothesis 1.** Choosing objects that separate competing rules will improve prediction accuracy at a fixed test budget.

The red ball floats. Four rules fit. In the example, testing the marble splits those rules evenly. Testing the metal block resolves the remaining disagreement. The program then predicts whether a wooden cube will float. With only one test, it withholds that prediction.

For a stronger test, vary the tray, reorder the objects and reserve unfamiliar shapes and materials for evaluation. Compare the selector with random choice and a fixed order on identical trays. Record accuracy, fraction answered and tests used. Include cases where no observation can settle the question. Count unsupported guesses and unnecessary refusals separately.

## Delivering Nova and transferring the strategy

**Hypothesis 2.** Changing one factor at a time helps CJ identify a fault and finish a delivery within budget.

Ask CJ to carry a parcel named Nova over a ridge before a deadline, with enough energy to return. The first grip slips. Terra, the proposed simulator, keeps the cause private. CJ receives only observations available through Soma, its simulated body.

| Possible cause | Test CJ could choose | Evidence to look for |
|---|---|---|
| Weak hand | Try a familiar parcel with the same hand | The fault follows the hand |
| Slippery parcel | Try Nova with the other hand | The fault follows Nova |
| Fatigue | Rest and repeat the same lift | Grip improves after rest |

Include ordinary variability and trials with no lasting fault. Record predictions before each test. Track energy spent on each attempt and time lost to rest. An independent evaluator checks ground truth for parcel identity, delivery, remaining energy and diagnosis. Score task success and explanation accuracy separately.

**Transfer test.** Freeze the policy and give CJ a new problem with a faulty scanner or a damaged tag. Reserve all scanner tasks until evaluation. Compare first attempts with and without access to the learned strategy under identical budgets. Report later adaptation separately.

## Reusing simulated work

**Hypothesis 3.** Fabric could reduce planning time by sharing the approach to a parcel across several possible next actions.

Compare replaying each approach with branching from one immutable snapshot. Give each branch its own clock, random state and changes. Verify identical state transitions, observations and costs. A preview must leave the live world untouched.

Measure both approaches on Fabric and an optimized native implementation on the same host. Match inputs, precision, threads and verification duties. Include a single-action control. Report median and 95th-percentile latency, peak memory and cold-start cost. Measure the benefit of sharing within each engine. Compare engines using the same algorithm to estimate the cost of virtual execution.

## Admitting new knowledge

Treat any rule extracted from a model file as a proposal. Record its source, version or content hash, extraction method and intended scope. Test it independently on fresh cases, counterexamples and tasks where applying it would be harmful. Compare performance with the rule disabled. Retain the prior version so a failed proposal can be withdrawn along with conclusions that depended on it.
