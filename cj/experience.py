"""Translate observations into integer channels for the shared transformation.

Old journals are evidence sources only. Their checksums detect accidental
changes. They do not authenticate authors or certify old predictions. No
recipe, authority, simulated result or proposed action crosses this boundary.
"""

import hashlib
import json
import os
import re
import stat


def _check(ok):
    if not ok:
        raise ValueError("Invalid CJ measurement journal or reference")


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def _events(path):
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_NOCTTY
    with os.fdopen(os.open(path, flags), "rb") as f:
        info = os.fstat(f.fileno())
        _check(stat.S_ISREG(info.st_mode) and info.st_nlink == 1)
        raw = f.read((1 << 20) + 1)
    _check(len(raw) <= 1 << 20)
    try:
        doc = json.loads(raw.decode("ascii"))
        _check(type(doc) is dict and raw == _canonical(doc) + b"\n")
        digest = doc.pop("sha256", None)
        _check(digest == hashlib.sha256(_canonical(doc)).hexdigest())
    except RecursionError as exc:
        raise ValueError("Legacy journal exceeds nesting limits") from exc

    version = doc.get("version")
    _check(type(version) is int and version in (1, 2))
    keys = {"version", "profile", "events"}
    _check(set(doc) == (keys if version == 1 else keys | {"first"}))
    profile, events = doc["profile"], doc["events"]
    _check(type(profile) is str and re.fullmatch("[0-9a-f]{32}", profile))
    _check(type(events) is list and len(events) <= 256)
    first = doc.get("first", len(events) + 1)
    if version == 2:
        _check(type(first) is int and 1 <= first <= len(events))

    fields, seen = {"id", "op", "command", "state", "at"}, set()
    for seq, event in enumerate(events, 1):
        if seq >= first:
            fields.add("decision")
            _check(type(event) is dict and type(event.get("decision")) is dict)
        _check(type(event) is dict and set(event) == fields)
        _check(event["id"] == f"{profile}:{seq}" and event["at"] in (None, f"{profile}:{seq-1}"))
        op, command = event["op"], event["command"]
        _check(type(op) is str and re.fullmatch(r"[A-Za-z0-9._-]{1,64}", op) and op not in seen)
        _check(type(command) is str and 0 < len(command) <= 32)
        seen.add(op)
        yield seq, command.split(" "), event["state"]


def _name(token):
    _check(token != "cube" and re.fullmatch(r"[a-z]{1,8}", token))
    return token


def _number(token, digits=3):
    _check(0 < len(token) <= digits and token.isascii() and token.isdecimal()
           and (token == "0" or token[0] != "0"))
    return int(token)


def _reading(kind, value):
    if kind == "stream":
        _check(value in ("floats", "sinks"))
        return value
    return _number(value, 4 if kind == "teach" else 3)


