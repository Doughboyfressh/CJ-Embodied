"""Continuum profile storage on Linux. Origin validates the meaning of each proof."""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import re
import stat
import uuid
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from pathlib import Path

from . import engine

MAX_EVENTS = 256
MAX_BYTES = 1 << 20
OP_ID = re.compile(r"[a-zA-Z0-9._-]{1,64}")
_INPUT = re.compile(r"0|[1-9][0-9]{0,2}")
_OUTPUT = re.compile(r"0|[1-9][0-9]{0,3}")
_COMMAND = re.compile(r"[a-z]+(?: [a-z0-9/]+){0,3}")
_SCOPE = re.compile(r"scope [a-z]{1,8} (?:saved|auto|induce|invent2?|"
                    r"[1-9][0-9]{0,2}(?: [1-9][0-9]{0,2}){1,3})")

# Arity is part of the public interface. Never pass a raw CLI string to Origin.
READS = {"status": 0, "history": 0, "topics": 0, "ask": 0, "study": 1,
         "recall": 1, "explain": 1, "simulate": 1, "probe": 2}
WRITES = {"observe": 2, "teach": 3, "trace": 3, "scope": 2, "withdraw": 1, "correct": 2,
          "predict": 0, "renew": 1, "catalog": 1, "recover": 0,
          "plan": 1, "act": 1, "learn": 1, "apply": 1, "execute": 1}
COMMANDS = {"init": 0, **READS, **WRITES}
EXTRA_ARITIES = {"ask": 2, "predict": 2, "apply": 2, "catalog": 2}
ARITIES = frozenset({*COMMANDS.items(), *EXTRA_ARITIES.items(), ("ask", 1),
                     *(("scope", n + 1) for n in range(2, engine.DISCOVERY_LIMIT + 1))})

_COMMON = {
    "catalog": str, "generation": int, "epoch": int, "verdict": str,
    "active": list, "answer": bool,
    "act": bool, "learn": bool, "ticks": int, "score": int,
}
_STREAM = {**_COMMON, "rules": list, "floating": list}
_NUMERIC = {**_COMMON, "subject": str, "input": int, "value": int, "stages": list}
_WITHHELD = {**_NUMERIC, "value": type(None)}
_STAGE = {"name": str, "input": int, "rules": list}
_DISCOVERY = {**_STAGE, "scope": list, "pairs": list}
_PINNED = {**_DISCOVERY, "binding": int, "expired": list}
_INDUCED = {**_PINNED, "routes": list}
_ROUTE = {"lessons": list, "cuts": list, "thin": list, "outputs": list}
_INVENTED = {**_PINNED, "operators": list}
_OPERATOR = {"branches": list, "tests": list, "table": int, "exceptions": list,
             "ready": bool, "selected": int, "output": int}
_FAILED_OPERATOR = {**_OPERATOR, "output": type(None)}
_PAIR = {"first": int, "second": int, "intermediate": int, "value": int}
_OUT_OF_RANGE = {**_PAIR, "value": type(None)}
_FAILED_FIRST = {**_OUT_OF_RANGE, "intermediate": type(None)}
_PATH = {**_PAIR, "path": list}
_PARTIAL_PATH = {**_PATH, "value": type(None)}
_PARTIAL_FIRST = {**_PARTIAL_PATH, "intermediate": type(None)}
_RULE = {"slope": int, "intercept": int}
_CURVE = {**_RULE, "square": int}
_CYCLE = {"cycle": list}


def _shape(record, fields):
    # Python considers False == 0. Check exact types before comparing with replay.
    return type(record) is dict and {k: type(v) for k, v in record.items()} == fields


