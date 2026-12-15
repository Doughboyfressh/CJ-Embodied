"""Follow learned selectors, their new uses and their evidence across restarts."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cj import store

if __package__:
    from .profile_recursive import ProfileCase, local
else:
    from profile_recursive import ProfileCase, local


class ProfileInvention(ProfileCase):
    def skill(self, name, offset):
        self.examples(name, offset, offset + 1)
        return self.learn(name)

    def invent(self, name):
        self.save("catalog", name, "v3")
        return self.save("scope", name, "invent")

    def measure(self, name, xs, offset):
        return [self.save("teach", name, x, x + offset) for x in xs]

    def test_legacy_scope_and_retries_survive_a_new_search_version(self):
        self.skill("a", 10)
        self.skill("b", 20)
        at = self.save("catalog", "z", "v3")
        # Scope receipt from aefa823, before any target measurements.
        # Fix the historical state independently of today's command encoder.
        pin = f"{self.profile}:10"
        legacy = dict(id=pin, op="old", at=at, command="scope z invent", state=dict(
            catalog="discovery-v1", subject="z", input=0, generation=10, active=[],
            stages=[dict(name="z", input=0, binding=10, scope=[4, 8], expired=[],
                         operators=[], pairs=[], rules=[])],
            verdict="missing", value=None, act=False, answer=False, learn=False,
            epoch=0, score=0, ticks=0))
        # Recreate the complete v1 prefix. Legacy rows can precede the
        # first joint receipt but cannot be spliced into a v2 suffix.
        for event in self.events.values():
            event.pop("decision")
        self.events[pin] = legacy
        document = dict(profile=self.profile, events=list(self.events.values()))
        self.path.write_bytes(store._encode(document))
        old = ("scope", "z", "invent", "--op", "old", "--at", at)
        self.assertEqual(self.call(*old)["event"], legacy)
        self.examples("z", 10, 11, 22)
        pred = self.save("predict", "z", 2)
        self.assertEqual(self.events[pred]["state"]["value"], 22)
        self.assertEqual(self.call(*old)["state"]["stages"][0]["binding"], 10)
        self.deny("scope", "z", "invent2")
        self.call("scope", "z", "invent", "--op", "old", reject=True)
        self.call("scope", "z", "induce", "--op", "old", "--at", at, reject=True)

        fresh = self.save("scope", "z", "invent")
        self.assertEqual(self.events[fresh]["command"], "scope z invent2")
        self.assertEqual(self.call("ask", pred)["lost"]["answer"], fresh)
        new = ("scope", "z", "invent", "--op", self.events[fresh]["op"])
        for request, receipt in ((old, legacy), (new, self.events[fresh])):
            retry = self.call(*request, "--native")
            self.assertTrue(retry["duplicate"])
            self.assertEqual(retry["event"], receipt)
            self.assertEqual(retry["state"]["stages"][0]["binding"], local(fresh))
        self.assertEqual(self.call("history")["events"], list(self.events.values()))

    def test_scope_is_distinct_from_induction(self):
        first = self.skill("weekday", 10)
        self.save("catalog", "fare", "v3")
        self.deny("scope", "fare", "invent")
        second = self.skill("weekend", 20)
        self.deny("scope", "fare", "invent", first)
        pin = self.save("scope", "fare", "invent")
        self.deny("trace", "fare", 0, 10)
        self.measure("fare", [0, 1, 2, 3, 4], 10)
        pred = self.save("predict", "fare", 2)
        plan = self.save("plan", pred)
        recipe = self.events[pred]["state"]["stages"][0]
        self.assertEqual(recipe["scope"], [local(first), local(second)])
        self.assertEqual(recipe["binding"], local(pin))
        self.assertNotIn("routes", recipe)

        # The same value and source IDs do not make two searches interchangeable.
        changed = self.save("scope", "fare", "induce")
        switched = self.call("ask", pred)
        self.assertEqual(switched["answer"], 12)
        self.assertIn("routes", switched["state"]["stages"][0])
        self.assertEqual(switched["lost"], dict(answer=changed, lesson=changed))
        retry = self.call("scope", "fare", "invent", "--op", self.events[pin]["op"])
        self.assertTrue(retry["duplicate"])
        self.assertEqual(retry["event"], self.events[pin])
        self.save("scope", "fare", "invent")
        self.deny("execute", plan)
        self.deny("renew", pred)
        self.save("scope", "fare", "auto")
        self.save("trace", "fare", 0, 10)
        self.deny("scope", "fare", "invent")

    def test_a_missing_measurement_can_be_a_single_exception(self):
        self.examples("usual", 1, 3)
        usual = self.learn("usual")
        self.examples("extra", 20, 23)
        extra = self.learn("extra")
        self.invent("z")
        default = [self.save("teach", "z", x, 2 * x + 1) for x in (5, 0, 1, 4, 2, 2)]
        early = self.save("predict", "z", 3)
        check = self.call("ask", early, "--native")
        self.assertEqual(check["answer"], 7)
        self.assertEqual(check["permissions"], dict(answer=True, lesson=False, act=False))
        self.assertEqual(check["challenge"], dict(name="z", input=3, kind="fill"))
        self.assertEqual(check["support"], dict(answer=default, lesson=[]))
        self.assertIn("z(3)", self.call("ask", early, "--reply"))
        for op in ("learn", "plan", "act"):
            self.deny(op, early)
        self.call("simulate", early, reject=True)

        # Measuring the missing input changes the rule. One duplicate at 2
        # did not enable action, and a single exception at 3 is preserved.
        observed = self.save("teach", "z", 3, 29)
        now = self.call("ask", "Why did you predict 7 for z of 3?")
        self.assertEqual(now["event"], check["event"])
        self.assertEqual(now["answer"], 29)
        self.assertEqual(now["lost"], dict(answer=observed, lesson=early))
        self.assertIsNone(now["challenge"])
        self.assertEqual(now["state"]["stages"][0]["operators"], [dict(
            branches=[local(usual), local(extra)], tests=[], table=0,
            exceptions=[3], ready=True, selected=local(extra), output=29)])
        self.assertEqual(self.call("probe", early, observed)["without"],
                         dict(check["state"], generation=local(observed)))

        # A plan for an ordinary input loses its authority when the exception
        # disappears, even though the ordinary output remains unchanged.
        prediction = self.save("predict", "z", 6)
        lesson = self.save("learn", prediction)
        plan = self.save("plan", prediction)
        applied = self.save("apply", lesson, 3)
        self.assertEqual(self.events[applied]["state"]["value"], 29)
        change = self.save("correct", observed, 7)
        self.save("correct", change, 29)
        stale = self.call("explain", prediction)
        self.assertEqual(stale["state"]["value"], 13)
        self.assertEqual(stale["lost"], dict(answer=change, lesson=change))
        self.deny("apply", lesson, 3)
        self.deny("renew", prediction)
        self.deny("execute", plan)
        self.assertEqual(self.call("history")["events"], list(self.events.values()))

    def test_reuse_the_choice_of_an_induced_lesson(self):
        self.skill("city", 10)
        self.skill("rural", 20)
        self.save("catalog", "zone", "v3")
        self.save("scope", "zone", "induce")
        self.measure("zone", [0, 2, 7, 9], 10)
        self.measure("zone", [3, 6], 20)
        zone = self.learn("zone")
        base = self.skill("base", 30)
        extra = self.skill("extra", 40)
        self.invent("bill")
        self.measure("bill", [0], 30)
        self.measure("bill", [3], 40)
        thin = self.save("predict", "bill", 4)
        direct = self.call("ask", thin)
        self.assertEqual(direct["answer"], 44)
        self.assertFalse(direct["permissions"]["act"])
        self.assertEqual(direct["challenge"]["kind"], "fill")
        self.deny("learn", thin)
        self.measure("bill", [8], 30)
        bill = self.learn("bill")
        self.assertEqual(self.events[bill]["state"]["stages"][0]["operators"], [dict(
            branches=[local(base), local(extra)], tests=[local(zone)], table=2,
            exceptions=[], ready=True, selected=local(extra), output=43)])
        for x, y in ((2, 32), (5, 45), (7, 37), (12, 42)):
            applied = self.save("apply", bill, x)
            self.assertEqual(self.events[applied]["state"]["value"], y)
        self.deny("scope", "zone", "invent")  # bill depends on zone

        # A learned operator remains an executable scalar in a pair search.
        self.save("catalog", "total", "v3")
        self.save("scope", "total", base, bill)
        self.save("teach", "total", 5, 75)
        self.save("trace", "total", 5, 45)
        total = self.call("ask", "total", 7)
        self.assertEqual(total["state"]["stages"][0]["pairs"], [dict(
            first=local(bill), second=local(base), intermediate=37, value=67)])
        self.assertEqual(self.call("ask", "What is base of bill of 7?")["answer"], total["answer"])

    def test_binding_cost_includes_available_predicates(self):
        self.examples("a", 1, 3)
        a = self.learn("a")
        self.examples("b", 20, 23)
        self.learn("b")
        self.invent("p")
        self.examples("p", 1, 23, 5)
        p = self.learn("p")  # one choice plus a scalar

        def pair(name, first, second, intermediate, value):
            self.save("catalog", name, "v3")
            self.save("scope", name, first, second)
            self.save("trace", name, 1, intermediate)
            self.save("teach", name, 1, value)
            return self.learn(name)

        t = pair("t", a, p, 23, 47)  # a(p(x)), cost 3
        u = pair("u", p, t, 23, 95)  # t(p(x)), cost 5
        pair("v", a, u, 3, 31)  # u(a(x)), cost 6
        binding = self.invent("future")  # decision + six operations + test p
        self.invent("q")
        self.examples("q", 20, 3, 26)
        self.learn("q")  # reuses p with opposite outputs
        # A second predicate now allows a candidate of cost nine. The
        # previous binding remains intact after the rejected switch.
        self.deny("scope", "future", "invent")
        stage, = self.call("ask", "future", 0)["state"]["stages"]
        self.assertEqual(stage["binding"], local(binding))
        self.assertEqual(len(stage["scope"]), 6)
        self.save("scope", "future", "induce")

    def test_invent_a_relation_then_use_it_as_one_test(self):
        low = self.skill("low", 10)
        high = self.skill("high", 20)
        first = self.skill("first", 30)
        second = self.skill("second", 40)
        self.invent("p")
        self.measure("p", [0, 1, 4, 5, 8], 10)
        source = self.measure("p", [2, 3, 6, 7], 20)
        p = self.learn("p")

        # With p alone no transferred choice works. Two literal explanations
        # cover the four examples and disagree on the unobserved input 5.
        self.invent("r")
        reports = self.measure("r", [0, 3], 30) + self.measure("r", [1, 2], 40)
        early = self.save("predict", "r", 5)
        before = self.call("ask", early)
        self.assertEqual(before["state"]["verdict"], "disputed")
        self.assertEqual(before["challenge"]["input"], 4)
        self.deny("learn", early)

        self.invent("q")
        self.measure("q", [0, 2, 4, 6, 8], 10)
        self.measure("q", [1, 3, 5, 7], 20)
        q = self.learn("q")
        self.assertEqual(self.call("ask", early)["state"], before["state"])
        self.save("scope", "r", "invent")
        r = self.learn("r")
        self.assertEqual(self.events[r]["state"]["stages"][0]["operators"], [dict(
            branches=[local(first), local(second)], tests=[local(p), local(q)], table=6,
            exceptions=[], ready=True, selected=local(first), output=33)])
        question = "Which operator explains r of 5?"
        answer = self.call("ask", question)
        self.assertEqual(answer, self.call("ask", "r", 5, "--native"))
        self.assertEqual(answer["answer"], 45)
        reply = self.call("ask", question, "--reply")
        for fragment in ("first", "second", "p and q", "truth table 6"):
            self.assertIn(fragment, reply)

        # Swap output skills. Three inputs leave one of the four cells
        # unobserved. The learned XOR suffices as a single test.
        self.invent("s")
        self.measure("s", [0, 3], 40)
        self.measure("s", [1], 30)
        pred = self.save("predict", "s", 6)
        lesson = self.save("learn", pred)
        plan = self.save("plan", pred)
        control = self.save("plan", self.save("predict", "first", 6))
        why = self.call("explain", pred)
        self.assertEqual(why["state"]["stages"][0]["operators"], [dict(
            branches=[local(second), local(first)], tests=[local(r)], table=2,
            exceptions=[], ready=True, selected=local(first), output=36)])
        self.assertEqual(why["ancestry"][-1], dict(
            id=r, name="r", evidence=reports, scope=[low, high, first, second, p, q],
            steps=[first, second, p, q]))
        self.assertEqual(self.call("simulate", pred)["preview"]["prediction"], 36)

        probe = self.call("ask", "What would change without p of 6 for s of 6?")
        self.assertEqual(probe["omitted"], source[2])
        self.assertEqual(probe["actual_answer"], 36)
        self.assertEqual(probe["without"]["stages"][0]["expired"], list(map(local, [p, q, r])))
        self.assertEqual(self.call("probe", pred, source[2])["without"], probe["without"])
        broken = self.save("withdraw", source[2])
        stale = self.call("ask", pred)
        self.assertEqual(stale["event"], why["event"])
        self.assertEqual(stale["state"]["verdict"], "expired")
        self.assertEqual(stale["lost"], dict(answer=broken, lesson=broken))
        self.assertEqual(self.call("status")["plans"], [control])
        self.deny("apply", lesson, 6)
        self.deny("execute", plan)
        self.save("execute", control)
        self.assertEqual(self.call("history")["events"], list(self.events.values()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