def legacy(path):
    """Return sorted active final measurements. Reject an ambiguous import."""
    active, targets, catalogs, scopes = {}, {}, {}, {}
    used_plans = set()
    for seq, words, state in _events(path):
        name, x = "cube", None
        match words:
            case [("teach" | "trace") as kind, subject, at, y]:
                name, x = _name(subject), _number(at)
                if kind == "trace":
                    _check(catalogs.get(name) == "v3" and scopes.get(name) not in
                           ("induce", "invent", "invent2"))
                active[seq] = kind, name, x, _reading(kind, y)
            case ["ball" | "wood" | "marble" | "metal", y]:
                active[seq] = "stream", name, x, _reading("stream", y)
            case ["correct", key, _] | ["withdraw", key]:
                ref = _number(key)
                _check(ref in active)
                kind, name, x, old = active.pop(ref)
                if words[0] == "correct":
                    y = _reading(kind, words[2])
                    _check(y != old)
                    active[seq] = kind, name, x, y
            case ["catalog", version] | ["catalog", _, version]:
                if len(words) == 3:
                    name, x = _name(words[1]), 0
                _check(version in (("v1", "v2") if name == "cube" else ("v1", "v2", "v3", "v4")))
                _check(catalogs.get(name, "v1") != version)
                _check(not any(k == "trace" and n == name for k, n, _, _ in active.values()))
                catalogs[name] = version
                scopes.pop(name, None)
            case ["scope", subject, mode, *more]:
                name, x = _name(subject), 0
                _check(catalogs.get(name) == "v3")
                if more:
                    refs = [_number(k) for k in (mode, *more)]
                    _check(2 <= len(refs) <= 4 and sorted(set(refs)) == refs)
                    _check(all(r in targets and targets[r][0] == "learn" for r in refs))
                    lessons = {targets[r][1] for r in refs}
                    _check(len(lessons) == len(refs) and name not in lessons
                           and all(s != "cube" and "/" not in s for s in lessons))
                else:
                    _check(mode in ("saved", "auto", "induce", "invent", "invent2"))
                    if mode in ("induce", "invent", "invent2"):
                        _check(not any(k == "trace" and n == name for k, n, _, _ in active.values()))
                if mode == "auto":
                    _check(scopes.pop(name, None) is not None)
                else:
                    scopes[name] = mode
            case ["predict", subject, at]:
                names = [_name(s) for s in subject.split("/")]
                _check(len(set(names)) == len(names) <= 2)
                name, x = subject, _number(at)
            case ["predict" | "recover"]:
                pass
            case ["act" | "plan" | "learn" | "renew" | "execute" | "apply", key] | ["apply", key, _]:
                ref = _number(key)
                _check(ref in targets)
                source, name, x = targets[ref]
                allowed = {"execute": ("plan",), "apply": ("learn",)}
                _check(source in allowed.get(words[0], ("predict", "apply", "renew")))
                if words[0] == "execute":
                    _check(ref not in used_plans)
                    used_plans.add(ref)
                if len(words) == 3:
                    _check(name != "cube")
                    x = _number(words[2])
            case _:
                raise ValueError("Unknown legacy command")

        # Verify the measured subject, position and membership independently.
        # Neither the old answer nor its claimed permissions are inputs.
        targets[seq] = words[0], name, x
        _check(type(state) is dict and state.get("subject", "cube") == name)
        _check(type(state.get("input")) is type(x) and state.get("input") == x)
        ids = state.get("active")
        _check(type(ids) is list and all(type(i) is int for i in ids))
        _check(ids == [i for i, (_, n, _, _) in active.items() if n in name.split("/")])

    result = {}
    for kind, name, x, y in active.values():
        if kind == "teach":
            points = result.setdefault(name, {})
            if points.setdefault(x, y) != y:
                raise ValueError(f"Conflicting current measurements for {name}({x})")
    return [dict(name=name, points=[[x, y] for x, y in sorted(points.items())])
            for name, points in sorted(result.items())]


def features(history):
    """Read only previous symbols and integer functions of the current step."""
    t = len(history)
    if t < 12:
        raise ValueError("Expected at least twelve earlier observations")
    inputs = {f"lag{k}": history[t-k] for k in range(1, 13)}
    for k in (2, 3, 4):
        inputs[f"quotient{k}"] = history[t//k]
        inputs[f"mod{k}"] = t % k
        inputs[f"digit{k}"] = (t//k) % k
    if any(type(v) is not int for v in inputs.values()):
        raise ValueError("Expected integer observations")
    return inputs


def _points(points, minimum):
    if (not isinstance(points, (list, tuple)) or len(points) < minimum
            or any(not isinstance(p, (list, tuple)) or len(p) != 2
                   or any(type(v) is not int for v in p) for p in points)
            or any(a[0] >= b[0] for a, b in zip(points, points[1:]))):
        raise ValueError(f"Expected at least {minimum} ordered integer measurements")


def examples(points):
    """Project a gap-free sequence into rows for transform.fit and one open query."""
    _points(points, 13)
    history, rows = [], []
    for i, (x, y) in enumerate(points):
        if x != i:
            raise ValueError("A sequence must be consecutive starting at zero")
        if i >= 12:
            rows.append((i+1, features(history), y))
        history.append(y)
    return rows, features(history)


def changes(points, x):
    """Represent sparse measurements as per-unit changes for the same fit.

    A predicted change d maps back to a value as base + span * d.
    Never round nonintegral slopes or use a prediction as an endpoint.
    """
    _points(points, 2)
    if type(x) is not int:
        raise ValueError("Expected an integer query")
    rows = []
    for ref, ((a, start), (b, end)) in enumerate(zip(points, points[1:]), 2):
        change, remainder = divmod(end - start, b - a)
        if remainder:
            raise ValueError("No exact integer change across this gap")
        rows.append((ref, {"x": b}, change))
    origin, base = points[-1]
    return rows, {"x": x}, base, x - origin
