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
MODEL_INTENTS = ("representation", "boundary", "language", "constructor")
REVIEW_INTENTS = ("evaluation", "revision", "evolution", "utility", *MODEL_INTENTS)
SEARCH_INTENTS = ("search", *REVIEW_INTENTS)
HELP = """Start with ./cj.sh PATH init. Give each later change a unique --op KEY.

Read a profile
  status | history | topics
  study NAME [--reply]       Discover a sequence rule from measurements beginning at input 0
  ask                        Will the cube float?
  ask NAME X                 Evaluate a named relationship
  ask OUTER/INNER X          Evaluate INNER first, then OUTER
  ask "What is cost(units(4))?" --reply
  ask "What is cost of units of 4?" --reply
  ask "Which lessons explain z of 3?" --reply
  ask "Which operator explains z of 5?" --reply
  ask ID                     Recheck the saved question and explain the evidence
  ask "What about PROFILE:N?" --reply
  ask "Why did you predict PROFILE:N?" --reply
  ask "How would you search for PROFILE:N?" --reply
  ask "How did you evaluate the search for PROFILE:N?" --reply
  ask "How did you revise the search for PROFILE:N?" --reply
  ask "How did you improve the search for PROFILE:N?" --reply
  ask "How did you invent the search for PROFILE:N?" --reply
  ask "How did you represent experience for PROFILE:N?" --reply
  ask "How did you change your learning limits for PROFILE:N?" --reply
  ask "How did you replace the math for PROFILE:N?" --reply
  ask "How did you invent a rule maker for PROFILE:N?" --reply
  ask "What would change without PROFILE:M for PROFILE:N?" --reply
  ask "Why did you predict 2401 for z of 3?" --reply
  ask "What would change without scale of 1 for z of 3?" --reply
  recall ID | explain ID     Check permissions, supporting evidence and any challenge
  simulate ID                Preview an authorized action without taking it
  probe ID EVIDENCE_ID       Recheck a prediction with one active report omitted

Append an event
  observe OBJECT OUTCOME | withdraw ID | catalog VERSION | recover
  catalog NAME VERSION       Choose v1 (affine), v2 (curves), v3 (discovery) or v4 (cycles)
  scope NAME saved           Pin the current saved lessons for v3 discovery
  scope NAME induce          Find a conditional rule among two to eight saved lessons (v3)
  scope NAME invent          Discover or reuse a selector among two to eight saved lessons (v3)
  scope NAME ID ID [ID [ID]] Pin two to four lessons in increasing ID order
  scope NAME auto            Return to automatic discovery with primitive lessons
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
New invent scopes record invent2 in the journal. Retrying an older
operation keeps the original search and receipt.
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
    parser.add_argument("--reply", action="store_true", help="print only the reply to ask or study")
    req = parser.parse_args(argv)
    if req.reply and req.action not in ("ask", "study"):
        parser.error("--reply is only available for ask or study")
    for name in ("op", "at"):
        values = getattr(req, name)
        if values:
            if len(values) != 1:
                parser.error(f"specify --{name} only once")
            setattr(req, name, values[0])
    req.intent = None
    req.lookup = None
    if req.action == "ask":
        # Translate only these fixed forms. All arguments still go through
        # the normal subject, input, evidence and permission checks.
        text = " ".join(req.args)
        single = re.fullmatch(r"What is ([a-z]{1,8})\(([0-9]+)\)\?", text)
        pair = re.fullmatch(r"What is ([a-z]{1,8})\(([a-z]{1,8})\(([0-9]+)\)\)\?", text)
        of = re.fullmatch(r"What is ([a-z]{1,8}) of (?:([a-z]{1,8}) of )?([0-9]+)\?", text)
        lessons = re.fullmatch(r"Which (?:lessons explain|operator explains) "
                               r"([a-z]{1,8}) of ([0-9]+)\?", text)
        followup = re.fullmatch(r"What about (\S+)\?", text)
        why = re.fullmatch(r"Why did you predict (\S+)\?", text)
        search = re.fullmatch(r"How would you search for (\S+)\?", text)
        review = re.fullmatch(r"How did you (evaluate|revise|improve|invent) the search for (\S+)\?", text)
        representation = re.fullmatch(r"How did you represent experience for (\S+)\?", text)
        boundary = re.fullmatch(r"How did you change your learning limits for (\S+)\?", text)
        language = re.fullmatch(r"How did you replace the math for (\S+)\?", text)
        constructor = re.fullmatch(r"How did you invent a rule maker for (\S+)\?", text)
        without = re.fullmatch(r"What would change without (\S+) for (\S+)\?", text)
        named_why = re.fullmatch(r"Why did you predict (-?[0-9]+) for ([a-z]{1,8}) of ([0-9]+)\?", text)
        named_without = re.fullmatch(r"What would change without ([a-z]{1,8}) of ([0-9]+) "
                                     r"for ([a-z]{1,8}) of ([0-9]+)\?", text)
        if text == QUESTION:
            req.args = []
        elif single:
            req.args = list(single.groups())
        elif pair:
            req.args = [pair[1] + "/" + pair[2], pair[3]]
        elif of:
            req.args = [of[1] + "/" + of[2] if of[2] else of[1], of[3]]
        elif lessons:
            req.args = list(lessons.groups())
        elif followup:
            req.args = [followup[1]]
        elif why:
            req.intent = "why"
            req.args = [why[1]]
        elif search:
            req.intent = "search"
            req.args = [search[1]]
        elif review:
            req.intent = {"evaluate": "evaluation", "revise": "revision",
                          "improve": "evolution", "invent": "utility"}[review[1]]
            req.args = [review[2]]
        elif representation:
            req.intent = "representation"
            req.args = [representation[1]]
        elif boundary:
            req.intent = "boundary"
            req.args = [boundary[1]]
        elif language:
            req.intent = "language"
            req.args = [language[1]]
        elif constructor:
            req.intent = "constructor"
            req.args = [constructor[1]]
        elif without:
            req.intent = "without"
            req.action = "probe"
            req.args = [without[2], without[1]]
        elif named_why:
            req.intent = "why"
            req.args = [named_why[2], named_why[3]]
            req.lookup = (named_why[1],)
        elif named_without:
            req.intent = "without"
            req.action = "probe"
            req.args = [named_without[3], named_without[4]]
            req.lookup = (named_without[1], named_without[2])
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


def sources(events, state, *, recursive=False):
    # Follow the exact lesson IDs Origin considered, including lessons whose
    # pairings were ruled out. Use evidence from the corresponding receipt.
    pending = [n for stage in state.get("stages", []) for n in stage.get("scope", [])]
    result = {}
    while pending:
        n = pending.pop()
        if n in result:
            continue
        lesson = events[n - 1]
        proof = lesson["state"]
        result[n] = dict(id=lesson["id"], name=proof["subject"],
                         evidence=[events[i - 1]["id"] for i in proof["active"]])
        if recursive:
            # Pairs use execution order, routes use region order, and
            # operators list the branches followed by the sources of their
            # tests. One lesson can contribute in more than one role.
            stage = proof["stages"][0]
            scope = stage.get("scope", [])
            pair = selected_pair(stage)
            order = [pair["first"], pair["second"]] if pair else []
            if stage.get("routes"):
                order = stage["routes"][0]["lessons"]
            if stage.get("operators"):
                op = stage["operators"][0]
                order = op["branches"] + op["tests"]
            result[n].update(scope=[events[i - 1]["id"] for i in scope],
                             steps=[events[i - 1]["id"] for i in order])
            pending.extend(scope)
    return [result[n] for n in sorted(result)]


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


def joined(items):
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def cycle_note(stage, argument):
    # Label the phase of a single complete rule. The predicted value is
    # always taken from Origin's receipt, including for nested lessons.
    rules = stage["rules"]
    if len(rules) != 1 or "cycle" not in rules[0]:
        return ""
    pattern = rules[0]["cycle"]
    if None in pattern:
        return ""
    return (f' The cycle for {stage["name"]} is {pattern}. '
            f'Input {argument} is at phase {argument % len(pattern)}, counting from 0.')


def lesson_result(name, argument, value):
    outcome = f"gives {value}" if value is not None else "requires an out-of-range intermediate input"
    return f"{name}({argument}) {outcome}"


def route_note(events, stage):
    # Describe only guaranteed regions. An unresolved cut leaves a gap
    # where either neighbor may apply. Origin supplied both possible values.
    def lesson(ref):
        return events[ref - 1]["state"]["subject"]

    x = stage["input"]
    lines = []
    for number, route in enumerate(stage["routes"], 1):
        names = [lesson(n) for n in route["lessons"]]
        cuts = route["cuts"]
        regions = []
        for i, name in enumerate(names):
            if not cuts:
                condition = "all inputs"
            elif i == 0:
                condition = f"x <= {cuts[0][0]}"
            elif i == len(cuts):
                condition = f"x > {cuts[-1][1]}"
            else:
                condition = f"{cuts[i - 1][1]} < x <= {cuts[i][0]}"
            support = " (only one observed input)" if route["thin"][i] else ""
            regions.append(f"{name} for {condition}{support}")
        prefix = "The rule" if len(stage["routes"]) == 1 else f"Alternative {number}"
        lines.append(f'{prefix} for {stage["name"]} uses {joined(regions)}.')
        for i, (lo, hi) in enumerate(cuts):
            if lo != hi:
                lines.append(f"The cut from {names[i]} to {names[i + 1]} could be any integer in [{lo}, {hi}].")
        outcomes = [lesson_result(lesson(ref), x, value)
                    for ref, value in zip(engine.selected(route, x), route["outputs"])]
        lines.append(f"Here {joined(outcomes)}.")
    return " ".join(lines)


def operator_note(events, stage):
    # Describe the relation encoded in the receipt. The selected lesson
    # and its result come from Origin, even for a test learned recursively.
    def lesson(ref):
        return events[ref - 1]["state"]["subject"]

    lines = []
    for i, op in enumerate(stage["operators"], 1):
        prefix = "The operator" if op["ready"] else "The proposed operator"
        if len(stage["operators"]) > 1:
            prefix = f"Alternative {i}"
        subject = f'{prefix} for {stage["name"]}'
        branches = [lesson(ref) for ref in op["branches"]]
        tests = [lesson(ref) for ref in op["tests"]]
        table = op["table"]
        if len(branches) == 1:
            lines.append(f"{subject} uses {branches[0]} for all inputs.")
        elif op["exceptions"]:
            inputs = joined([str(x) for x in op["exceptions"]])
            label = "the exception at input" if len(op["exceptions"]) == 1 else "the exceptions at inputs"
            lines.append(f"{subject} uses {branches[0]} by default "
                         f"and {branches[1]} for {label} {inputs}.")
        elif len(tests) == 1:
            lines.append(f"{subject} (truth table {table}) reuses the test from {tests[0]}. "
                         f"It uses {branches[0]} when {tests[0]} selects its first lesson "
                         f"and {branches[1]} otherwise.")
        else:
            p, q = tests
            condition = {2: f"only {q} switches", 4: f"only {p} switches",
                         6: "exactly one switches", 8: "both switch",
                         14: "at least one switches"}[table]
            lines.append(f"{subject} combines the tests from {p} and {q} (truth table {table}). "
                         f"It uses {branches[0]} by default and {branches[1]} when {condition}. "
                         "A source switches when it selects a lesson other than its first.")
        lines.append("Here " + lesson_result(lesson(op["selected"]), stage["input"], op["output"]) + ".")
    return " ".join(lines)


def nested_reply(events, stage, pair):
    # Walk only selected lessons, in execution order. Use this query's
    # recorded leaf values, never the old inputs from the lessons themselves.
    path = pair["path"]
    inputs = [stage["input"], *path]
    lines = []

    def describe(name, order, index):
        first, second = (events[order[key] - 1]["state"] for key in ("first", "second"))
        lines.append(f'{name}({inputs[index]}) uses {first["subject"]} then {second["subject"]}.')
        for lesson in (first, second):
            if index == len(path):
                break  # A failed intermediate prevents every remaining step.
            selected = selected_pair(lesson["stages"][0])
            if selected:
                index = describe(lesson["subject"], selected, index)
            else:
                lines.append(lesson_result(lesson["subject"], inputs[index], path[index]) + "."
                             + cycle_note(lesson["stages"][0], inputs[index]))
                index += 1
        return index

    describe(stage["name"], pair, 0)
    return " ".join(lines)


def withheld_reply(events, stage, verdict):
    name = stage["name"]
    if verdict == "expired":
        names = [events[n - 1]["state"]["subject"] for n in stage["expired"]]
        if len(names) == 1:
            reply = f"The saved lesson for {names[0]} has expired."
        else:
            reply = f"The saved lessons for {joined(names)} have expired."
        return reply + f" CJ needs a new scope to answer {name}."
    if verdict == "limit":
        if "operators" in stage:
            return (f"The search for {name} needs more than {engine.EXCEPTION_LIMIT} exception inputs "
                    f"or has more than {engine.OPERATOR_LIMIT} tied operators. CJ cannot answer.")
        if "routes" in stage:
            return (f"The search for {name} needs more than {engine.RUN_LIMIT} regions "
                    f"or has more than {engine.ROUTE_LIMIT} equally short explanations. CJ cannot answer.")
        return (f"The search for {name} exceeds the limit of {engine.DISCOVERY_LIMIT} "
                "source lessons. CJ cannot answer.")
    if verdict == "range":
        failed = [p for p in stage.get("pairs", []) if p["value"] is None]
        inside = (any(None in route["outputs"] for route in stage.get("routes", []))
                  or any(op["output"] is None for op in stage.get("operators", [])))
        if inside or any("path" in p or p["intermediate"] is None or 0 <= p["intermediate"] <= 999
                         for p in failed):
            step = f"An intermediate result for {name}"
        elif failed:
            step = f"A first step for {name}"
        else:
            step = f"The result of {name}"
        return f"{step} falls outside the next input range of 0 to 999."
    if verdict == "missing" and "scope" in stage:
        return f"There are no active observations of the final result for {name}."
    if verdict == "disputed" and "operators" in stage:
        return f'The possible operators for {name} disagree at {stage["input"]}.'
    if verdict == "disputed" and "routes" in stage:
        return f'The possible lessons for {name} disagree at {stage["input"]}.'
    return {
        "missing": f"There are no active examples for {name}.",
        "conflict": f"No rule fits all active examples for {name}.",
        "partial": f"A possible cycle for {name} is incomplete. CJ needs more observations to answer.",
        "disputed": f'The surviving rules for {name} disagree at {stage["input"]}.',
    }[verdict]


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
        if not state["act"] and any("routes" in part or "operators" in part for part in stages):
            reply += " CJ needs more evidence to act or save a lesson."
        elif not state["act"]:
            reply += " Several explanations agree on this answer. CJ cannot act or save a lesson yet."
    else:
        reply = withheld_reply(events, stage, state["verdict"])
    # A conditional can have several equally short explanations. For an
    # ordered pair, show the individual steps only if the order is unique.
    for part in stages:
        reply += cycle_note(part, part["input"])
        if part.get("routes"):
            reply += " " + route_note(events, part)
        if part.get("operators"):
            reply += " " + operator_note(events, part)
        pair = selected_pair(part)
        if pair and "path" in pair:
            reply += " " + nested_reply(events, part, pair)
        elif pair:
            first = events[pair["first"] - 1]["state"]["stages"][0]
            second = events[pair["second"] - 1]["state"]["stages"][0]
            mid = pair["intermediate"]
            reply += f' For {part["name"]}, ' + lesson_result(first["name"], part["input"], mid) + "."
            reply += cycle_note(first, part["input"])
            if mid is not None and 0 <= mid <= 999:
                reply += " Then " + lesson_result(second["name"], mid, pair["value"]) + "."
                reply += cycle_note(second, mid)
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


def continuation(text):
    return text[0].lower() + text[1:]


def evaluation_note(strategy, view=None):
    # Explain Origin's replay. The trial paths are hypothetical inputs
    # for this target, even when the held-out lesson concerns another name.
    review = strategy.get("evaluation")
    if review is None:
        return ("To compare policies, CJ needs at least three saved lessons from different subjects. "
                "Each must point to a single alternative that the current questions can distinguish. "
                "The first two provide a warm-up.")

    policy = review["policy"]
    trials = review["trials"]
    unit = "trial" if len(trials) == 1 else "trials"
    totals = ", ".join(f"{name} {score}" for name, score in review["scores"].items())
    choice = f"{policy} as the baseline" if "revision" in strategy else policy
    lines = [
        "The replay held out one lesson at a time. CJ kept the current alternatives and questions "
        "fixed and used only earlier lessons to set weights. Each trial counted how many questions "
        "each policy would need to identify the held-out alternative.",
        f"Totals over {len(trials)} {unit} were {totals}. CJ chose {choice}. "
        "The lowest total wins, with ties settled in the order shown."
    ]
    if policy == "uniform":
        reason = "All alternatives keep equal weight."
    elif policy == "history":
        reason = "Each alternative gets one extra vote per matching subject."
    elif policy == "recent":
        reason = "Each of the last two eligible lessons adds one vote to its alternative."
    elif review["context"]:
        sequence = ", ".join(map(str, review["context"]))
        reason = (f"CJ matched the longest recent pattern seen at least twice before, [{sequence}]. "
                  "Each earlier occurrence adds one vote to the alternative that followed it.")
    else:
        reason = "No recent sequence has two earlier matches with known successors, so weights stay equal."
    weights = ", ".join(map(str, review["weights"]))
    if view is not None:
        last = trials[-1]
        ref = view.events[last["lesson"] - 1]["id"]
        lines.append(f"The last trial compared these paths with lesson {ref} held out.")
        basis = dict(uniform="equal weights", history="all matches", recent="last two eligible lessons",
                     context="what followed a repeated sequence")
        for name, inputs in last["paths"].items():
            path = " then ".join(f'{strategy["name"]}({x})' for x in inputs)
            lines.append(f"- {name} ({basis[name]}) would test {path}.")
    kind = "Baseline" if "revision" in strategy else "Current"
    lines.append(f"Each alternative starts at weight 1. {reason} {kind} weights in alternative order are {weights}.")
    return "\n".join(lines)


def repeat_note(revision, episodes, view, planner):
    period = revision["program"]["period"]
    when = "the last eligible lesson" if period == 1 else f"{period} eligible lessons ago"
    lines = [
        f'The revision is {revision["status"]}. CJ found a repeat with period {period}, the shortest '
        "interval matching all six fit outcomes. It beat the baseline and any qualifying conditional "
        "rule on those six trials.",
        f"Before each trial the repeat gives weight 3 to the alternative from {when} and 1 to each "
        "other alternative. The replay scores it on every trial, so the repair and conditional totals agree."
    ]
    for field, sample in (("fit", "Six fit trials"), ("validation", "Four separate validation trials")):
        row = revision[field]
        lines.append(f'- {sample} gave question totals of baseline {row["incumbent"]}, repeat {row["repair"]}.')

    # Describe a failed comparison from the verified episode sequence.
    # A mismatch can retire the rule even if it saves questions.
    def mismatch(lesson):
        index = next(i for i, row in enumerate(episodes) if row["lesson"] == lesson)
        expected = episodes[index - period]["candidate"]
        actual = episodes[index]["candidate"]
        if actual != expected:
            return f"The repeat favored alternative {expected} and the lesson identified alternative {actual}."
        return ""

    if revision["status"] == "rejected":
        for trial in revision["trials"]:
            if trial["phase"] == "validation":
                reason = mismatch(trial["lesson"])
                if reason:
                    ref = view.events[trial["lesson"] - 1]["id"]
                    lines.append(f"The first validation mismatch came at lesson {ref}. {reason}")
                    break
        else:
            lines.append("The repeat matched all four validation lessons but did not reduce the question total.")
        lines.append("Validation required all four matches and fewer questions than the baseline. "
                     f"{planner} keeps the baseline without selecting a runner-up.")
    elif revision["status"] == "retired":
        reason = mismatch(revision["retired"])
        if reason:
            lines.append(reason)
        lines.append("After validation, one mismatch or a longer search retires the repeat.")
    else:
        candidate = episodes[-period]["candidate"]
        lines.append("The repeat matched all four validation lessons and saved questions. "
                     f"{planner} now gives alternative {candidate} the extra weight.")
    return lines


def conditional_note(revision, planner):
    status = revision["status"]
    program = revision["program"]
    span, threshold = program["span"], program["threshold"]
    reference = program["reference"]
    if reference == "best":
        reference = "the shortest of the four paths on each trial, known only in hindsight"
    period = "the previous trial" if span == 1 else f"the previous {span} trials"
    unit = "question" if threshold == 1 else "questions"
    lines = [
        f"The revision is {status}. CJ tested conditions and 28 possible repairs together on six "
        "replay trials. Each trial used the baseline chosen from earlier trials alone.",
        f"The proposed rule fires if the baseline would have needed at least {threshold} extra {unit} "
        f"in total over {period} compared with {reference}. The current difference is {revision['margin']}."
    ]
    lags = program["lags"]
    votes = []
    for lag in sorted(set(lags) - {0}):
        when = "the last eligible lesson" if lag == 1 else f"{lag} eligible lessons ago"
        votes.append(f"{2 * lags.count(lag)} votes for the alternative from {when}")
    lines.append("The repair resets every weight to 1" + (f" and adds {joined(votes)}." if votes else "."))
    lines.append("Question totals compare the baseline, always applying the repair and applying it "
                 "only when the condition holds.")
    for field, sample in (("fit", "Six fit trials"), ("validation", "Four separate validation trials")):
        row = revision[field]
        count = row["triggers"]
        unit = "trigger" if count == 1 else "triggers"
        lines.append(f'- {sample} gave baseline {row["incumbent"]}, repair {row["repair"]}, '
                     f'conditional {row["conditional"]} ({count} {unit}).')
    if status == "rejected":
        lines.append("Validation required at least two triggers, fewer questions than the baseline "
                     f"and no more than using the repair every time. {planner} keeps the baseline.")
    elif status == "ready":
        actor = planner if planner == "CJ" else planner.lower()
        lines.append(f"The repair passed validation. The condition is false now, so {actor} uses the baseline.")
    elif status == "active":
        lines.append(f"The repair passed validation and the condition holds now. {planner} uses the repair.")
    return lines


def weight_note(strategy, report):
    """Distinguish earlier proposals from the tree that will actually be used."""
    kind = "Earlier" if "practice" in strategy and report is not strategy["practice"] else "Current"
    weights = ", ".join(map(str, report["weights"]))
    return f"{kind} weights in alternative order are {weights}."


def revision_note(strategy, view):
    revision = strategy.get("revision")
    if revision is None:
        intro = "Testing a search revision requires at least 20 eligible lessons."
        if "evaluation" in strategy:
            intro += f' This search has {len(strategy["evaluation"]["episodes"])}.'
        return intro

    weights = ", ".join(map(str, revision["weights"]))
    planner = "The earlier planner" if "evolution" in strategy or "practice" in strategy else "CJ"
    if revision["program"] is None:
        return ("No revision qualified. CJ tested conditional repairs and looked for an interval "
                "that repeated all six fit outcomes. Neither approach met the requirements for "
                f"reducing questions. {planner} keeps the baseline weights of {weights}.")
    if "period" in revision["program"]:
        lines = repeat_note(revision, strategy["evaluation"]["episodes"], view, planner)
    else:
        lines = conditional_note(revision, planner)
    if revision["status"] == "retired":
        ref = revision["retired"]
        trial = next(row for row in revision["trials"] if row["lesson"] == ref)
        method = "repeat" if "period" in revision["program"] else "repair"
        lines.append(f'For lesson {view.events[ref - 1]["id"]}, replay question counts were '
                     f'baseline {len(trial["path"])}, {method} {len(trial["repair"])}. '
                     f"{planner} uses the baseline until the next review.")
    note = (f"Recommended weights in alternative order are {weights}."
            if "evolution" in strategy and "practice" not in strategy else weight_note(strategy, revision))
    lines.append(f"{note} Withdrawing evidence can change "
                 "or remove this revision when CJ replays the surviving lessons.")
    return "\n".join(lines)


def evolution_note(strategy, view, *, standalone=False):
    evolution = strategy.get("evolution")
    if evolution is None:
        intro = "Testing how to improve the search requires at least 28 eligible lessons."
        if "evaluation" in strategy:
            intro += f' This search has {len(strategy["evaluation"]["episodes"])}.'
        return intro

    pilots = evolution["pilots"]
    winner = pilots[evolution["chosen"]]
    status = evolution["status"]
    program = evolution["program"]
    signal = winner["signal"]
    penalty = winner["penalty"]
    scores = [sum(pilot["costs"]) for pilot in pilots]
    opening = "No change to the starting rule qualified." if status == "none" else f"The evolved search is {status}."
    lines = [opening]
    if standalone:
        earlier = strategy["revision"]
        weights = ", ".join(map(str, earlier["weights"]))
        policy = strategy["evaluation"]["policy"]
        lines.append("CJ replayed hypothetical searches using the current alternatives and questions. "
                     f"The baseline policy is {policy}. The earlier planner recommends weights of {weights}.")
    lines.extend([
        "CJ trained six pilot rules on six lessons and ranked them by question count on the next four. "
        "A miss means favoring the wrong alternative. Slow means needing more questions than the shortest "
        "of four lag choices.",
        f"With training penalties of 0, 1 and 2 per miss, pilot totals were miss {scores[::2]} "
        f"and slow {scores[1::2]}. Ties favor a lower penalty, then the miss signal.",
        f"CJ chose the {signal} signal and a penalty of {penalty} per miss, then started over on six new lessons.",
        f"The starting rule uses lag {program[0]}. A lag counts eligible lessons back from the current case. "
        "The alternative from that lesson gets weight 3 and all others get weight 1."
    ])
    # Each condition looks back at its immediate parent, which may
    # itself have a condition. Use Origin's choice for the current lag.
    for index in range(1, len(program), 2):
        delay, lag = program[index:index + 2]
        parent = "starting rule" if index == 1 else "rule including the first change"
        when = "the preceding lesson" if delay == 1 else "the lesson two steps back"
        event = "missed" if signal == "miss" else "been slow"
        lines.append(f"- If the {parent} would have {event} on {when}, the proposal switches to lag {lag}. "
                     "Otherwise it keeps that rule's choice for the current case.")
    if standalone and len(program) > 1:
        last = evolution["trials"][-1]
        ref = view.events[last["lesson"] - 1]["id"]
        lines.append(f'On replay of lesson {ref}, successive versions would have chosen lags {last["lags"]}, '
                     f'with question counts {last["costs"]}.')
    lines.append(f'Fit scores including penalties were {evolution["fit"]} in generation order. '
                 "The following replay totals count questions alone.")
    labels = ("seed", "first change", "second change")
    for phase, title in (("fit", "Six fit trials"), ("validation", "Four separate validation trials")):
        trials = [row for row in evolution["trials"] if row["phase"] == phase]
        baseline = sum(row["baseline"] for row in trials)
        revision = sum(row["revision"] for row in trials)
        costs = zip(*(row["costs"] for row in trials))
        totals = ", ".join(f"{label} {sum(counts)}" for label, counts in zip(labels, costs))
        lines.append(f"- {title} gave baseline {baseline}, revision {revision}, {totals}.")
    if strategy["revision"]["status"] in ("rejected", "retired"):
        lines.append("The revision total includes its proposed changes even though CJ set them aside.")
    if status in ("active", "provisional"):
        baseline = engine.remaining_savings(evolution["trials"], "baseline")
        revision = engine.remaining_savings(evolution["trials"], "revision")
        lines.append("The new rule beat every comparison in fitting and validation. "
                     "To check whether one case explains the gain, CJ recounts questions across validation "
                     "and monitoring, omitting the case with the biggest saving for each comparison "
                     "separately. All search choices stay fixed.")
        lines.append(f"Remaining question savings are {baseline} against the baseline and {revision} "
                     "against the revision. Both must stay positive to use the new rule.")
        if status == "provisional":
            lines.append("Zero means a tie. Negative savings mean extra questions. "
                         "Later wins can activate the rule. A loss to either comparison retires it.")
    elif status == "retired":
        ref = evolution["retired"]
        trial = next(row for row in evolution["trials"] if row["lesson"] == ref)
        lines.append(f'On lesson {view.events[ref - 1]["id"]}, replay costs were baseline {trial["baseline"]}, '
                     f'revision {trial["revision"]}, evolved {trial["costs"][-1]}. '
                     "A loss to either comparison retires the rule.")
    else:
        lines.append({
            "none": "CJ requires an improved rule before adopting a lag proposal.",
            "outscored": "At least one comparison matched or beat the new rule on the fit lessons.",
            "rejected": "At least one comparison matched or beat the new rule on the validation lessons."
        }[status])
    lag = evolution["lag"]
    candidate = strategy["evaluation"]["episodes"][-lag]["candidate"]
    if "utility" in strategy or "practice" in strategy:
        lines.append(f"The lag proposal favors alternative {candidate} at lag {lag}.")
    else:
        decision = "CJ uses that lag." if status == "active" else "CJ keeps the earlier planner's weights."
        weights = ", ".join(map(str, evolution["weights"]))
        lines.append(f"The proposal favors alternative {candidate} at lag {lag}. {decision} "
                     f"Current weights in alternative order are {weights}.")
    return "\n".join(lines)


def utility_note(strategy, view, *, detailed=False):
    report = strategy.get("utility")
    if report is None:
        intro = "Learning how to choose the first question requires at least 28 eligible lessons."
        if "evaluation" in strategy:
            intro += f' This search has {len(strategy["evaluation"]["episodes"])}.'
        return intro

    name = strategy["name"]
    program = report["program"]
    status = report["status"]
    weights = ", ".join(map(str, report["weights"]))
    grouped = any(strategy.get(key, {}).get("status") == "active" for key in MODEL_INTENTS)
    replaced = grouped or "practice" in strategy
    current = (f"Before grouping alternatives, the planner proposed weights of {weights}."
               if grouped else weight_note(strategy, report))
    if program is None:
        if not replaced:
            current = "CJ keeps the existing search. " + current
        return ("No evaluator qualified. Across 14 replay cases, CJ looked for two inputs that "
                f"both affect the choice and consistent savings or losses in all four groups. {current}")

    uniform = f'{name}({report["uniform"]})'
    alternative = f'{name}({program["alternative"]})'
    lines = [
        f"The learned evaluator is {status}. CJ replayed 14 lessons to estimate how many questions "
        f"starting with {alternative} would save over the equal-weight search starting with {uniform}. "
        "Both searches use equal weights after the first question.",
        "A and B each equal 1 for agreement with alternative 1 and 0 for disagreement."
    ]
    for bit, probe in zip("AB", program["probes"]):
        lag = probe["lag"]
        when = "the last eligible lesson" if lag == 1 else f"{lag} eligible lessons ago"
        lines.append(f'- {bit} compares answers at {name}({probe["input"]}) using the solution from {when}.')

    # Use the exact fitted equation, including its original denominator.
    constant, *terms = program["coefficients"]
    expression = str(constant)
    for value, term in zip(terms, ("A", "B", "A*B")):
        sign = "+" if value >= 0 else "-"
        expression += f" {sign} {abs(value)}*{term}"
    denominator = program["denominator"]
    lines.append(f"Estimated savings = ({expression}) / {denominator}. "
                 f"Positive savings favor {alternative}. Otherwise the evaluator favors {uniform}.")
    if detailed:
        lines.append("The A*B term lets the effect of one answer depend on the other. "
                     "The equation gives the mean saving in each group.")
        for bits, count, gain in zip(("00", "01", "10", "11"), program["counts"], program["savings"]):
            verb = "saved" if gain > 0 else "added"
            unit = "question" if abs(gain) == 1 else "questions"
            lines.append(f"- AB={bits} had {count} cases. Starting at {alternative} would have "
                         f"{verb} {abs(gain)} {unit} in total.")
    else:
        lines.append(f'For AB=00, 01, 10, 11, case counts were {program["counts"]} '
                     f'and total savings were {program["savings"]}.')
    a, b = report["context"]
    lines.append(f'With A={a} and B={b}, the estimated saving is {report["score"]}/{denominator}. '
                 f'The evaluator proposes {name}({report["input"]}) first.')

    lines.append("A sign error means choosing the longer path. Equal lengths count as ties.")
    for phase, title in (("check", "Six checks"), ("validation", "Four validation trials")):
        rows = [row for row in report["trials"] if row["phase"] == phase]
        baseline, uniform_cost, cost = (sum(row[key] for row in rows) for key in ("baseline", "uniform", "cost"))
        errors = sum(engine.utility_sign_error(row) for row in rows)
        unit = "error" if errors == 1 else "errors"
        lines.append(f"- {title} gave question totals of baseline {baseline}, uniform {uniform_cost}, "
                     f"evaluator {cost} ({errors} sign {unit}).")

    if status == "retired":
        ref = report["retired"]
        row = next(row for row in report["trials"] if row["lesson"] == ref)
        lines.append(f'On replay of lesson {view.events[ref - 1]["id"]}, the estimated saving was '
                     f'{row["score"]}/{denominator} and the gain from forcing {alternative} was {row["gain"]}. '
                     f'Question counts were evaluator {row["cost"]}, baseline {row["baseline"]}. '
                     "A wrong sign or a longer search retires the evaluator.")
    elif status == "superseded":
        prior = "evolved search" if strategy["evolution"]["status"] == "active" else "revision"
        lines.append(f"The evaluator passed. The earlier {prior} is already active and keeps priority.")
    elif status == "rejected":
        lines.append("Validation required fewer questions than both comparisons and no sign errors.")
    elif status == "outscored":
        lines.append("CJ requires a win over both comparisons with no sign errors in the first six checks. "
                     "Across all ten trials the gain must also survive dropping the best case for each comparison.")
    elif status == "active":
        prior = ", ".join(map(str, strategy["evolution"]["weights"]))
        lines.append("The savings against both comparisons survive removing any one of the ten cases.")
        lines.append(f"The earlier planner recommended weights of {prior}. CJ uses the evaluator's first "
                     "question and compares all remaining alternatives with equal weight.")
    if not replaced and status in ("retired", "rejected", "outscored"):
        lines.append("CJ keeps the earlier planner's search.")
    lines.append(current)
    return "\n".join(lines)


def representation_note(strategy, view, *, detailed=False):
    report = strategy.get("representation")
    if report is None:
        intro = "Learning how to group solutions requires at least 28 eligible lessons."
        if "evaluation" in strategy:
            intro += f' This search has {len(strategy["evaluation"]["episodes"])}.'
        return intro

    program = report["program"]
    if program is None:
        if strategy.get("boundary", {}).get("program"):
            return "No two-input representation qualified. " + boundary_note(strategy, view, detailed=detailed)
        if strategy.get("language", {}).get("program"):
            return language_note(strategy, view, detailed=detailed)
        if strategy.get("constructor", {}).get("program"):
            return constructor_note(strategy, view, detailed=detailed)
        return ("No representation qualified. CJ needs a search with more than one question, "
                "examples of every alternative and a rule that fits the evidence. A wider rule also needs "
                "an independent check across distinct inputs. " + weight_note(strategy, report))

    status = report["status"]
    classes = program["classes"]
    a, b = program["lags"]
    left, right = report["operands"]
    lines = [f"The learned representation is {status}. In alternative order, the states are {classes}."]
    if detailed:
        table = program["table"]
        lines.append("CJ can group solutions into two or three states. On 12 cases he looked for "
                     "a table that combines two earlier states to predict the next one.")
        if all(len(set(line)) == len(table) for line in (*table, *zip(*table))):
            lines.append("In this table each state appears exactly once in each row and column. "
                         "CJ can infer missing entries when only one way to fill them obeys that rule. "
                         "A count of zero marks an inferred entry.")
        else:
            lines.append("This table repeats a state within a row or column. CJ observed every pair "
                         "during fitting and checked that no two rows or two columns were identical.")
        for i, row in enumerate(table):
            lines.append(f'- Row {i} gives {row} in column order, with counts {program["counts"][i]}.')
        episodes = strategy["evaluation"]["episodes"]
        lines.append("A lag counts eligible lessons back from the current case.")
        for lag, state, role in ((a, left, "row"), (b, right, "column")):
            lesson = episodes[-lag]["lesson"]
            lines.append(f'At lag {lag}, lesson {view.events[lesson - 1]["id"]} supplies {role} {state}.')
    source = "inferred" if program["counts"][left][right] == 0 else "observed"
    prediction = f"At lags {a} and {b}, the {source} entry ({left}, {right})"
    return state_proposal(lines, prediction, strategy, report, view, detailed)


def boundary_note(strategy, view, *, detailed=False):
    report = strategy.get("boundary")
    if report is None:
        intro = "Testing whether to widen the rule requires at least 28 eligible lessons."
        if "evaluation" in strategy:
            intro += f' This search has {len(strategy["evaluation"]["episodes"])}.'
        return intro
    program = report["program"]
    if program is None:
        if strategy["representation"]["program"]:
            return ("The two-input representation already fits the design cases. "
                    "CJ keeps the two-input limit for this review. "
                    + representation_note(strategy, view, detailed=detailed))
        if strategy.get("language", {}).get("program"):
            return language_note(strategy, view, detailed=detailed)
        if strategy.get("constructor", {}).get("program"):
            return constructor_note(strategy, view, detailed=detailed)
        return ("No wider rule qualified. CJ requires evidence that two inputs are insufficient, "
                "a unique rule and a way to check its predictions across different inputs. "
                + weight_note(strategy, report))

    lags = program["lags"]
    letters = "ABCDEF"[:len(lags)]

    # The first lag occupies the least significant bit in every mask.
    def term(mask):
        return "*".join(name for i, name in enumerate(letters) if mask & (1 << i)) or "1"

    formula = " XOR ".join(map(term, program["terms"]))
    lines = [f'The wider rule is {report["status"]}. In alternative order, the states are {program["classes"]}.',
             f'For this grouping, the 12 training cases require at least {len(lags)} inputs from the last '
             f'six eligible lessons. CJ chose lags {joined(list(map(str, lags)))}.',
             f"Next state = {formula}. The letters give the states at those lags in order."]
    if detailed:
        product = " A product is 1 when every factor is 1." if program["degree"] > 1 else ""
        lines.append(f'This polynomial has degree {program["degree"]}.{product} '
                     "XOR gives 1 when an odd number of terms are 1. A lag counts eligible lessons back.")
        episodes = strategy["evaluation"]["episodes"]
        for letter, lag, bit, pair in zip(letters, lags, report["operands"], program["witnesses"]):
            lesson = episodes[-lag]["lesson"]
            first, second = (view.events[n - 1]["id"] for n in pair)
            lines.append(f'- {letter}={bit} from lesson {view.events[lesson - 1]["id"]}. '
                         f"Without lag {lag}, lessons {first} and {second} have identical remaining "
                         "inputs but different next states.")
        distinct = sum(count > 0 for count in program["counts"])
        lines.append(f'Self-checks recover {program["recoverable"]} of {distinct} distinct contexts. '
                     "CJ removes all copies of one input at a time and checks whether the others "
                     "determine its output. The groups, lags and degree stay fixed.")
        example = joined([format(x, f"0{len(lags)}b")[::-1] for x in program["checks"][0]])
        lines.append(f"For example, the outputs for {letters} inputs {example} must XOR to 0. "
                     "If one output is missing, it equals the XOR of the others.")
        if "extrapolation" in report:
            limit = report["extrapolation"]
            refs = joined([view.events[n - 1]["id"] for n in limit["lessons"]])
            rival = " XOR ".join(map(term, limit["terms"]))
            lines.append(f'This input is new. Keeping the same groups and lags, every rule up to degree '
                         f'{limit["degree"] - 1} that fits the observed cases gives the same answer here. '
                         f'It equals the XOR of the output states from lessons {refs}.')
            lines.append(f'At degree {limit["degree"]}, the rule {rival} agrees on every observed case '
                         f'and predicts {1 - report["predicted"]} here. This alternative only explains '
                         'the limit of the prediction. It cannot change the search.')
    context = sum(bit << i for i, bit in enumerate(report["operands"]))
    source = "observed" if program["counts"][context] else "inferred"
    prediction = f'The {source} context {letters}={"".join(map(str, report["operands"]))}'
    return state_proposal(lines, prediction, strategy, report, view, detailed)


def algebra_note(algebra):
    """Illustrate identities on the whole machine, including unvisited event sequences."""
    words, append, maps = algebra["words"], algebra["append"], algebra["maps"]
    lines = [f"Event sequences produce {len(maps)} distinct transformations. "
             "Two sequences count as equal if they end in the same state from every starting state."]
    if algebra["commute"]:
        lines.append("Events 0 then 1 and 1 then 0 always have the same effect.")
    else:
        start = words.index("")
        first = maps[append[append[start][0]][1]]
        second = maps[append[append[start][1]][0]]
        i = next(i for i, pair in enumerate(zip(first, second)) if pair[0] != pair[1])
        lines.append(f"Events 0 then 1 and 1 then 0 take state {i} to different states, "
                     f"{first[i]} and {second[i]} respectively.")
    reset = algebra["reset"]
    if reset is None:
        lines.append("No event sequence takes every starting state to a single state.")
    else:
        target = maps[words.index(reset)][0]
        lines.append(f"The shortest reset sequence is {reset}. It takes every starting state to state {target}.")
    # Prefer a return to the starting state, then a short example.
    reductions = [(len(words[j]), len(word), word + str(bit), words[j])
                  for word, row in zip(words, append) for bit, j in enumerate(row)
                  if len(words[j]) <= len(word)]
    _, _, longer, shorter = min(reductions)
    if shorter:
        lines.append(f"Events {longer} have the same effect as {shorter} from every starting state.")
    else:
        lines.append(f"Applying {longer} returns every state to itself.")
    current = words[algebra["current"]]
    if current:
        lines.append(f"The full event sequence since fitting began has the same effect as {current}.")
    else:
        lines.append("The full event sequence since fitting began returns every state to itself.")
    if "memory" in algebra:
        memory = algebra["memory"]
        limit = memory["limit"]
        if limit is None:
            a, b = memory["starts"]
            lines.append(f'Within this machine, no fixed number of recent solutions suffices. '
                         f'From states {a} and {b}, repeat alternatives {memory["loop"]} any number '
                         f'of times, then follow {memory["suffix"]}. The same ending gives different '
                         'predictions for the next group.')
        elif limit == 1:
            lines.append("Within this machine, the most recent solution alone determines the next group.")
        else:
            lines.append(f'Within this machine, the last {limit} solutions determine the next group. '
                         f'One fewer can leave both groups possible, as when the last alternatives '
                         f'are {memory["suffix"]}.')
    return " ".join(lines)


def language_note(strategy, view, *, detailed=False):
    report = strategy.get("language")
    if report is None:
        intro = "Testing a replacement for the current math requires at least 28 eligible lessons."
        if "evaluation" in strategy:
            intro += f' This search has {len(strategy["evaluation"]["episodes"])}.'
        return intro
    program = report["program"]
    if program is None:
        for key, explain in (("representation", representation_note), ("boundary", boundary_note)):
            if strategy[key]["program"]:
                return ("An earlier rule fit the design cases. CJ cannot use later checks to choose "
                        "a replacement. " + explain(strategy, view, detailed=detailed))
        if strategy.get("constructor", {}).get("program"):
            return constructor_note(strategy, view, detailed=detailed)
        return ("No state machine qualified. CJ needs four alternatives, a search requiring more than "
                "one question, conflicting outcomes after the same six groups and a unique smallest "
                "machine with two to four states and evidence for every transition. " + weight_note(strategy, report))

    classes = program["classes"]
    lines = [f'The learned state machine is {report["status"]}. '
             f'In alternative order, groups are {classes} and events are {program["events"]}.',
             "Event 0 means the first member of a group and event 1 the second. "
             "CJ predicts a group before seeing the solution, then uses its event to change state."]
    if detailed:
        episodes = strategy["evaluation"]["episodes"]
        positions = {row["lesson"]: i for i, row in enumerate(episodes)}
        a, b = program["conflict"]
        i, j = positions[a], positions[b]
        candidates = [row["candidate"] for row in episodes]
        groups = [classes[c - 1] for c in candidates]
        lines.append(f'Lessons {view.events[a - 1]["id"]} and {view.events[b - 1]["id"]} followed the same six '
                     f'groups {groups[i - 6:i]} but gave groups {groups[i]} and {groups[j]}. '
                     "For this grouping no rule using only those six groups can predict both outcomes.")
        if candidates[i - 6:i] == candidates[j - 6:j]:
            lines.append(f"Even the six alternatives were identical in order, {candidates[i - 6:i]}. "
                         "Distinguishing these cases requires information from further back.")
        lines.append("CJ started in state 0. The 18 design lessons identified a unique smallest machine "
                     "among the eligible machines with two to four states. CJ observed every transition "
                     "and froze the machine before the checks.")
        for state, row in enumerate(program["transitions"]):
            lines.append(f'- State {state} predicts group {program["outputs"][state]}. '
                         f'Events 0 and 1 lead to states {row}, with counts {program["counts"][state]}.')
        for left, right, word in program["distinctions"]:
            if word:
                lines.append(f"- States {left} and {right} predict the same group now. "
                             f"The shortest event sequence that separates their predictions is {word}.")
        lines.append(algebra_note(strategy["algebra"]))
        test = strategy["algebra"].get("experiment")
        if test:
            left, right = test["choices"]
            a, b = test["predictions"]
            lines.append(f"A possible test starts two copies with alternatives {left} and {right}. "
                         f"Give both the same six later solutions {test['suffix']}. "
                         f"CJ predicts group {a} in the first case and group {b} in the second. "
                         "These are hypothetical solutions. They add no evidence.")
        lesson = episodes[-1]["lesson"]
        event = program["events"][candidates[-1] - 1]
        lines.append(f'Lesson {view.events[lesson - 1]["id"]} supplied event {event}, taking the machine '
                     f'from state {report["trials"][-1]["state"]} to state {report["state"]}.')
    prediction = f'The current state {report["state"]}'
    return state_proposal(lines, prediction, strategy, report, view, detailed, outcome="group")


def construction_note(machine, word, source_size):
    """Show how a generated machine can distinguish otherwise identical forecasts."""
    current = machine["current"]
    outputs = machine["outputs"]
    text = (f'Starting from map {machine["seed"]}, {word} generates {len(machine["maps"])} reachable maps. '
            f'They reduce to {len(outputs)} distinct states, compared with {source_size} in the source '
            f'machine. The current map belongs to generated state {current}.')
    # Use a probe that makes the value of keeping these states separate visible.
    signatures = machine["signatures"]
    for i, probe in sorted(enumerate(machine["probes"]), key=lambda pair: len(pair[1])):
        for other, output in enumerate(outputs):
            if output == outputs[current] and signatures[current][i] != signatures[other][i]:
                return (text + f" Generated states {current} and {other} both predict group {output} now. "
                        f"After the event sequence {probe}, they would predict groups "
                        f"{signatures[current][i]} and {signatures[other][i]} respectively.")
    return text


def constructor_note(strategy, view, *, detailed=False):
    report = strategy.get("constructor")
    if report is None:
        intro = "Learning a rule maker requires at least 36 eligible lessons."
        if "evaluation" in strategy:
            intro += f' This search has {len(strategy["evaluation"]["episodes"])}.'
        return intro
    program = report["program"]
    if program is None:
        for key, explain in (("representation", representation_note), ("boundary", boundary_note),
                             ("language", language_note)):
            if strategy[key]["program"]:
                return ("An earlier method fit the current design cases. CJ cannot use the later checks "
                        "to choose another method. " + explain(strategy, view, detailed=detailed))
        return ("No rule maker qualified. CJ needs four alternatives, a source machine from 18 lessons "
                "and eight more cases with at least one error under the ordinary update. CJ needs both "
                "events, both groups and exactly one shortest update that fits. " + weight_note(strategy, report))

    word, source, design = program["word"], program["source"], program["design"]
    lines = [f'The learned rule maker is {report["status"]}. Its update is {word}.',
             "H maps each starting state to its destination so far. X maps each state through the "
             "latest event. Read the update left to right, using the same H each time it occurs. "
             "The resulting map becomes H for the next event."]
    if detailed:
        a, b = source["conflict"]
        lines.append(f'Lessons {view.events[a - 1]["id"]} and {view.events[b - 1]["id"]} had the same six '
                     'preceding groups but different outcomes. From 18 lessons CJ recovered a '
                     f'{len(source["outputs"])}-state machine. In alternative order its groups are '
                     f'{source["classes"]} and its events are {source["events"]}.')
        lines.append(f'The source states predict groups {source["outputs"]} in order. '
                     f'Event 0 sends them to {[row[0] for row in source["transitions"]]} and '
                     f'event 1 to {[row[1] for row in source["transitions"]]}.')
        errors = [row for row in design if row["ordinary"] != row["actual"]]
        miss = errors[0]
        ref = view.events[miss["lesson"] - 1]["id"]
        lines.append(f'CJ began with the ordinary update HX for 17 events. Continuing HX missed '
                     f'{len(errors)} of the next eight groups. On lesson {ref}, HX predicted group '
                     f'{miss["ordinary"]}. With {word}, the preceding event {miss["event"]} gave '
                     f'map {miss["map"]}, correctly predicting group {miss["actual"]}.')
        lines.append(f'Among updates of length two through seven using both H and X, {word} was the '
                     'unique shortest fit to all eight cases. CJ froze it before testing it on later lessons.')
        held = report["trials"][:10]
        correct = sum(row["ordinary"] == row["actual"] for row in held)
        lines.append(f"Continuing HX would have predicted {correct} of the ten later groups correctly.")
        machine = strategy["construction"]
        lines.append(construction_note(machine, word, len(source["outputs"])))
        positions = machine["evidence"]["positions"]
        offset = len(strategy["evaluation"]["episodes"]) - len(report["trials"]) - 26
        episodes = strategy["evaluation"]["episodes"]
        refs = [view.events[episodes[offset + t]["lesson"] - 1]["id"] for t in positions]
        lines.append(f'For this event encoding, the design data alone require at least '
                     f'{len(machine["design_evidence"]["positions"])} states. The observations '
                     f'through today require at least {len(positions)}. Each pair among lessons '
                     f'{joined(refs)} gives different groups immediately or after identical events.')
        generations = machine["generations"]
        sizes = ", ".join(str(size) for size in generations["sizes"])
        if generations["stop"] == "repeat":
            stop = f'The final machine repeats generation {generations["repeat"] + 1} exactly.'
        elif generations["stop"] == "budget":
            stop = "Building the next machine exceeded the map budget."
        else:
            stop = "The exploration reached its generation limit."
        lines.append(f'Applying {word} again to the machine it produces gives successive sizes '
                     f'{sizes}, including the first machine. {stop} '
                     "These further generations are mathematical experiments only.")
        size = len(machine["experiment"]["outputs"])
        lines.append(f'CJ designed a {size}-state test. Start from the identity on that table and '
                     f'give events 0 then 1. Only {word} among fixed updates using both H and X '
                     'predicts 1 at the end. This test has no recorded answer.')
        latest = strategy["evaluation"]["episodes"][-1]
        event = source["events"][latest["candidate"] - 1]
        updates = {"H": report["trials"][-1]["map"], "X": [row[event] for row in source["transitions"]]}
        path = [0]
        for symbol in word:
            path.append(updates[symbol][path[-1]])
        lines.append(f'Lesson {view.events[latest["lesson"] - 1]["id"]} supplied event {event}. '
                     f'Using H = {updates["H"]} and X = {updates["X"]}, {word} visits '
                     f'source states {joined(list(map(str, path)))} in order.')
    prediction = f'The current map {report["map"]} sends source state 0 to state {report["map"][0]} and'
    return state_proposal(lines, prediction, strategy, report, view, detailed, outcome="group")


def state_proposal(lines, prediction, strategy, report, view, detailed, *, outcome="state"):
    """All learned state models share the same checks and deployment policy."""
    status = report["status"]
    current = weight_note(strategy, report)
    members = joined(list(map(str, report["members"])))
    kind = "alternative" if len(report["members"]) == 1 else "alternatives"
    lines.append(f'{prediction} predicts {outcome} {report["predicted"]}. '
                 f'The proposal gives weight {len(report["weights"]) + 1} to '
                 f'{kind} {members} and 1 to all others.')
    if detailed:
        lines.append(f"In each replay, the proposal must predict every {outcome} correctly and use fewer "
                     "questions in total than both the rolling baseline and the equal-weight search.")
        for phase, title in (("check", "Six checks"), ("validation", "Four validation trials")):
            rows = [row for row in report["trials"] if row["phase"] == phase]
            correct = sum(row["predicted"] == row["actual"] for row in rows)
            cost, baseline, uniform = (sum(row[key] for row in rows) for key in ("cost", "baseline", "uniform"))
            lines.append(f"- {title} gave {correct} correct predictions. Question totals were "
                         f"proposal {cost}, baseline {baseline}, uniform {uniform}.")
    if status == "retired":
        ref = report["retired"]
        row = next(row for row in report["trials"] if row["lesson"] == ref)
        lines.append(f'On lesson {view.events[ref - 1]["id"]}, the proposal predicted {outcome} {row["predicted"]} '
                     f'and the solution had {outcome} {row["actual"]}. Question counts were proposal {row["cost"]}, '
                     f'baseline {row["baseline"]}, uniform {row["uniform"]}. '
                     f"A wrong {outcome} or a longer search retires the proposal.")
    elif status == "superseded":
        lines.append("The proposal passed. An earlier strategy is active and keeps priority.")
    if status == "active":
        lines.append("CJ uses these weights to plan the questions. " + current)
    elif detailed and "practice" not in strategy:
        lines.append("CJ keeps the earlier search. " + current)
    return "\n".join(lines)


def search_note(strategy, view=None, *, intent="search"):
    # Render Origin's hypothetical branches in their recorded order. An
    # ordinary follow-up needs just the first question and its next steps.
    name = strategy["name"]
    root = strategy["tree"]
    lines = [f'Measure {name}({root["input"]}) first.']
    if view is not None:
        operators = next(s["operators"] for s in view.state["stages"] if s["name"] == name)

    if "practice" in strategy:
        learned = strategy["practice"]
        source = learned["source"]
        if "axis" in learned:
            source = f'coordinate {learned["axis"]} of {source}'
        lines.append(f'CJ reused a pattern from {source} to predict alternative {learned["predicted"]}. '
                     f'On replay of {len(learned["validation"])} later lessons, this search needed '
                     f'{learned["cost"]} measurements to identify the solutions. The best comparison '
                     f'policy ({learned["rival"]}) needed {learned["baseline"]}. '
                     f'This changes only the order of questions. {weight_note(strategy, learned)}')

    def label(number):
        if view is None:
            return str(number)
        op = operators[number - 1]
        role = "testing" if op["tests"] else "using"
        refs = op["tests"] or op["branches"]
        names = [view.events[n - 1]["state"]["subject"] for n in refs]
        return f"{number} ({role} {joined(names)})"

    def describe(node, level):
        for branch in node["branches"]:
            child = branch["next"]
            candidates = child["candidates"]
            if "input" in child:
                outcome = f'measure {name}({child["input"]}) next'
            elif len(candidates) == 1:
                outcome = f"only alternative {label(candidates[0])} remains"
            else:
                outcome = f"alternatives {joined([label(i) for i in candidates])} still tie on these tests"
            prefix = "  " * level + "- " if view is not None else ""
            lines.append(f'{prefix}If {name}({node["input"]}) gives {branch["output"]}, {outcome}.')
            if view is not None and "input" in child:
                describe(child, level + 1)

    if view is None:
        describe(root, 0)
        return " ".join(lines)

    depth = strategy["depth"]
    unit = "measurement" if depth == 1 else "measurements"
    lines[0] += f' This search compares {len(root["candidates"])} alternatives in at most {depth} {unit}.'
    lines.append("")
    describe(root, 0)
    lines.append("")
    if strategy["truncated"]:
        lines.append(f'CJ considered only the first {strategy["partitions"]} distinct ways to divide the alternatives.')
    matches = []
    for i, refs in enumerate(strategy["sources"], 1):
        if refs:
            names = [view.events[n - 1]["state"]["subject"] for n in refs]
            kind = ("rule", "test", "combination of tests")[len(operators[i - 1]["tests"])]
            matches.append(f"Alternative {i} uses the same {kind} as {joined(names)}.")
    notes = []
    model_notes = {"representation": representation_note, "boundary": boundary_note,
                   "language": language_note, "constructor": constructor_note}
    if intent in model_notes:
        notes.append(model_notes[intent](strategy, view, detailed=True))
    elif intent == "evolution" and "evolution" in strategy:
        notes.append(evolution_note(strategy, view, standalone=True))
    elif intent != "utility" or "utility" not in strategy:
        if "evaluation" in strategy or intent != "search":
            notes.append(evaluation_note(strategy, view if intent == "evaluation" else None))
        if "revision" in strategy or intent == "revision":
            notes.append(revision_note(strategy, view))
        if "evolution" in strategy or intent == "evolution":
            notes.append(evolution_note(strategy, view))
    if intent not in model_notes and ("utility" in strategy or intent == "utility"):
        notes.append(utility_note(strategy, view, detailed=intent == "utility"))
        for key, explain in model_notes.items():
            if strategy.get(key, {}).get("program"):
                notes.append(explain(strategy, view))
                break
    if intent == "search":
        lines.extend(notes)
    else:
        if intent in ("revision", "evolution", "utility") and intent not in strategy:
            notes.insert(0, notes.pop())
        lines = [*notes, "", *lines]
    if "evaluation" in strategy:
        lines.append(" ".join(matches))
    elif matches:
        lines.append("CJ gave extra weight to patterns from saved lessons when choosing questions. "
                     + " ".join(matches))
    else:
        lines.append("CJ gave each alternative equal weight.")
    lines.append("Check again after each real measurement. The search alone cannot authorize action or learning.")
    return "\n".join(lines)


def plain_reply(result, intent=None):
    reply = result["reply"]
    challenge = result.get("challenge")
    if "strategy" in result:
        if intent not in SEARCH_INTENTS:
            reply += " " + search_note(result["strategy"])
    elif challenge and challenge.get("kind") == "fill":
        stage = next(s for s in result["state"]["stages"] if s["name"] == challenge["name"])
        if "operators" in stage:
            reason = ("test the operator on another input" if stage["operators"][0]["tests"]
                      else "check for a missed exception")
        elif "routes" in stage:
            reason = "check a region with only one observed input"
        else:
            reason = "fill a missing phase"
        reply += f' To {reason}, observe {challenge["name"]}({challenge["input"]}).'
    elif challenge and challenge.get("kind") == "check":
        # The rival is a proposed test of the current rule. It has not
        # earned a place among the shortest explanations of the evidence.
        ref = f'{result["profile"]}:{challenge["rival"]}'
        rival = next(source["name"] for source in result["current_sources"] if source["id"] == ref)
        prediction, alternative = challenge["outputs"]
        reply += (f' To check for a hidden switch between observations, measure '
                  f'{challenge["name"]}({challenge["input"]}). The simplest rule predicts {prediction}. '
                  f'A switch to {rival} there would give {alternative}.')
    elif challenge and any(mode in result["state"]["catalog"] for mode in (engine.DISCOVERY, engine.CYCLE)):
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
        if len(old.get("operators", [])) == len(new.get("operators", [])) == 1:
            past, present = old["operators"][0], new["operators"][0]
            if any(past[k] != present[k] for k in ("branches", "tests", "table", "exceptions")):
                notice += f' The operator for {new["name"]} changed.'
        if len(old.get("routes", [])) == len(new.get("routes", [])) == 1:
            past, present = old["routes"][0], new["routes"][0]
            if past["lessons"] == present["lessons"]:
                for i, (a, b) in enumerate(zip(past["cuts"], present["cuts"]), 1):
                    if a != b:
                        start = a[0] if a[0] == a[1] else a
                        end = b[0] if b[0] == b[1] else b
                        notice += f' Cut {i} for {new["name"]} changed from {start} to {end}.'
        before, after = selected_pair(old), selected_pair(new)
        if (before and after and old["input"] == new["input"]
                and before["intermediate"] is not None and after["intermediate"] is not None
                and before["intermediate"] != after["intermediate"]):
            notice += (f' The first step of {new["name"]}({new["input"]}) changed from '
                       f'{before["intermediate"]} to {after["intermediate"]}.')
    return f"{notice} Now {continuation(reply)}"


def comparison(view):
    # Both branches are part of one verified probe. Keep the actual proof
    # in state and the hypothetical proof in without, as for a direct probe.
    actual = question_reply(view.state, view.events)
    branch = question_reply(view.details, view.events)
    source = view.events[view.omitted - 1]["state"]
    report = f"report {view.omitted}"
    if "subject" in source:
        report += f' for {source["subject"]}({source["input"]})'
    reply = f'With the current evidence, {continuation(actual["reply"])} '
    if actual["reply"] == branch["reply"]:
        outcome = "still withhold an answer" if branch["answer"] is None else "give the same answer"
        reply += f"Without {report}, CJ would {outcome}."
    else:
        reply += f'In a replay without {report}, {continuation(branch["reply"])}'
    if (actual["answer"] == branch["answer"] and view.state["act"] == view.details["act"]
            and view.state["learn"] != view.details["learn"]):
        permission = "could" if view.details["learn"] else "could no longer"
        reply += f" CJ {permission} save a lesson in that case."
    return dict(question=actual["question"], actual_answer=actual["answer"],
                answer=branch["answer"], reply=reply)


def report_text(report):
    # A correction supplies the replacement result. The original observation
    # still tells us what was measured, including whether it was a trace.
    source = report["source_chain"][-1] if "source_chain" in report else report
    fields = source["command"].split()
    value = report["command"].split()[-1]
    if fields[0] in ("teach", "trace"):
        prefix = "the first step of " if fields[0] == "trace" else ""
        return f"{prefix}{fields[1]}({fields[2]}) = {value}"
    return f"the {fields[0]} {value}"


def read_view(action, view, intent=None):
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
        omitted = events[view.omitted - 1]["id"]
        result = dict(event=event, omitted=omitted, without=view.details)
        if intent == "without":
            result.update(comparison(view))
        return result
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
    if "strategy" in audit:
        strategy = audit["strategy"]
        result["strategy"] = dict(strategy, sources=[
            [events[n - 1]["id"] for n in refs] for refs in strategy["sources"]])
        if "practice" in strategy:
            practice = strategy["practice"]
            result["strategy"]["practice"] = dict(
                practice, evidence=[events[i - 1]["id"] for i in practice["evidence"]],
                validation=[dict(r, lesson=events[r["lesson"] - 1]["id"]) for r in practice["validation"]])
        for section in REVIEW_INTENTS:
            if section not in strategy:
                continue
            review = strategy[section].copy()
            fields = ("episodes", "trials") if section == "evaluation" else ("trials",)
            for key in fields:
                review[key] = [dict(row, lesson=events[row["lesson"] - 1]["id"]) for row in review[key]]
            if review.get("retired") is not None:
                review["retired"] = events[review["retired"] - 1]["id"]
            if section == "boundary" and review["program"]:
                program = review["program"]
                review["program"] = dict(program, witnesses=[
                    [events[n - 1]["id"] for n in pair] for pair in program["witnesses"]])
                if "extrapolation" in review:
                    limit = review["extrapolation"]
                    review["extrapolation"] = dict(limit, lessons=[
                        events[n - 1]["id"] for n in limit["lessons"]])
            elif section in ("language", "constructor") and review["program"]:
                program = review["program"]
                source = program["source"] if section == "constructor" else program
                machine = dict(source, conflict=[events[n - 1]["id"] for n in source["conflict"]])
                if section == "constructor":
                    design = [dict(row, lesson=events[row["lesson"] - 1]["id"]) for row in program["design"]]
                    review["program"] = dict(program, source=machine, design=design)
                else:
                    review["program"] = machine
            result["strategy"][section] = review
    if action in ("explain", "ask"):
        result.update(explain(events, event, audit["changes"]))
        proofs = (event["state"], state)
        if any(engine.DISCOVERY in s["catalog"] for s in proofs):
            result.update(sources=sources(events, event["state"]), current_sources=sources(events, state))
        if any("binding" in stage for proof in proofs for stage in proof.get("stages", [])):
            result.update(ancestry=sources(events, event["state"], recursive=True),
                          current_ancestry=sources(events, state, recursive=True))
    if action == "ask":
        result.update(question_reply(state, events))
        if intent in SEARCH_INTENTS:
            if "strategy" in audit:
                result["reply"] = search_note(audit["strategy"], view, intent=intent)
            else:
                result["reply"] = "No search tree is available for this prediction. " + result["reply"]
        if intent == "why":
            if result["freshness"] == "stale":
                then = question_reply(event["state"], events)
                if then["reply"] != result["reply"]:
                    result["reply"] += f' At prediction time, {continuation(then["reply"])}'
            evidence = [report_text(report) for report in result["dependencies"]]
            if evidence:
                result["reply"] += f" The observations showed that {joined(evidence)}."
            else:
                result["reply"] += " CJ had no direct observations for the saved prediction."
    return result


def execute(req):
    options = dict(op=req.op, at=req.at, native=req.native)
    if req.lookup is not None:
        options["lookup"] = req.lookup
    view = store.resolve(req.path, req.action, req.args, **options)
    revision = len(view.events)
    result = dict(profile=view.profile, revision=revision, snapshot=f"{view.profile}:{revision}",
                  state=view.state)
    if view.receipt is not None:
        result.update(event=view.receipt, duplicate=view.duplicate)
    elif req.action == "study":
        result.pop("state")
        result.update(permissions=dict(answer=False, act=False, lesson=False))
    elif req.action != "init":
        result.update(read_view(req.action, view, req.intent))

    result["decision"] = view.decision
    if view.without is not None:
        result["without_decision"] = view.without
    if view.original is not None:
        result["original_decision"] = view.original
    if view.study and req.action in ("study", "ask", "recall", "explain", "probe"):
        from cj import learning, study
        record = result["study"] = view.study
        subject = record["subject"]
        note = learning.explain(subject, record, study.explain(subject, record["report"]))
        decision = view.decision
        if decision["status"] == "conflict" and record["decision"]["status"] == "supported":
            disputed = decision["stages"][-1]
            note = (f'At {disputed["name"]}({disputed["input"]}), the surviving rules disagree. '
                    'CJ withholds the result and cannot use it for a lesson or action.')
            if req.action == "ask":
                result["reply"] = note
        if req.action == "study":
            result["reply"] = note
        elif req.action == "ask" and req.intent not in SEARCH_INTENTS and result["reply"] != note:
            if decision["status"] == "provisional" and "/" in view.state["subject"]:
                note = (f'The provisional forecast for {view.state["subject"]}({view.state["input"]}) '
                        f'is {decision["value"]}. It cannot authorize an action or lesson.')
                result["reply"] = note
            else:
                if view.state["verdict"] == "conflict" and req.intent is None:
                    result["reply"] = f'The current catalog cannot resolve {subject}({view.state["input"]}).'
                result["reply"] += " " + note
    return result


def main(argv=None):
    try:
        request = parse(argv)
        result = execute(request)
        print(plain_reply(result, request.intent) if request.reply
              else json.dumps(result, sort_keys=True, separators=(",", ":")))
    except (OSError, ValueError) as error:
        print(f"cj: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
