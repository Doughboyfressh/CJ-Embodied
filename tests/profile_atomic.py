"""Exercise the persistent CJ writer across competing and interrupted processes."""

import errno
import json
import os
import runpy
import stat
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cj import store


def inject_fault():
    # Only the child running the real CLI gets these faults. Do not unwind
    # Python or run cleanup handlers on either side of the publication point.
    _, fault = sys.argv[1:3]
    del sys.argv[1:3]
    replace = os.replace
    sync = os.fsync

    def interrupt(src, dst, **kwargs):
        if Path(dst).name != Path(sys.argv[1]).name:
            return replace(src, dst, **kwargs)
        if fault == "after":
            replace(src, dst, **kwargs)
        os._exit(71)

    def io_error(fd):
        if fault == "directory" and not stat.S_ISDIR(os.fstat(fd).st_mode):
            return sync(fd)
        raise OSError(errno.EIO, "simulated sync failure")

    if fault in ("sync", "directory"):
        os.fsync = io_error
    else:
        os.replace = interrupt
    runpy.run_module("cj.cli", run_name="__main__")


class ProfileAtomic(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "CJ profile.json"
        self.initial = self.ok("init")

    def invoke(self, args, fault=None):
        cmd = [ROOT / "cj.sh"]
        env = os.environ.copy()
        if fault == "fuel":
            env["FABRIC_FUEL"] = "1"
        elif fault:
            cmd = [sys.executable, __file__, "--fault", fault]
        return subprocess.run([*cmd, self.path, *args], cwd=ROOT, env=env,
                              capture_output=True, timeout=30)

    def ok(self, *args):
        result = self.invoke(args)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def refused(self, *args, fault=None):
        before = self.path.read_bytes()
        result = self.invoke(args, fault)
        self.assertGreater(result.returncode, 0)
        self.assertEqual(result.stdout, b"")
        self.assertTrue(result.stderr)
        self.assertNotIn(b"Traceback", result.stderr)
        self.assertEqual(self.path.read_bytes(), before)

    def ready(self):
        self.ok("observe", "marble", "sinks", "--op", "marble")
        self.ok("observe", "metal", "sinks", "--op", "metal")
        return self.ok("predict", "--op", "prediction")

    def single_winner(self, pool, *args):
        attempts = [(*args, "--op", f"a{i}") for i in range(4)]
        results = list(pool.map(self.invoke, attempts))
        self.assertEqual(sum(r.returncode == 0 for r in results), 1, results)
        for result in results:
            if result.returncode:
                self.assertGreater(result.returncode, 0)
                self.assertEqual(result.stdout, b"")
                self.assertTrue(result.stderr)
                self.assertNotIn(b"Traceback", result.stderr)
        return json.loads(next(r.stdout for r in results if not r.returncode))

    def test_parallel_writers(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            batch = [("observe", "ball", "floats", "--op", str(i)) for i in range(4)]
            results = list(pool.map(self.invoke, batch))
            for result in results:
                self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(self.ok("status")["state"]["active"], [1, 2, 3, 4])

            prediction = self.ready()
            self.single_winner(pool, "act", prediction["event"]["id"], "--at", prediction["snapshot"])
            current = self.ok("status")
            self.assertEqual(current["revision"], prediction["revision"] + 1)
            self.assertEqual(current["state"]["ticks"], 1)

            retry = ("act", prediction["event"]["id"], "--op", "once", "--at", current["snapshot"])
            receipts = list(pool.map(lambda _: self.ok(*retry), range(4)))
            self.assertEqual(sum(r["duplicate"] for r in receipts), 3)
            for result in receipts:
                self.assertEqual(result["event"], receipts[0]["event"])
        self.assertEqual(self.ok("status")["state"]["ticks"], 2)
        self.ok("recover", "--op", "barrier")
        self.refused("predict", "--op", "barrier")  # A valid command cannot rebind an ID.
        before = self.path.read_bytes()
        replay = self.ok(*retry)
        self.assertTrue(replay["duplicate"])
        self.assertEqual(replay["event"], receipts[0]["event"])
        self.assertEqual(self.path.read_bytes(), before)
        self.refused(*retry[:-2])  # Same operation ID, missing snapshot.

    def test_one_execution_per_plan(self):
        decision = self.ready()["event"]["id"]
        plan = self.ok("plan", decision, "--op", "plan")
        ref = plan["event"]["id"]
        self.assertEqual(self.ok("status")["plans"], [ref])
        # Distinct operations and no --at. The plan itself can be consumed once.
        with ThreadPoolExecutor(max_workers=4) as pool:
            winner = self.single_winner(pool, "execute", ref)
        committed = self.ok("status")
        self.assertEqual(committed["revision"], plan["revision"] + 1)
        self.assertEqual(committed["plans"], [])
        self.assertEqual(committed["state"]["ticks"], 1)
        self.assertEqual(committed["state"]["score"], 1)
        retry = self.ok("execute", ref, "--op", winner["event"]["op"])
        self.assertTrue(retry["duplicate"])
        self.assertEqual(retry["event"], winner["event"])
        self.assertEqual(self.ok("status"), committed)

        pending = self.ok("plan", decision, "--op", "pending")["event"]["id"]
        self.ok("recover", "--op", "recover")
        self.refused("execute", pending, "--op", "stale")
        decision = self.ok("predict", "--op", "again")["event"]["id"]
        pending = self.ok("plan", decision, "--op", "last")["event"]["id"]
        self.ok("withdraw", f'{plan["profile"]}:2', "--op", "correct")
        self.ok("observe", "metal", "sinks", "--op", "replace")
        self.refused("execute", pending, "--op", "obsolete")
        status = self.ok("status")
        self.assertEqual(status["plans"], [])
        self.assertEqual(status["state"]["ticks"], 1)

    def test_correction_racing_a_numeric_plan(self):
        def prepare(name):
            source = self.ok("teach", name, "2", "7", "--op", name)["event"]["id"]
            point = self.ok("predict", name, "2", "--op", name + "-ask")["event"]["id"]
            plan = self.ok("plan", point, "--op", name + "-plan")["event"]["id"]
            return source, plan

        source, plan = prepare("tax")
        _, other = prepare("fee")
        with ThreadPoolExecutor(max_workers=2) as pool:
            action, correction = pool.map(self.invoke, [
                ("execute", plan, "--op", "try"),
                ("withdraw", source, "--op", "correct", "--native"),
            ])
        self.assertEqual(correction.returncode, 0, correction.stderr)
        # Only execution before the withdrawal may have charged a tick.
        self.assertIn(action.returncode, (0, 1))
        suffix = ["try", "correct"] if not action.returncode else ["correct"]
        events = self.ok("history")["events"]
        self.assertEqual([e["op"] for e in events[6:]], suffix)
        if action.returncode:
            self.assertEqual(action.stdout, b"")
            self.assertIn(b"stale", action.stderr.lower())
        else:
            self.assertEqual(json.loads(action.stdout)["event"], events[6])
        status = self.ok("status")
        self.assertEqual(status["state"]["ticks"], int(action.returncode == 0))
        self.assertEqual(status["plans"], [other])
        self.refused("execute", plan, "--op", "late")
        self.assertEqual(self.ok("execute", other, "--op", "other")["state"]["value"], 7)

    def test_interrupted_discovery_retires_a_pending_plan(self):
        # No report on z changes. A new lesson supplies a competing procedure.
        def multiplier(name, factor):
            self.ok("teach", name, "0", "0", "--op", name + "0")
            self.ok("teach", name, "1", factor, "--op", name + "1")
            return self.ok("predict", name, "7", "--op", name)["event"]["id"]

        self.ok("learn", multiplier("triple", "3"), "--op", "first")
        prediction = multiplier("four", "4")
        self.ok("catalog", "z", "v3", "--op", "search")
        self.ok("teach", "z", "1", "12", "--op", "one")
        self.ok("teach", "z", "2", "24", "--op", "two")
        saved = self.ok("predict", "z", "7", "--op", "saved")["event"]
        self.assertEqual(saved["state"]["value"], 114)
        plan = self.ok("plan", saved["id"], "--op", "pending")
        execute = ("execute", plan["event"]["id"], "--op", "late")
        learn = ("learn", prediction, "--op", "second", "--at", plan["snapshot"])
        original = self.path.read_bytes()
        interrupted = self.invoke(learn, fault="before")
        self.assertEqual(interrupted.returncode, 71, interrupted.stderr)
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(self.ok("status")["plans"], [plan["event"]["id"]])
        self.refused(*learn, fault="sync")
        interrupted = self.invoke(learn, fault="after")
        self.assertEqual(interrupted.returncode, 71, interrupted.stderr)
        # The writer died before returning a receipt. Even a concurrent
        # execution must see the new alternatives before a retry completes.
        before = self.path.read_bytes()
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(self.invoke, [execute, learn, execute, learn]))
        for result in results[::2]:
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertIn(b"stale", result.stderr.lower())
        for result in results[1::2]:
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(json.loads(result.stdout)["duplicate"])
        now = self.ok("ask", saved["id"])
        self.assertEqual(now["event"], saved)
        self.assertEqual(now["revision"], plan["revision"] + 1)
        self.assertEqual(now["state"]["verdict"], "disputed")
        self.assertEqual(now["state"]["ticks"], 0)
        self.assertEqual(self.ok("status")["plans"], [])
        self.assertEqual(self.path.read_bytes(), before)

    def test_interrupted_rebind_blocks_a_plan_even_if_the_number_survives(self):
        for name, factor in (("a", "2"), ("b", "3")):
            self.ok("teach", name, "0", "0", "--op", name + "0")
            self.ok("teach", name, "1", factor, "--op", name + "1")
            point = self.ok("predict", name, "1", "--op", name)["event"]["id"]
            self.ok("learn", point, "--op", name + "-learn")
        self.ok("catalog", "z", "v3", "--op", "discovery")
        self.ok("scope", "z", "saved", "--op", "pin")
        self.ok("teach", "z", "1", "6", "--op", "end")
        self.ok("trace", "z", "1", "2", "--op", "mid")
        point = self.ok("predict", "z", "7", "--op", "seven")["event"]["id"]
        plan = self.ok("plan", point, "--op", "pending")
        rebind = ("scope", "z", "saved", "--op", "rebind", "--at", plan["snapshot"])
        self.assertEqual(self.invoke(rebind, fault="after").returncode, 71)
        # The new binding is durable even though the original writer never
        # received its ID. Repeating the request cannot authorize a new plan.
        with ThreadPoolExecutor(max_workers=4) as pool:
            receipts = list(pool.map(lambda _: self.ok(*rebind), range(4)))
        self.assertTrue(all(r["duplicate"] and r == receipts[0] for r in receipts))
        self.assertEqual(receipts[0]["revision"], plan["revision"] + 1)
        self.refused("execute", plan["event"]["id"], "--op", "late")
        self.refused("renew", point, "--op", "refresh")
        current = self.ok("ask", "Why did you predict 42 for z of 7?")
        self.assertEqual(current["lost"]["answer"], receipts[0]["event"]["id"])
        self.assertEqual(current["answer"], 42)
        self.assertFalse(current["usable"])
        self.assertEqual(current["state"]["ticks"], 0)

    def test_same_value_cannot_disguise_a_redirected_plan(self):
        self.ok("teach", "flat", "0", "7", "--op", "a")
        self.ok("teach", "flat", "1", "7", "--op", "b")
        first = self.ok("predict", "flat", "3", "--op", "first")["event"]["id"]
        second = self.ok("predict", "flat", "4", "--op", "second")["event"]["id"]
        plan = self.ok("plan", first, "--op", "plan")["event"]["id"]
        history = self.ok("history")
        events = history["events"]
        events[-1]["command"] = "plan 4"  # Same result, different bound input.
        self.path.write_bytes(store._encode(dict(profile=history["profile"], events=events)))
        self.refused("status")
        self.refused("plan", second, "--op", "plan")
        self.refused("execute", plan, "--op", "try")

    def test_interrupted_action(self):
        prediction = self.ready()
        act = ("act", prediction["event"]["id"], "--op", "try", "--at", prediction["snapshot"])
        self.refused(*act, fault="fuel")
        self.refused(*act, fault="sync")
        before = self.path.read_bytes()
        for fault in ("before", "after"):
            result = self.invoke(act, fault)
            self.assertEqual(result.returncode, 71, result.stderr)
            self.assertEqual(result.stdout, b"")
            if fault == "before":
                self.assertEqual(self.path.read_bytes(), before)
                self.assertEqual(self.ok("status")["state"], prediction["state"])
        committed = self.ok("status")
        self.assertEqual(committed["revision"], prediction["revision"] + 1)
        self.assertEqual(committed["state"]["ticks"], 1)
        self.assertEqual(committed["state"]["score"], 1)
        self.assertTrue(self.ok(*act)["duplicate"])
        self.assertEqual(self.ok("status"), committed)

    def test_renewal_retry_after_an_intervening_withdrawal(self):
        # A crash after rename can hide a successful renewal from its caller.
        # Later retries must return that receipt, even after its answer is lost.
        one = self.ok("teach", "cost", "1", "3", "--op", "one")["event"]["id"]
        four = self.ok("teach", "cost", "4", "12", "--op", "four")["event"]["id"]
        original = self.ok("predict", "cost", "1", "--op", "save")["event"]["id"]
        at = self.ok("withdraw", four, "--op", "drop-four")["snapshot"]
        renew = ("renew", original, "--op", "check", "--at", at)
        interrupted = self.invoke(renew, fault="after")
        self.assertEqual(interrupted.returncode, 71, interrupted.stderr)
        self.assertEqual(interrupted.stdout, b"")
        committed = self.ok("history")["events"][-1]
        lost = self.ok("withdraw", one, "--op", "drop-one")["event"]["id"]
        before = self.path.read_bytes()
        with ThreadPoolExecutor(max_workers=4) as pool:
            for result in pool.map(lambda _: self.ok(*renew), range(4)):
                self.assertTrue(result["duplicate"])
                self.assertEqual(result["event"], committed)
                self.assertEqual(result["event"]["state"]["value"], 3)
                self.assertEqual(result["state"]["verdict"], "missing")
        followup = self.ok("ask", committed["id"])
        self.assertEqual(followup["lost"]["answer"], lost)
        self.assertEqual(followup["lineage"], [original])
        self.refused("renew", committed["id"], "--op", "again")
        self.refused("act", committed["id"], "--op", "try")
        self.assertEqual(self.path.read_bytes(), before)

    def test_directory_sync_failure_leaves_retryable_receipt(self):
        prediction = self.ready()
        act = ("act", prediction["event"]["id"], "--op", "trial", "--at", prediction["snapshot"])
        result = self.invoke(act, fault="directory")
        self.assertGreater(result.returncode, 0)
        self.assertEqual(result.stdout, b"")
        self.assertIn(b"durability uncertain", result.stderr)
        # Rename succeeded. A process restart can see the commit even though
        # the directory sync failed and power-loss durability is unknown.
        committed = self.ok("status")
        self.assertEqual(committed["revision"], prediction["revision"] + 1)
        self.assertEqual(committed["state"]["ticks"], 1)
        self.refused(*act, fault="directory")  # The duplicate must retry the directory sync.
        self.assertTrue(self.ok(*act)["duplicate"])
        self.assertEqual(self.ok("status"), committed)

    def test_store_only_accepts_one_append(self):
        event = self.ok("predict", "--op", "original")["event"]
        before = self.path.read_bytes()
        profile = self.initial["profile"]
        second = dict(event, id=f"{profile}:2", op="second")
        third = dict(event, id=f"{profile}:3", op="third")
        snapshot = store.resolve(self.path, "history")
        snapshot.events[0]["state"]["answer"] = True
        snapshot.events.extend([second, third])
        self.assertEqual(self.path.read_bytes(), before)
        with self.assertRaises(ValueError):
            store.resolve(self.path, "act", [event["id"]], op="disputed")
        self.assertEqual(self.path.read_bytes(), before)
        for events in [
            [second], [event, third], [event, dict(second, op="original")],
            [event, dict(second, at=f"{profile}:2")],
            # False and 0 compare equal in Python. Only the Boolean is valid.
            [event, dict(second, state=dict(event["state"], answer=0))],
        ]:
            self.path.write_bytes(store._encode(dict(profile=profile, events=events)))
            self.refused("predict", "--op", "append")

    def test_corrupt_history(self):
        prediction = self.ready()
        self.refused("init")
        original = self.path.read_bytes()
        # Valid checksum, wrong historical proof. The latest proof is untouched.
        doc = json.loads(original)
        doc["events"][0]["state"] = self.initial["state"]
        forged = store._encode({"profile": prediction["profile"], "events": doc["events"]})
        changed = original.replace(b'"prediction"', b'"other"')
        self.assertNotEqual(changed, original)
        for invalid in (b"", original[:len(original) // 2], changed, forged):
            self.path.write_bytes(invalid)
            self.refused("status")
            self.refused("predict", "--op", "append")
            self.refused("predict", "--op", "prediction")  # A retry also needs a valid history.
        self.path.unlink()
        self.assertGreater(self.invoke(["status"]).returncode, 0)
        self.assertFalse(self.path.exists())


if __name__ == "__main__":
    if sys.argv[1:2] == ["--fault"]:
        inject_fault()
    else:
        unittest.main(verbosity=2)
