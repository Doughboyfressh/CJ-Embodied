# CJ Universe

**Can CJ learn how to learn by living in a world he can experiment with?**

![CJ holding the red ball on a hillside overlooking Terra, its research dome and distant city](docs/vision/terra.png)

*Terra, as we imagine it. All eight illustrations in this guide are generated concept art. The runnable project begins with the language underneath this world.*

[Phase 1 mechanism](#one-history-and-one-way-to-make-a-decision) · [Start here](#run-origin) · [Teach CJ](#teach-cj-two-rules) · [Discover a procedure](#discover-a-procedure) · [Reuse a discovery](docs/recursive.md) · [Find a hidden switch](docs/induction.md) · [Learn a new test](docs/invention.md) · [Evaluate a search](docs/assessment.md) · [Study a sequence](docs/study.md) · [Transfer a pattern](docs/transfer.md) · [Test a relationship](docs/relations.md) · [Discover hidden coordinates](docs/frameworks.md) · [Stream experiment](#cj-at-the-stream) · [What survives a correction?](#what-survives-a-correction) · [Persistent memory](docs/memory.md) · [Nine systems](#the-nine-systems) · [Fabric VM](docs/fabric.md) · [Architecture](docs/architecture.md) · [Roadmap](#roadmap) · [Research tests](docs/experiments.md)

## Phase 1 architecture freeze

Keep Origin, Fabric, Axiom, Continuum and the shared executable representation.
Improve the existing mechanism in place. These five rules apply to every change.

1. **No new independent learning systems.**
2. **Every capability must emerge through the shared mechanism.**
3. **Every implementation must reduce or prevent architectural fragmentation.**
4. **Existing specialized solutions must progressively become reusable operations.**
5. **No advancement beyond Phase 1 until unification is demonstrated.**

A change to learning must identify the independent path it removes or prevents,
show the shared operations it uses and include a test that fails if it bypasses
them. Preserve previous behavior and history during migration. Keep independent
tests and evidence checks outside the control of the candidates they judge.

## Where we are

**CJ is the intelligence. [Origin](docs/origin.md) is his programming language. [Fabric](docs/fabric.md) is the virtual machine that runs Origin programs.** The [Origin compiler](origin/compiler) is itself written in Origin. It can compile its own source. [Axiom](cj/axiom.ori) uses the same language to decide what CJ can answer, learn or act on.

CJ Universe is an independent project built from scratch. Our goal is an embodied intelligence that can notice uncertainty, design an experiment, explain the result, and turn a discovery into a skill it can use somewhere new. We also want to find out whether CJ can improve his own learning algorithms under independent evaluation.

| Milestone | Evidence |
|---|---|
| **Working now** | Origin 0.1, a statically typed language with a self-hosting compiler, a C11 runtime, a command-line driver and tests |
| **Working now** | [Fabric](docs/fabric.md), a reference virtual machine for Origin. The compiler runs as a guest and reproduces its own bytecode image. |
| **Runnable demonstration** | A small Origin program chooses experiments that separate competing rules. It can withhold a prediction when evidence runs out. |
| **Phase 1 in progress** | [CJ’s evidence and reasoning](docs/memory.md) share one versioned journal. CJ can [discover a procedure](docs/discovery.md), [reuse it in another discovery](docs/recursive.md), [find a hidden switch between skills](docs/induction.md), [turn a switch into a new test](docs/invention.md), learn a repeating pattern, [evaluate search strategies](docs/assessment.md), [revise a failing search](docs/revision.md), [use a strategy’s mistakes to build its successor](docs/evolution.md), [learn how to value a first question](docs/utility.md), [learn groups and an operation on them](docs/representation.md), [change the number of inputs a rule uses](docs/boundary.md), [replace a fixed window with learned state transitions](docs/language.md), [learn how to build new machines from earlier ones](docs/constructor.md), [discover operations from ordinary measurements](docs/study.md), [transfer a pattern to a new vocabulary](docs/transfer.md), [revise the correspondence between roles](docs/relations.md), [discover hidden coordinates and derive equations from them](docs/frameworks.md), explain a prediction and stop dependent plans when the evidence changes. |
| **Proposed** | A Fabric guest kernel, an autonomous CJ, continuous learning, a simulated body and world, and the full cognitive architecture described below |

**Phase 1 uses one [decision process](cj/kernel.py) for every profile command.** CJ rebuilds executable rules from memory, tests them on the evidence available at that point and checks for disagreement before saving or using a result. An ordinary discovery can now change how CJ searches for his next solution. The [worked cases](#one-history-and-one-way-to-make-a-decision) show both a useful transfer and a disagreement that stops an action.

The long-term question is whether a better learner can invent an even better learner. Superintelligence remains an open research question. We will report specific capabilities and the conditions under which they were measured.

## Run Origin

Start in the project root on Linux with Python 3.9+, a C11 compiler available as `cc`, a POSIX shell and standard command-line utilities. The build uses the Python standard library. No model weights, external services or packages are required. Use trusted source files. Native programs have the permissions of the host process. Fabric checks program structure and limits resources, but does not provide operating-system isolation.

```sh
./origin.sh test
./origin.sh run examples/hello.ori
./origin.sh run examples/clock.ori
./origin.sh run examples/stream.ori --one-test
./origin.sh run examples/stream.ori
```

The driver builds the compiler on first use. Set `CC` to select a C compiler. A program can be as small as this.

```origin
fn main() -> Int {
    print("Hello, CJ!");
    return 0;
}
```

| Command | Result |
|---|---|
| `./origin.sh build` | Rebuild the compiler from source and verify that successive translations stabilize |
| `./origin.sh check examples/stream.ori` | Check tokens, declarations, scopes, signatures and types |
| `./origin.sh emit-c examples/stream.ori` | Inspect the generated C11 source |
| `./origin.sh compile examples/stream.ori build/stream` | Create a standalone native executable |
| `./origin.sh run examples/stream.ori` | Compile and run, passing through any arguments and standard input |
| `./origin.sh emit-fabric examples/stream.ori > build/stream.fab` | Save a binary image after building |
| `./origin.sh exec-fabric build/stream.fab` | Run a saved image without invoking a compiler |
| `./origin.sh run-fabric examples/stream.ori` | Compile and run directly on Fabric |
| `./origin.sh test` | Rebuild, test language behavior and errors, compare arithmetic with Python, verify examples and exercise persistent profiles |

Read the [language reference](docs/origin.md) and [example walkthrough](examples/README.md). Origin 0.1 supports functions, forward calls, recursion, local variables, conditions, loops, short-circuit logic, checked signed arithmetic, byte strings and mutable integer lists. Runtime allocations live until process exit. A long-running world will require a different memory strategy.

## Teach CJ two rules

How many credits will a workshop spend on four orders? Teach CJ how orders translate to units and how units translate to credits. Each command starts a new process and uses the same profile.

```sh
workshop="$(mktemp -d)/workshop.json"
./cj.sh "$workshop" init
./cj.sh "$workshop" teach units 0 1 --op spare
./cj.sh "$workshop" teach units 2 5 --op pair
./cj.sh "$workshop" teach cost 1 3 --op single
./cj.sh "$workshop" teach cost 4 12 --op four
./cj.sh "$workshop" ask "What is cost(units(4))?" --reply
```

> units(4) gives 9. cost(9) gives 27.

CJ inferred two rules from the examples. Neither example set contains the input used for its step. By default, CJ tests rules of the form `y = m*x + b` with integer slopes from 0 to 9. One example can support an answer at that exact point while leaving ten rules possible. CJ will save a reusable lesson only when every step has one surviving rule.

**What happens when an example changes?** The [workshop walkthrough](docs/memory.md#combine-two-named-rules) reuses a lesson for six orders and then corrects the unit count. The estimate changes from 39 to 57 credits. CJ can still explain the original 39, blocks the outdated plan and keeps an independent cost calculation available.

The [Origin source](cj/axiom.ori) handles both question types. A profile stores up to 256 events, with one set of identifiers, one clock and one writer. The command line accepts structured questions and fixed sentence forms. Open-ended conversation remains a goal.

### What survives a correction?

Suppose CJ learns that one unit costs 3 credits and four cost 12. He can predict that six will cost 18. Now withdraw the report for four units. The answer for one unit survives. The evidence for the general price rule disappears.

| Saved prediction | What CJ can still explain | What CJ can do |
|---|---|---|
| `cost(1) = 3` | One active report establishes the price directly. | Renew this answer under a fresh ID. |
| `cost(6) = 18` | The original calculation used both reports. The remaining rules disagree at six. | Withhold the answer until more evidence arrives. |
| A plan based on either prediction | The withdrawal changed the evidence used when the plan was made. | Refuse to execute the old plan. |

Use [the squares example](docs/memory.md#keep-an-answer-after-losing-the-rule) to try this with a harder question. With `catalog area v2`, CJ considers both straight lines and curves. The observations `area(0) = 0` and `area(1) = 1` fit both `x` and `x*x`. CJ suggests measuring at 2, where the two rules predict 2 and 4. The suggestion stays hypothetical until someone supplies an observation.

- `ask "What about PROFILE:N?"` follows the saved prediction back to its original question and answers it using current evidence.
- `explain PROFILE:N` shows which reports support the current answer and rule, and when the original prediction first lost each kind of support.
- `probe PROFILE:N PROFILE:M` evaluates that question without report M and leaves the profile unchanged.
- `renew PROFILE:N --op KEY` issues a new prediction only if the answer held through every relevant change, including intermediate calculations. The old plans stay stale.

## Discover a procedure

**Can learning something new make CJ less certain about an old answer?** In the [discovery walkthrough](docs/discovery.md), CJ has already learned to triple a number. With `catalog z v3`, he searches for an explanation of two observations, `z(1) = 12` and `z(2) = 24`. Nobody tells him which lessons to combine.

| What changes | What CJ can say about z(7) | What happens to the plan |
|---|---|---|
| Only one formula fits, `x*x + 9*x + 2`. | **114** | CJ can make a plan. |
| CJ learns to multiply by four. Both orders of the two lessons fit the original observations. | **114 or 84** | The old plan expires. CJ suggests measuring z(0). |
| A measurement gives `z(0) = 0`. The formula predicted 2. | **84**, with two possible orders | CJ can answer. He needs the order before he can act. |
| A first-step observation, `trace z 1 3`, shows that tripling came first. | **7 → 21 → 84** | A fresh prediction can authorize a new plan or lesson. |

The original prediction stays in memory with its evidence. Omit a measurement behind a source lesson with `probe` and CJ can show how his answer would change. In a [second test](docs/discovery.md#predict-an-unseen-result), he discovers which operation to run first, predicts **49** at a new input and reuses the procedure to predict **81** at another.

Discovery is opt-in for each numeric name. The default search tests up to 20 formulas and 12 ordered pairs of saved lessons. A fifth eligible name stops the search with `limit`. Existing profiles keep their original settings.

### Can a discovery become the next building block?

In the [next experiment](docs/recursive.md), CJ has learned to scale a number and to square it. He has also discovered that `area` means scaling first and then squaring. We run `scope z saved` to record which lessons CJ can investigate. He chooses the order from three observations of `z`.

| Input | Measured final result | Calculation CJ discovers |
|---:|---:|---|
| 0 | 1 | 0 → 1 → 1 → 1 |
| 1 | 81 | 1 → 3 → 9 → 81 |
| 2 | 625 | 2 → 5 → 25 → 625 |
| 3 | Unseen | 3 → 7 → 49 → **2,401** |

The resulting rule, `(2*x + 1)^4`, comes from applying `area` and then `square`. Ask “Why did you predict 2401 for z of 3?” or “What would change without scale of 1 for z of 3?” CJ looks up the records behind those descriptions. A hypothetical omission leaves the profile unchanged. A real withdrawal retires the dependent lessons and plans. Learning a replacement cannot silently restore their authority.

A different [experiment with cycles](docs/recursive.md#try-a-repeating-pattern) lets CJ learn a pattern whose values rise and fall. With `catalog lamp v4`, the readings 8, 3, 5, 8 still fit two periods. A fifth reading of 3 identifies the repeating sequence 8, 3, 5. A saved cycle can become a step in another discovery.

### Which skills belong together?

In the [hidden switch experiment](docs/induction.md), CJ has six saved skills. Four measurements all fit the same one. That rule predicts **11** at input 5. CJ notices a gap in the measurements and asks to test whether another skill takes over there.

The measurement is **35**. The old plan expires. CJ asks for five more measurements and discovers that the first skill works through input 3, a second takes over from 4 through 8, and the original skill returns at 9. At input 6, which he never measured, CJ predicts **38**.

Use `scope z induce` to let CJ select skills and boundaries. This mode searches for the fewest input regions that fit the evidence. It can consider up to eight saved skills and three regions. A [generated test](tests/induction_trials.py) gives CJ four starting observations per task, follows his requests for new measurements and tests the resulting lesson on every remaining input.

### Can a discovery change the next search?

In the [new experiment](docs/invention.md), CJ has two explanations for four observations. At a new input, one predicts 120 and the other predicts 225. Then he learns two skills on different tasks. Each has exceptions where it switches to a different calculation.

With `scope r invent`, CJ can use **when a skill switches** as a test in a new rule. He finds that exactly one of the two earlier skills switches when the second calculation is needed. That relationship is called exclusive OR. It selects **225**. In another task CJ reuses the entire relationship as one test and reverses the calculations.

We [tested the effect of memory](tests/invention_trials.py) by giving CJ the same target measurements with and without access to one learned relationship. Across 100 generated pairs he withheld all 300 test answers without it. With it he answered all 300 correctly. The targets depended on three binary properties that earlier tasks had already observed. The relationship was learned within a fixed search procedure.

We then [left out an entire combination of conditions](docs/invention.md#when-a-shortcut-fits-every-example). In one case seven examples made a shortcut look perfect. CJ asked for the one input that exposed its exception. Across 200 such tasks the new check reduced incorrect predictions eligible for action from 18 to zero. It also held back three correct predictions. CJ still proposed 29 wrong answers, all provisional.

These are small numeric experiments. Each stage can use up to eight operations. Cycle lengths are limited to two, three or four. The [question forms](docs/memory.md#read-without-changing-the-profile) have a fixed grammar.

### Can CJ design the search?

When several learned rules fit, CJ can [build a decision tree of experiments](docs/search.md). He considers which questions would remain after each possible answer. In one example he asks about input 3. If the result is 13, he asks about 2 next. If it's 23, he asks about 5. Solving another task changes his first question to 5. Withdrawing its evidence restores the first tree. The target's evidence and permissions stay the same.

In [150 synthetic tasks](tests/strategy_trials.py) with six possible switch points, CJ identified all 150 rules with three more measurements or fewer. Asking for the first disagreement solved 75 within that budget. [Prior experience can also mislead him](docs/search.md#when-memory-costs-more). CJ generates the tree within a fixed set of possible questions and a human-designed scoring rule.

### Can CJ learn how to use experience?

CJ can now [compare four ways of choosing questions](docs/assessment.md). He hides a saved solution, builds a tree using earlier lessons and counts how many questions would have revealed that solution. He can give every rule equal weight, count all matches, favor the last two solutions or learn what followed a repeated sequence. Ask `How did you evaluate the search for PROFILE:N?` to see the scores and the paths behind the latest trial.

In [four runs of 16 tasks](tests/assessment_stream.py), CJ solved each problem and used its saved lesson on the next. When the pattern changed halfway through a run, he switched strategies after three more solutions. Across all 64 tasks he needed **88 extra measurements**. Counting all matches took 111. Always following repeated patterns took 87.

A [separate test](docs/assessment.md#what-happens-when-a-pattern-breaks) tried every continuation of a four-rule cycle. CJ saved 12 questions when the cycle continued and spent 24 extra when it broke. The four starting strategies and the cost of a question are human-designed.

### Can CJ invent a better strategy?

With 20 comparable solutions, CJ can [learn when to change course](docs/revision.md). In one run he found that his usual search had spent three extra questions over four cases. He built a rule that favors the two most recent solutions when that warning appears. The rule saved a question on four separate validation cases. A later solution cost it an extra question, so CJ retired it. Ask `How did you revise the search for PROFILE:N?` for the rule and its evidence.

CJ can also discover an interval between repeating solutions. Across 4,096 [synthetic histories](docs/revision.md#results-on-new-tasks) built from nine-position patterns, the revised search used **4,289 questions versus 5,166** when the pattern continued. When the opposite switch came next, it used **8,011 versus 7,140**. With all four outcomes equally represented it spent six more questions overall. CJ can propose and test strategies within a bounded set of operations. Whether to trust a fragile pattern is still an open problem.

### Can CJ improve the way he invents strategies?

With 28 comparable solutions, CJ can [compare six ways of training a strategy](docs/evolution.md), then use the winner to build a fresh one. Each change can test whether the **previous version of the strategy** would have made a mistake. In one profile, the first change made a mistake the starting rule would have avoided. The second change learned to recognize exactly that situation.

On four validation cases, the starting rule and first change each needed seven questions. The second change needed **six**, compared with **eight** for the usual planner. A later loss retired it. CJ also keeps a proposal provisional when its advantage depends on one favorable result. Ask `How did you improve the search for PROFILE:N?` to see what he tried, what failed and which rule he uses now.

Across [16,384 later synthetic trials](docs/evolution.md#does-the-validation-advantage-carry-over), the new planner used **25,598 questions** to the previous planner’s **25,610**. Keeping the training method fixed used 25,599. Only one deployed program had two changes, and it produced the same tree as the previous planner on that trial. CJ can use a strategy as a building block. Whether the extra depth reliably helps is still open.

### Can CJ invent a way to score an experiment?

CJ can [learn a formula for how many questions a different opening would save](docs/utility.md). He replays the same solved tasks with different first questions. He then searches for two earlier answers that explain when the change helps and when it hurts. In one test he learned to switch questions when the two clues disagreed. In another he switched only when both were true. The new operation can change the first question even when every candidate has the same weight.

In a [seven-rule test](tests/utility_limits.py), the correct rule was absent from the four most recent solutions. CJ asked about input 9, learned from the answer 18 and returned **22 at input 11** without seeing that example. A bad opening can still cost extra questions. The formula estimates the cost of a planned tree, and CJ can change that tree after each real reply. Ask `How did you invent the search for PROFILE:N?` to inspect the equation, the four groups of cases behind it and the first measurement CJ actually recommends.

In [4,096 synthetic histories](docs/utility.md#population-comparison), CJ activated a formula 188 times. Planned measurements across the full sample fell from **7,684 to 7,628**. On the 188 activations, reaching a saved rule took 411 real measurements versus 450 for the prior planner. When every next answer was equally represented, identification alone took 12 extra measurements. How much a question helps depends on what comes next.

### Can CJ decide what counts as the same experience?

In a [four-rule experiment](docs/representation.md), two rules give different answers but play the same role in predicting what comes next. CJ learned to group them together. That gave him three states. He learned to combine the state one solution back with the state four solutions back. Reversing their order can change the result.

Only six of the nine possible pairs occurred during fitting. One pair stayed unseen through all ten checks. CJ inferred its result from the other entries, asked one question and identified the right rule. Across the ten checks, the search took **13 questions instead of 20**. On a separate replay, a wrong prediction retired the operation even when it cost no extra questions.

CJ can also [learn an operation with repeated results](tests/representation_trials.py) when he has evidence for every pair. The representation helps him choose what to ask. It grants no permission to act or save a lesson. Ask `How did you represent experience for PROFILE:N?` to see the groups, the table, which entries he inferred and how much the search cost.

Across [4,096 generated histories](docs/representation.md#population-comparison), CJ used a learned representation 838 times. Planned questions across the full sample fell from **7,882 to 7,534**. On 22 activations the next pair had never appeared during fitting or evaluation. CJ predicted its group correctly in all 22. Saving the solution took 171 fewer measurements across the 838 generated continuations. Giving each possible next rule equal weight instead cost 135 extra measurements across 3,352 continuations.

### Can CJ tell when his learning rule is too limited?

When two experiences look the same to a rule but have different outcomes, CJ can ask what information he lost. In a [four-rule experiment](docs/boundary.md), he found that **every choice of three or fewer previous states failed** for his grouping. He learned to combine four states instead. One of them tells him which comparison to make.

CJ also derives checks from the structure of the equation. In one example, hiding all copies of a particular input left enough evidence to reconstruct its answer. Hiding a different input left two answers possible. Ask `How did you change your learning limits for PROFILE:N?` to see the equation, the earlier lessons that make each input necessary and which results the other observations can recover.

When a new input appears, CJ can [show which assumption his prediction depends on](docs/boundary.md#what-assumption-forces-a-new-prediction). In one example seven lessons force the same answer for every quadratic or simpler rule using his chosen groups and inputs. His verifier constructed a cubic that agrees on all 22 observed cases and predicts the opposite. This rival explains the uncertainty and cannot change the search.

Across [2,048 synthetic histories](docs/boundary.md#population-comparison), CJ used a wider rule 129 times. Planned questions fell from **3,930 to 3,881**. The new check for recoverability never broke a tie on this sample. In a [separate experiment](docs/boundary.md#when-the-checks-disagree) where two rules fit the past and predict different futures, preferring the one that could reconstruct more of the past cost **eight extra questions** across 1,152 possible outcomes. For these equations the six input positions and allowed mathematical terms are human-designed.

### What if no equation on those inputs can work?

In one [Phase 1 experiment](docs/language.md), the very same six solutions led to opposite groups. CJ learned three internal states and two ways of changing them. Combining those changes generated all six permutations of the three states. He can show why the order matters and propose an experiment where changing one earlier solution should change his prediction after six identical later solutions.

Across [two synthetic samples](docs/language.md#population-comparison) totaling 10,240 histories, CJ used a replacement 493 times and predicted the next group correctly 488 times. Planned questions fell from **20,016 to 19,855**. Switching the next group after the same evidence made the new search more expensive.

Giving the learned machine only the last six complete solutions matched every ordinary forecast. To see when more memory mattered, CJ designed 25 paired tests. Independent processes confirmed both predictions in 20 pairs. The search currently covers four candidates and machines with two to four states. Ask `How did you replace the math for PROFILE:N?` to see the evidence.

### Can CJ learn the machinery that builds a mathematical language?

CJ can take a machine that failed, keep what its events do and [learn a new instruction for combining them](docs/constructor.md). In one journal, a four-state machine supplied the parts. The new instruction generated **nine states**. The recorded observations alone rule out every smaller deterministic machine using the same event and group labels. Ask `How did you invent a rule maker for PROFILE:N?` to see the evidence.

Across 5,120 synthetic histories, the update changed the plan in 76. It saved 24 planned questions overall. Even a successful forecast can hide a wrong explanation. Only 58 of 152 tests on unfamiliar tables matched the hidden process on every possible event sequence without extra evidence.

In a [separate experiment](docs/constructor.md#when-the-instruction-itself-changes), CJ could choose new tables and receive one bit per test. He inferred a graph that changes which instruction to use. On 640 simulated systems, **429 passed an independent check and matched the hidden instruction sequence for every possible input**. Two proposals failed the check and 209 systems yielded no proposal.

[Asking for more evidence](docs/constructor.md#when-to-ask-for-more-evidence) only when no graph fit raised the number of confirmed results from **208 to 291 on 320 fresh systems**. The cost rose from 101,821 to 186,138 one-bit observations. These experiments need a source that can answer questions about new tables. They carry no authority in a live profile.

### What can CJ discover from ordinary measurements?

Use `./cj.sh PATH study NAME --reply` for an ordered series starting at input zero. [One Phase 1 experiment](docs/study.md) connects six abilities. CJ identifies which earlier values matter, builds reusable operations, proposes a measurement, learns how to rank explanations, revises how he builds them and reconstructs the result from the evidence journal. Origin independently rebuilds the selected operations and checks their forecasts.

In [one example](tests/study_search.py), the fitting data covered 19 of 32 relevant combinations. The frozen rule also got the other 13 right. In [another](tests/study_probe.py), six surviving rules agreed at 48 and 49. CJ asked for input 50, where the predictions split four to two. A contradictory result can suspend the forecast immediately.

Across 640 fresh synthetic histories CJ offered **171 provisional forecasts and got 170 right**. A simpler search got 169 right in 172 attempts. The difference is too small to establish a general advantage. Where rivals disagreed, CJ's proposed measurements contradicted 59 forecasts across 23 histories, compared with 23 by always measuring the next input. The [results and limits](docs/study.md#what-changed-on-fresh-histories) include abstentions and failures.

### What if no rule using the last twelve values can work?

CJ can identify two identical histories followed by different outcomes. That pair rules out every deterministic function of just those histories. In a [working example](docs/transfer.md), CJ learns how each symbol expands into a word. He can then compare two subjects, find parts of their rules that change together, and test that relationship on a third subject with entirely different labels.

On **1,280 fresh synthetic problems**, CJ offered 990 provisional forecasts and withheld 290. All 990 matched the next 32 symbols. A rule fitted to the same sixteen target observations alone got 156 of those 990 continuations right. Transfer used 120 additional source measurements per problem.

The [failure tests](docs/transfer.md#when-transfer-fails) show why a forecast stays provisional. A fixed target rule can match all sixteen visible measurements while breaking one inferred relationship. All 170 forecasts in that control failed, and CJ retired each one on the first contradiction. Run the [profile example](docs/transfer.md#try-it-in-a-temporary-profile) to see CJ name a measurement that tests the relationship.

### How does CJ know which parts of two problems correspond?

CJ can [compare what symbols do](docs/relations.md) even when they appear in a different order. In one example two distinct symbols in a five-symbol system play the same role in a four-symbol system. CJ verifies that expanding a symbol and then translating gives exactly the same result as translating it and then expanding.

When an assumed relationship fails, CJ can try a different mapping or split a shared variable. Six fresh checks are required. He also has to find a later observation where the revision beats the failed rule. If he makes two changes, he undoes each separately to see whether both matter.

On [1,280 synthetic cases](docs/relations.md#fresh-benchmark) designed to break first-appearance matching, CJ recovered the hidden maps and all 32 unseen symbols in **1,104 cases**. He withheld 176. The earlier method solved four. In the [paired failure tests](docs/relations.md#a-failed-relationship-versus-a-single-error), 222 initial forecasts failed in each group. At 40 observations CJ had verified 140 repairs in the group with a persistent difference. He accepted none after a single bad reading.

### Can CJ discover the mathematics behind a measurement?

In an [independently prepared challenge](docs/frameworks.md), CJ saw 96 numbers representing six directions. Nobody supplied the drawing or told the solver what the numbers meant. CJ discovered two coordinates, one governed by pairs of inputs and the other by groups of four. Together they predicted **all 32 hidden directions**.

After scoring, we added a procedure that converts compatible systems of equations into a simpler rule. From the same learned model it recovered a six-position cycle. Each heading leads to four headings in order. Continue straight, turn one step forward, turn one step back, then continue straight. All 24 transitions match the generating construction.

The [shared study](cj/learning.py) rebuilds proposals from one journal, tests new rules on fresh measurements, checks revisions against earlier failures and withholds a forecast if supported methods disagree. CJ can also reuse just [one learned coordinate](tests/analogy.py) in a different subject.

Across [31 distinct challenge problems](docs/frameworks.md#two-independently-prepared-challenges), CJ got nine complete continuations right, missed three and withheld nineteen. The earlier methods solved seven. These experiments use bounded mathematical searches. Broad mathematical invention and reliable transfer remain open Phase 1 goals.

## CJ at the stream

![CJ touching a red ball floating in a stream](docs/vision/stream.png)

A red ball floats. Is that because it is red, round, light, or less dense than water? CJ's first program has four possible rules, a tray of objects and a budget. Trying another object that fits all four rules would teach it little.

The [stream program](examples/stream.ori) chooses the test that separates the most pairs of rules. A blue glass marble splits the four predictions evenly. It sinks. A red metal block then distinguishes color from density. It sinks too. Only then does the program receive the description of a wooden cube.

| Experiment budget | What the program does |
|---|---|
| One test | Two candidates disagree about the cube. The program withholds a prediction and never reads the answer. |
| Two tests | One rule survives. The program predicts that the cube floats, then checks the held-out observation. |

### What if a report turns out to be wrong?

Replay a [journal of observations and corrections](examples/README.md#replay-a-correction) on Fabric.

```sh
./origin.sh run-fabric examples/stream.ori --replay < examples/stream.log
```

The history first supports a prediction that the cube floats. A second report contradicts the first account of the metal block. Every rule now fails. Withdraw the conflicting report and a new prediction becomes possible. The original prediction remains in history, marked stale. Withdrawing both reports leaves two rules that disagree.

The automatic experiment and journal replay run in memory. They share their rule checks with the persistent version below.

### What does CJ remember after a restart?

Each call below starts a new process. The first question has a supported answer. Add a competing rule and ask the same question again.

```sh
profile="$(mktemp -d)/stream.json"
./cj.sh "$profile" init
./cj.sh "$profile" observe marble sinks --op marble
./cj.sh "$profile" observe metal sinks --op metal
./cj.sh "$profile" predict --op first
./cj.sh "$profile" ask "Will the cube float?"
./cj.sh "$profile" catalog v2 --op rival
./cj.sh "$profile" ask "Will the cube float?"
```

The first reply says the cube floats. Catalog v2 adds a rule that only light red objects float. It fits both reports and predicts that the cube sinks. CJ now withholds the answer. The saved prediction can still be explained, but its authority to act has expired.

The [memory guide](docs/memory.md) shows how to follow the evidence, apply a saved lesson, preview an action and execute a plan once. The stream task uses four observable objects and scores trials against a fictional fixture. A numeric action records the calculated value without using it as new evidence.

The stream experiment chooses the test order from a hand-written catalog and fictional observations. Numeric questions use direct formulas, short repeating patterns and combinations of saved lessons. Inventing unrestricted new rule families, choosing measurements through the body and handling noisy observations remain research goals.

![Inside a thought, a memory of the ball and a new observation of the cube branch into two predictions](docs/vision/thought.png)

*The distinction that matters most is between a memory, a prediction and a fresh observation. An imagined outcome can guide an experiment. Only the actual experiment can supply its result.*

## The nine systems

| System | Responsibility in the proposed design |
|---|---|
| **CJ** | Combine perception, language, goals and evidence into decisions. Maintain a continuing identity. |
| **Origin** | Express the compiler, runtime, algorithms and learned skills in a common programming language. |
| **Axiom** | Check reasoning, compare rival explanations and report uncertainty. |
| **Continuum** | Preserve one versioned history of observations, decisions, corrections and skills. |
| **Soma** | Sense, move, handle objects and manage effort through a digital body. |
| **Terra** | Simulate a persistent world with hidden causes and physical consequences. |
| **Fabric** | Provide virtual computation, memory, storage, scheduling and snapshots. |
| **Horizon** | Imagine alternative futures using CJ's learned model of Terra. |
| **Genesis** | Propose, test and refine concepts, programs, tools and learning strategies in isolation. |

```mermaid
flowchart TD
    Terra["Terra"] -->|sensory input| Soma["Soma"]
    Soma -->|observations| CJ["CJ"]
    CJ -->|actions| Soma
    Soma -->|physical effects| Terra
    CJ <-->|evidence and episodes| M["Continuum"]
    CJ <-->|possible futures| H["Horizon"]
    H -->|predictions| A["Axiom"]
    M -->|evidence| A
    A -->|supported choices| CJ
    M -->|practice cases| G["Genesis"]
    G -->|candidate skills| V["Independent evaluation"]
    V -->|accepted versions| M
```

Origin is the planned language for CJ’s reasoning, memory policies, perception and language, as well as Soma, Terra, Horizon and Genesis. Fabric already runs Origin programs. We intend to build the guest operating system in Origin as its low-level capabilities grow. The current Fabric interpreter and Origin runtime use C11. The host still supplies the actual processor, memory, files and devices. See the [technical design](docs/architecture.md) for boundaries, responsibilities and recovery.

## How CJ would think

![Close-up of CJ's proposed synthetic brain and optical pathways](docs/vision/brain.png)

We want a hybrid, embodied architecture. Learned perception can recognize patterns. Typed programs and symbolic checks can represent what a rule means, where it works and which evidence could overturn it. A predictive world model connects the two.

| Timescale | Cognitive work |
|---|---|
| Reflexes | Sensory processing, attention to urgent signals, balance, grip and motor control |
| Deliberation | Perception, language, world modeling, recall, reasoning, imagination, curiosity, executive decisions and planning |
| Reflection | Review outcomes, identify knowledge gaps, consolidate experience, assess reasoning and invent new strategies |

CJ should predict what will change **after an action**, record that prediction, act, observe and revise. Next-token prediction may help with language. Other objectives include predicting sensory changes, explaining a failure, selecting informative tests and reducing the cost of solving unfamiliar tasks.

Candidate approaches include neural perception, transformers for language, recurrent state for sequences, graphs for relations, reinforcement learning for control, active learning for selecting experiments, symbolic inference, program synthesis and evolutionary search. Each earns its place by improving a measured outcome under a comparable budget.

### One history and one way to make a decision

Axiom and Continuum are two views of one journal. Remembering an answer means reconstructing the programs that supported it, executing them and checking what changed. [Ordinary procedures](cj/recipes.py), [sequence discoveries](cj/learning.py) and [search strategies](cj/tactics.py) use the same [expression language](cj/program.py). Each new event records the decision that this replay produced. A predicted value never becomes a measurement.

| What crosses between tasks | What the test checks |
|---|---|
| [A discovery changes an action](tests/decision_conflict.py) | A learned exception rule gives 10 at input 22. The 60th observation of another subject makes a transferred rule eligible. It gives 20. CJ now withholds the result, blocks the saved plan and can show what would happen without that observation. |
| [A forecast becomes an input](tests/decision_conflict.py) | An inferred recurrence predicts 1. Composing it with a calculation that adds 3 yields a provisional 4. Neither step can turn that forecast into permission to act or teach. |
| [A measurement changes the search](tests/profile_practice.py) | A coordinate learned from 60 headings predicted which kind of solution to investigate. On 12 later cases CJ used 12 measurements against 20 for the strongest control. On a separate task it took one question instead of two to isolate the candidate. Saving it still required further evidence. |

These are bounded tests. Different search procedures still propose candidates. The common execution and evidence rules constrain how those candidates affect a live profile. We have yet to show that CJ can invent and select arbitrary search procedures or transfer reliably across unfamiliar domains. [Implementation and limits](docs/architecture.md#one-executable-decision).

Over time, Continuum would provide working, episodic, semantic, procedural, causal, spatial, reflective and prospective views of the same history. A reusable skill would contain an executable Origin program, input types, tested scope, evidence, dependencies, exceptions, version and cost. Aliases must preserve the same identity. Proposed knowledge from external models must retain its source and pass independent tests.

1. **Snapshot** the relevant observations, rule catalog, body state and versions.
2. **Decide** which answers or actions the surviving alternatives support. Include missing evidence and search limits.
3. **Stage** a proposed change privately and check its cost and preconditions.
4. **Commit** once after rechecking the dependencies. Record the consequences for the next decision.

Each request still verifies the complete profile. Within that replay, Origin reuses unchanged programs and checks the affected step of a calculation when a report changes. A relevant change of catalog or eligible lessons, or a recovery, ends continuity even when a prediction happens to match again. The [replay measurements](docs/fabric.md#phase-1-journal-replay) show the cost for short and full histories.

### Imagination and self-improvement

Terra owns the world. Horizon predicts it from information available to CJ. Each imagined branch has its own changes, clock and random state. Previewing futures must leave lived time, energy and memory untouched.

Genesis would study failures, invent a change, compile it in Origin, and test it on isolated copies. An independent evaluator compares it with the strongest existing strategy at equal cost on fresh tasks. Candidates cannot change their own scores, evaluator, release rules or live history. Preserve failed trials and a working rollback version. A meaningful recursive test is whether one accepted improvement helps discover a second improvement that also passes fresh evaluations.

## Soma and Terra

| Through CJ's eyes | Soma in Terra | Inside Soma |
|---|---|---|
| ![First-person view of the ball, a ramp, blocks and hands](docs/vision/eyes.png) | ![CJ holding the red ball beside the stream](docs/vision/soma.png) | ![Soma cutaway showing sensors, muscles, ribs and the thermal system](docs/vision/anatomy.png) |

**Soma** is a digital body. Proposed stereo eyes can turn, focus and trade central detail for peripheral coverage. CJ should learn depth, motion, object permanence, visual attention and hand-eye coordination by looking and acting. Directional sound, contact, pressure, slip, texture, temperature, joint position, balance and internal effort supply additional evidence. There are no hidden object labels in the sensory feed.

A simulated skeleton, articulated hands and feet, tendons and muscles constrain reach and force. Fatigue, energy stores, circulation, cooling, rest, damage, repair and adaptation give actions lasting costs. The illustrated anatomy is a design vocabulary. Each added mechanism should create a measurable perception, prediction or control problem. Start with one grip and one object.

**Terra** begins at a stream and grows toward the pavilion, discovery valley, research dome, city and mountains. We want a persistent environment with gravity, friction, buoyancy, terrain, materials, changing weather, light, sound, seasons, resources and tools. Later challenges include construction, other agents, cooperation, ecosystems and exploration beyond the valley. Photorealistic rendering is a long-term visual goal.

| Simulation mode | Rule |
|---|---|
| Lived world | Maintain consistent physics and persistent consequences. An object can keep moving after CJ looks away. |
| Accelerated practice | Run isolated trials faster when compute allows. Keep practice separate from personal history. |
| Experimental worlds | Vary gravity, materials or the body and record which assumptions changed. Verify transfer before applying discoveries in the lived world. |

Before adding expensive detail, compare the learner's decisions with and without it. Test that two worlds with identical sensor histories induce the same behavior under the same policy and random stream until something observable changes.

## Origin and Fabric

![Conceptual display of Fabric's virtual processor, memory banks, storage and interconnect inside Terra](docs/vision/fabric.png)

*The cabinet is how CJ might inspect Fabric from inside Terra. The current VM runs in software on the host.*

### Building the language

Origin is the language. CJ is the intelligence we want to build with it. Self-hosting means that the compiler is written in the language it compiles.

1. The [Python seed](origin/bootstrap/seed.py) reads the [Origin compiler](origin/compiler) in filename order. A host C11 toolchain builds the first executable using the [runtime](origin/runtime/origin.h).
2. Stage 1 compiles the same Origin source to C. The host builds stage 2. Stage 2 repeats the process to produce stage 3.
3. The [bootstrap script](tools/bootstrap.sh) requires the stage 2 and 3 C files to match byte for byte, then checks a stage 3 replay. It reports whether native binaries also match on this host. Stable output alone cannot prove compiler correctness.
4. The [test driver](tools/test.sh) checks independent expectations for valid programs, rejection, runtime faults, arithmetic and example output. The built compiler runs without Python. Generating a new native executable still requires the C toolchain.
5. The native compiler translates itself into a portable FAB1 program. Fabric runs that guest compiler twice, first to reproduce its own image, then to regenerate the native C source. Both comparisons must match byte for byte.

**Why is Python still here?** The compiler is self-hosting. Python starts the first build, runs tests and supplies the [profile command line](cj/cli.py) and [durable storage](cj/store.py). Origin 0.1 can read standard input and write output. It has no file locking, atomic file replacement or disk synchronization primitives. Those services currently come from the Linux host through Python. The [decision rules](cj/axiom.ori) run in Origin. Each profile request runs on Fabric and as native code. Both results must match before CJ returns an answer or saves a change.

The language roadmap includes an intermediate representation shared across backends, modules, data types for richer records, a standard library, memory management for long-running programs, optimization, a debugger, profiler, interactive shell and package management. Keep ahead-of-time execution for stable programs, an interpreter for checking semantics, and consider just-in-time compilation for frequent guest code after measuring it.

### Building a virtual computer

The [FAB1 instruction set](docs/fabric.md) covers Origin 0.1. Its 32 executable operations include arithmetic, calls, typed slot access and structured branches. The C11 interpreter checks every function before its first instruction runs. It limits steps, memory, stack, call depth and output. Set `FABRIC_STATS=1` to inspect the work a program performs.

Here is the full guest compiler loop. After the first build these commands only need the interpreter, the compiler image and their inputs.

```sh
./origin.sh build
build/fabric build/originc.fab --fabric < build/combined.ori > build/replay.fab
cmp build/originc.fab build/replay.fab
build/fabric build/replay.fab --fabric < examples/stream.ori > build/stream.fab
FABRIC_STATS=1 build/fabric build/stream.fab
```

The compiler can rebuild its program image. A complete guest system with its own kernel, loader, storage and recovery remains future work. Soma, Terra and the cognitive systems would each have initialization, diagnostics and recovery routines while sharing one language toolchain.

| Proposed layer | What it owns |
|---|---|
| VM and boot | Virtual CPU, instruction semantics, firmware, bootloader, device interfaces, interconnect and reference interpreter |
| One guest OS kernel | Scheduling, memory isolation, resource budgets, permissions, virtual clocks, faults and communication |
| Memory and devices | Virtual RAM, caches, virtual disk, files, snapshots, permitted network and sensor interfaces |
| Specialized compute kernels | Parallel graphics, tensor math, perception, search, memory lookup, motor control, contact physics and simulation |
| Origin runtime | Types, allocation, errors and the interface between Origin programs and guest services |

Fabric should make useful work cheaper through batching, compiling stable code, sharing read-only pages until a write, saving changed pages, reusing verified results and forking plans at the first different action. The physical host still sets the resource limits.

See the [initial timing results](docs/fabric.md#initial-measurements). Run [`python3 tools/compare.py`](tools/compare.py) after building to compare the stream program and compiler on both engines. Timed runs include process launch, I/O and guest verification. The script checks outputs, alternates the order and measures guest steps separately. A guest step measures work in this particular instruction set and does not correspond to a fixed time on the host.

**Performance target to test.** For selected body routines, aim for a median time within 1.25 times optimized native execution with equal input, precision, thread count, algorithm and checking duties. This target is unmeasured. Report cold starts, whole-turn latency, tail latency and memory. Verify outputs, faults and work accounting against the interpreter. Count profile revisions, world ticks, guest work and elapsed host time separately.

### Waking CJ up

Once an image exists, an ordinary restart should restore it. Boot Fabric, verify the kernel, start the runtime, recover Continuum, match the saved Terra and Soma revisions, restore Axiom and Horizon, start Genesis in isolation, then check CJ's pending actions before enabling movement. Keep innate capabilities, acquired knowledge, personal history and software versions distinct. Upgrades must preserve identity and avoid replaying an action or charging energy twice.

## Roadmap

**The Origin foundation is underway. Phase 1 remains the first system-wide gate.** The table specifies what evidence is needed to advance. It makes no calendar commitments.

| Phase | Question | Required demonstration |
|---|---|---|
| 1 · Unification | Does every route honor the same evidence? | Chat, recall, lessons, plans, simulations and actions agree on supported uses. Reject disputed actions, allow valid ones, propagate corrections and account for every live writer. |
| 2 · Continuity | Can CJ resume the same life? | Interrupt before and after a commit. Restore world, body, history and unfinished goals with no duplicated movement or cost. |
| 3 · Autonomy | Can CJ choose what to investigate? | Identify uncertainty during a goal, choose a useful test under a budget, revise a rule and continue. Compare with fixed and random tests. |
| 4 · Complexity | Can CJ combine skills under pressure? | Deliver the named parcel Nova over a ridge with enough energy to return. Diagnose a slipping grip, fatigue or a changed parcel through observations alone. |
| 5 · Generalization | Does a discovery travel? | Apply the same method to an unfamiliar faulty scanner or damaged tag. Score the first attempt separately from subsequent learning. |

### Work queue

- [x] Create an independent repository and record the visual direction.
- [x] Build the Origin compiler, seed, runtime and command-line tools.
- [x] Rebuild Origin with itself and compare successive generations.
- [x] Run the first bounded experiment and its insufficient-evidence control.
- [x] Define the first Fabric instruction subset, resource counters and trap behavior.
- [x] Run the Origin compiler inside Fabric and reproduce the FAB1 compiler image and C11 translation.
- [x] Execute the same small Origin program on the host and the Fabric interpreter. Compare results and costs.
- [x] Establish one decision and memory path for the stream experiment, including conflicting evidence and withdrawal.
- [x] Give records stable identities, version the rule catalog and reject stale decisions after restart.
- [x] Verify that a reader can explain a withdrawn decision without treating it as current.
- [x] Exercise all current [profile commands](tests/profile_contract.py) through the same Origin checks and test [concurrent and interrupted writes](tests/profile_atomic.py).
- [x] [Combine named rules](tests/affine_parity.py) and [test selective corrections across restarts](tests/profile_domains.py), including shared evidence, a withheld intermediate answer and reusable lessons.
- [x] Reject a plan redirected to a different input that happens to produce the same answer. Keep unrelated plans executable after a correction.
- [x] [Separate support for answers, lessons and actions](tests/profile_support.py). Bind follow-up questions and renewals to the original inputs across restarts.
- [x] [Compare explanations with exhaustive rule and evidence checks](tests/reasoning_oracle.py). Test probes, restored evidence, mixed catalogs and repeated renewals at full capacity.
- [x] [Discover ordered procedures](tests/discovery_oracle.py) inside the same decision program. [Check the saved evidence](tests/profile_discovery.py), block plans after new lessons or corrections and reject [invalid receipts](tests/discovery_wire.py).
- [x] Reuse [nested procedures](tests/recursive_oracle.py), follow the evidence through shared ancestors and check [questions about earlier decisions](tests/profile_recursive.py) after a restart.
- [x] [Learn repeating patterns](tests/cycle_oracle.py) from measured values, choose a missing observation and transfer the pattern into discovery.
- [x] [Choose skills and infer switching points](tests/induction_oracle.py), [challenge a simple rule](tests/induction_trials.py) and [retire its dependent plans](tests/profile_induction.py) when a new measurement overturns it.
- [x] [Learn exceptions and combine selectors](tests/invention_oracle.py), [compare searches with and without a learned relationship](tests/invention_trials.py) and [verify the same evidence through restarts](tests/profile_invention.py).
- [x] [Synthesize conditional searches](docs/search.md), [test the cost of misleading experience](tests/profile_strategy.py) and [check the limits of the search](tests/strategy_limits.py).
- [x] [Compare search strategies using earlier lessons](docs/assessment.md), [check the effect on fresh tasks](tests/assessment_trials.py) and [rebuild the scores after a withdrawal](tests/profile_assessment.py).
- [x] [Learn criteria for changing a search](docs/revision.md), [test new strategies on separate cases](tests/revision_trials.py), [retire failed proposals](tests/profile_revision.py) and [check long dependencies at the journal limit](tests/revision_limits.py).
- [x] [Compare ways to train a strategy](docs/evolution.md), [reuse the previous strategy’s errors](tests/evolution_trials.py), [keep fragile gains provisional](tests/profile_evolution.py) and [measure the next unseen case](tools/replay_evolution.py).
- [x] [Learn the value of changing a first question](docs/utility.md), [check new combinations of clues](tests/utility_trials.py), [reject forged formulas](tests/utility_wire.py) and [revisit a decision after withdrawal](tests/profile_utility.py).
- [x] [Learn a representation and a binary operation together](docs/representation.md), [test unseen combinations and incomplete evidence](tests/representation_limits.py), [verify each decision](tests/representation_wire.py) and [rebuild the operation after a withdrawal](tests/profile_representation.py).
- [x] [Use contradictions to infer how many inputs a rule needs](docs/boundary.md), [derive consistency checks](tests/boundary_trials.py), [reject overfitting](tests/boundary_wire.py) and [recompute after a correction](tests/profile_boundary.py).
- [x] [Learn a finite algebra when the previous inputs lose information](docs/language.md), [prove how much history the model needs](tests/language_memory.py) and [check its proposed experiments against hidden processes](tools/replay_language.py).
- [x] [Learn a reusable instruction on maps](docs/constructor.md), [feed its output back into it](tests/constructor_build.py), [test transfer](tools/replay_constructor.py) and [recover switching instructions through one-bit experiments](tools/replay_control.py).
- [x] [Unify six discovery steps in a single study](docs/study.md), [compare provisional explanations using ordinary measurements](tests/study_probe.py), [check corrections across restarts](tests/profile_study.py) and [measure each change against simpler searches](tools/replay_study.py).
- [x] [Detect a limitation of recent history](tests/profile_rewrite.py), [infer recursive substitutions](cj/rewrite.py), [transfer a pattern across disjoint vocabularies](tests/profile_transfer.py) and [test where the transfer breaks](tools/replay_rewrite.py).
- [x] [Identify equivalent roles across unequal alphabets](cj/correspondence.py), [split a disproved relationship](cj/relation_repair.py), [test each change on fresh evidence](tests/relation.py) and [recheck support across restarts](tests/profile_relation.py).
- [x] [Separate hidden states](cj/framework.py), [infer two coordinates from a single signal](cj/factor.py), [derive an equivalent rule](cj/equations.py) and [test revisions and disagreement across methods](tests/inquiry.py).
- [x] [Check every profile command](tests/profile_contract.py) through the same [executable decision](cj/kernel.py), [replay new receipts alongside legacy events](cj/store.py), [veto conflicting uses](tests/decision_conflict.py) and [reuse a discovered coordinate to order questions](tests/profile_practice.py).
- [ ] Stay in Phase 1. Learn when to narrow the search, invent decompositions beyond the current two-coordinate limit and detect unreliable forecasts before a long rollout. Improve the selection of ranking criteria under distribution changes and measure the cost of getting each answer. Predict what a strategy will cost as the search changes after each reply, including the work needed to save a solution. Test whether CJ can discover which signals and mathematical operations to combine, and how to select compatible skills by meaning and units.

### How to keep the project honest

Run `./origin.sh test` from a clean checkout. Include a successful case and a counterexample with each capability. Report failures, cost and remaining limitations. Keep untested ideas labeled as proposals. Update this page when a milestone has an executable check. The [architecture notes](docs/architecture.md) explain the design decisions, and the [research plan](docs/experiments.md) defines the controls and transfer tests.

The long-term aim is for CJ to discover a useful principle in one setting, explain when it applies, encode it in Origin and use it to solve a problem we never showed him.
