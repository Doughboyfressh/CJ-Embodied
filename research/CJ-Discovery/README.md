# When should a new memory make CJ less certain?

A read-only Phase 1 experiment for [CJ Universe at 68eb594](https://github.com/Doughboyfressh/CJ-Universe/tree/68eb5946d3079c5116e12952e21a58785a5e7c32).

## Reproduce the experiment

Start with a trusted checkout at the linked revision, Linux, Python 3.9 or later,
a POSIX shell and a C11 compiler. Extract this archive. From the directory
containing this file, run the following command with your checkout path.

```sh
python3 run.py /path/to/CJ-Universe
```

The runner checks the Axiom source fingerprint, constructs a temporary Origin
program and compiles it to native code and Fabric. The checkout's normal build
tools can populate the build directory. The experiment uses synthetic journals
and leaves the source and user profiles untouched. The console output from a
successful run is in results.txt.

## What the fixtures show

1. The released program fits a single permitted formula to two observations and
   permits a plan for 114. Learning two other skills leaves that permission intact.
   The Origin probe tries the two possible orders of those skills and finds two
   more explanations predicting 84. A measurement at zero could distinguish
   both of them from the formula.
2. The synthetic observation at zero rejects the direct formula. The two orders
   agree at all 250 inputs where both intermediate results are valid. At input 1
   their first steps produce 3 and 4. This tells us which internal measurement
   would be informative if the operation has an observable first step.
3. The third fixture uses a different pair of skills. With input 2 still unmeasured,
   the candidates predict 17, 19 and 25. After adding an observation of 25, the
   remaining composition predicts 49 at the unseen input 3. Withdrawing the
   observation restores the disagreement.

## What to carry into Phase 1

Record the search scope alongside the evidence used for a decision. When a
new lesson enters that scope, check whether it produces an alternative that
changes the supported result or the permitted procedure. Retain history and
recheck affected plans before they run. For this to work at scale, restrict
composition by meaning, units, input types and allowed operations. Counting
equivalent programs as separate votes would create misleading confidence.

## Limits

This is a research probe. It compares direct formulas with ordered pairs of
at most two distinct, current, single-stage numeric lessons. It uses the
existing Origin evaluator and checks each candidate against active target
examples. It rejects a third eligible lesson. The illustrative tasks assume
compatible quantities. The intermediate probe is an experiment suggestion.
The runner never records it as an observation. No discovered program is
promoted to a lesson, granted permission to act, or written to a profile.

The fixtures test finite search and evidence changes. They cannot establish
the true physical mechanism or the accuracy of unrestricted discovery.
