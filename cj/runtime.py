"""Build the two Origin programs on demand. Cache code only, never answers."""

import fcntl
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

_ROOT = Path(__file__).resolve().parents[1]
_SOURCE = _ROOT / "cj"
_CACHE = _ROOT / "build" / "cj"
_TIMEOUT = 15


def _invoke(argv, data=b"", *, timeout=120):
    # Guests inherit FABRIC_FUEL. In particular a trap must discard any output
    # already written, even if it looks like a valid result.
    try:
        proc = subprocess.run(argv, input=data, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"{Path(argv[0]).name} timed out") from exc
    if proc.returncode:
        error = proc.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(error or f"{Path(argv[0]).name} exited {proc.returncode}")
    return proc.stdout


def _toolchain():
    # Isolate builds from the developer's ./origin.sh test or build running
    # concurrently. The two guests can share one bootstrap of a given toolchain.
    paths = ["origin.sh", "tools/bootstrap.sh", "origin/bootstrap/seed.py",
             "origin/runtime/origin.h"]
    for pattern in ("origin/compiler/*.ori", "fabric/*.c", "fabric/*.h"):
        paths.extend(str(p.relative_to(_ROOT)) for p in sorted(_ROOT.glob(pattern)))
    files = {name: (_ROOT / name).read_bytes() for name in paths}
    cc = shutil.which(os.getenv("CC") or "cc")
    if not cc:
        raise RuntimeError("A C11 compiler is required to build Origin")
    stat = Path(cc).stat()
    key = hashlib.sha256(repr((cc, stat.st_ino, stat.st_ctime_ns)).encode())
    for name, content in files.items():
        key.update(name.encode() + b"\0" + hashlib.sha256(content).digest())
    tools = _CACHE / key.hexdigest()
    if not tools.exists():
        with TemporaryDirectory(dir=_CACHE) as staging:
            for name, content in files.items():
                path = Path(staging) / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(content)
            _invoke(["sh", Path(staging) / "origin.sh", "build"])
            Path(staging).rename(tools)
    return tools


def _commands(program, backend):
    _CACHE.mkdir(parents=True, exist_ok=True)
    with (_CACHE / "compile.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        tools = _toolchain()
        code = (_SOURCE / f"{program}.ori").read_bytes()
        base = tools / (program + "-" + hashlib.sha256(code).hexdigest())
        image = base.with_suffix(".fab")
        native = base.with_suffix(".native")
        build_vm = backend != "native" and not image.exists()
        build_native = backend != "fabric" and not native.exists()
        if build_vm or build_native:
            with TemporaryDirectory(dir=tools) as staging:
                # Compile the bytes used for the key even during a source edit.
                source = Path(staging) / f"{program}.ori"
                source.write_bytes(code)
                driver = ["sh", tools / "origin.sh"]
                if build_vm:
                    tmp = Path(staging) / "image"
                    tmp.write_bytes(_invoke([*driver, "emit-fabric", source]))
                    tmp.rename(image)
                if build_native:
                    # origin.sh compile publishes its result by atomic rename.
                    _invoke([*driver, "compile", source, native])
    return [tools / "build" / "fabric", image], [native]


def run(program: str, data: bytes, *, backend="fabric") -> bytes:
    """Execute on Fabric by default, optionally checking bytes against native."""
    if program not in ("kernel", "terra") or backend not in ("fabric", "native", "check"):
        raise ValueError("Expected kernel or terra and a fabric, native or check backend")
    if not isinstance(data, bytes):
        raise TypeError("Origin input must be bytes")
    fabric, native = _commands(program, backend)
    if backend == "native":
        return _invoke(native, data, timeout=_TIMEOUT)
    result = _invoke(fabric, data, timeout=_TIMEOUT)
    if backend == "check" and result != _invoke(native, data, timeout=_TIMEOUT):
        raise RuntimeError(f"Fabric and native {program} results disagree")
    return result
