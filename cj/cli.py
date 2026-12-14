"""CJ's profile interface. Origin evaluates every history and proposed use."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
import sys

if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cj import engine, store


QUESTION = "Will the cube float?"
HELP = """Start with ./cj.sh PATH init. Give each later change a unique --op KEY.

Read a profile
  status | history | topics
  ask                        Will the cube float?
  ask NAME X                 Evaluate a named relationship
  ask OUTER/INNER X          Evaluate INNER first, then OUTER
  ask "What is cost(units(4))?" --reply
  ask ID                     Recheck the saved question and explain the evidence
  ask "What about PROFILE:N?" --reply
  recall ID | explain ID     Check permissions, supporting evidence and any challenge
  simulate ID                Preview an authorized action without taking it
  probe ID EVIDENCE_ID       Recheck a prediction with one active report omitted

Append an event
  observe OBJECT OUTCOME | withdraw ID | catalog VERSION | recover
  catalog NAME VERSION       Choose v1 (affine), v2 (also curves) or v3 (discovery)
  teach NAME X Y             Record an example, such as teach pack 2 5
  trace NAME X Y             Record an observed first step for a v3 relationship
  correct ID RESULT          Replace one active result with Y, floats or sinks
  predict [NAME X]           Save the cube or a named prediction
  renew ID                   Reissue a continuously supported prediction
  learn ID | apply ID [X]    Save a lesson or reuse it at an optional new input
  plan ID | execute ID | act ID

