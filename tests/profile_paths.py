"""Drive one persistent CJ profile through separate native and Fabric processes."""

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

DRIVER = Path(__file__).resolve().parents[1] / "cj.sh"


class ProfilePaths(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "stream profile.json"
        initial = self.invoke("init")
        self.profile = initial["profile"]
        self.assertRegex(self.profile, r"^[0-9a-f]{32}$")
        self.assertEqual(initial["revision"], 0)
        self.events = []
        self.state = initial["state"]

    def invoke(self, *args, reject=False):
        before = self.path.read_bytes() if self.path.exists() else None
        result = subprocess.run([DRIVER, self.path.name, *args], cwd=self.path.parent,
                                capture_output=True, timeout=60)
        if reject or (args[0] != "init" and "--op" not in args):
            self.assertEqual(self.path.read_bytes(), before, args)
        if reject:
            self.assertGreater(result.returncode, 0, args)
            self.assertEqual(result.stdout, b"", args)
            self.assertTrue(result.stderr, args)
            self.assertNotIn(b"Traceback", result.stderr)
            return
        self.assertEqual(result.returncode, 0, (args, result.stderr))
        output = json.loads(result.stdout)
        self.assertEqual(output["snapshot"], f'{output["profile"]}:{output["revision"]}')
        return output

    def write(self, *args):
        revision = len(self.events) + 1
        op = f"step-{revision}"
        result = self.invoke(*args, "--op", op)
        self.assertIs(result["duplicate"], False)
        self.assertEqual(result["revision"], revision)
        self.state = result["state"]
        event = result["event"]
        self.assertEqual(event["id"], f"{self.profile}:{revision}")
        self.assertEqual(event["op"], op)
        self.assertEqual(event["state"], self.state)
        self.events.append(event)
        return event

    def read(self, *args):
        result = self.invoke(*args)
        self.assertEqual(result["snapshot"], f"{self.profile}:{len(self.events)}")
        self.assertEqual(result["state"], self.state)
        return result

    def check_memory(self, prediction, freshness):
        for route in ("recall", "explain"):
            result = self.read(route, prediction["id"])
            self.assertEqual(result["event"], prediction)
            self.assertEqual(result["freshness"], freshness)
            self.assertIs(result["usable"], freshness == "current" and self.state["answer"])
        return result

    def refuse_uses(self, prediction):
        self.invoke("simulate", prediction["id"], reject=True)
        for route in ("plan", "act", "learn"):
            self.invoke(route, prediction["id"], "--op", route, reject=True)

    def density_prediction(self):
        self.write("observe", "marble", "sinks")
        self.write("observe", "metal", "sinks", "--native")
        prediction = self.write("predict")
        self.assertEqual(self.state["rules"], ["density-v1"])
        self.assertEqual(self.state["verdict"], "floats")
        return prediction

    def test_authorized_uses_share_one_decision(self):
        prediction = self.density_prediction()
        ref = prediction["id"]
        question = "Will the cube float?"
        response = self.read("ask", question, "--native")
        self.assertEqual(response["question"], question)
        self.assertEqual(response["answer"], "floats")
        self.assertEqual(self.read("simulate", ref)["preview"], {"prediction": "floats", "ticks": 1})
        plan = self.write("plan", ref)
        lesson = self.write("learn", ref)
        self.assertEqual(self.state, prediction["state"])
        self.write("act", ref, "--native")
        self.assertEqual(self.state, dict(prediction["state"], ticks=1, score=1))
        self.check_memory(prediction, "current")
        current = self.read("status")
        self.assertEqual(current["plans"], [plan["id"]])
        self.assertEqual(current["lessons"], [lesson["id"]])
        self.write("observe", "metal", "floats")
        revised = self.read("status")
        self.assertEqual(revised["plans"], [])
        self.assertEqual(revised["lessons"], [])
        self.assertEqual(revised["state"]["ticks"], 1)
        self.assertEqual(self.read("history", "--native")["events"], self.events)

    def test_withdrawal_and_replacement_do_not_revive_a_decision(self):
        prediction = self.density_prediction()
        correction = self.write("withdraw", f"{self.profile}:2")
        self.assertEqual(self.state["verdict"], "disputed")
        self.assertEqual(self.state["active"], [1])
        self.assertIsNone(self.read("ask")["answer"])
        explanation = self.check_memory(prediction, "stale")
        self.assertEqual(explanation["dependencies"], [
            {"id": f"{self.profile}:1", "command": "marble sinks", "withdrawn_by": None},
            {"id": f"{self.profile}:2", "command": "metal sinks", "withdrawn_by": correction["id"]},
        ])
        self.assertEqual(explanation["changes"], [correction["id"]])
        self.refuse_uses(prediction)
        self.write("observe", "metal", "sinks")
        self.assertEqual(self.state, dict(prediction["state"], generation=5, active=[1, 5]))
        self.check_memory(prediction, "stale")
        self.refuse_uses(prediction)
        replacement = self.write("predict")
        self.write("act", replacement["id"])

    def test_lesson_chain_and_sibling_plans_follow_their_evidence(self):
        root = self.density_prediction()
        lesson = self.write("learn", root["id"])
        first = self.write("apply", lesson["id"], "--native")
        derived = self.write("learn", first["id"], "--native")
        second = self.write("apply", derived["id"])
        lineage = [derived["id"], first["id"], lesson["id"], root["id"]]
        explanation = self.check_memory(second, "current")
        self.assertEqual(explanation["lineage"], lineage)
        self.assertEqual(explanation["dependencies"], self.read("explain", root["id"])["dependencies"])
        self.assertEqual(self.read("simulate", second["id"])["preview"]["prediction"], "floats")

        plan = self.write("plan", second["id"])
        sibling = self.write("plan", second["id"], "--native")
        self.invoke("execute", derived["id"], "--op", "wrong-type", reject=True)
        self.invoke("apply", plan["id"], "--op", "wrong-type", reject=True)
        self.write("execute", plan["id"], "--native")
        self.assertEqual(self.state, dict(root["state"], ticks=1, score=1))
        self.invoke("execute", plan["id"], "--op", "twice", reject=True)
        remaining = self.read("status")
        self.assertEqual(remaining["plans"], [sibling["id"]])
        self.assertEqual(remaining["lessons"], [lesson["id"], derived["id"]])

        # Replacing a withdrawn source restores the verdict, never old permissions.
        correction = self.write("withdraw", f"{self.profile}:2")
        self.write("observe", "metal", "sinks")
        revised = self.read("status", "--native")
        self.assertEqual(revised["plans"], [])
        self.assertEqual(revised["lessons"], [])
        self.assertEqual(self.state["verdict"], "floats")
        stale = self.check_memory(second, "stale")
        self.assertEqual(stale["lineage"], lineage)
        self.assertEqual(stale["dependencies"][1]["withdrawn_by"], correction["id"])
        self.invoke("execute", sibling["id"], "--op", "retired", reject=True)
        for old_lesson in (lesson, derived):
            self.invoke("apply", old_lesson["id"], "--op", "retired", reject=True)
        self.refuse_uses(second)

    def test_conflict_is_distinct_from_disagreement(self):
        old = self.density_prediction()
        bad = self.write("observe", "metal", "floats")
        conflict = self.write("predict")
        self.assertEqual(self.state["verdict"], "conflict")
        self.assertEqual(self.state["rules"], [])
        self.assertIsNone(self.read("ask")["answer"])
        self.check_memory(old, "stale")
        self.check_memory(conflict, "current")
        self.refuse_uses(conflict)
        self.write("withdraw", bad["id"])
        self.check_memory(conflict, "stale")
        self.assertEqual(self.state["verdict"], "floats")

    def test_competing_catalog_and_recovery_are_independent_barriers(self):
        prediction = self.density_prediction()
        self.write("catalog", "v2")
        self.assertEqual(self.state["active"], [1, 2])
        self.assertEqual(self.state["rules"], ["density-v1", "light-red-v1"])
        self.assertEqual(self.state["floating"], ["density-v1"])
        self.assertEqual(self.state["verdict"], "disputed")
        self.check_memory(prediction, "stale")
        self.refuse_uses(self.write("predict"))
        self.write("catalog", "v1")
        self.refuse_uses(prediction)
        restored = self.write("predict")
        self.write("recover")
        self.assertEqual(self.state, dict(restored["state"], generation=8, epoch=1))
        self.check_memory(restored, "stale")
        self.refuse_uses(restored)

    def test_point_agreement_cannot_promote_a_rule(self):
        self.write("observe", "marble", "floats")
        prediction = self.write("predict")
        self.assertEqual(self.state["rules"], ["round-v1", "light-v1"])
        self.assertEqual(self.state["verdict"], "sinks")
        self.assertEqual(self.read("ask")["answer"], "sinks")
        self.assertFalse(self.state["learn"])
        self.invoke("learn", prediction["id"], "--op", "lesson", reject=True)
        self.write("plan", prediction["id"])
        self.write("act", prediction["id"])
        # The wrong prediction cost a tick. The held-out label is never evidence.
        self.assertEqual(self.state, dict(prediction["state"], ticks=1, score=0))
        self.read("status", "--native")

    def test_references_must_be_local_typed_and_canonical(self):
        prediction = self.density_prediction()
        self.invoke("ask", "Will the marble float?", reject=True)
        foreign = "0" * 32
        for args in [
            ("observe", "cube", "floats"), ("observe", "ball", "floats\npredict"),
            ("withdraw", prediction["id"]), ("withdraw", f"{foreign}:2"),
            ("act", f"{foreign}:3"), ("act", "3"), ("act", f"{self.profile}:03"),
            ("learn", f"{self.profile}:1"), ("plan", f"{self.profile}:4"),
            ("catalog", "v1"), ("catalog", "v3"),
        ]:
            self.invoke(*args, "--op", "invalid", reject=True)
        for route in ("recall", "explain", "simulate"):
            self.invoke(route, f"{self.profile}:1", reject=True)
        self.read("status")

    def test_write_options_are_bound_to_the_request_and_profile(self):
        self.invoke("predict", reject=True)
        self.invoke("ask", "--op", "read", reject=True)
        self.invoke("predict", "--op", "old", "--op", "new", reject=True)
        self.invoke("predict", "--op", "cas", "--at", "stale", "--at", f"{self.profile}:0", reject=True)
        for op in ("", "bad op", "x" * 65, "line\n"):
            self.invoke("predict", "--op", op, reject=True)
        for snapshot in ("0", f"{self.profile}:00", f"{self.profile}:1", "0" * 32 + ":0"):
            self.invoke("predict", "--op", "cas", "--at", snapshot, reject=True)
        receipt = self.write("predict", "--at", f"{self.profile}:0")
        self.assertEqual(receipt["at"], f"{self.profile}:0")


if __name__ == "__main__":
    unittest.main(verbosity=2)
