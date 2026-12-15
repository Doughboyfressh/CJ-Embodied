"""One ordered journal for a life. Only the caller knows how to derive a transition.

The hash chain detects corruption, not replacement by someone who can rewrite
the entire directory. All cooperating writers lock the directory so that the
lock survives an atomic file replacement. Use a trusted local directory.
"""

from contextlib import contextmanager
from copy import deepcopy
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import secrets
import stat


VERSION = 1
GENESIS = "0" * 64
MAX_BYTES = 64 * 1024 * 1024
_FIELDS = {"seq", "request", "result", "op", "hash", "prev"}


def _check(value, depth=0):
    """Enforce the same lossless integer JSON vocabulary on reads and writes."""
    if depth > 64:
        raise ValueError("Journal value is too deeply nested")
    if type(value) is dict and all(type(k) is str for k in value):
        for item in value.values():
            _check(item, depth + 1)
    elif type(value) is list:
        for item in value:
            _check(item, depth + 1)
    elif value is not None and type(value) not in (bool, int, str):
        raise ValueError("Expected integer JSON data with textual keys")


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def same(left, right):
    """Compare receipts without conflating JSON booleans and integers."""
    _check(left)
    _check(right)
    return _json(left) == _json(right)


def _request(request, op):
    if type(op) is not str or not 1 <= len(op) <= 128 or not op.isprintable() or not op.strip():
        raise ValueError("Provide a printable operation ID of 1 to 128 characters")
    if type(request) is not dict or type(request.get("kind")) is not str or not request["kind"]:
        raise ValueError("A journal request needs a kind")
    _check(request)


def _digest(row):
    return sha256(b"CJ/1\n" + _json({k: v for k, v in row.items() if k != "hash"})).hexdigest()


def _validate(events):
    if type(events) is not list or not events:
        raise ValueError("Expected a nonempty journal")
    seen = set()
    previous = GENESIS
    for n, row in enumerate(events, 1):
        if type(row) is not dict or set(row) != _FIELDS:
            raise ValueError(f"Invalid fields at event {n}")
        _request(row["request"], row["op"])
        _check(row["result"])
        if (type(row["seq"]) is not int or row["seq"] != n or row["op"] in seen
                or type(row["result"]) is not dict or (row["request"]["kind"] == "birth") != (n == 1)
                or row["prev"] != previous or row["hash"] != _digest(row)):
            raise ValueError(f"Invalid journal event {n}")
        previous = row["hash"]
        seen.add(row["op"])


def _encode(events):
    return _json(dict(version=VERSION, head=events[-1]["hash"], events=events)) + b"\n"


@contextmanager
def _locked(path, write):
    path = Path(path)
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(directory, fcntl.LOCK_EX if write else fcntl.LOCK_SH)
        yield directory, path.name
    finally:
        os.close(directory)


def _read(directory, name):
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    with os.fdopen(os.open(name, flags, dir_fd=directory), "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError("Expected a regular journal with one link")
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("Journal exceeds the size limit")
    try:
        envelope = json.loads(raw.decode("ascii"))
    except (ValueError, RecursionError) as exc:
        raise ValueError("Unreadable journal") from exc
    if type(envelope) is not dict or type(envelope.get("version")) is not int or envelope["version"] != VERSION:
        raise ValueError("Unsupported journal version")
    events = envelope.get("events")
    _validate(events)
    # Full canonical comparison also catches duplicate keys and trailing bytes.
    if raw != _encode(events):
        raise ValueError("Invalid journal head or encoding")
    return events


def read(path):
    """Read a consistent, structurally checked snapshot. Replay before using it."""
    with _locked(path, False) as location:
        return _read(*location)


def verify(events, derive):
    """Recompute every result from strictly earlier experience."""
    _validate(events)
    prefix = []
    for event in events:
        actual = derive(prefix, deepcopy(event["request"]))
        if not same(actual, event["result"]):
            raise ValueError(f"Replay disagrees at event {event['seq']}")
        prefix.append(deepcopy(event))


def _publish(directory, name, raw):
    if len(raw) > MAX_BYTES:
        raise ValueError("Journal exceeds the size limit")
    temp = ".cj-" + secrets.token_hex(16)
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600, dir_fd=directory)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, name, src_dir_fd=directory, dst_dir_fd=directory)
    except BaseException:
        try:
            os.unlink(temp, dir_fd=directory)
        except FileNotFoundError:
            pass
        raise
    # If this fails, the new event may already be visible. Retrying the
    # same operation syncs the directory again without applying it twice.
    os.fsync(directory)


def append(path, request, op, derive, *, expected=None, verify_all=None):
    """Commit once under lock, or return the original event and current history.

    A caller with a single-pass replay can supply verify_all(events), which
    must reject any incorrect result. No callback receives the writable log.
    """
    _request(request, op)
    request = deepcopy(request)
    if expected is not None and (type(expected) is not int or expected < 0):
        raise ValueError("Expected a nonnegative revision")
    with _locked(path, True) as (directory, name):
        try:
            events = _read(directory, name)
        except FileNotFoundError:
            events = []
        if events:
            if verify_all is None:
                verify(events, derive)
            elif verify_all(deepcopy(events)) is False:
                raise ValueError("Journal replay failed")
        for prior in events:
            if prior["op"] == op:
                if not same(prior["request"], request):
                    raise ValueError("Operation ID already used for another request")
                os.fsync(directory)
                return events, prior, True
        if expected is not None and expected != len(events):
            raise ValueError("Stale journal revision")
        if (request["kind"] == "birth") != (not events):
            raise ValueError("Exactly one birth must start a life")
        result = derive(deepcopy(events), deepcopy(request))
        if type(result) is not dict:
            raise ValueError("Expected a transition result")
        _check(result)
        row = dict(seq=len(events) + 1, op=op, request=request, result=result,
                   prev=events[-1]["hash"] if events else GENESIS)
        row["hash"] = _digest(row)
        events.append(row)
        _publish(directory, name, _encode(events))
        return events, row, False