Use 1 to 8 lowercase letters per name. The name cube is reserved.
Inputs and trace results range from 0 to 999. Final observations range
from 0 to 9999. Use PROFILE:N for each event ID.
See docs/memory.md and docs/discovery.md for examples, evidence and limits."""


def parse(argv):
    parser = argparse.ArgumentParser(
        prog="cj.sh", allow_abbrev=False,
        description="CJ’s persistent observations, lessons and decisions.",
        formatter_class=argparse.RawDescriptionHelpFormatter, epilog=HELP)
    parser.add_argument("path", type=Path, metavar="PATH")
    parser.add_argument("action", choices=store.COMMANDS, metavar="COMMAND")
    parser.add_argument("args", nargs="*", metavar="ARG")
    parser.add_argument("--op", metavar="KEY", action="append", help="operation ID for an append or retry")
    parser.add_argument("--at", action="append", help="require the specified PROFILE:REVISION")
    parser.add_argument("--native", action="store_true", help="run native Origin first, then check Fabric")
    parser.add_argument("--reply", action="store_true", help="print only the reply to an ask command")
    req = parser.parse_args(argv)
    if req.reply and req.action != "ask":
        parser.error("--reply is only available for ask")
    for name in ("op", "at"):
        values = getattr(req, name)
        if values:
            if len(values) != 1:
                parser.error(f"specify --{name} only once")
            setattr(req, name, values[0])
    if req.action == "ask":
        # Translate only these fixed forms. All arguments still go through
        # the normal subject, input, evidence and permission checks.
        text = " ".join(req.args)
        single = re.fullmatch(r"What is ([a-z]{1,8})\(([0-9]+)\)\?", text)
        pair = re.fullmatch(r"What is ([a-z]{1,8})\(([a-z]{1,8})\(([0-9]+)\)\)\?", text)
        followup = re.fullmatch(r"What about (\S+)\?", text)
        if text == QUESTION:
            req.args = []
        elif single:
            req.args = list(single.groups())
        elif pair:
            req.args = [pair[1] + "/" + pair[2], pair[3]]
        elif followup:
            req.args = [followup[1]]
    return req


def explain(events, prediction, change_ids):
    # Origin supplies the indices of the changes that retired this decision.
    withdrawn = {}
    changes = []
    revisions = []
    for n in change_ids:
        event = events[n - 1]
        proof = event["state"]
        changes.append(event["id"])
        revision = dict(id=event["id"], command=event["command"])
        if "subject" in proof:
            revision.update(subject=proof["subject"], input=proof["input"])
        # A recovery's cube verdict has no bearing on a numeric answer.
        if event["command"] != "recover" or "subject" not in prediction["state"]:
            revision["verdict"] = proof["verdict"]
        revisions.append(revision)
        if event["command"].startswith(("withdraw ", "correct ")):
            withdrawn[int(event["command"].split()[1])] = event["id"]
    deps = []
    for n in prediction["state"]["active"]:
        source = events[n - 1]
        dependency = dict(id=source["id"], command=source["command"], withdrawn_by=withdrawn.get(n))
        # Preserve the observation's original name and input or stream object
        # even when the evidence at prediction time was a later correction.
        chain = []
        while source["command"].startswith("correct "):
            source = events[int(source["command"].split()[1]) - 1]
            chain.append(dict(id=source["id"], command=source["command"]))
        if chain:
            dependency["source_chain"] = chain
        deps.append(dependency)
    # Follow renewals and applied lessons back to the first prediction.
    # Origin already checked each edge and its strictly decreasing event ID.
    lineage = []
    source = prediction
    while source["command"].split()[0] != "predict":
        source = events[int(source["command"].split()[1]) - 1]
        lineage.append(source["id"])
    return dict(dependencies=deps, changes=changes, revisions=revisions, lineage=lineage)


def sources(events, state):
    # Follow the exact lesson IDs Origin considered, including lessons whose
    # pairings were ruled out. Use evidence from the corresponding receipt.
    scope = {n for stage in state.get("stages", []) for n in stage.get("scope", [])}
    result = []
    for n in sorted(scope):
        lesson = events[n - 1]
        proof = lesson["state"]
        result.append(dict(id=lesson["id"], name=proof["subject"],
                           evidence=[events[i - 1]["id"] for i in proof["active"]]))
    return result


def topics(events, cube):
    # Use the last verified evidence list for each topic. A prediction alone
    # does not introduce a new topic into the evidence index.
    active = {"cube": cube["active"]}
    for event in events:
        proof = event["state"]
        if "subject" in proof and event["command"].startswith(("teach ", "trace ", "correct ", "withdraw ")):
            active[proof["subject"]] = proof["active"]
    return {subject: [events[i - 1]["id"] for i in ids] for subject, ids in active.items()}


def selected_pair(stage):
    # A single surviving pair can still compete with direct formulas.
    if not stage["rules"] and len(stage.get("pairs", [])) == 1:
        return stage["pairs"][0]
    return None


def numeric_reply(state, events):
    question = f'{state["subject"]} {state["input"]}'
    answer = state["value"] if state["answer"] else None
    # The next stage's recorded input is the intermediate result. Never
    # recompute it on the host or invent a value for a withheld stage.
    stages = state["stages"]
    steps = [f'{a["name"]}({a["input"]}) gives {b["input"]}.'
             for a, b in zip(stages, stages[1:])]
    stage = stages[-1]
    name = stage["name"]
    if answer is not None:
        reply = f'{name}({stage["input"]}) gives {answer}.'
        if not state["act"]:
            reply += " Several explanations agree on this answer. CJ cannot act or save a lesson yet."
    else:
        reply = {
            "missing": f"There are no active examples for {name}.",
            "conflict": f"No rule fits all active examples for {name}.",
            "disputed": f'The surviving rules for {name} disagree at {stage["input"]}.',
            "range": f"The result of {name} falls outside the next input range of 0 to 999.",
            "limit": (f"The search for {name} exceeds the limit of {engine.DISCOVERY_LIMIT} "
                      "source lessons. CJ cannot answer."),
        }[state["verdict"]]
        if state["verdict"] == "missing" and "scope" in stage:
            reply = f"There are no active observations of the final result for {name}."
        if state["verdict"] == "range" and any(p["value"] is None for p in stage.get("pairs", [])):
            reply = f"A first step for {name} falls outside the next input range of 0 to 999."
    # Surface the discovered order only when the stage has one explanation.
    # All values come from the receipt, including the first step.
    for part in stages:
        pair = selected_pair(part)
        if pair:
            first = events[pair["first"] - 1]["state"]["subject"]
            second = events[pair["second"] - 1]["state"]["subject"]
            reply += f' For {part["name"]}, {first}({part["input"]}) gives {pair["intermediate"]}.'
            if pair["value"] is not None:
                reply += f' Then {second}({pair["intermediate"]}) gives {pair["value"]}.'
    return dict(question=question, answer=answer, reply=" ".join([*steps, reply]))


def question_reply(state, events):
    if "subject" in state:
        return numeric_reply(state, events)
    answer = state["verdict"] if state["answer"] else None
    if answer:
        reply = f"The cube {answer}."
    elif state["verdict"] == "disputed":
        reply = "The surviving rules disagree about the cube."
    else:
        reply = "No rule in the catalog fits all active reports."
    return dict(question=QUESTION, answer=answer, reply=reply)


def plain_reply(result):
    reply = result["reply"]
    challenge = result.get("challenge")
    if challenge and engine.DISCOVERY in result["state"]["catalog"]:
        step = "first step" if challenge.get("kind") == "first" else "final result"
        a, b = challenge["outputs"]
        reply += (f' To test the alternatives, observe the {step} of '
                  f'{challenge["name"]}({challenge["input"]}). The predictions include {a} and {b}.')
    if result.get("freshness") != "stale":
        return reply
    # Plain text omits the structured audit. Surface staleness even if the
    # final value happens to agree after a changed intermediate result.
    notice = "The saved prediction is stale."
    original = result["event"]["state"].get("stages", [])
    current = result["state"].get("stages", [])
    if len(original) == len(current) == 2 and original[1]["input"] != current[1]["input"]:
        notice += (f' The input to {current[1]["name"]} changed from {original[1]["input"]}'
                   f' to {current[1]["input"]}.')
    for old, new in zip(original, current):
        before, after = selected_pair(old), selected_pair(new)
        if (before and after and old["input"] == new["input"]
                and before["intermediate"] != after["intermediate"]):
            notice += (f' The first step of {new["name"]}({new["input"]}) changed from '
                       f'{before["intermediate"]} to {after["intermediate"]}.')
    return f"{notice} Now {reply[0].lower()}{reply[1:]}"


def read_view(action, view):
    events, state = view.events, view.state
    if action == "history":
        return dict(events=events)
    if action == "topics":
        return dict(topics=topics(events, state))
    if action == "status":
        return {name: [events[i - 1]["id"] for i in ids]
                for name, ids in view.details.items()}
    if action == "ask" and view.number is None:
        return question_reply(state, events)

    event = events[view.number - 1]
    if action == "probe":
        return dict(event=event, omitted=events[view.omitted - 1]["id"], without=view.details)
    if action == "simulate":
        # A private preview is only returned if Origin authorized the action.
        prediction = view.details.get("value", view.details["verdict"])
        preview = dict(prediction=prediction, ticks=view.details["ticks"])
        return dict(event=event, preview=preview)
    # Origin audits the original permissions and selects supporting evidence
    # for the current answer. Qualify both sets of references in this profile.
    audit = view.details
    result = dict(event=event, freshness=audit["freshness"], usable=audit["usable"],
                  permissions=audit["permissions"], challenge=audit["challenge"],
                  lost={key: events[n - 1]["id"] if n is not None else None
                        for key, n in audit["lost"].items()},
                  support={key: [events[n - 1]["id"] for n in ids]
                           for key, ids in audit["support"].items()})
    if action in ("explain", "ask"):
        result.update(explain(events, event, audit["changes"]))
        if any(engine.DISCOVERY in s["catalog"] for s in (event["state"], state)):
            result.update(sources=sources(events, event["state"]), current_sources=sources(events, state))
    if action == "ask":
        result.update(question_reply(state, events))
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
        request = parse(argv)
        result = execute(request)
        print(plain_reply(result) if request.reply else json.dumps(result, sort_keys=True, separators=(",", ":")))
    except (OSError, ValueError) as error:
        print(f"cj: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
