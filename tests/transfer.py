"""Frozen one-sample scores and a separate two-sample diagnostic.

A hit requires sampling at the *first* positive tick. A later positive
reading alone is insufficient. Fixed schedules make no onset forecasts.
Energy counts idle + sample tick + two actions. Training is charged once
across six separate lives. Every scene reports its own evaluation costs.
The paired diagnostic reuses the trained sample and pays for a second
trial. Neither reading enters CJ's history or repairs the original score.
"""

import argparse
import json
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cj import runtime
from cj.life import State, trial

GRIPS = ((1, 1, 0), (4, 1, 0), (1, 4, 0), (1, 1, 4)) * 3
HELD_OUT = ((2, 2), (2, 3), (3, 4), (4, 4))
IDLE = 2


def measure(scene, bias, x, y, tick, first, backend):
    packet = bytes((scene, bias, x, y, IDLE, tick))
    reading, cost = runtime.run("terra", packet, backend=backend)
    if reading != (tick >= first) or cost != IDLE + tick + 2:
        raise ValueError("Terra disagrees with independent scorer")
    return reading, cost


def score(report, choices, samples, first):
    hits = {}
    for policy, choice in choices.items():
        tick = choice["tick"]
        reading, cost = samples[policy]
        hits[policy] = tick == first and reading == 1
        row = report.setdefault(policy, dict(hits=0, positive_samples=0, energy=0))
        row["hits"] += hits[policy]
        row["positive_samples"] += reading
        row["energy"] += cost
        if "onset" in choice:
            bounds = choice["onset"]
            unresolved = bounds is None or bounds[0] != bounds[1]
            row["unresolved"] = row.get("unresolved", 0) + unresolved
            row["wrong_onset"] = row.get("wrong_onset", 0) + int(
                not unresolved and bounds[0] != first)
    report["cases"] += 1
    report["gained_vs_cold"] += hits["trained"] and not hits["cold"]
    report["lost_vs_cold"] += hits["cold"] and not hits["trained"]


def diagnose(pair, normal, probe, sample, earlier):
    # A later positive sample alone cannot distinguish "on time" from "early".
    if (probe["tick"] != normal["tick"] - 1 or
            (probe["prediction"], normal["prediction"]) != (0, 1)):
        raise ValueError("Expected a pair of predictions bracketing the onset")
    agrees = earlier[0] == probe["prediction"] and sample[0] == normal["prediction"]
    pair["compatible" if agrees else "contradicted"] += 1
    pair["energy"] += sample[1] + earlier[1]


def evaluate(backend="fabric"):
    names = ("lamp", "instant", "broken", "bypass")
    scenes = {name: dict(cases=0, gained_vs_cold=0, lost_vs_cold=0) for name in names}
    paired = {name: dict(compatible=0, contradicted=0, energy=0) for name in names}
    training = dict(grip_samples=0, energy=0)
    for bias in range(6):
        trained, cold = State(backend=backend), State(backend=backend)
        for x, y, idle in GRIPS:
            result = trained.apply(trial("grip", x, y, idle, bias=bias))
            training["grip_samples"] += 1
            training["energy"] += result["cost"]
        for x, y in HELD_OUT:
            # The same frozen decisions face all four worlds, including the
            # controls on which prior experience may make things worse.
            choices = dict(trained=trained.decide(x, y, IDLE), cold=cold.decide(x, y, IDLE),
                           fixed_1=dict(tick=1), fixed_14=dict(tick=14))
            probe = trained.decide(x, y, IDLE, probe=True)
            # Scoring key stays outside CJ. Tick 15 means dark through tick 14.
            onsets = (x + y + bias, 1, 15, x + bias)
            for scene, (name, first) in enumerate(zip(names, onsets), 1):
                samples = {k: measure(scene, bias, x, y, v["tick"], first, backend)
                           for k, v in choices.items()}
                score(scenes[name], choices, samples, first)
                earlier = measure(scene, bias, x, y, probe["tick"], first, backend)
                diagnose(paired[name], choices["trained"], probe, samples["trained"], earlier)
    return dict(samples_per_policy_per_case=1, training=training, scenes=scenes,
                paired=dict(samples_per_case=2, scenes=paired))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=("fabric", "native", "check"), default="fabric")
    print(json.dumps(evaluate(parser.parse_args().backend), indent=2))
