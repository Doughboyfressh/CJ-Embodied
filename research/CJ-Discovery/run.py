"""Compile a temporary Origin probe and compare it with CJ's normal engine."""
import argparse
import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path


HERE = Path(__file__).resolve().parent
VERSION = "ee368fd05e05b94efa6ffec6fca3badc963306c18a81736840bcf394f5185dbb"


def run(*args, data=b""):
    return subprocess.check_output(args, input=data, timeout=120)


def build(root, work):
    source = (root / "cj/axiom.ori").read_text(encoding="ascii").rstrip() + "\n"
    if hashlib.sha256(source.encode("ascii")).hexdigest() != VERSION:
        raise SystemExit("Use CJ-Universe revision 68eb594. Axiom has changed.")
    original = root / "cj/axiom.ori"
    driver = root / "origin.sh"
    modified = work / "trial.ori"
    source = source.replace('if arg(1) == "--query" {', '''if arg(1) == "--investigate" {
        let query: List = question(target);
        if get(query, 1) != 0 { fail("Expected a single target name."); }
        return investigate(rows, log, cube, get(query, 0), get(query, 2));
    }
    if arg(1) == "--query" {''')
    source = source.replace('arg(1) == "--query" || readMode',
                            'arg(1) == "--query" || arg(1) == "--investigate" || readMode')
    modified.write_text(source + "\n" + (HERE / "investigate.ori").read_text(encoding="ascii"),
                        encoding="ascii")
    run(driver, "compile", original, work / "original")
    run(driver, "compile", modified, work / "pilot")
    (work / "pilot.fab").write_bytes(run(driver, "emit-fabric", modified))


def check(root, work):
    sys.path.insert(0, str(root))
    from cj import engine

    def trial(commands, query):
        payload = ("\n".join(commands) + "\n").encode("ascii")
        args = ("--engine", "--investigate", query)
        native = run(work / "pilot", *args, data=payload)
        fab = run(root / "build/fabric", work / "pilot.fab", *args, data=payload)
        assert native == fab, "Origin and Fabric disagreed"
        prefix = run(work / "original", "--engine", data=payload)
        assert native.startswith(prefix), "Ordinary replay changed"
        return native[len(prefix):].decode("ascii").strip().splitlines()

    print("1. Can a newly remembered skill challenge a saved plan?")
    start = ["catalog z v2", "teach z 1 12", "teach z 2 24", "predict z 7", "plan 4"]
    learned = start + ["teach a 0 0", "teach a 1 3", "predict a 7", "learn 8",
                       "teach b 0 0", "teach b 1 4", "predict b 7", "learn 12"]
    for journal in [start, learned]:
        state, view = engine.run(journal, view=4, audit=True)[-2:]
        assert state["value"] == 114 and view["permissions"]["act"]
        assert engine.run(journal, view=0)[-1]["plans"] == [5]
        print("   Released engine at revision", len(journal), "still permits the 114 plan.")
    # Simulated tick in a disposable journal only.
    assert engine.run(learned + ["execute 5"])[-1]["ticks"] == 1
    assert trial(start, "z 7") == ["direct 114", "one candidate in search"]
    rivals = trial(learned, "z 7")
    assert rivals == ["direct 114", "b then a first 28 final 84", "a then b first 21 final 84",
                      "test output at 0 rivals 2 and 0"]
    print("   Pilot", *rivals, sep="\n   ")

    print("2. Which measurements can distinguish the surviving procedures?")
    more = learned + ["teach z 0 0"]
    assert engine.run(more, query="z 7")[-1]["verdict"] == "conflict"
    group = trial(more, "z 7")
    assert group == ["b then a first 28 final 84", "a then b first 21 final 84",
                     "shared inputs 250", "test first step at 1",
                     "b then a first 4 final 12", "a then b first 3 final 12"]
    print("   Pilot", *group, sep="\n   ")
    assert trial(more + ["withdraw 14"], "z 7") == rivals
    assert trial(more + ["learn 8", "learn 12"], "z 7") == group
    stale = more + ["withdraw 7"]
    assert trial(stale, "z 7") == ["unresolved"]
    replaced = stale + ["teach a 1 3"]
    assert trial(replaced, "z 7") == ["unresolved"]
    renewed = replaced + ["predict a 1", "learn 17"]
    assert sorted(trial(renewed, "z 7")) == sorted(group)
    print("   Withdrawal, duplicate lessons, stale handles and relearning passed.")

    print("3. Can the order be recovered when the evidence separates it?")
    before = ["teach ka 0 1", "teach ka 1 3", "predict ka 2", "learn 3",
              "catalog lu v2", "teach lu 0 0", "teach lu 1 1", "teach lu 2 4",
              "predict lu 2", "learn 9", "catalog zn v2", "teach zn 0 1", "teach zn 1 9"]
    rivals = trial(before, "zn 2")
    assert rivals[:3] == ["direct 17", "direct 19", "ka then lu first 5 final 25"]
    after = before + ["teach zn 2 25"]
    forecast = trial(after, "zn 3")
    assert forecast == ["ka then lu first 7 final 49", "one candidate in search"]
    assert trial(after + ["withdraw 14"], "zn 2") == rivals
    assert trial(after + ["correct 2 4"], "zn 3") == ["unresolved"]
    print("   At input 2", *rivals[:3], sep="\n   ")
    print("   After observing 25, at held-out input 3", *forecast, sep="\n   ")
    print("PASS. Both targets agreed, all ordinary replay receipts stayed unchanged.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O so all checks are enabled.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path, help="Trusted CJ-Universe 68eb594 checkout")
    root = parser.parse_args().checkout.resolve()
    with tempfile.TemporaryDirectory() as temp:
        build(root, Path(temp))
        check(root, Path(temp))
