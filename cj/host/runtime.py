"""Build one CJ executable from a consistent snapshot. Cache code only."""

import fcntl
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

from .sources import kernel_source

_ROOT = Path(__file__).resolve().parents[2]
_SOURCE = _ROOT / "cj"
_CACHE = _ROOT / "build" / "cj"
_TIMEOUT = 15


def invoke(argv, data=b"", *, timeout=120, building=False):
    # A build uses the standard verification budget. A live invocation
    # inherits the caller's Fabric limits, even on the first run.
    env = None
    if building:
        env = os.environ.copy()
        env.pop("FABRIC_FUEL", None)
        env.pop("FABRIC_STATS", None)
    try:
        proc = subprocess.run(argv, input=data, capture_output=True, timeout=timeout, env=env)
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"{Path(argv[0]).name} timed out") from exc
    if proc.returncode:
        error = proc.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(error or f"{Path(argv[0]).name} exited {proc.returncode}")
    return proc.stdout


def _toolchain():
    # The bootstrap is independent of the current learning experiment.
    paths = ["origin.sh", "tools/bootstrap.sh", "cj/origin/bootstrap/seed.py",
             "cj/origin/runtime/origin.h"]
    for pattern in ("cj/origin/compiler/*.ori", "cj/fabric/*.c", "cj/fabric/*.h"):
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
            invoke(["sh", Path(staging) / "origin.sh", "build"], building=True)
            Path(staging).rename(tools)
    return tools, cc


def _embed(stream, name, data):
    stream.write(f"static const unsigned char {name}[] = {{\n")
    for i in range(0, len(data), 32):
        stream.write(",".join(map(str, data[i:i+32])) + ",\n")
    stream.write("};\n")


def _build(folder, tools, cc, sources):
    build = tools / "build"
    fabric = tools / "cj" / "fabric"
    compiler = build / "originc"
    guest = [build / "fabric", build / "originc.fab", "--fabric"]
    (folder / "machine.c").write_bytes(sources["machine.c"])
    sources = {"origin": (build / "combined.ori").read_bytes(),
               "kernel": sources["kernel.ori"], "terra": sources["terra.ori"]}
    with (folder / "components.h").open("w", encoding="ascii") as header:
        for name, source in sources.items():
            # Generate the images with Origin running on Fabric. Compare
            # the standalone compiler before linking either implementation.
            image = invoke(guest, source, building=True)
            if image != invoke([compiler, "--fabric"], source, building=True):
                raise RuntimeError(f"Origin compilers disagree on {name}")
            _embed(header, name + "_src", source)
            _embed(header, name + "_fab", image)
            native = "NULL" if name == "origin" else "native_" + name
            header.write(f"static const Component {name} = {{\n"
                         f"    {{{name}_src, sizeof {name}_src}},\n"
                         f"    {{{name}_fab, sizeof {name}_fab}}, {native}}};\n")
            if name != "origin":
                # Native reference translations use the same isolated
                # streams and step logic as the verified Fabric images.
                code = invoke([compiler], source, building=True)
                (folder / f"{name}.c").write_bytes(
                    b"#define ORIGIN_EMBEDDED\n" + code + f"""
int {native}(int argc, char **argv, FILE *input, FILE *output) {{
    rt_argc = argc;
    rt_argv = argv;
    rt_input = input;
    rt_output = output;
    int64_t status = o_main();
    if (fflush(output)) rt_trap("output write failed");
    rt_release();
    if (status < 0 || status > 255) rt_trap("exit status out of range");
    return (int)status;
}}
""".encode("ascii"))
    binary = folder / "cj"
    invoke([cc, "-std=c11", "-O2", "-DFABRIC_EMBEDDED", "-I", fabric,
            "-I", tools / "cj/origin/runtime", *sorted(fabric.glob("*.c")),
            *sorted(folder.glob("*.c")), "-o", binary], building=True)
    # A broken or stale image must never replace a working build.
    invoke([binary, "verify"], building=True)
    return binary


def machine():
    """Return the path of the complete, verified CJ executable."""
    _CACHE.mkdir(parents=True, exist_ok=True)
    with (_CACHE / "compile.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        tools, cc = _toolchain()
        sources = {
            "machine.c": (_SOURCE / "machine.c").read_bytes(),
            "kernel.ori": kernel_source(_SOURCE / "kernel"),
            "terra.ori": (_SOURCE / "terra" / "world.ori").read_bytes(),
        }
        key = hashlib.sha256(Path(__file__).read_bytes())
        for data in sources.values():
            key.update(hashlib.sha256(data).digest())
        binary = tools / ("cj-" + key.hexdigest())
        if not binary.exists():
            with TemporaryDirectory(dir=tools) as staging:
                _build(Path(staging), tools, cc, sources).rename(binary)
    return binary


def run(program: str, data: bytes, *, backend="fabric") -> bytes:
    """Run an entire step or inspect a single component for verification."""
    if program not in ("kernel", "terra", "step") or backend not in ("fabric", "native", "check"):
        raise ValueError("Expected kernel, terra or step and a fabric, native or check backend")
    if not isinstance(data, bytes):
        raise TypeError("Origin input must be bytes")
    binary = machine()
    native = [binary, "--native", program]
    if backend == "native":
        return invoke(native, data, timeout=_TIMEOUT)
    result = invoke([binary, program], data, timeout=_TIMEOUT)
    if backend == "check" and result != invoke(native, data, timeout=_TIMEOUT):
        raise RuntimeError(f"Fabric and native {program} results disagree")
    return result
