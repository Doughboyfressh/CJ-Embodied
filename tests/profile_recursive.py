"""Exercise nested discovery, its evidence and its authority across CLI restarts."""

import json
from pathlib import Path
import subprocess
import tempfile
import unittest


DRIVER = Path(__file__).resolve().parents[1] / "cj.sh"


def local(reference):
    return int(reference.split(":")[1])


class ProfileCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "profile.json"
        self.events = {}
        self.profile = self.call("init")["profile"]

    def call(self, *args, append=False, reject=False):
        before = self.path.read_bytes() if self.path.exists() else None
        result = subprocess.run([DRIVER, self.path, *map(str, args)], capture_output=True, timeout=60)
        if before is not None and not append:
            self.assertEqual(self.path.read_bytes(), before, args)
        if reject:
            self.assertGreater(result.returncode, 0, args)
            self.assertEqual(result.stdout, b"", args)
            self.assertTrue(result.stderr, args)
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

    def examples(self, name, *values):
        return [self.save("teach", name, x, y) for x, y in enumerate(values)]

    def learn(self, name):
        return self.save("learn", self.save("predict", name, 3))


class ProfileRecursive(ProfileCase):
    def build(self, *, saved=False):
        self.rate = self.examples("scale", 1, 3)
        self.scale = self.learn("scale")
        self.save("catalog", "square", "v2")
        self.squares = self.examples("square", 0, 1, 4)
        self.square = self.learn("square")
        self.save("catalog", "area", "v3")
        if not saved:
            self.save("scope", "area", self.scale, self.square)
        self.areas = self.examples("area", 1, 9, 25)
        self.area = self.learn("area")
        self.save("catalog", "z", "v3")
        scope = ["saved"] if saved else [self.square, self.area]
        self.binding = self.save("scope", "z", *scope)
        self.zs = self.examples("z", 1, 81, 625)

    def expired(self, state, *lessons):
        self.assertEqual(state["verdict"], "expired")
        self.assertIsNone(state["value"])
        for key in ("answer", "learn", "act"):
            self.assertFalse(state[key])
        stage = state["stages"][-1]
        self.assertEqual(stage["expired"], list(map(local, lessons)))
        self.assertEqual(stage["rules"], [])
        self.assertEqual(stage["pairs"], [])

    def test_incomplete_cycle_withholds_even_at_an_observed_phase(self):
        self.deny("catalog", "v4")
        self.save("catalog", "lamp", "v4")
        self.deny("trace", "lamp", 0, 8)
        self.deny("scope", "lamp", "saved")
        reports = self.examples("lamp", 8)
        first = self.save("predict", "lamp", 0)
        partial = self.call("ask", first)
        self.assertEqual(partial["state"]["catalog"], "cycle-v1")
        self.assertEqual(partial["state"]["verdict"], "partial")
        self.assertIsNone(partial["answer"])
        self.assertEqual(partial["challenge"], dict(name="lamp", input=1, kind="fill"))
        rules = partial["state"]["stages"][0]["rules"]
        self.assertEqual(len(rules), 23)
        self.assertEqual(rules[-3:], [dict(cycle=[8] + [None] * n) for n in (1, 2, 3)])
        reply = self.call("ask", first, "--reply").lower()
        for phrase in ("incomplete", "cycle", "observe lamp(1)"):
            self.assertIn(phrase, reply)
        for op in ("learn", "act", "plan"):
            self.deny(op, first)

        # Both complete cycles agree at zero. At eight they disagree.
        reports.extend(self.save("teach", "lamp", i, y) for i, y in enumerate((3, 5, 8), 1))
        same = self.save("predict", "lamp", 0)
        agreed = self.call("ask", same)
        self.assertEqual(agreed["answer"], 8)
        self.assertEqual(agreed["permissions"], dict(answer=True, lesson=False, act=True))
        self.deny("learn", same)
        disputed = self.save("predict", "lamp", 8)
        rivals = self.call("ask", disputed, "--native")
        self.assertIsNone(rivals["answer"])
        self.assertEqual(rivals["state"]["verdict"], "disputed")
        self.assertEqual(rivals["state"]["stages"][0]["rules"],
                         [dict(cycle=[8, 3, 5]), dict(cycle=[8, 3, 5, 8])])
        self.assertEqual(rivals["challenge"], dict(name="lamp", input=4, outputs=[3, 8]))
        reports.append(self.save("teach", "lamp", 4, 3))
        confirmed = self.save("predict", "lamp", 8)
        why = self.call("ask", f"Why did you predict {confirmed}?")
        self.assertEqual(why["answer"], 5)
        self.assertEqual(why["support"], dict(answer=reports, lesson=reports))
        self.assertIsNone(why["challenge"])
        for phrase in ("lamp(8) gives 5", "cycle", "[8, 3, 5]", "phase 2"):
            self.assertIn(phrase, why["reply"].lower())
        for report, verdict in ((reports[2], "partial"), (reports[4], "disputed")):
            without = self.call("probe", confirmed, report)["without"]
            self.assertEqual(without["verdict"], verdict)
            self.assertIsNone(without["value"])
        self.assertEqual(self.call("history")["events"], list(self.events.values()))

    def test_cycle_transfers_into_discovery_and_retires_downstream_lessons(self):
        self.examples("scale", 1, 3)
        scale = self.learn("scale")
        self.save("catalog", "lamp", "v4")
        reports = self.examples("lamp", 8, 3, 5, 8, 3)
        self.save("catalog", "area", "v3")
        self.examples("area", 3, 8, 5, 3)
        self.assertEqual(self.call("ask", "area", 4)["state"]["verdict"], "conflict")
        lamp = self.learn("lamp")
        auto = self.save("predict", "area", 4)
        proof = self.call("ask", auto)
        self.assertEqual(proof["answer"], 8)
        self.assertEqual(proof["state"]["stages"], [dict(
            name="area", input=4, rules=[], scope=[local(scale), local(lamp)],
            pairs=[dict(first=local(scale), second=local(lamp), intermediate=9, value=8)])])
        self.assertEqual(self.call("ask", "What is lamp of scale of 4?")["answer"], 8)
        for phrase in ("lamp(9)", "cycle", "[8, 3, 5]", "phase 0"):
            self.assertIn(phrase, proof["reply"].lower())

        area = self.save("learn", auto)
        self.save("catalog", "z", "v3")
        self.save("scope", "z", scale, area)
        self.examples("z", 7, 17, 11)
        nested = self.save("predict", "z", 4)
        lesson = self.save("learn", nested)
        plan = self.save("plan", nested)
        why = self.call("explain", nested, "--native")
        self.assertEqual(why["state"]["stages"][0]["pairs"], [dict(
            first=local(area), second=local(scale), intermediate=8, value=17, path=[9, 8, 17])])
        self.assertEqual(why["ancestry"][1], dict(
            id=lamp, name="lamp", evidence=reports, scope=[], steps=[]))
        probe = self.call("ask", f"What would change without {reports[4]} for {nested}?")
        self.assertEqual(probe["actual_answer"], 17)
        self.assertIsNone(probe["answer"])
        self.expired(probe["without"], area)
        change = self.save("withdraw", reports[4])
        self.assertEqual(self.call("ask", "lamp", 8)["state"]["verdict"], "disputed")
        self.assertEqual(self.call("ask", auto)["state"]["verdict"], "conflict")
        stale = self.call("ask", nested)
        self.expired(stale["state"], area)
        self.assertEqual(stale["lost"], dict(answer=change, lesson=change))
        self.assertEqual(self.call("status")["lessons"], [scale])
        self.deny("apply", lesson, 4)
        self.deny("execute", plan)
        self.assertEqual(self.call("history")["events"], list(self.events.values()))

    def test_saved_scope_explains_and_probes_each_level(self):
        self.build(saved=True)
        prediction = self.save("predict", "z", 3)
        question = self.call("ask", "What is z of 3?")
        self.assertEqual(question, self.call("ask", "z", 3, "--native"))
        self.assertEqual(question["answer"], 2401)
        self.assertEqual(question["state"]["stages"], [dict(
            name="z", input=3, binding=local(self.binding), expired=[], rules=[],
            scope=list(map(local, [self.scale, self.square, self.area])),
            pairs=[dict(first=local(self.area), second=local(self.square),
                        intermediate=49, value=2401, path=[7, 49, 2401])])])
        outer = self.call("ask", "What is square of z of 1?")
        self.assertEqual(outer, self.call("ask", "square/z", 1))
        self.assertEqual(outer["answer"], 6561)
        phrase = f"Why did you predict {prediction}?"
        why = self.call("ask", phrase)
        by_value = "Why did you predict 2401 for z of 3?"
        self.assertEqual(self.call("ask", by_value), why)
        self.assertEqual(self.call("ask", "What would change without scale of 1 for z of 3?"),
                         self.call("ask", f"What would change without {self.rate[1]} for {prediction}?"))
        self.call("ask", "Why did you predict 2400 for z of 3?", reject=True)
        self.call("ask", "Why did you predict 81 for z of 1?", reject=True)
        for key, value in self.call("explain", prediction).items():
            self.assertEqual(why[key], value, key)
        parts = [self.scale, self.square]
        ancestry = [dict(id=self.scale, name="scale", evidence=self.rate, scope=[], steps=[]),
                    dict(id=self.square, name="square", evidence=self.squares, scope=[], steps=[]),
                    dict(id=self.area, name="area", evidence=self.areas, scope=parts, steps=parts)]
        self.assertEqual(why["ancestry"], ancestry)
        self.assertEqual(why["current_ancestry"], ancestry)
        reply = self.call("ask", phrase, "--reply")
        for fragment in ("area(3)", "scale(3)", "square(7)", "square(49)", "2401"):
            self.assertIn(fragment, reply)

        for report, lost in ((self.rate[1], [self.scale, self.area]),
                             (self.squares[2], [self.square, self.area]),
                             (self.areas[2], [self.area])):
            probe = self.call("probe", prediction, report)
            self.expired(probe["without"], *lost)
            for key in ("active", "generation", "ticks", "epoch"):
                self.assertEqual(probe["without"][key], probe["state"][key])
            phrase = f"What would change without {report} for {prediction}?"
            asked = self.call("ask", phrase, "--native")
            for key, value in probe.items():
                self.assertEqual(asked[key], value, key)
            self.assertEqual(asked["actual_answer"], 2401)
            self.assertIsNone(asked["answer"])
            self.assertIn("2401", self.call("ask", phrase, "--reply"))

        other = self.save("teach", "other", 0, 0)
        foreign = "0" * 32 + ":1"
        for bad in ("What is z of 03?", "What is z of area of scale of 1?",
                    f"Why did you predict {foreign}?", f"Why did you predict {other}?",
                    f"What would change without {other} for {prediction}?",
                    f"What would change without {self.area} for {prediction}?"):
            self.call("ask", bad, reject=True)
        self.deny("ask", phrase)
        # The unpinned area lesson itself depends on the open primitive set.
        self.save("teach", "other", 1, 2)
        change = self.learn("other")
        stale = self.call("ask", prediction)
        self.expired(stale["state"], self.area)
        self.assertEqual(stale["lost"]["answer"], change)
        self.assertIn("area", self.call("ask", prediction, "--reply"))
        historical = self.call("ask", by_value)
        self.assertEqual(historical["event"], why["event"])
        self.assertIsNone(historical["answer"])
        self.assertEqual(historical["freshness"], "stale")

    def test_named_questions_require_unambiguous_records(self):
        first = self.examples("tax", 1, 3)[1]
        current = self.save("correct", self.save("correct", first, 4), 5)
        source = self.save("predict", "tax", 2)
        why = "Why did you predict 9 for tax of 2?"
        probe = "What would change without tax of 1 for tax of 2?"
        self.assertEqual(self.call("ask", probe)["omitted"], current)
        self.assertEqual(self.call("ask", why)["event"]["id"], source)
        # Answers remain available by ID even when their descriptions collide.
        self.save("renew", source)
        self.call("ask", why, reject=True)
        self.call("ask", probe, reject=True)
        self.assertEqual(self.call("ask", source)["answer"], 9)
        self.save("teach", "tax", 1, 5)
        self.save("predict", "tax", 3)
        self.call("ask", "What would change without tax of 1 for tax of 3?", reject=True)
        self.call("ask", "What would change without tax of 01 for tax of 3?", reject=True)
        self.assertEqual(self.call("probe", source, current)["without"]["value"], 9)

    def test_direct_discovery_counts_as_one_step_and_as_a_considered_rival(self):
        self.examples("scale", 1, 3)
        scale = self.learn("scale")
        self.save("catalog", "square", "v2")
        self.examples("square", 0, 1, 4)
        square = self.learn("square")
        self.learn("square")  # saved picks the oldest live handle for each name
        self.save("catalog", "bonus", "v3")
        reports = self.examples("bonus", 1, 2, 3)
        bonus = self.learn("bonus")
        self.save("catalog", "area", "v3")
        self.save("scope", "area", "saved")
        self.examples("area", 1, 9, 25)
        prediction = self.save("predict", "area", 3)
        why = self.call("explain", prediction)
        self.assertEqual([s["id"] for s in why["sources"]], [scale, square, bonus])
        self.assertEqual(why["ancestry"][-1], dict(
            id=bonus, name="bonus", evidence=reports, scope=[scale, square], steps=[]))
        self.assertEqual(why["state"]["stages"][0]["pairs"], [
            dict(first=local(scale), second=local(square), intermediate=7, value=49)])
        self.expired(self.call("probe", prediction, reports[1])["without"], bonus)

        # The same lesson is now part of the selected procedure. Its own
        # search considered two sources, but its execution takes one step.
        self.save("catalog", "other", "v3")
        self.save("scope", "other", square, bonus)
        self.examples("other", 1, 2, 5)
        self.save("trace", "other", 2, 4)
        state = self.call("ask", "other", 3)["state"]
        self.assertTrue(state["learn"])
        self.assertEqual(state["stages"][0]["pairs"], [
            dict(first=local(square), second=local(bonus), intermediate=9, value=10)])
        self.save("withdraw", reports[1])
        self.expired(self.call("ask", prediction)["state"], bonus)
        self.expired(self.call("ask", "other", 3)["state"], bonus)

    def test_cascade_and_rebinding_do_not_revive_authority(self):
        self.build()
        z = self.learn("z")
        applied = self.save("apply", z, 4)
        self.assertEqual(self.call("simulate", applied)["preview"], dict(prediction=6561, ticks=1))
        self.save("catalog", "w", "v3")
        self.save("scope", "w", self.scale, z)
        self.examples("w", 81, 2401)
        prediction = self.save("predict", "w", 2)
        lesson = self.save("learn", prediction)
        plan = self.save("plan", prediction)
        control = self.save("plan", self.save("predict", "scale", 2))
        before = self.call("explain", prediction)
        self.assertEqual(before["state"]["stages"][0]["pairs"], [
            dict(first=local(self.scale), second=local(z),
                 intermediate=5, value=14641, path=[5, 11, 121, 14641])])
        self.assertEqual([s["id"] for s in before["sources"]], [self.scale, z])
        self.assertEqual([s["id"] for s in before["ancestry"]],
                         [self.scale, self.square, self.area, z])
        self.assertEqual(before["ancestry"][-1], dict(
            id=z, name="z", evidence=self.zs, scope=[self.square, self.area],
            steps=[self.area, self.square]))
        self.expired(self.call("probe", prediction, self.squares[2])["without"], z)
        self.examples("fee", 0, 2)
        fee = self.learn("fee")
        self.assertEqual(self.call("ask", prediction)["freshness"], "current")

        broken = self.save("correct", self.areas[2], 26)
        self.expired(self.call("ask", "z", 3)["state"], self.area)
        why = self.call("ask", f"Why did you predict {prediction}?")
        self.expired(why["state"], z)
        self.assertIn("14641", why["reply"])
        self.assertIn("expired", why["reply"])
        self.assertEqual(why["event"], self.events[prediction])
        self.assertEqual(why["lost"], dict(answer=broken, lesson=broken))
        self.assertEqual(why["permissions"], dict(answer=False, lesson=False, act=False))
        self.assertEqual(why["freshness"], "stale")
        status = self.call("status")
        self.assertEqual(status["lessons"], [self.scale, self.square, fee])
        self.assertEqual(status["plans"], [control])
        # The live sibling still supports probes. Its expired sibling does not.
        self.expired(self.call("probe", prediction, self.rate[0])["without"], self.scale, z)
        self.call("probe", prediction, self.squares[2], reject=True)
        for op in ("act", "plan", "learn", "renew"):
            self.deny(op, prediction)
        self.call("simulate", prediction, reject=True)
        self.deny("renew", applied)
        self.deny("apply", lesson, 1)
        self.deny("execute", plan)
        self.save("execute", control)

        restored = self.save("correct", broken, 25)
        area = self.learn("area")
        self.expired(self.call("ask", "z", 3)["state"], self.area)
        self.deny("scope", "z", self.square, self.area)
        self.save("scope", "z", self.square, area)
        new_z = self.learn("z")
        self.expired(self.call("ask", "w", 2)["state"], z)
        self.save("scope", "w", self.scale, new_z)
        now = self.call("ask", prediction, "--native")
        self.assertEqual(now["answer"], 14641)
        self.assertEqual(now["lost"], why["lost"])
        self.assertEqual(now["ancestry"], before["ancestry"])
        self.assertEqual([s["id"] for s in now["current_ancestry"]],
                         [self.scale, self.square, area, new_z])
        self.assertEqual(now["current_ancestry"][2]["evidence"], self.areas[:2] + [restored])
        self.deny("renew", prediction)
        self.deny("execute", plan)
        self.deny("apply", lesson, 1)
        fresh = self.save("predict", "w", 2)
        executed = self.save("execute", self.save("plan", fresh))
        self.assertEqual(self.events[executed]["state"]["ticks"], 2)
        self.assertEqual(self.call("history")["events"], list(self.events.values()))

    def test_range_and_trace_follow_top_level_order(self):
        self.build()
        for x, path, mid, value in ((15, [31, 961, 923521], 961, 923521),
                                    (16, [33, 1089], 1089, None),
                                    (500, [1001], None, None)):
            question = self.call("ask", "z", x)
            self.assertEqual(question["answer"], value)
            self.assertEqual(question["state"]["verdict"], "range" if value is None else "value")
            self.assertEqual(question["state"]["stages"][0]["pairs"], [dict(
                first=local(self.area), second=local(self.square),
                intermediate=mid, value=value, path=path)])
        trace = self.save("trace", "z", 3, 49)
        prediction = self.save("predict", "z", 3)
        self.assertEqual(self.events[prediction]["state"]["value"], 2401)
        # The first primitive yields 7. The first entire lesson yields 49.
        incorrect = self.save("correct", trace, 7)
        self.assertEqual(self.call("ask", prediction)["state"]["verdict"], "conflict")
        self.assertEqual(self.call("probe", prediction, incorrect)["without"]["value"], 2401)

        self.save("catalog", "reverse", "v3")
        self.save("scope", "reverse", self.square, self.area)
        self.examples("reverse", 1, 9, 81)
        state = self.call("ask", "reverse", 23)["state"]
        self.assertEqual(state["verdict"], "range")
        self.assertEqual(state["stages"][0]["pairs"], [dict(
            first=local(self.square), second=local(self.area),
            intermediate=529, value=None, path=[529, 1059])])

    def test_scope_identity_and_recovery(self):
        self.build()
        z = self.learn("z")
        duplicate = self.learn("square")
        for name, members in (("scale", [self.square, self.area]), ("z", [self.square]),
                              ("z", [self.square, self.square]), ("z", [self.area, self.square]),
                              ("z", [self.square, duplicate]), ("z", [self.square, z]),
                              ("area", [self.square, z]), ("z", [self.rate[0], self.square]),
                              ("z", ["0" * 32 + ":1", self.square])):
            self.deny("scope", name, *members)
        self.deny("scope", "z", "saved", "--at", z)
        retry = self.call("scope", "z", self.square, self.area, "--op", self.events[self.binding]["op"])
        self.assertTrue(retry["duplicate"])
        self.assertEqual(retry["event"], self.events[self.binding])
        prediction = self.save("predict", "z", 3)
        plan = self.save("plan", prediction)
        changed = self.save("scope", "z", self.square, self.area)
        self.assertEqual(self.call("explain", prediction)["lost"]["answer"], changed)
        self.deny("execute", plan)
        self.save("scope", "z", "auto")
        self.deny("scope", "z", "auto")
        opened = self.call("ask", "z", 3)
        self.assertIsNone(opened["answer"])
        stage = opened["state"]["stages"][0]
        self.assertNotIn("binding", stage)
        self.assertNotIn("expired", stage)
        self.assertEqual(stage["scope"], [local(self.scale), local(self.square)])
        binding = self.save("scope", "z", self.area, duplicate)
        self.assertEqual(self.call("ask", "z", 3)["answer"], 2401)
        self.save("recover")
        state = self.call("ask", "z", 3)["state"]
        self.expired(state, self.area, duplicate)
        self.assertEqual(state["stages"][0]["binding"], local(binding))
        self.assertEqual(self.call("status")["lessons"], [])
        self.save("catalog", "z", "v2")
        self.save("catalog", "z", "v3")
        self.assertNotIn("binding", self.call("ask", "z", 3)["state"]["stages"][0])
        self.assertEqual(self.call("history")["events"], list(self.events.values()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
