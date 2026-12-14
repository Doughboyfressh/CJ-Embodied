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
_OUTPUT = re.compile(r"0|[1-9][0-9]{0,3}")

# Arity is part of the public interface. Never pass a raw CLI string to Origin.
READS = {"status": 0, "history": 0, "topics": 0, "ask": 0, "recall": 1, "explain": 1, "simulate": 1}
WRITES = {"observe": 2, "teach": 3, "withdraw": 1, "correct": 2,
          "predict": 0, "catalog": 1, "recover": 0,
          "plan": 1, "act": 1, "learn": 1, "apply": 1, "execute": 1}
COMMANDS = {"init": 0, **READS, **WRITES}
EXTRA_ARITIES = {"ask": 2, "predict": 2, "apply": 2}

_COMMON = {
    "catalog": str, "generation": int, "epoch": int, "verdict": str,
    "active": list, "answer": bool,
    "act": bool, "learn": bool, "ticks": int, "score": int,
}
_STREAM = {**_COMMON, "rules": list, "floating": list}
_AFFINE = {**_COMMON, "subject": str, "input": int, "value": int, "stages": list}
_WITHHELD = {**_AFFINE, "value": type(None)}
_STAGE = {"name": str, "input": int, "rules": list}
_RULE = {"slope": int, "intercept": int}


def _shape(record, fields):
    # Python considers False == 0. Check exact types before comparing with replay.
    return type(record) is dict and {k: type(v) for k, v in record.items()} == fields


def _valid_proof(state):
    if type(state) is not dict:
        return False
    if state.get("catalog") == "affine-v1":
        fields = _AFFINE if state.get("verdict") == "value" else _WITHHELD
        if not _shape(state, fields) or not 1 <= len(state["stages"]) <= 2:
            return False
        for stage in state["stages"]:
            if (not _shape(stage, _STAGE) or len(stage["rules"]) > 10
                    or not all(_shape(rule, _RULE) for rule in stage["rules"])):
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
    for i, event in enumerate(events, 1):
        if type(event) is not dict or set(event) != {"id", "command", "state", "op", "at"}:
            raise ValueError("Invalid event fields.")
        if event["id"] != f"{profile}:{i}" or event["at"] not in (None, f"{profile}:{i - 1}"):
            raise ValueError("Invalid event identity or revision.")
        op = event["op"]
        if type(op) is not str or not OP_ID.fullmatch(op) or op in seen:
            raise ValueError("Invalid or duplicate operation ID.")
        seen.add(op)
        command = event["command"]
        if (type(command) is not str or len(command) > 32
                or not re.fullmatch(r"[a-z]+(?: [a-z0-9/]+){0,3}", command)):
            raise ValueError("Invalid journal command.")
        if not _valid_proof(event["state"]):
            raise ValueError("Invalid decision proof.")


def _json(value: dict) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def _encode(doc: dict) -> bytes:
    body = {"version": 1, **doc}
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
    if not re.fullmatch(r"0|[1-9][0-9]{0,2}", text):
        raise ValueError("expected an input from 0 to 999 without leading zeros")
    return text


def _question(subject: str, x: str) -> str:
    engine.subjects(subject)
    return f"{subject} {_input(x)}"


def _canonical(action, args, profile, events):
    if action == "teach":
        name, x, y = args
        if "/" in name or not _OUTPUT.fullmatch(y):
            raise ValueError("expected a single name, input and result from 0 to 9999")
        return f"teach {_question(name, x)} {y}"
    if action == "predict" and args:
        return "predict " + _question(*args)
    if action == "observe":
        obj, outcome = args
        if obj not in ("ball", "wood", "marble", "metal") or outcome not in ("floats", "sinks"):
            raise ValueError("expected ball, wood, marble or metal followed by floats or sinks")
        return f"{obj} {outcome}"
    if action == "catalog":
        if not re.fullmatch("v[0-9]+", args[0]):
            raise ValueError("expected a catalog version")
        return "catalog " + args[0]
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


def resolve(path: Path, action: str, args=(), *, op=None, at=None, native=False) -> Snapshot:
    """The only profile entry point. Callers provide requests, never proofs."""
    if (type(action) is not str or action not in COMMANDS or not isinstance(args, (tuple, list))
            or len(args) not in (COMMANDS[action], EXTRA_ARITIES.get(action))
            or any(type(arg) is not str for arg in args)):
        raise ValueError("unknown command or incorrect arguments")
    writing = action in WRITES
    if writing:
        if not isinstance(op, str) or not OP_ID.fullmatch(op):
            raise ValueError("provide --op with 1 to 64 letters, digits, dots, underscores or hyphens")
    elif op is not None or at is not None:
        raise ValueError("only appends accept --op and --at")
    if action == "init":
        initial = engine.run([], native=native)[0]
        return Snapshot(_init(path), [], initial)

    with _locked(path, writing) as directory:
        doc = _decode(_read(directory, path.name))
        profile, events = doc["profile"], doc["events"]
        commands = [event["command"] for event in events]
        prior = None
        number = None
        query = None
        if writing:
            command = _canonical(action, args, profile, events)
            prior = next((e for e in events if e["op"] == op), None)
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
        elif action in ("ask", "history", "topics"):
            query = _question(*args) if args else "cube"
        elif args:
            number = _reference(args[0], profile, events)

        # One replay under the lock. Verify every receipt including those issued
        # by the other backend. Discard even a valid prefix if replay failed.
        view = None
        if action == "status":
            view = 0
        elif action in ("recall", "explain"):
            view = number
        preview = number if action == "simulate" else None
        states = engine.run(commands, native=native, preview=preview, view=view, query=query)
        # Initial proof, saved receipts, current proof, then any view or
        # preview. For a new write the proposed event is the current proof.
        has_details = preview is not None or view is not None
        if len(states) != len(events) + 2 + int(has_details):
            raise ValueError("unexpected number of proofs")
        details = states.pop() if has_details else None
        for n, event in enumerate(events, 1):
            if event["state"] != states[n]:
                raise ValueError(f"stored proof differs from replay at event {n}")
        state = states[-1]
        if not writing:
            return Snapshot(profile, events, state, number=number, details=details)
        if prior is not None:
            # A retried operation may have died between rename and directory sync.
            _sync_directory(directory)
            return Snapshot(profile, events, state, receipt=prior, duplicate=True)

        receipt = dict(id=f"{profile}:{len(events) + 1}", command=command,
                       state=state, op=op, at=at)
        events.append(receipt)
        _validate(doc)
        _publish(directory, path.name, _encode(doc))
        return Snapshot(profile, events, state, receipt=receipt)
