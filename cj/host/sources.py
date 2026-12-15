"""Assemble the one kernel source shared by CJ and the Origin driver."""

from pathlib import Path
import sys


# Explicit order keeps unrelated scratch programs out of a live build.
KERNEL_FILES = ("10_input.ori", "20_soma.ori", "30_continuum.ori", "40_learner.ori")


def kernel_source(folder: Path) -> bytes:
    return b"\n".join((folder / part).read_bytes() for part in KERNEL_FILES)


def read_source(path: Path) -> bytes:
    """Accept individual programs and the complete CJ kernel."""
    root = Path(__file__).resolve().parents[1]
    source = path.resolve()
    if source == root / "kernel" or (source == root / "kernel.ori" and not path.exists()):
        return kernel_source(root / "kernel")
    if source == root / "terra.ori" and not path.exists():
        return (root / "terra/world.ori").read_bytes()
    return path.read_bytes()


if __name__ == "__main__":
    sys.stdout.buffer.write(kernel_source(Path(sys.argv[1])))