def _valid_pair(pair, pinned):
    if _shape(pair, _PAIR) or _shape(pair, _OUT_OF_RANGE):
        return True
    if not pinned:
        return False
    if _shape(pair, _FAILED_FIRST):
        return True
    # A nested recipe can stop inside the first lesson, before the
    # intermediate at the boundary between lessons is available. A
    # conditional is one step and may itself fail without a scalar result.
    if not any(_shape(pair, fields) for fields in (_PATH, _PARTIAL_PATH, _PARTIAL_FIRST)):
        return False
    path = pair["path"]
    return (1 <= len(path) <= engine.STEP_LIMIT and all(type(n) is int for n in path[:-1])
            and (type(path[-1]) is int or (path[-1] is None and pair["value"] is None)))


def _valid_route(route, scope):
    if not _shape(route, _ROUTE):
        return False
    size = len(route["lessons"])
    return (1 <= size <= engine.RUN_LIMIT
            and all(type(n) is int and n in scope for n in route["lessons"])
            and len(route["thin"]) == size and all(type(flag) is bool for flag in route["thin"])
            and len(route["cuts"]) == size - 1
            and all(type(cut) is list and len(cut) == 2 and all(type(x) is int for x in cut)
                    and 0 <= cut[0] <= cut[1] < 999 for cut in route["cuts"])
            and 1 <= len(route["outputs"]) <= min(2, size)
            and all(x is None or type(x) is int for x in route["outputs"]))


def _valid_operator(op, scope):
    if not (_shape(op, _OPERATOR) or _shape(op, _FAILED_OPERATOR)):
        return False
    branches, tests, exceptions = op["branches"], op["tests"], op["exceptions"]
    if (not 1 <= len(branches) <= 2 or len(tests) > 2
            or any(type(n) is not int or n not in scope for n in branches + tests)
            or op["selected"] not in branches or len(set(branches)) != len(branches)
            or tests != sorted(set(tests))):
        return False
    if tests:
        return (len(branches) == 2 and not exceptions
                and (op["table"] == 2 if len(tests) == 1 else op["table"] in engine.RELATION_TABLES))
    return (op["table"] == 0 and bool(exceptions) == (len(branches) == 2)
            and len(exceptions) <= engine.EXCEPTION_LIMIT
            and all(type(x) is int and 0 <= x <= 999 for x in exceptions)
            and exceptions == sorted(set(exceptions)))


def _valid_rule(rule, mode):
    if _shape(rule, _RULE):
        return True
    if _shape(rule, _CURVE):
        return mode != "affine-v1" and rule["square"] == 1
    if mode != engine.CYCLE or not _shape(rule, _CYCLE):
        return False
    slots = rule["cycle"]
    return (2 <= len(slots) <= 4 and any(value is not None for value in slots)
            and all(value is None or (type(value) is int and 0 <= value <= 9999) for value in slots))


def _valid_stage(stage, mode):
    # A discovery receipt keeps lesson references and attempted intermediate
    # values. Origin will verify their meaning on replay, including any
    # candidate that failed to produce a legal input to the second lesson.
    if mode == engine.DISCOVERY:
        induced = _shape(stage, _INDUCED)
        invented = _shape(stage, _INVENTED)
        pinned = induced or invented or _shape(stage, _PINNED)
        if not pinned and not _shape(stage, _DISCOVERY):
            return False
        if not all(type(n) is int for n in stage["scope"]):
            return False
        count = len(stage["scope"])
        if pinned:
            limit = engine.INDUCTION_LIMIT if induced or invented else engine.DISCOVERY_LIMIT
            if not 2 <= count <= limit:
                return False
            if not all(type(n) is int for n in stage["expired"]):
                return False
            if induced or invented:
                if induced:
                    candidates, cap, valid = stage["routes"], engine.ROUTE_LIMIT, _valid_route
                else:
                    candidates, cap, valid = stage["operators"], engine.OPERATOR_LIMIT, _valid_operator
                return (not stage["rules"] and not stage["pairs"]
                        and (not stage["expired"] or not candidates)
                        and len(candidates) <= cap
                        and all(valid(candidate, stage["scope"]) for candidate in candidates))
            if stage["expired"] and (stage["rules"] or stage["pairs"]):
                return False
        elif count > engine.DISCOVERY_LIMIT:
            return count == engine.DISCOVERY_LIMIT + 1 and not stage["rules"] and not stage["pairs"]
        if (len(stage["pairs"]) > count * (count - 1)
                or not all(_valid_pair(p, pinned) for p in stage["pairs"])):
            return False
    elif not _shape(stage, _STAGE):
        return False
    limit = 23 if mode == engine.CYCLE else 10 if mode == "affine-v1" else 20
    return len(stage["rules"]) <= limit and all(_valid_rule(rule, mode) for rule in stage["rules"])


