"""Build CJ, run Origin programs on Fabric, or explore a persistent life."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from cj.host.life import SCENES, Session, trial
from cj.host.runtime import invoke, machine
from cj.host.sources import read_source


def _grip_copy(state):
    """Compare a physical outcome on a copy without giving CJ an extra lesson."""
    result = state.fork().apply(trial("grip", 3, 2, 2))
    return dict(remaining_before=state.status()["remaining"], tick=result["decision"]["tick"],
                drive=result["drive"], cost=result["cost"], reading=result["reading"])


def demo(path, backend):
    """The harness sets up four grips. CJ chooses every sample time."""
    life = Session(path, backend=backend)
    initial = life.read()
    if initial.revision:
        raise ValueError("Use an unused path for the demo")
    before = initial.decide(3, 2, 2)
    trace = []
    for n, setup in enumerate([(1, 1, 0), (4, 1, 0), (1, 4, 0), (1, 1, 4)] * 3):
        event = life.commit(trial("grip", *setup), expected=n)
        result = event["result"]
        trace.append(dict(trial=n+1, models=result["decision"]["models"],
                          tick=result["decision"]["tick"], drive=result["drive"],
                          reading=result["reading"]))
    # Forecast on a different input before the first lamp reading. Test
    # dependence on the grip evidence before any lamp evidence exists.
    trained = life.read()
    learned = trained.decide(3, 2, 2)
    life.commit(dict(kind="forget", ref=10), expected=12)
    revised = life.read()
    withdrawn = revised.decide(3, 2, 2)
    copies = dict(all_readings=_grip_copy(trained), without_trial_10=_grip_copy(revised))
    life.commit(dict(kind="restore", ref=10), expected=13)
    lamp = life.commit(trial("lamp", 3, 2, 2), expected=14, op="first-lamp")
    reopened = Session(path, backend=backend)
    return dict(cold=before, grip=trace, trained=learned, without_trial_10=withdrawn,
                grip_comparison=copies, lamp=lamp["result"], replayed=reopened.read().status())


def arguments():
    parser = argparse.ArgumentParser(prog="./cj.sh", description=__doc__)
    parser.add_argument("--backend", choices=("fabric", "native", "check"), default="fabric",
                        help="Use Fabric, native Origin, or compare both outputs")
    parser.add_argument("--life", type=Path, help="Journal path for life commands. Optional for demo.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("build", help="Build CJ and print the executable path")
    commands.add_parser("verify", help="Recompile and verify CJ’s embedded Origin images")
    run = commands.add_parser("run", usage="%(prog)s SOURCE [ARG ...]",
                              help="Compile and run an Origin file on CJ’s Fabric VM")
    # Keep the source with the remaining words so even a literal '--' after
    # the filename reaches the Origin program unchanged.
    run.add_argument("program", nargs=argparse.REMAINDER, metavar="SOURCE [ARG ...]",
                     help="Origin source file followed by its program arguments")
    commands.add_parser("demo", help="Run 12 grip trials and check the first lamp decision")
    commands.add_parser("status", help="Verify the journal and report remaining energy")
    for name, help_text in (("ask", "Preview a decision without acting"),
                            ("plan", "Inspect CJ’s evidence, grip and energy before acting"),
                            ("trial", "Measure one response in Terra")):
        cmd = commands.add_parser(name, help=help_text)
        if name == "trial":
            cmd.add_argument("scene", choices=SCENES)
            cmd.add_argument("--bias", type=int, default=2, help="Hidden setup, 0 to 5")
        cmd.add_argument("x", type=int, help="First public reading, 1 to 4")
        cmd.add_argument("y", type=int, help="Second public reading, 1 to 4")
        cmd.add_argument("--idle", type=int, default=0, help="Pre-trigger idle ticks, 0 to 4")
        mode = cmd.add_mutually_exclusive_group()
        mode.add_argument("--tick", type=int, default=0, help="1 to 14, or 0 to let CJ choose")
        mode.add_argument("--probe", action="store_true",
                          help="Try to disprove an onset by checking one tick earlier")
    for name in ("forget", "restore", "why"):
        commands.add_parser(name).add_argument("ref", type=int, help="Event number")
    for name in ("trial", "forget", "restore"):
        cmd = commands.choices[name]
        cmd.add_argument("--at", type=int, help="Require this previous revision")
        cmd.add_argument("--op", help="Unique identifier for a retryable request")
    args = parser.parse_args()
    if args.command in ("build", "verify", "run"):
        if args.life is not None:
            parser.error(f"{args.command} does not accept --life")
        if args.backend != "fabric":
            parser.error(f"{args.command} requires the fabric backend")
        if args.command == "run" and not args.program:
            parser.error("run requires an Origin source file")
    elif args.command != "demo" and args.life is None:
        parser.error("Set --life FILE before the command")
    return args


def execute(args):
    if args.command == "build":
        return machine().resolve()
    if args.command == "verify":
        return invoke([machine(), "verify"])
    if args.command == "run":
        source, *words = args.program
        data = read_source(Path(source))
        # Origin permits any normal exit status from 0 to 255. Preserve
        # that status and binary stdout. The executable buffers traps.
        try:
            proc = subprocess.run([machine(), "run", *words], input=data, timeout=120)
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError("Origin program timed out") from exc
        raise SystemExit(proc.returncode)
    if args.command == "demo":
        if args.life:
            return demo(args.life, args.backend)
        with TemporaryDirectory() as folder:
            return demo(Path(folder) / "demo.json", args.backend)
    life = Session(args.life, backend=args.backend)
    if args.command == "status":
        return life.read().status()
    if args.command == "why":
        return life.why(args.ref)
    if args.command in ("ask", "plan"):
        plan = life.read().plan(args.x, args.y, args.idle, args.tick, probe=args.probe)
        return plan if args.command == "plan" else plan["decision"]
    if args.command == "trial":
        request = trial(args.scene, args.x, args.y, args.idle, args.tick, args.bias,
                        probe=args.probe)
    else:
        request = dict(kind=args.command, ref=args.ref)
    return life.commit(request, op=args.op, expected=args.at)


if __name__ == "__main__":
    try:
        result = execute(arguments())
        if isinstance(result, bytes):
            sys.stdout.buffer.write(result)
        elif isinstance(result, Path):
            print(result)
        else:
            print(json.dumps(result, indent=2))
    except (ValueError, OSError, RuntimeError) as exc:
        sys.exit(f"CJ: {exc}")
