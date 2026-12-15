"""Check proposed transformations on native Origin and the Fabric VM.

Only signed 32-bit observations and queries cross the boundary. A projection
has up to three inputs and 4,096 training rows. Batch at most 4,096 queries
and 32,768 words per execution. An unknown cell returns a single '?' line.
The host never sends a learned answer to either backend.
"""

import fcntl
import hashlib
import os
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_BUILD = _ROOT / "build"
_SOURCE = Path("cj/transform.ori")


def _run(args, payload=b""):
    response = subprocess.run(args, input=payload, capture_output=True, timeout=90)
    if response.returncode:
        # Even if a previous table printed a valid result, discard the whole batch.
        message = response.stderr[:512].decode("utf8", "replace").strip()
        raise ValueError(message or "Origin execution failed")
    return response.stdout


def _snapshot():
    cc = shutil.which(os.getenv("CC") or "cc")
    if cc is None:
        raise ValueError("Origin requires a C compiler")
    files = {}
    key = hashlib.sha256()
    compiler = Path(cc).resolve()
    key.update(os.fsencode(compiler) + b"\0")
    key.update(hashlib.sha256(compiler.read_bytes()).digest())
    for path in (_ROOT / _SOURCE, _ROOT / "origin.sh", _ROOT / "tools/bootstrap.sh",
                 _ROOT / "origin/bootstrap/seed.py", _ROOT / "origin/runtime/origin.h",
                 *sorted(_ROOT.glob("origin/compiler/*.ori")), *sorted(_ROOT.glob("fabric/*.[ch]"))):
        name = path.relative_to(_ROOT)
        files[name] = path.read_bytes()
        key.update(os.fsencode(name) + b"\0")
        key.update(hashlib.sha256(files[name]).digest())
    return key.hexdigest(), files


def _executables():
    # Build from the hashed sources in a private checkout. A concurrent
    # origin.sh build or a stale compiler/VM cannot affect this pair.
    _BUILD.mkdir(exist_ok=True)
    with (_BUILD / "transform.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        digest, files = _snapshot()
        target = _BUILD / f"transform-{digest}"
        if not target.is_dir():
            with tempfile.TemporaryDirectory(dir=_BUILD) as tmp:
                work = Path(tmp)
                for name, data in files.items():
                    (work / name).parent.mkdir(parents=True, exist_ok=True)
                    (work / name).write_bytes(data)
                pair = work / "pair"
                pair.mkdir()
                driver = ["sh", work / "origin.sh"]
                _run([*driver, "compile", work / _SOURCE, pair / "native"])
                (pair / "transform.fab").write_bytes(_run([*driver, "emit-fabric", work / _SOURCE]))
                shutil.copy(work / "build/fabric", pair / "vm")
                if _snapshot()[0] != digest:
                    raise ValueError("Origin sources changed while compiling")
                pair.rename(target)
    return [target / "native"], [target / "vm", target / "transform.fab"]


def _number(value):
    if type(value) is not int or not -(2**31) <= value < 2**31:
        raise ValueError("Expected a signed 32-bit integer")
    return value


def _key(values, width):
    if not isinstance(values, (tuple, list)) or len(values) != width:
        raise ValueError("Inconsistent projection width")
    return tuple(map(_number, values))


def _encode(tables):
    fields = [len(tables)]
    answers = []
    for (width, rows), queries in tables.items():
        fields.extend((width, len(rows), len(queries)))
        for row in rows:
            fields.extend(row)
        for key, expected in sorted(queries, key=lambda pair: pair[0]):
            fields.extend(key)
            answers.append("?" if expected is None else str(expected))
    return struct.pack(f"<{len(fields)}i", *fields), ("\n".join(answers) + "\n").encode("ascii")


def _batches(cases):
    tables = {}
    words, count = 1, 0
    for examples, query, expected in cases:
        if not isinstance(query, (tuple, list)) or len(query) > 3:
            raise ValueError("Expected zero to three inputs")
        if not isinstance(examples, (tuple, list)) or len(examples) > 4096:
            raise ValueError("Expected up to 4096 observations")
        width = len(query)
        item = _key(query, width), None if expected is None else _number(expected)
        # Preserve all observations including duplicates and disagreements.
        rows = tuple(sorted((*_key(xs, width), _number(y)) for xs, y in examples))
        table = width, rows
        header = 3 + (width + 1) * len(rows)
        extra = width + (0 if table in tables else header)
        if words + extra > 32768 or count == 4096:
            yield _encode(tables)
            tables = {}
            words, count, extra = 1, 0, width + header
        tables.setdefault(table, []).append(item)
        count += 1
        words += extra
    if tables:
        yield _encode(tables)


def verify(cases):
    """Require identical complete answers for each (observations, query, expected)."""
    commands = None
    try:
        for payload, expected in _batches(cases):
            if commands is None:
                commands = _executables()
            native, guest = (_run(command, payload) for command in commands)
            if native != guest:
                raise ValueError("Native Origin and Fabric disagree")
            if native != expected:
                raise ValueError("Learned transformation disagrees with Origin")
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ValueError(f"Cannot execute Origin projection: {exc}") from exc
    except TypeError as exc:
        raise ValueError("Malformed projection case") from exc