def _valid_proof(state):
    if type(state) is not dict or type(state.get("catalog")) is not str:
        return False
    catalog = state["catalog"]
    if catalog in engine.NUMERIC_CATALOGS:
        fields = _NUMERIC if state.get("verdict") == "value" else _WITHHELD
        if not _shape(state, fields):
            return False
        try:
            modes = engine.numeric_modes(catalog, engine.subjects(state["subject"]))
        except ValueError:
            return False
        if not 1 <= len(state["stages"]) <= len(modes):
            return False
        if not all(_valid_stage(stage, mode) for stage, mode in zip(state["stages"], reversed(modes))):
            return False
    elif (not _shape(state, _STREAM) or state["catalog"] not in ("v1", "v2")
          or any(type(r) is not str for k in ("rules", "floating") for r in state[k])):
        return False
    return all(type(n) is int for n in state["active"])


def _validate(doc: dict) -> None:
    if set(doc) != {"profile", "events"}:
        raise ValueError("Invalid profile fields.")
    profile, events = doc["profile"], doc["events"]
    if type(profile) is not str or not re.fullmatch("[0-9a-f]{32}", profile):
        raise ValueError("Invalid profile identity.")
    if type(events) is not list or len(events) > MAX_EVENTS:
        raise ValueError("Expected at most 256 events.")

    seen = set()
    fields = {"id", "command", "state", "op", "at"}
    for i, event in enumerate(events, 1):
        if type(event) is dict and "decision" in event:
            fields.add("decision")
            if type(event["decision"]) is not dict:
                raise ValueError("Invalid decision record.")
        if type(event) is not dict or set(event) != fields:
            raise ValueError("Invalid event fields.")
        if event["id"] != f"{profile}:{i}" or event["at"] not in (None, f"{profile}:{i - 1}"):
            raise ValueError("Invalid event identity or revision.")
        op = event["op"]
        if type(op) is not str or not OP_ID.fullmatch(op) or op in seen:
            raise ValueError("Invalid or duplicate operation ID.")
        seen.add(op)
        command = event["command"]
        if type(command) is not str or len(command) > 32:
            raise ValueError("Invalid journal command.")
        pattern = _SCOPE if command.startswith("scope ") else _COMMAND
        if not pattern.fullmatch(command):
            raise ValueError("Invalid journal command.")
        if not _valid_proof(event["state"]):
            raise ValueError("Invalid decision proof.")


def _json(value: dict) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def _encode(doc: dict) -> bytes:
    # A v1 prefix remains byte-for-byte reproducible. All appends from
    # the first v2 decision onward must include the executable result.
    first = next((i for i, e in enumerate(doc["events"], 1)
                  if type(e) is dict and "decision" in e), None)
    body = {"version": 1, **doc} if first is None else {"version": 2, "first": first, **doc}
    body["sha256"] = hashlib.sha256(_json(body)).hexdigest()
    return _json(body) + b"\n"


def _decode(raw: bytes) -> dict:
    try:
        envelope = json.loads(raw.decode("ascii"))
    except (ValueError, RecursionError) as exc:
        raise ValueError("Unreadable profile.") from exc
    if type(envelope) is not dict or not {"profile", "events"} <= envelope.keys():
        raise ValueError("Invalid profile format.")
    doc = {"profile": envelope["profile"], "events": envelope["events"]}
    _validate(doc)
    # Compare the complete canonical encoding to reject duplicate keys and trailing data.
    if _encode(doc) != raw:
        raise ValueError("Profile checksum, format or version mismatch.")
    return doc


