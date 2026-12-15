"""Account for every public profile command, including its failure path."""

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cj import cli, engine, kernel, store


# Public requests in order, paired with the only event each may append.
# @ expands to the profile ID returned by init. Reads have no event.
REQUESTS = [
    ("init", None),
    ("observe marble sinks", "marble sinks"),
    ("observe metal sinks", "metal sinks"),
    ("predict", "predict"),
    ("learn @:3", "learn 3"),
    ("apply @:4", "apply 4"),
    ("plan @:5", "plan 5"),
    ("status", None),
    ("ask", None),
    ("simulate @:5", None),
    ("act @:3", "act 3"),
    ("execute @:6", "execute 6"),
    ("withdraw @:2", "withdraw 2"),
    ("catalog v2", "catalog v2"),
    ("recover", "recover"),
    ("recall @:3", None),
    ("ask @:3", None),
    ("explain @:5", None),
    ("history", None),
    ("teach units 0 1", "teach units 0 1"),
    ("teach units 2 5", "teach units 2 5"),
    ("topics", None),
    ("study units", None),
    ("ask units 4", None),
    ("predict units 4", "predict units 4"),
    ("learn @:14", "learn 14"),
    ("apply @:15 6", "apply 15 6"),
    ("correct @:13 7", "correct 13 7"),
    ("predict units 0", "predict units 0"),
    ("probe @:18 @:17", None),
    ("renew @:18", "renew 18"),
    ("catalog units v2", "catalog units v2"),
    ("catalog units v3", "catalog units v3"),
    ("trace units 0 1", "trace units 0 1"),
    *[(req, cmd) for m, name in enumerate("abcd", 1) for req, cmd in (
        (f"teach {name} 0 0", f"teach {name} 0 0"),
        (f"teach {name} 1 {m}", f"teach {name} 1 {m}"),
        (f"predict {name} 1", f"predict {name} 1"),
        (f"learn @:{21 + 4*m}", f"learn {21 + 4*m}"),
    )],
    ("scope units saved", "scope units saved"),
    ("scope units @:26 @:30", "scope units 26 30"),
    ("scope units @:26 @:30 @:34", "scope units 26 30 34"),
    ("scope units @:26 @:30 @:34 @:38", "scope units 26 30 34 38"),
    ("scope units auto", "scope units auto"),
    ("catalog lamp v4", "catalog lamp v4"),
    ("teach lamp 0 8", "teach lamp 0 8"),
    ("catalog z v3", "catalog z v3"),
    ("scope z induce", "scope z induce"),
    ("scope z invent", "scope z invent2"),
]


class ProfileContract(unittest.TestCase):
    def request(self, argv, journal, *, fail=False, publish=False):
        path = Path(argv[0])
        before = path.read_bytes() if path.exists() else None
        out, err = io.StringIO(), io.StringIO()
        with patch.object(store, "resolve", wraps=store.resolve) as resolve, \
                patch.object(engine, "run", wraps=engine.run) as run, \
                patch.object(store, "_publish", wraps=store._publish) as commit, \
                redirect_stdout(out), redirect_stderr(err):
            if fail:
                # Keep the entire Origin wire operational. A profile must
                # still fail closed if the common program execution fails.
                with patch.object(kernel.Replay, "decide", side_effect=ValueError("engine unavailable")):
                    code = cli.main(argv)
            else:
                code = cli.main(argv)
        resolve.assert_called_once()
        run.assert_called_once()
        self.assertEqual(run.call_args.args[0], journal)
        followup = argv[1] == "ask" and len(argv) == 3
        view = 3 if followup else {"status": 0, "recall": 3, "explain": 5}.get(argv[1])
        self.assertEqual(run.call_args.kwargs.get("view"), view)
        self.assertEqual(run.call_args.kwargs.get("preview"), 5 if argv[1] == "simulate" else None)
        self.assertEqual(run.call_args.kwargs.get("study"), "units" if argv[1] == "study" else None)
        self.assertEqual(run.call_args.kwargs.get("probe"), (18, 17) if argv[1] == "probe" else None)
        self.assertEqual(run.call_args.kwargs.get("audit", False), followup or argv[1] in ("recall", "explain"))
        self.assertEqual(commit.call_count, int(publish))
        after = path.read_bytes() if path.exists() else None
        self.assertEqual(before != after, publish)
        if fail:
            self.assertEqual(code, 1)
            self.assertIn("engine unavailable", err.getvalue())
            self.assertEqual(out.getvalue(), "")
            return
        self.assertEqual(code, 0, err.getvalue())
        result = json.loads(out.getvalue())
        self.assertEqual(result["revision"], len(journal))
        return result

    def test_one_origin_source(self):
        # The original demo must never diverge from the profile decision code.
        self.assertTrue(engine._SOURCE.samefile(ROOT / "examples" / "stream.ori"))

    def test_disagreement_never_becomes_memory(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "profile"
            store.resolve(path, "init")
            store.resolve(path, "observe", ["marble", "sinks"], op="a")
            store.resolve(path, "observe", ["metal", "sinks"], op="b")
            profile = store.resolve(path, "predict", op="p").profile
            ref = profile + ":3"
            before = path.read_bytes()
            run = engine._execute

            def disagree(argv, data=b""):
                result = run(argv, data)
                if "--engine" not in argv or "run-fabric" in argv:
                    return result
                # Make the final native line well formed but wrong. Keep all
                # prior receipts intact, so historical replay alone would pass.
                lines = result.splitlines()
                if "--view" in argv:
                    lines[-1] = b"current|0|"
                else:
                    lines[-1] = lines[-1].replace(b"|floats|", b"|sinks|")
                return b"\n".join(lines) + b"\n"

            with patch.object(engine, "_execute", side_effect=disagree):
                for action, op in [("recall", None), ("simulate", None), ("act", "try")]:
                    for native in (False, True):
                        with self.subTest(action=action, native=native):
                            with self.assertRaisesRegex(ValueError, "disagree"):
                                store.resolve(path, action, [ref], op=op, native=native)
                            self.assertEqual(path.read_bytes(), before)
            self.assertEqual(store.resolve(path, "act", [ref], op="try").state["ticks"], 1)

    def test_every_command_requires_the_same_replay(self):
        exercised = {(req.split()[0], len(req.split()) - 1) for req, _ in REQUESTS}
        self.assertEqual(store.ARITIES, exercised)
        self.assertEqual(set(store.WRITES), {req.split()[0] for req, cmd in REQUESTS if cmd})
        self.assertEqual(set(store.READS), {name for name, _ in exercised} - set(store.WRITES) - {"init"})
        with tempfile.TemporaryDirectory() as tmp:
            profile, journal = "", []
            for request, command in REQUESTS:
                argv = [str(Path(tmp) / "profile"), *request.replace("@", profile).split()]
                if command:
                    journal.append(command)
                    argv.extend(["--op", str(len(journal))])
                with self.subTest(request=request):
                    self.request(argv, journal, fail=True)
                    result = self.request(argv, journal, publish=bool(command) or request == "init")
                    profile = result["profile"]
                    self.assertIn(result["decision"]["status"],
                                  ("accepted", "provisional", "withheld", "conflict"))
                    if command:
                        self.assertEqual(result["event"]["decision"], result["decision"])
                        self.assertEqual(result["event"]["command"], command)
                        self.assertFalse(result["duplicate"])
                        self.request(argv, journal, fail=True)
                        self.assertTrue(self.request(argv, journal)["duplicate"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
