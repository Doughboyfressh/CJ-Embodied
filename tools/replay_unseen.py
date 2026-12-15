"""Freeze unlabelled continuations before scoring any of the hidden values."""

import argparse
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cj import cli, engine, learning, store


def review(prefix):
    """Use an isolated profile per problem. Case IDs are unavailable to CJ."""
    if len(prefix) != 96 or any(type(x) is not int or not 0 <= x <= 9999 for x in prefix):
        raise ValueError("Expected 96 measurements")
    with TemporaryDirectory() as directory:
        path = Path(directory) / "memory.json"
        profile = cli.execute(cli.parse([str(path), "init"]))["profile"]
        commands = [f"teach signal {i} {y}" for i, y in enumerate(prefix)]
        proofs = engine.run(commands)
        events = [dict(id=f"{profile}:{i}", op=str(i), command=command, at=None, state=proofs[i])
                  for i, command in enumerate(commands, 1)]
        path.write_bytes(store._encode(dict(profile=profile, events=events)))
        return cli.execute(cli.parse([str(path), "study", "signal"]))["study"]


def agree(paths):
    """Stop at the first disagreement or undefined prediction. Never refit."""
    result = []
    for column in zip(*paths):
        if len(set(column)) > 1:
            break
        result.append(column[0])
    return result


def forecast(prefix):
    record = review(prefix)
    paths = {key: learning.rollout(key, record[key], prefix, 32)
             for key in record["decision"]["support"]}
    joint = agree(paths.values())
    if (joint[0] if joint else None) != record["decision"]["value"]:
        raise ValueError("Rollout does not match the live decision")
    return dict(support=list(paths), prior=agree([v for k, v in paths.items() if k != "framework"]),
                framework=paths.get("framework", []), joint=joint)


def score(predictions, keys):
    if predictions.keys() != keys.keys() or any(len(y) != 32 for y in keys.values()):
        raise ValueError("Case IDs or answer lengths disagree")
    for arm in ("prior", "framework", "joint"):
        exact, wrong, partial, withheld = [], [], [], []
        for case, truth in sorted(keys.items()):
            path = predictions[case][arm]
            if not path:
                withheld.append(case)
            elif path != truth[:len(path)]:
                wrong.append(case)
            elif len(path) != 32:
                partial.append(case)
            else:
                exact.append(case)
        print(arm, json.dumps(dict(exact=exact, wrong=wrong, partial=partial, withheld=withheld)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("freeze", "score"))
    parser.add_argument("inputs", type=Path)
    parser.add_argument("predictions", type=Path)
    args = parser.parse_args()
    data = json.loads(args.inputs.read_bytes())
    if args.mode == "freeze":
        frozen = {key: forecast(prefix) for key, prefix in sorted(data.items())}
        with args.predictions.open("x", encoding="ascii") as f:
            json.dump(frozen, f, sort_keys=True, separators=(",", ":"))
        print(hashlib.sha256(args.predictions.read_bytes()).hexdigest())
    else:
        score(json.loads(args.predictions.read_bytes()), data)


if __name__ == "__main__":
    main()
