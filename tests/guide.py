"""Check local links, the visual gallery and runnable Origin documentation."""
import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / "README.md"


def check_links(path):
    text = path.read_text(encoding="utf-8")
    for link in re.findall(r"\[[^\]]*\]\(([^)]+)\)", text):
        if link.startswith(("https://", "http://")):
            continue
        name, _, fragment = link.partition("#")
        target = (path.parent / name).resolve() if name else path
        if not target.is_relative_to(ROOT) or not target.exists():
            raise ValueError(f"{path.name} cannot resolve {link}")
        if fragment:
            headers = re.findall(r"^#+ (.+)$", target.read_text(encoding="utf-8"), re.M)
            anchors = [re.sub(r"[^\w -]", "", header.lower()).replace(" ", "-")
                       for header in headers]
            if fragment not in anchors:
                raise ValueError(f"missing heading for {link}")


def main():
    for path in [GUIDE, *sorted((ROOT / "docs").glob("*.md")), ROOT / "examples/README.md"]:
        check_links(path)
    readme = GUIDE.read_text(encoding="utf-8")
    images = set(re.findall(r"!\[[^\]]*\]\(([^)]+)\)", readme))
    originals = {p.relative_to(ROOT).as_posix() for p in (ROOT / "docs/vision").glob("*.png")}
    if images != originals or len(images) < 8:
        raise ValueError("Every concept image should have a place in the README")
    for path, expected in [(GUIDE, "Hello, CJ!"), (ROOT / "docs/origin.md", "Total = 5")]:
        source = re.search(r"```origin\n(.*?)\n```", path.read_text(encoding="utf-8"), re.S)
        if not source:
            raise ValueError(f"missing Origin sample in {path}")
        with TemporaryDirectory() as tmp:
            sample = Path(tmp) / "sample.ori"
            sample.write_text(source[1], encoding="ascii")
            result = subprocess.check_output([ROOT / "origin.sh", "run", sample], timeout=30)
            if result != (expected + "\n").encode():
                raise ValueError(f"unexpected output in {path}")
    print(f"PASS guide links, {len(images)} illustrations and runnable code samples")


if __name__ == "__main__":
    main()