@contextmanager
def _locked(path: Path, write: bool) -> Iterator[int]:
    if not path.name or path.name == "..":
        raise ValueError("Expected a profile filename.")
    # A file lock on the profile inode would be lost on replacement. Its parent
    # stays stable, at the cost of serializing profiles in the same directory.
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX if write else fcntl.LOCK_SH)
        yield fd
    finally:
        os.close(fd)


def _read(directory: int, name: str) -> bytes:
    def opener(filename: str, flags: int) -> int:
        safe = flags | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_NOCTTY
        return os.open(filename, safe, dir_fd=directory)

    with open(name, "rb", opener=opener) as source:
        info = os.fstat(source.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError("Expected a regular profile with one link.")
        raw = source.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("Profile exceeds the size limit.")
    return raw


def _publish(directory: int, name: str, raw: bytes) -> None:
    if len(raw) > MAX_BYTES:
        raise ValueError("Profile exceeds the size limit.")
    temp = f".cj-{uuid.uuid4().hex}.tmp"
    fd = os.open(temp, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600, dir_fd=directory)
    try:
        with os.fdopen(fd, "wb") as target:
            target.write(raw)
            target.flush()
            os.fsync(fd)
        os.replace(temp, name, src_dir_fd=directory, dst_dir_fd=directory)
    except BaseException:
        with suppress(FileNotFoundError):
            os.unlink(temp, dir_fd=directory)
        raise
    _sync_directory(directory)


def _sync_directory(directory: int) -> None:
    try:
        os.fsync(directory)
    except OSError as exc:
        raise OSError("Profile visible but durability uncertain. Check status before retrying.") from exc


def _init(path: Path) -> str:
    """Create an empty profile without resetting any existing history."""
    with _locked(path, True) as directory:
        try:
            os.stat(path.name, dir_fd=directory, follow_symlinks=False)
        except FileNotFoundError:
            profile = uuid.uuid4().hex
            _publish(directory, path.name, _encode({"profile": profile, "events": []}))
            return profile
        raise FileExistsError("Profile path already exists.")


def _reference(value: str, profile: str, events: list) -> int:
    prefix, _, local = value.partition(":")
    if (prefix != profile or not re.fullmatch("[1-9][0-9]{0,2}", local)
            or int(local) > len(events)):
        raise ValueError("expected an existing PROFILE:N from this profile")
    return int(local)


def _input(text: str) -> str:
    if not _INPUT.fullmatch(text):
        raise ValueError("expected an input from 0 to 999 without leading zeros")
    return text


def _question(subject: str, x: str) -> str:
    engine.subjects(subject)
    return f"{subject} {_input(x)}"


def _unique(matches, description):
    if not matches:
        raise ValueError(f"No matching {description}.")
    if len(matches) > 1:
        raise ValueError(f"Ambiguous {description}. Use PROFILE:N references.")
    return matches[0]


def _named_references(action, args, lookup, events):
    # Resolve names under the same lock as the read. These are only proposed
    # references until replay verifies the complete journal and the request.
    name, x = args
    if "/" in name:
        raise ValueError("expected a single prediction name")
    _question(name, x)
    if action == "ask" and not re.fullmatch(r"0|-?[1-9][0-9]{0,6}", lookup[0]):
        raise ValueError("expected an integer prediction without leading zeros")
    matches = []
    for event in events:
        state = event["state"]
        if (state.get("subject") == name and str(state["input"]) == x
                and event["command"].startswith(("predict ", "apply ", "renew "))
                and (action == "probe" or (state["answer"] and str(state["value"]) == lookup[0]))):
            matches.append(event["id"])
    description = f"saved prediction for {name}({x})"
    if action == "ask":
        description += f" with result {lookup[0]}"
    prediction = _unique(matches, description)
    if action == "ask":
        return [prediction]

    # Origin's latest receipt for the measured name supplies the live IDs.
    # Follow only corrections descended from a matching final observation.
    # A trace, even a corrected trace at the same input, is a different fact.
    target = _question(*lookup)
    if "/" in target:
        raise ValueError("expected a single observation name")
    measurements = set()
    active = []
    for n, event in enumerate(events, 1):
        if event["state"].get("subject") == lookup[0]:
            active = event["state"]["active"]
        command = event["command"]
        if command.startswith(f"teach {target} ") or (
                command.startswith("correct ") and int(command.split()[1]) in measurements):
            measurements.add(n)
    reports = [events[n - 1]["id"] for n in active if n in measurements]
    return [prediction, _unique(reports, f"active observation of {lookup[0]}({lookup[1]})")]


def _canonical(action, args, profile, events, prior_command=None):
    if action == "scope":
        name, *members = args
        if len(engine.subjects(name)) != 1:
            raise ValueError("expected a single name for a scope change")
        if len(members) == 1:
            if members[0] not in ("saved", "auto", "induce", "invent"):
                raise ValueError("expected saved, auto, induce, invent or two to four lesson IDs")
            # Keep the original search version on a retry. The caller
            # still checks the exact command and snapshot under the lock.
            if members[0] == "invent" and prior_command != f"scope {name} invent":
                return f"scope {name} invent2"
            return f"scope {name} {members[0]}"
        ids = [_reference(member, profile, events) for member in members]
        if ids != sorted(set(ids)):
            raise ValueError("expected distinct lesson IDs in increasing order")
        return f"scope {name} " + " ".join(map(str, ids))
    if action in ("teach", "trace"):
        name, x, y = args
        if action == "trace" and ("/" in name or not _INPUT.fullmatch(y)):
            raise ValueError("expected a single name, input and first-step result from 0 to 999")
        if action == "teach" and ("/" in name or not _OUTPUT.fullmatch(y)):
            raise ValueError("expected a single name, input and result from 0 to 9999")
        return f"{action} {_question(name, x)} {y}"
    if action == "predict" and args:
        return "predict " + _question(*args)
    if action == "observe":
        obj, outcome = args
        if obj not in ("ball", "wood", "marble", "metal") or outcome not in ("floats", "sinks"):
            raise ValueError("expected ball, wood, marble or metal followed by floats or sinks")
        return f"{obj} {outcome}"
    if action == "catalog":
        if not re.fullmatch("v[0-9]+", args[-1]):
            raise ValueError("expected a catalog version")
        if len(args) == 2 and len(engine.subjects(args[0])) != 1:
            raise ValueError("expected a single name for a catalog change")
        return "catalog " + " ".join(args)
    if args:
        local = _reference(args[0], profile, events)
        if action == "correct":
            replacement = args[1]
            if replacement not in ("floats", "sinks") and not _OUTPUT.fullmatch(replacement):
                raise ValueError("expected floats, sinks or a result from 0 to 9999")
            return f"correct {local} {replacement}"
        if action == "apply" and len(args) == 2:
            return f"apply {local} {_input(args[1])}"
        return f"{action} {local}"
    return action


@dataclass(frozen=True)
class Snapshot:
    """Detached result. Editing an event in memory cannot publish a change."""
    profile: str
    events: list
    state: dict
    receipt: dict | None = None
    duplicate: bool = False
    number: int | None = None
    details: dict | None = None
    omitted: int | None = None
    consultation: dict | None = None
    decision: dict | None = None
    original: dict | None = None
    without: dict | None = None
    study: dict | None = None


def resolve(path: Path, action: str, args=(), *, op=None, at=None, native=False, lookup=None) -> Snapshot:
    """The only profile entry point. Callers provide requests, never proofs."""
    if (type(action) is not str or not isinstance(args, (tuple, list))
            or (action, len(args)) not in ARITIES
            or any(type(arg) is not str for arg in args)):
        raise ValueError("unknown command or incorrect arguments")
    if lookup is not None and (type(lookup) is not tuple or len(args) != 2
                               or (action, len(lookup)) not in (("ask", 1), ("probe", 2))
                               or any(type(arg) is not str for arg in lookup)):
        raise ValueError("invalid named question")
    writing = action in WRITES
    if writing:
        if not isinstance(op, str) or not OP_ID.fullmatch(op):
            raise ValueError("provide --op with 1 to 64 letters, digits, dots, underscores or hyphens")
    elif op is not None or at is not None:
        raise ValueError("only appends accept --op and --at")
    if action == "init":
        initial = engine.run([], native=native)
        return Snapshot(_init(path), [], initial[0], decision=initial.current.decision)

    with _locked(path, writing) as directory:
        doc = _decode(_read(directory, path.name))
        profile, events = doc["profile"], doc["events"]
        if lookup is not None:
            args = _named_references(action, args, lookup, events)
        commands = [event["command"] for event in events]
        prior = None
        number = None
        query = None
        study = None
        followup = action == "ask" and len(args) == 1
        if writing:
            prior = next((e for e in events if e["op"] == op), None)
            command = _canonical(action, args, profile, events, prior["command"] if prior else None)
            if prior is not None:
                if (prior["command"], prior["at"]) != (command, at):
                    raise ValueError("operation ID is already bound to a different request")
                # A retry returns the original receipt and the current proof
                # for its target. The latest event might concern another name.
                query = "@" + prior["id"].split(":")[1]
            else:
                if at is not None and at != f"{profile}:{len(events)}":
                    raise ValueError("stale or foreign snapshot")
                commands.append(command)
        elif action in ("ask", "history", "topics") and not followup:
            query = _question(*args) if args else "cube"
        elif action == "study":
            study = args[0]
        elif args:
            number = _reference(args[0], profile, events)

        # One replay under the lock. Verify every receipt including those issued
        # by the other backend. Discard even a valid prefix if replay failed.
        # A follow-up uses the saved target. No caller-supplied input can
        # redirect it, and the current state and audit come from one replay.
        audit = followup or action in ("recall", "explain")
        view = number if audit else (0 if action == "status" else None)
        preview = number if action == "simulate" else None
        omitted = _reference(args[1], profile, events) if action == "probe" else None
        probe = (number, omitted) if omitted is not None else None
        states = engine.run(commands, native=native, preview=preview, view=view, query=query,
                            audit=audit, probe=probe, study=study, profile=profile)
        # After the initial proof and saved receipts, a study adds only its
        # observations. Other requests add a current proof and optional details.
        extra = preview is not None or view is not None or probe is not None
        if len(states) != len(events) + 2 + int(extra):
            raise ValueError("unexpected number of proofs")
        details = states.pop() if extra or study is not None else None
        for n, event in enumerate(events, 1):
            current_format = "decision" in event
            if current_format and _json(event["decision"]) != _json(states.original[n]):
                raise ValueError(f"stored decision differs from replay at event {n}")
            if event["state"] != (states.recorded[n] if current_format else states[n]):
                raise ValueError(f"stored proof differs from replay at event {n}")
        outcome = states.current
        state = outcome.state
        result = dict(decision=outcome.decision, study=outcome.record,
                      original=states.original.get(number),
                      without=states.without.decision if states.without else None)
        if not writing:
            return Snapshot(profile, events, state, number=number, details=details,
                            omitted=omitted, consultation=outcome.evidence, **result)
        if prior is not None:
            # A retried operation may have died between rename and directory sync.
            _sync_directory(directory)
            return Snapshot(profile, events, state, receipt=prior, duplicate=True, **result)

        receipt = dict(id=f"{profile}:{len(events) + 1}", command=command,
                       state=state, decision=outcome.decision, op=op, at=at)
        events.append(receipt)
        _validate(doc)
        _publish(directory, path.name, _encode(doc))
        return Snapshot(profile, events, state, receipt=receipt, **result)
