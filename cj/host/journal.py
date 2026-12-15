"""Continuum storage for a trusted local Linux directory.

A journal is a canonical JSON array followed by LF. The chain detects broken
records, not replacement of the whole file or rollback to a valid prefix.
The owner of the decision process must replay the meaning of each receipt.
"""

import fcntl
import hashlib
import json
import os
import secrets
import stat
from contextlib import contextmanager, suppress
from copy import deepcopy
from pathlib import Path


_GENESIS = "0" * 64
_LIMIT = 64 * 1024 * 1024
_FIELDS = {"seq", "op", "request", "result", "prev", "hash"}


def _encode(value):
    return json.dumps(value, separators=(",", ":"), sort_keys=True,
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def _digest(event):
    body = {k: v for k, v in event.items() if k != "hash"}
    return hashlib.sha256(_encode(body)).hexdigest()


def _validate(value, depth=0):
    """Use the same exact integer values as Origin, keeping booleans distinct."""
    if depth > 64:
        raise ValueError("Excessive nesting in journal record")
    if value is None or type(value) is bool:
        return
    if type(value) is int and -(1 << 63) <= value < (1 << 63):
        return
    if type(value) is str:
        value.encode("utf-8")
        return
    if type(value) is list:
        for item in value:
            _validate(item, depth + 1)
        return
    if type(value) is dict and all(type(key) is str for key in value):
        for key, item in value.items():
            _validate(key)
            _validate(item, depth + 1)
        return
    raise ValueError("Expected plain JSON values with signed 64-bit integers")


def _record(value):
    if type(value) is not dict:
        raise ValueError("Expected an object")
    _validate(value)


def _check_op(op):
    if op is not None and (type(op) is not str or not op.strip()):
        raise ValueError("Operation ID must be a nonempty string")
    _validate(op)


def _decode(raw):
    try:
        events = json.loads(raw.decode("ascii"))
        if not isinstance(events, list) or not events or raw != _encode(events) + b"\n":
            raise ValueError("Expected a nonempty canonical journal")
        previous, used = _GENESIS, set()
        for seq, event in enumerate(events, start=1):
            if (type(event) is not dict or event.keys() != _FIELDS
                    or type(event["seq"]) is not int or event["seq"] != seq
                    or event["prev"] != previous or event["hash"] != _digest(event)):
                raise ValueError(f"Invalid journal entry at {seq}")
            _record(event["request"])
            _record(event["result"])
            op = event["op"]
            _check_op(op)
            if op is not None:
                if op in used:
                    raise ValueError("Repeated operation ID in journal")
                used.add(op)
            previous = event["hash"]
        return events
    except RecursionError as exc:
        raise ValueError("Excessive nesting in journal") from exc


def _read(folder, name):
    try:
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_NOCTTY,
                     dir_fd=folder)
    except FileNotFoundError:
        return []
    except OSError as exc:
        raise ValueError("Cannot open journal safely") from exc
    info = os.fstat(fd)
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        os.close(fd)
        raise ValueError("Journal must be a regular file without other links")
    with os.fdopen(fd, "rb") as stream:
        raw = stream.read(_LIMIT + 1)
    if len(raw) > _LIMIT:
        raise ValueError("Journal exceeds 64 MiB")
    return _decode(raw)


def _publish(folder, name, events):
    raw = _encode(events) + b"\n"
    if len(raw) > _LIMIT:
        raise ValueError("Journal exceeds 64 MiB")
    temp = ".cj-" + secrets.token_hex(16)
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600, dir_fd=folder)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(fd)
        os.replace(temp, name, src_dir_fd=folder, dst_dir_fd=folder)
        os.fsync(folder)
    finally:
        with suppress(FileNotFoundError):
            os.unlink(temp, dir_fd=folder)


class Journal:
    def __init__(self, path):
        self.path = Path(path)
        if self.path.name in ("", ".."):
            raise ValueError("Expected a journal file path")

    @contextmanager
    def _locked(self, write):
        # A file lock on the journal itself would remain on the old inode
        # after replacement. The directory stays stable across every commit.
        try:
            if write:
                self.path.parent.mkdir(parents=True, exist_ok=True)
            folder = os.open(self.path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        except FileNotFoundError:
            if write:
                raise
            yield None
            return
        except OSError as exc:
            raise ValueError("Invalid journal directory") from exc
        try:
            fcntl.flock(folder, fcntl.LOCK_EX if write else fcntl.LOCK_SH)
            yield folder
        finally:
            os.close(folder)

    def read(self):
        with self._locked(False) as folder:
            return [] if folder is None else _read(folder, self.path.name)

    def append(self, request, apply, *, op=None, expected=None, replay=None):
        """Replay under lock before any retry, then commit apply(state, request) once."""
        _record(request)
        _check_op(op)
        if expected is not None and (type(expected) is not int or expected < 0):
            raise ValueError("Expected revision must be a nonnegative integer")
        with self._locked(True) as folder:
            events = _read(folder, self.path.name)
            state = deepcopy(events)
            if replay is not None:
                state = replay(state)
            if op is not None:
                for old in events:
                    if old["op"] == op:
                        if _encode(request) != _encode(old["request"]):
                            raise ValueError("Operation ID already used for a different request")
                        return old
            if expected is not None and expected != len(events):
                raise ValueError(f"Stale revision: expected {expected}, found {len(events)}")
            result = apply(state, deepcopy(request))
            _record(result)
            event = dict(seq=len(events) + 1, op=op, request=request, result=result,
                         prev=events[-1]["hash"] if events else _GENESIS)
            event["hash"] = _digest(event)
            _publish(folder, self.path.name, events + [event])
            return event
