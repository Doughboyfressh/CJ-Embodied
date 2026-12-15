#!/bin/sh
set -eu
unset FABRIC_FUEL FABRIC_STATS
work=$(mktemp -d build/test.XXXXXXXX)
trap 'rm -rf "$work"' EXIT
trap 'exit 1' HUP INT TERM

python3 tests/suite.py
python3 tests/fabric_images.py
python3 tests/fabric_compiler.py
python3 tests/stream_replay.py
python3 tests/decision_parity.py
python3 tests/affine_parity.py
python3 tests/profile_contract.py
python3 tests/profile_paths.py
python3 tests/profile_domains.py
python3 tests/profile_support.py
python3 tests/reasoning_oracle.py
python3 tests/discovery_wire.py
python3 tests/discovery_oracle.py
python3 tests/profile_discovery.py
python3 tests/recursive_wire.py
python3 tests/recursive_oracle.py
python3 tests/cycle_oracle.py
python3 tests/profile_recursive.py
python3 tests/induction_wire.py
python3 tests/induction_oracle.py
python3 tests/induction_trials.py
python3 tests/profile_induction.py
python3 tests/invention_wire.py
python3 tests/invention_oracle.py
python3 tests/invention_trials.py
python3 tests/profile_invention.py
python3 tests/strategy_wire.py
python3 tests/strategy_limits.py
python3 tests/strategy_trials.py
python3 tests/profile_strategy.py
python3 tests/assessment_wire.py
python3 tests/assessment_limits.py
python3 tests/assessment_trials.py
python3 tests/assessment_stream.py
python3 tests/profile_assessment.py
python3 tests/revision_wire.py
python3 tests/revision_limits.py
python3 tests/revision_trials.py
python3 tests/profile_revision.py
python3 tests/evolution_wire.py
python3 tests/evolution_limits.py
python3 tests/evolution_trials.py
python3 tests/profile_evolution.py
python3 tests/utility_wire.py
python3 tests/utility_limits.py
python3 tests/utility_trials.py
python3 tests/profile_utility.py
python3 tests/representation_wire.py
python3 tests/representation_limits.py
python3 tests/representation_trials.py
python3 tests/profile_representation.py
python3 tests/boundary_wire.py
python3 tests/boundary_limits.py
python3 tests/boundary_trials.py
python3 tests/profile_boundary.py
python3 tests/language_wire.py
python3 tests/language_limits.py
python3 tests/language_trials.py
python3 tests/language_memory.py
python3 tests/profile_language.py
python3 tests/constructor_wire.py
python3 tests/constructor_limits.py
python3 tests/constructor_trials.py
python3 tests/constructor_evidence.py
python3 tests/constructor_build.py
python3 tests/constructor_probe.py
python3 tests/constructor_control.py
python3 tests/profile_constructor.py
python3 tests/study_representation.py
python3 tests/study_primitives.py
python3 tests/study_criteria.py
python3 tests/study_experiment.py
python3 tests/study_search.py
python3 tests/study_probe.py
python3 tests/study_wire.py
python3 tests/study_origin.py
python3 tests/profile_study.py
python3 tests/rewrite.py
python3 tests/rewrite_wire.py
python3 tests/rewrite_origin.py
python3 tests/transfer.py
python3 tests/profile_rewrite.py
python3 tests/profile_transfer.py
python3 tests/correspondence.py
python3 tests/align_origin.py
python3 tests/contrast_origin.py
python3 tests/relation_repair.py
python3 tests/relation.py
python3 tests/profile_relation.py
python3 tests/framework_search.py
python3 tests/framework_origin.py
python3 tests/factor.py
python3 tests/factor_origin.py
python3 tests/inquiry.py
python3 tests/analogy.py
python3 tests/framework_trials.py
python3 tests/profile_learning.py
python3 tests/recipes.py
python3 tests/fold_origin.py
python3 tests/replay_program.py
python3 tests/practice.py
python3 tests/profile_practice.py
python3 tests/decision_conflict.py
python3 tests/tactics.py
python3 tests/profile_atomic.py
python3 tests/arithmetic.py
for src in examples/*.ori; do
    # Also compare independently translated seed examples against the fixtures.
    python3 origin/bootstrap/seed.py <"$src" >"$work/seed.c"
    "${CC:-cc}" -std=c11 -Iorigin/runtime "$work/seed.c" -o "$work/seed"
    "$work/seed" >"$work/seed.out"
    cmp "$work/seed.out" "${src%.ori}.out"
    ./origin.sh run "$src" >"$work/self.out"
    cmp "$work/self.out" "$work/seed.out"
    build/originc --fabric <"$src" >"$work/host.fab"
    build/fabric build/originc.fab --fabric <"$src" >"$work/guest.fab"
    cmp "$work/host.fab" "$work/guest.fab"
    build/fabric "$work/guest.fab" >"$work/guest.out"
    cmp "$work/self.out" "$work/guest.out"
    printf 'PASS %s (seed, native, guest compiler, Fabric, fixture)\n' "$src"
done

./origin.sh run examples/stream.ori --one-test >"$work/limited"
./origin.sh run-fabric examples/stream.ori --one-test >"$work/limited.fab.out"
cmp "$work/limited" "$work/limited.fab.out"
grep -q '^Withhold prediction' "$work/limited"
if grep -Eq '^(Predict |Observe .*cube)' "$work/limited"; then
    echo 'The limited experiment leaked a prediction or held-out outcome.' >&2
    exit 1
fi
echo 'PASS limited experiment withholds judgment'
python3 tests/guide.py
