"""CJ's profile interface. Origin evaluates every history and proposed use."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cj import store


QUESTION = "Will the cube float?"


def parse(argv):
    parser = argparse.ArgumentParser(
        prog="cj.sh", allow_abbrev=False,
        description="CJ at the stream. Create a profile with PATH init.",
        epilog="See docs/memory.md for commands, evidence and limits.")
    parser.add_argument("path", type=Path, metavar="PATH")
    parser.add_argument("action", choices=store.COMMANDS)
    parser.add_argument("args", nargs="*", metavar="ARG")
    parser.add_argument("--op", action="append", help="unique operation ID required for every append")
    parser.add_argument("--at", action="append", help="require the specified PROFILE:REVISION")
    parser.add_argument("--native", action="store_true", help="run native Origin first, then check Fabric")
    req = parser.parse_args(argv)
    for name in ("op", "at"):
        values = getattr(req, name)
        if values:
            if len(values) != 1:
                parser.error(f"specify --{name} only once")
            setattr(req, name, values[0])
    if req.action == "ask" and " ".join(req.args) == QUESTION:
        req.args = []
    return req


def explain(events, prediction, number):
    withdrawn = {}
    changes = []
    revisions = []
    for n, event in enumerate(events[number:], number + 1):
        if event["state"]["generation"] == n:
            changes.append(event["id"])
            revisions.append(dict(id=event["id"], command=event["command"],
                                  verdict=event["state"]["verdict"]))
        if event["command"].startswith("withdraw "):
            withdrawn[int(event["command"].split()[1])] = event["id"]
    deps = []
    for n in prediction["state"]["active"]:
        source = events[n - 1]
        deps.append(dict(id=source["id"], command=source["command"], withdrawn_by=withdrawn.get(n)))
    # Follow saved lessons back to their decisions. Origin has already checked
    # every edge, including its type and strictly decreasing event number.
    lineage = []
    source = prediction
    while source["command"] != "predict":
        source = events[int(source["command"].split()[1]) - 1]
        lineage.append(source["id"])
    return dict(dependencies=deps, changes=changes, revisions=revisions, lineage=lineage)


def read_view(action, view):
    events, state = view.events, view.state
    if action == "history":
        return dict(events=events)
    if action == "status":
        return {name: [events[i - 1]["id"] for i in ids]
                for name, ids in view.details.items()}
    if action == "ask":
        answer = state["verdict"] if state["answer"] else None
        if answer:
            reply = f"The cube {answer}."
        elif state["verdict"] == "disputed":
            reply = "The surviving rules disagree about the cube."
        else:
            reply = "No rule in the catalog fits all active reports."
        return dict(question=QUESTION, answer=answer, reply=reply)

    event = events[view.number - 1]
    if action == "simulate":
        # A private preview is only returned if Origin authorized the action.
        preview = dict(prediction=view.details["verdict"], ticks=view.details["ticks"])
        return dict(event=event, preview=preview)
    result = dict(event=event, **view.details)
    if action == "explain":
        result.update(explain(events, event, view.number))
    return result


def execute(req):
    view = store.resolve(req.path, req.action, req.args, op=req.op, at=req.at, native=req.native)
    revision = len(view.events)
    result = dict(profile=view.profile, revision=revision, snapshot=f"{view.profile}:{revision}",
                  state=view.state)
    if view.receipt is not None:
        result.update(event=view.receipt, duplicate=view.duplicate)
    elif req.action != "init":
        result.update(read_view(req.action, view))
    return result


def main(argv=None):
    try:
        result = execute(parse(argv))
        print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    except (OSError, ValueError) as error:
        print(f"cj: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
