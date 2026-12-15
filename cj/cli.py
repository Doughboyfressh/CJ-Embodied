"""Small command surface for inspecting, teaching and living one life."""

import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

if __package__ in ("", None):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cj import experience, terra, view
from cj.life import Session


def export(path, frames):
    page = view.render(frames)
    with Path(path).open("x", encoding="utf-8") as dest:
        dest.write(page)
    return dict(file=str(path), moves=len(frames))


def run(session, limit):
    if not 1 <= limit <= 256:
        raise ValueError("Use a limit between 1 and 256 steps")
    life = session.read()
    frames = []
    revision = life.revision
    senses = terra.sense(life.world)
    start = senses["energy"]
    reason = "Step limit reached."
    for _ in range(limit):
        if senses["placed"]:
            break
        event = session.commit(dict(kind="move", action=None, word=None), expected=revision)
        revision = event["seq"]
        frame = event["result"]
        frames.append(frame)
        senses = frame["after"]
    if senses["placed"]:
        reason = "Parcel delivered."
    return dict(moves=len(frames), revision=revision, placed=bool(senses["placed"]), reason=reason,
                energy_change=senses["energy"] - start, probes=sum(f["probes"] for f in frames),
                predicted=sum(len(f["predicted"]) for f in frames),
                errors=sum(len(f["errors"]) for f in frames))


def demo(args):
    with TemporaryDirectory() as directory:
        path = Path(directory) / "life.json"
        session = Session(path)
        session.commit(dict(kind="birth", seed=28, wiring=args.wiring))
        cold = run(session, 48)
        session = Session(path)
        session.commit(dict(kind="scene", seed=28))
        repeat = run(session, 48)
        session = Session(path)
        session.commit(dict(kind="scene", seed=6))
        transfer = run(session, 48)
        life = Session(path).read()
        result = dict(cold=cold, repeat=repeat, transfer=transfer,
                      review=life.decide()["review"], replayed=life.revision)
        if args.html is not None:
            result["replay"] = export(args.html, life.frames)
        return result


def parse(argv):
    if argv and argv[0] == "demo":
        parser = argparse.ArgumentParser(prog="cj.sh demo")
        parser.add_argument("--html", help="Write the replay to a new HTML file")
        parser.add_argument("--wiring", default="abcd")
        parser.set_defaults(command="demo")
        return parser.parse_args(argv[1:])
    parser = argparse.ArgumentParser(prog="cj.sh", description="Run './cj.sh demo' for a complete experiment.")
    parser.add_argument("path", help="Local journal in a trusted directory")
    commands = parser.add_subparsers(dest="command", required=True)

    def write(name, description):
        p = commands.add_parser(name, help=description)
        p.add_argument("--op", help="An idempotency key unique to this request")
        p.add_argument("--at", type=int, help="Require this journal revision")
        return p

    birth = write("init", "Start a new life")
    birth.add_argument("--seed", type=int, default=28)
    birth.add_argument("--wiring", default="abcd")
    write("scene", "Reset the scene and body, retaining experience").add_argument("--seed", type=int, required=True)
    write("step", "Act once or demonstrate a control").add_argument("action", nargs="?", choices=terra.ACTIONS)
    label = write("label", "Name a demonstrated movement")
    label.add_argument("ref", type=int)
    label.add_argument("word")
    write("do", "Act on a grounded word").add_argument("word")
    write("import", "Read active measurements from a legacy profile").add_argument("profile")
    for name in ("forget", "restore"):
        write(name, f"{name.title()} evidence").add_argument("ref", type=int)
    commands.add_parser("run", help="Act until delivery or the limit").add_argument("--limit", type=int, default=48)
    commands.add_parser("ask", help="Show the next decision without acting")
    commands.add_parser("imagine", help="Predict a control without acting").add_argument("action", choices=terra.ACTIONS)
    commands.add_parser("why", help="Show historical reasons, evidence and effects").add_argument("ref", type=int)
    commands.add_parser("status", help="Verify, replay and inspect the current body")
    commands.add_parser("watch", help="Write an offline replay to a new file").add_argument("html")
    for prediction in (
        commands.add_parser("predict", help="Predict from active measurements"),
        commands.add_parser("anticipate", help="Preview the movement labeled name=value for a forecast"),
        write("follow", "Perform the movement labeled name=value for a forecast"),
    ):
        prediction.add_argument("name")
        prediction.add_argument("x", type=int, nargs="?")
        prediction.add_argument("--source", help="Transfer an independently tested feature selection")
    return parser.parse_args(argv)


def execute(args):
    k = args.command
    if k == "demo":
        return demo(args)
    session = Session(args.path)
    if k == "run":
        return run(session, args.limit)
    if hasattr(args, "op"):
        if k == "init":
            request = dict(kind="birth", seed=args.seed, wiring=args.wiring)
        elif k == "scene":
            request = dict(kind="scene", seed=args.seed)
        elif k in ("step", "do"):
            request = dict(kind="move", action=getattr(args, "action", None), word=getattr(args, "word", None))
        elif k == "label":
            request = dict(kind=k, word=args.word, ref=args.ref)
        elif k == "import":
            request = dict(kind=k, subjects=experience.legacy(args.profile))
        elif k == "follow":
            request = dict(kind=k, name=args.name, x=args.x, source=args.source)
        else:
            request = dict(kind=k, ref=args.ref)
        return session.commit(request, op=args.op, expected=args.at)
    life = session.read()
    if k == "status":
        return life.status()
    if k == "watch":
        return export(args.html, life.frames)
    if k == "why":
        for f in life.frames:
            if f["seq"] == args.ref:
                return dict(f, withdrawn=sorted(set(f["evidence"] + [args.ref]) & life.withdrawn))
        raise ValueError("Expected a movement reference")
    if k == "predict":
        return life.forecast(args.name, args.x, args.source)
    if k == "anticipate":
        return life.anticipate(args.name, args.x, args.source)
    return life.decide(action=getattr(args, "action", None))


if __name__ == "__main__":
    try:
        print(json.dumps(execute(parse(sys.argv[1:])), sort_keys=True))
    except (ValueError, OSError) as exc:
        sys.exit(f"CJ: {exc}")
