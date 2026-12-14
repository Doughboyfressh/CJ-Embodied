"""Exercise independent and composed questions through fresh CJ processes."""

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

DRIVER = Path(__file__).resolve().parents[1] / "cj.sh"


class ProfileDomains(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "shared profile.json"
        self.events = []
        self.profile = self.call("init")["profile"]

    def call(self, *args, append=False, reject=False):
        before = self.path.read_bytes() if self.path.exists() else None
        result = subprocess.run([DRIVER, self.path.name, *map(str, args)],
                                cwd=self.path.parent, capture_output=True, timeout=60)
        if not append and before is not None:
            self.assertEqual(self.path.read_bytes(), before, args)
        if reject:
            self.assertGreater(result.returncode, 0, args)
            self.assertEqual(result.stdout, b"", args)
            self.assertTrue(result.stderr, args)
            self.assertNotIn(b"Traceback", result.stderr, args)
            return
        self.assertEqual(result.returncode, 0, (args, result.stderr))
        doc = json.loads(result.stdout)
        self.assertEqual(doc["revision"], len(self.events) + int(append))
        return doc

    def write(self, *args):
        index = len(self.events) + 1
        doc = self.call(*args, "--op", f"op{index}", append=True)
        event = doc["event"]
        self.assertFalse(doc["duplicate"])
        self.assertEqual(event["state"], doc["state"])
        self.assertEqual(event["id"], f"{self.profile}:{index}")
        self.events.append(event)
        return event["id"]

    def deny(self, *args):
        self.call(*args, "--op", "denied", reject=True)

    def ask(self, subject, x, verdict, answer=None):
        doc = self.call("ask", subject, x)
        self.assertEqual(doc["question"], f"{subject} {x}")
        self.assertEqual(doc["answer"], answer)
        self.assertIs(type(doc["answer"]), type(answer))
        state = doc["state"]
        self.assertEqual(state["catalog"], "affine-v1")
        self.assertEqual((state["subject"], state["input"]), (subject, x))
        self.assertEqual((state["verdict"], state["value"]), (verdict, answer))
        self.assertIs(state["answer"], answer is not None)
        self.assertIs(state["act"], answer is not None)
        return state

    def test_resume_a_stream_only_profile(self):
        # The v1 receipt shape and checksum come from the stream-only release
        # 2ad4801. Avoid re-creating them with the current encoder or engine.
        self.profile = "0123456789abcdef0123456789abcdef"
        state = dict(act=True, active=[1], answer=True, catalog="v1", epoch=0,
                     floating=[], generation=1, learn=False, rules=["round-v1", "light-v1"],
                     score=0, ticks=0, verdict="sinks")
        for n, cmd in enumerate(("marble floats", "predict", "plan 2"), 1):
            self.events.append(dict(at=None, command=cmd, id=f"{self.profile}:{n}",
                                    op=f"op{n}", state=state))
        old = dict(profile=self.profile, version=1, events=self.events,
                   sha256="98d0620b6a420afb5f32f7dbf5446ace74412185e47e8a25d31d5d9b1a464fae")
        self.path.write_bytes((json.dumps(old, sort_keys=True, separators=(",", ":")) + "\n").encode())
        plan = self.events[2]["id"]
        self.assertEqual(self.call("status")["plans"], [plan])
        self.write("teach", "marble", 1, 2)
        self.ask("marble", 1, "value", 2)
        self.write("execute", plan)
        self.assertEqual(self.events[-1]["state"], dict(state, ticks=1))
        self.assertEqual(self.call("history")["events"], self.events)

    def test_shared_sources_retire_only_dependent_decisions(self):
        marble = self.write("observe", "marble", "sinks")
        metal = self.write("observe", "metal", "sinks")
        cube = self.write("predict")
        trial = self.write("plan", cube)
        # Interleave units(x) = 2x + 1 and cost(x) = 3x in one journal.
        first = self.write("teach", "units", 0, 1)
        rate = self.write("teach", "cost", 1, 3)
        second = self.write("teach", "units", 2, 5)
        price = self.write("teach", "cost", 4, 12, "--native")
        self.assertEqual(self.call("topics")["topics"], {
            "cube": [marble, metal], "units": [first, second], "cost": [rate, price],
        })
        units = self.write("predict", "units", 4)
        cost = self.write("predict", "cost", 4)
        cost_lesson = self.write("learn", cost)
        cost_plan = self.write("plan", cost)
        estimate = self.write("predict", "cost/units", 4)
        state = self.ask("cost/units", 4, "value", 27)
        self.assertEqual(self.events[-1]["state"], state)
        self.assertEqual(state["active"], [5, 6, 7, 8])
        self.assertEqual(state["stages"], [
            {"name": "units", "input": 4, "rules": [{"slope": 2, "intercept": 1}]},
            {"name": "cost", "input": 9, "rules": [{"slope": 3, "intercept": 0}]},
        ])
        self.ask("units/cost", 4, "value", 25)
        lesson = self.write("learn", estimate)
        applied = self.write("apply", lesson, 6, "--native")
        receipt = self.events[-1]
        self.assertEqual(receipt["state"]["value"], 39)
        self.assertEqual(self.call("simulate", applied)["preview"], {"prediction": 39, "ticks": 1})
        plan = self.write("plan", applied)
        self.assertEqual(self.call("status")["plans"], [trial, cost_plan, plan])

        correction = self.write("withdraw", second)
        self.assertEqual(self.call("topics")["topics"]["units"], [first])
        self.assertEqual(self.call("recall", units)["freshness"], "stale")
        self.assertEqual(self.call("recall", estimate)["freshness"], "stale")
        self.assertTrue(self.call("recall", cost)["usable"])
        self.assertTrue(self.call("recall", cube)["usable"])
        self.assertEqual(self.call("ask")["answer"], "floats")
        cube_lesson = self.write("learn", cube)
        self.deny("apply", cube_lesson, 3)
        self.write("execute", trial)
        self.write("catalog", "v2")
        self.assertIsNone(self.call("ask")["answer"])
        self.assertEqual(self.call("status")["plans"], [cost_plan])
        self.assertEqual(self.call("status")["lessons"], [cost_lesson])
        self.write("execute", cost_plan)
        self.write("apply", cost_lesson, 6)
        current = self.events[-1]["state"]
        self.assertEqual((current["value"], current["ticks"], current["score"]), (18, 2, 1))

        # The retry returns the original application plus today's answer to
        # that same calculation, even though another subject was used last.
        retry = self.call("apply", lesson, 6, "--op", receipt["op"])
        self.assertTrue(retry["duplicate"])
        self.assertEqual(retry["event"], receipt)
        self.assertEqual(retry["state"], self.ask("cost/units", 6, "disputed"))
        self.call("apply", lesson, 7, "--op", receipt["op"], reject=True)
        restored = self.write("teach", "units", 2, 5)
        why = self.call("explain", applied, "--native")
        self.assertEqual(why["event"], receipt)
        self.assertEqual(why["lineage"], [lesson, estimate])
        self.assertEqual(why["changes"], [correction, restored])
        self.assertEqual([d["id"] for d in why["dependencies"]], [first, rate, second, price])
        self.assertEqual(why["dependencies"][2]["withdrawn_by"], correction)
        self.assertEqual(why["state"]["value"], 39)
        self.assertEqual(why["freshness"], "stale")
        self.assertFalse(why["usable"])
        self.deny("apply", lesson, 6)
        self.deny("execute", plan)
        self.deny("act", applied)
        self.call("simulate", applied, reject=True)
        self.assertEqual(self.call("history")["events"], self.events)

    def test_outer_rule_cannot_hide_an_unresolved_inner_question(self):
        # flat(x) = 7, so even a disputed intermediate result would give
        # the same endpoint if a caller improperly skipped a dependency.
        self.write("teach", "flat", 0, 7)
        self.write("teach", "flat", 2, 7)
        subject = "flat/scale"
        missing = self.ask(subject, 4, "missing")
        self.assertEqual(missing["active"], [1, 2])
        self.assertEqual([s["name"] for s in missing["stages"]], ["scale"])
        self.write("teach", "scale", 2, 1)
        self.ask(subject, 4, "disputed")
        unresolved = self.write("predict", subject, 4)
        for action in ("act", "learn", "plan"):
            self.deny(action, unresolved)
        self.call("simulate", unresolved, reject=True)
        # An unattempted outer stage is still a dependency. A similar name
        # is independent, even if it appears between two relevant changes.
        revised = self.write("teach", "flat", 3, 7)
        self.write("teach", "scaleup", 3, 2)
        barrier = self.write("recover")
        why = self.call("explain", unresolved)
        self.assertEqual(why["changes"], [revised, barrier])
        self.assertEqual([r["id"] for r in why["revisions"]], why["changes"])
        self.assertEqual(why["revisions"][0]["subject"], "flat")
        point = self.write("predict", subject, 2)
        at_point = self.ask(subject, 2, "value", 7)
        self.assertFalse(at_point["learn"])
        self.assertEqual(len(at_point["stages"][0]["rules"]), 10)
        self.deny("learn", point)
        self.write("act", point)
        bad = self.write("teach", "scale", 2, 0)
        self.ask(subject, 2, "conflict")
        self.write("withdraw", bad)
        self.write("teach", "scale", 4, 5)  # scale(x) = 2x - 3
        self.ask("scale", 1, "value", -1)
        self.ask(subject, 1, "range")
        self.ask(subject, 501, "value", 7)
        outside = self.ask(subject, 502, "range")
        valid = self.write("predict", subject, 501)
        lesson = self.write("learn", valid)
        withheld = self.write("apply", lesson, 502)
        self.assertEqual(self.events[-1]["state"], outside)
        self.assertEqual(self.call("explain", withheld)["lineage"], [lesson, valid])
        self.deny("plan", withheld)
        self.deny("learn", withheld)
        self.deny("act", withheld)
        self.call("simulate", withheld, reject=True)
        self.assertIn(lesson, self.call("status")["lessons"])
        self.assertFalse(self.call("recall", point)["usable"])

    def test_recovery_invalidates_every_name_without_forgetting_examples(self):
        self.write("teach", "rate", 0, 0)
        self.write("teach", "rate", 5, 10)
        start = self.write("predict", "rate", 2)
        lesson = self.write("learn", start)
        copy = self.write("apply", lesson)
        self.assertEqual(self.events[-1]["state"]["value"], 4)
        self.write("teach", "base", 0, 3)
        self.write("teach", "base", 1, 4)
        combo = self.write("predict", "base/rate", 2)
        pending = self.write("plan", combo)
        self.write("teach", "base", 3, 6)
        self.assertTrue(self.call("recall", copy)["usable"])
        self.assertFalse(self.call("recall", combo)["usable"])
        self.deny("execute", pending)
        plan = self.write("plan", copy)
        barrier = self.write("recover")
        self.assertEqual(self.call("explain", copy)["changes"], [barrier])
        self.assertEqual(self.call("status")["lessons"], [])
        self.assertEqual(self.call("status")["plans"], [])
        self.deny("apply", lesson)
        self.deny("execute", plan)
        self.assertEqual(self.ask("rate", 0, "value", 0)["epoch"], 1)
        self.ask("base/rate", 2, "value", 7)

    def test_atomic_correction_replaces_one_report_in_its_own_domain(self):
        # The numeric topic and the stream object deliberately share a name.
        report = self.write("observe", "marble", "floats")
        cube = self.write("predict")
        trial = self.write("plan", cube)
        origin = self.write("teach", "marble", 0, 0)
        sample = self.write("teach", "marble", 1, 3)
        decision = self.write("predict", "marble", 2)
        pending = self.write("plan", decision)
        for source, label in [(report, "floats"), (sample, 3), (report, 5),
                              (sample, "sinks"), (sample, 10000), (decision, 5)]:
            self.deny("correct", source, label)
        replacement = self.write("correct", sample, 5)
        receipt = self.events[-1]
        self.assertEqual(receipt["state"], self.ask("marble", 1, "value", 5))
        self.assertEqual(self.call("topics")["topics"], {
            "cube": [report], "marble": [origin, replacement],
        })
        self.assertEqual(self.call("status")["plans"], [trial])
        self.deny("execute", pending)
        self.deny("correct", sample, 9)
        self.write("execute", trial)
        self.assertEqual(self.call("status")["plans"], [])
        revised = self.write("predict", "marble", 2)
        self.assertEqual(self.events[-1]["state"]["value"], 10)

        stream = self.write("correct", report, "sinks", "--native")
        self.assertIsNone(self.call("ask")["answer"])
        self.assertTrue(self.call("recall", revised)["usable"])
        why = self.call("explain", cube)
        self.assertEqual(why["changes"], [stream])
        self.assertEqual(why["dependencies"][0]["withdrawn_by"], stream)
        restored = self.write("correct", replacement, 3)
        source = self.call("explain", revised)["dependencies"][1]
        self.assertEqual(source["id"], replacement)
        self.assertEqual(source["withdrawn_by"], restored)
        self.assertEqual([entry["id"] for entry in source["source_chain"]], [sample])
        retry = self.call("correct", sample, 5, "--op", receipt["op"])
        self.assertTrue(retry["duplicate"])
        self.assertEqual(retry["event"], receipt)
        self.assertEqual(retry["state"], self.ask("marble", 1, "value", 3))
        self.call("correct", sample, 6, "--op", receipt["op"], reject=True)

        removed = self.write("withdraw", restored)
        self.ask("marble", 1, "disputed")
        self.assertEqual(self.call("topics")["topics"], {"cube": [stream], "marble": [origin]})
        why = self.call("explain", decision)
        self.assertEqual(why["changes"], [replacement, restored, removed])
        self.assertEqual(why["dependencies"][1]["withdrawn_by"], replacement)
        self.assertEqual(self.call("status")["plans"], [])
        self.assertEqual(self.call("history")["events"], self.events)

    def test_question_forms_share_the_same_checked_answer(self):
        def check():
            before = self.path.read_bytes()
            for subject, expression in [("cost", "cost(4)"), ("cost/units", "cost(units(4))")]:
                expected = self.call("ask", subject, 4)
                text = f"What is {expression}?"
                self.assertEqual(self.call("ask", text), expected)
                reply = subprocess.check_output([DRIVER, self.path, "ask", text, "--reply"],
                                                timeout=60, text=True)
                self.assertEqual(reply, expected["reply"] + "\n")
            self.assertEqual(before, self.path.read_bytes())

        self.write("teach", "cost", 1, 3)
        self.write("teach", "cost", 2, 6)
        self.write("teach", "units", 0, 1)
        check()
        self.write("teach", "units", 2, 5)
        check()
        self.assertEqual(self.call("ask", "What is cost(units(4))?")["answer"], 27)
        self.call("ask", "What is cost(units(04))?", reject=True)
        self.call("ask", "What is cost(units(4))? withdraw 1", reject=True)
        self.call("predict", "--op", "silent", "--reply", reject=True)

    def test_binding_and_canonical_input(self):
        old = self.write("teach", "catalog", 999, 9999)
        self.ask("catalog", 999, "value", 9999)
        self.write("withdraw", old)
        self.assertEqual(self.call("topics")["topics"]["catalog"], [])
        self.ask("catalog", 999, "missing")
        for name, x, y in [("cube", 1, 2), ("tax/fee", 1, 2), ("a", "01", 1),
                           ("a", 1, "00"), ("a", 1, 10000), ("a", 1000, 1),
                           ("a", 1, "1\npredict"), ("X", 1, 2)]:
            self.deny("teach", name, x, y)
        for name in ("cube", "a/a", "a/b/c", "/a", "a/", "abcdefghi", "a1", "a/cube"):
            self.call("ask", name, 1, reject=True)
        self.write("teach", "tax", 0, 1)
        self.write("teach", "tax", 1, 4)
        prediction = self.write("predict", "tax", 2)
        lesson = self.write("learn", prediction)
        self.deny("apply", prediction, 3)
        self.deny("act", lesson)
        self.deny("apply", lesson, "03")
        self.deny("apply", lesson, "fee", 3)
        self.call("explain", lesson, reject=True)
        other = self.path.with_name("other.json")
        foreign = json.loads(subprocess.check_output([DRIVER, other, "init"], timeout=60))
        self.deny("apply", lesson.replace(self.profile, foreign["profile"]), 3)
        self.write("apply", lesson, 3)
        self.assertEqual(self.events[-1]["state"]["value"], 10)


if __name__ == "__main__":
    unittest.main(verbosity=2)
