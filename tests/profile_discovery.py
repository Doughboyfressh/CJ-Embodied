"""Replay CJ's discovery experiments through independent profile processes."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
DRIVER = ROOT / "cj.sh"
sys.path.insert(0, str(ROOT))
from cj import store


class ProfileDiscovery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "profile.json"
        self.events = {}
        self.profile = self.call("init")["profile"]

    @staticmethod
    def local(reference):
        return int(reference.split(":")[1])

    def source(self, lesson):
        proof = self.events[lesson]["state"]
        return dict(id=lesson, name=proof["subject"], evidence=[
            f"{self.profile}:{n}" for n in proof["active"]])

    def call(self, *args, append=False, reject=False):
        before = self.path.read_bytes() if self.path.exists() else None
        result = subprocess.run([DRIVER, self.path, *map(str, args)], capture_output=True, timeout=60)
        if before is not None and not append:
            self.assertEqual(self.path.read_bytes(), before, args)
        if reject:
            self.assertGreater(result.returncode, 0, args)
            self.assertEqual(result.stdout, b"")
            self.assertTrue(result.stderr)
            self.assertNotIn(b"Traceback", result.stderr)
            return
        self.assertEqual(result.returncode, 0, (args, result.stderr))
        if "--reply" in args:
            return result.stdout.decode().strip()
        reply = json.loads(result.stdout)
        self.assertEqual(reply["revision"], len(self.events) + int(append))
        return reply

    def save(self, *args):
        n = len(self.events) + 1
        reply = self.call(*args, "--op", f"op{n}", append=True)
        self.assertFalse(reply["duplicate"])
        event = reply["event"]
        self.assertEqual(event["state"], reply["state"])
        self.assertEqual(event["id"], f"{self.profile}:{n}")
        self.events[event["id"]] = event
        return event["id"]

    def deny(self, *args):
        self.call(*args, "--op", "refused", reject=True)

    def learn(self, name):
        return self.save("learn", self.save("predict", name, 2))

    def multiplier(self, name, factor):
        self.save("teach", name, 0, 0)
        report = self.save("teach", name, 1, factor)
        return report, self.learn(name)

    def start(self, name="z", version="v3"):
        self.save("catalog", name, version)
        self.save("teach", name, 1, 12)
        self.save("teach", name, 2, 24)
        return self.save("predict", name, 7)

    def test_learning_a_rival_reopens_a_saved_decision(self):
        # x*x + 9*x + 2 is the only direct formula that fits both points.
        original = self.start()
        self.assertEqual(self.events[original]["state"]["value"], 114)
        plan = self.save("plan", original)
        legacy = self.start("other", "v2")
        other_plan = self.save("plan", legacy)
        a_evidence, a = self.multiplier("a", 3)
        # Even the first scope change fences the old authority. A fresh
        # decision can still return 114 while only one skill is available.
        self.assertEqual(self.call("recall", original)["lost"]["answer"], a)
        self.deny("execute", plan)
        before = self.save("predict", "z", 7)
        pending = self.save("plan", before)
        saved = self.save("learn", before)
        self.save("teach", "b", 0, 0)
        self.save("teach", "b", 1, 4)
        # A and B now fit the target in either order, but B isn't a lesson yet.
        self.assertEqual(self.call("ask", original)["answer"], 114)
        self.assertIn(saved, self.call("status")["lessons"])
        rival = self.learn("b")
        why = self.call("explain", before)
        self.assertEqual(why["event"], self.events[before])
        self.assertEqual(why["sources"], [self.source(a)])
        self.assertEqual(why["current_sources"], [self.source(a), self.source(rival)])
        self.assertEqual(why["challenge"], dict(name="z", input=0, outputs=[2, 0]))
        self.assertEqual(why["state"]["stages"][0]["rules"], [
            dict(square=1, slope=9, intercept=2)])
        self.assertEqual([p["value"] for p in why["state"]["stages"][0]["pairs"]], [84, 84])
        # This is an indirect dependency. Omitting a's source report
        # withdraws the skill without changing either target observation.
        indirect = self.call("probe", before, a_evidence)
        self.assertEqual(indirect["state"], why["state"])
        self.assertEqual(indirect["without"]["active"], why["state"]["active"])
        self.assertEqual(indirect["without"]["stages"][0]["scope"], [self.local(rival)])
        self.assertEqual(indirect["without"]["value"], 114)
        self.call("probe", legacy, a_evidence, reject=True)
        self.call("probe", before, a, reject=True)
        self.assertEqual(why["state"]["verdict"], "disputed")
        self.assertEqual(why["lost"], dict(answer=rival, lesson=rival))
        self.assertEqual(why["permissions"], dict(answer=False, lesson=False, act=False))
        self.assertEqual(why["freshness"], "stale")
        self.assertIn(rival, why["changes"])
        self.assertIsNone(self.call("ask", f"What about {original}?")["answer"])
        self.assertEqual(self.call("ask", "z", 7, "--native")["state"], why["state"])
        self.assertEqual(self.call("recall", original)["challenge"], why["challenge"])
        status = self.call("status")
        self.assertEqual(status["plans"], [other_plan])
        self.assertNotIn(saved, status["lessons"])
        self.deny("apply", saved, 7)
        self.call("simulate", before, reject=True)
        for op in ("act", "plan", "learn", "renew"):
            self.deny(op, before)
        self.deny("execute", pending)
        retry = self.call("predict", "z", 7, "--op", self.events[before]["op"])
        self.assertTrue(retry["duplicate"])
        self.assertEqual(retry["state"], why["state"])
        self.assertEqual(retry["event"], why["event"])
        self.assertEqual(self.call("ask", legacy)["answer"], 114)
        recorded = self.save("execute", other_plan)
        self.assertEqual(self.events[recorded]["state"]["ticks"], 1)
        self.assertEqual(self.call("history")["events"], list(self.events.values()))

    def ambiguity(self):
        _, a = self.multiplier("a", 3)
        _, b = self.multiplier("b", 4)
        self.start()
        self.save("teach", "z", 0, 0)
        prediction = self.save("predict", "z", 7)
        return self.local(a), self.local(b), prediction

    def test_trace_can_resolve_and_reopen_an_ambiguous_procedure(self):
        a, b, ambiguous = self.ambiguity()
        why = self.call("ask", f"What about {ambiguous}?", "--native")
        self.assertEqual(why["answer"], 84)
        self.assertEqual(why["permissions"], dict(answer=True, act=False, lesson=False))
        self.assertEqual(why["challenge"], dict(name="z", kind="first", input=1, outputs=[3, 4]))
        plain = self.call("ask", ambiguous, "--reply")
        self.assertIn("84", plain)
        self.assertIn("first step", plain.lower())
        orders = [dict(first=a, second=b, intermediate=21, value=84),
                  dict(first=b, second=a, intermediate=28, value=84)]
        self.assertEqual(why["state"]["stages"][0], dict(
            name="z", input=7, rules=[], scope=[a, b], pairs=orders))
        for op in ("learn", "act", "plan"):
            self.deny(op, ambiguous)
        self.call("simulate", ambiguous, reject=True)

        trace = self.save("trace", "z", 1, 3)
        self.assertIn(trace, self.call("topics")["topics"]["z"])
        renewed = self.save("renew", ambiguous)
        found = self.call("explain", renewed)
        self.assertEqual(found["lineage"], [ambiguous])
        self.assertEqual(found["state"]["stages"][0]["pairs"], orders[:1])
        self.assertEqual(found["permissions"], dict(answer=True, act=True, lesson=True))
        self.assertIsNone(found["challenge"])
        self.assertIn(trace, found["support"]["lesson"])
        probe = self.call("probe", renewed, trace)["without"]
        self.assertEqual(probe["stages"][0]["pairs"], orders)
        self.assertFalse(probe["act"])
        self.assertTrue(probe["answer"])

        # The same observation can be both a direct and an indirect
        # dependency. Removing a(0) leaves a(1) = 3 established at the
        # first stage, but the second stage loses the whole lesson.
        both = self.save("predict", "z/a", 1)
        self.assertEqual(self.events[both]["state"]["value"], 36)
        zero = why["sources"][0]["evidence"][0]
        omitted = self.call("probe", both, zero)["without"]
        self.assertNotIn(self.local(zero), omitted["active"])
        self.assertEqual(omitted["stages"][1]["scope"], [b])
        self.assertEqual(omitted["verdict"], "conflict")
        lesson = self.save("learn", renewed)
        plan = self.save("plan", renewed)

        # The endpoint stays at 84 but the selected first step changes.
        corrected = self.save("correct", trace, 4)
        self.assertNotIn(trace, self.call("topics")["topics"]["z"])
        changed = self.call("ask", renewed)
        self.assertEqual(changed["answer"], 84)
        self.assertEqual(changed["lost"], dict(answer=corrected, lesson=corrected))
        self.assertEqual(changed["state"]["stages"][0]["pairs"], orders[1:])
        self.assertNotIn(lesson, self.call("status")["lessons"])
        self.deny("apply", lesson)
        self.deny("execute", plan)
        self.deny("renew", renewed)
        reversed_order = self.save("predict", "z", 7)
        self.save("withdraw", corrected)
        self.assertEqual(self.call("recall", reversed_order)["state"]["stages"][0]["pairs"], orders)
        self.assertNotIn(corrected, self.call("topics")["topics"]["z"])
        self.deny("act", reversed_order)
        self.call("probe", reversed_order, trace, reject=True)
        retry = self.call("trace", "z", 1, 3, "--op", self.events[trace]["op"])
        self.assertTrue(retry["duplicate"])
        self.assertEqual(retry["event"], self.events[trace])
        self.assertEqual(len(retry["state"]["stages"][0]["pairs"]), 2)

        # Swap only the historical procedure, keeping its output and
        # shape valid. A fresh checksum cannot make this a valid journal.
        history = self.call("history")
        self.assertEqual(history["events"], list(self.events.values()))
        past = history["events"][self.local(renewed) - 1]["state"]
        past["stages"][0]["pairs"] = orders[1:]
        self.path.write_bytes(store._encode(dict(profile=self.profile, events=history["events"])))
        self.call("status", reject=True)
        self.deny("predict", "z", 7)

    def test_v3_gates_apply_inside_explicit_compositions(self):
        self.ambiguity()
        self.save("teach", "plus", 0, 1)
        self.save("teach", "plus", 1, 2)
        for name, answer in (("plus/z", 85), ("z/plus", 96)):
            prediction = self.save("predict", name, 7)
            question = self.call("ask", prediction)
            self.assertEqual(question["answer"], answer)
            self.assertFalse(question["state"]["act"])
            self.assertEqual(question["challenge"]["kind"], "first")
            self.deny("plan", prediction)
        # With 250 as input, one order would need a first step of 1000.
        self.assertEqual(self.call("ask", "z/plus", 249)["state"]["verdict"], "range")
        trace = self.save("trace", "z", 1, 3)
        chosen = self.save("predict", "z/plus", 249)
        self.assertEqual(self.call("ask", chosen)["answer"], 3000)
        self.assertEqual(self.call("probe", chosen, trace)["without"]["verdict"], "range")
        committed = self.save("plan", chosen)
        plan = self.save("plan", chosen)
        charge = self.save("execute", committed)
        self.assertEqual(self.events[charge]["state"]["value"], 3000)
        self.assertEqual(self.events[charge]["state"]["ticks"], 1)
        self.deny("execute", committed)
        self.save("withdraw", trace)
        self.deny("execute", plan)
        retry = self.call("execute", committed, "--op", self.events[charge]["op"])
        self.assertTrue(retry["duplicate"])
        self.assertEqual(retry["state"]["verdict"], "range")
        self.assertEqual(retry["state"]["ticks"], 1)

        # Both explicit stages may opt into discovery. Recovery discards
        # the active source skills, while keeping the original reports.
        self.save("catalog", "plus", "v3")
        self.save("teach", "plus", 2, 3)
        both = self.save("predict", "plus/z", 7)
        self.assertEqual(self.events[both]["state"]["catalog"], "discovery-v1/discovery-v1")
        self.assertEqual(self.events[both]["state"]["value"], 85)
        recovery = self.save("recover")
        stale = self.call("ask", both)
        self.assertEqual(stale["lost"]["answer"], recovery)
        self.assertEqual(stale["current_sources"], [])
        self.assertIsNone(stale["answer"])
        self.assertEqual(stale["state"]["active"], self.events[both]["state"]["active"])

    def test_only_measured_first_steps_in_discovery_scope(self):
        self.deny("catalog", "v3")
        self.deny("trace", "z", 1, 3)
        self.save("catalog", "z", "v3")
        for name, x, y in (("cube", 1, 3), ("z/a", 1, 3), ("z", "01", 3),
                           ("z", 1000, 3), ("z", 1, -1), ("z", 1, 1000)):
            self.deny("trace", name, x, y)
        trace = self.save("trace", "z", 999, 999)
        self.assertEqual(self.call("ask", "z", 999)["state"]["verdict"], "missing")
        self.deny("catalog", "z", "v2")
        self.deny("correct", trace, 1000)
        self.deny("correct", trace, "floats")
        self.deny("correct", trace, 999)
        self.save("withdraw", trace)
        self.save("catalog", "z", "v2")
        self.deny("trace", "z", 1, 3)

    def test_discover_a_unique_order_and_reuse_it(self):
        # square(scale(x)) where scale(x) = 2*x+1. Never supply a composition.
        self.save("teach", "scale", 0, 1)
        rate = self.save("teach", "scale", 1, 3)
        self.learn("scale")
        self.save("catalog", "square", "v2")
        for x in (0, 1, 2):
            self.save("teach", "square", x, x * x)
        self.learn("square")
        self.save("catalog", "target", "v3")
        self.save("teach", "target", 0, 1)
        self.save("teach", "target", 1, 9)
        disputed = self.save("predict", "target", 2)
        self.assertEqual(self.events[disputed]["state"]["verdict"], "disputed")
        test = self.save("teach", "target", 2, 25)
        self.deny("renew", disputed)
        answer = self.call("ask", "What is target(3)?")
        self.assertEqual(answer["answer"], 49)
        self.assertIn("scale(3)", answer["reply"])
        self.assertIn("square(7)", answer["reply"])
        prediction = self.save("predict", "target", 3)
        self.assertEqual(self.call("probe", prediction, test)["without"]["verdict"], "disputed")
        lesson = self.save("learn", prediction)
        applied = self.save("apply", lesson, 4)
        self.assertEqual(self.call("ask", applied)["answer"], 81)
        self.assertEqual(self.call("simulate", applied)["preview"], dict(prediction=81, ticks=1))
        pending = self.save("plan", applied)
        self.assertIn(pending, self.call("status")["plans"])
        indirect = self.call("probe", applied, rate)
        self.assertEqual(indirect["without"]["verdict"], "conflict")
        changed = self.save("correct", rate, 4)
        self.call("probe", applied, rate, reject=True)
        self.call("probe", applied, changed, reject=True)
        why = self.call("explain", applied)
        self.assertEqual(why["lineage"], [lesson, prediction])
        self.assertEqual(why["lost"]["answer"], changed)
        self.assertEqual(why["state"]["verdict"], "conflict")
        self.deny("execute", pending)
        self.deny("apply", lesson, 4)
        self.assertNotIn(lesson, self.call("status")["lessons"])
        # Reinstating the original examples cannot silently restore a stale skill.
        self.save("correct", changed, 3)
        self.assertIsNone(self.call("ask", "target", 3)["answer"])
        self.learn("scale")
        self.assertEqual(self.call("ask", applied)["answer"], 81)
        self.deny("renew", applied)
        self.deny("execute", pending)
        self.save("withdraw", test)
        self.assertEqual(self.call("ask", "target", 3)["state"]["verdict"], "disputed")
        self.assertEqual(self.call("history")["events"], list(self.events.values()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
