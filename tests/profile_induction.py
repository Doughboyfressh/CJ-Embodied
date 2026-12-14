"""Follow induced procedures and their evidence through independent CLI processes."""

import unittest

if __package__:
    from .profile_recursive import ProfileCase, local
else:
    from profile_recursive import ProfileCase, local


class ProfileInduction(ProfileCase):
    def skill(self, name, offset, slope):
        reports = self.examples(name, offset, offset + slope)
        return self.learn(name), reports

    def pool(self):
        # The two useful lessons are separated by distractors. Neither the
        # order of saving nor the order of the target reports specifies a path.
        self.fee, _ = self.skill("fee", 200, 1)
        self.rush, _ = self.skill("rush", 20, 3)
        flat, _ = self.skill("flat", 99, 0)
        self.city, _ = self.skill("city", 10, 1)
        self.rural, self.outlying = self.skill("rural", 70, 2)
        self.lessons = [self.fee, self.rush, flat, self.city, self.rural]
        self.save("catalog", "route", "v3")
        self.deny("scope", "route", "saved")
        self.binding = self.save("scope", "route", "induce")
        self.reports = [self.save("teach", "route", x, y) for x, y in
                        ((9, 19), (0, 10), (6, 38), (2, 12), (11, 21), (8, 44))]

    def close_gap(self):
        self.reports.append(self.save("teach", "route", 4, 32))
        self.reports.append(self.save("teach", "route", 3, 13))

    def test_suggested_check_is_not_evidence_until_measured(self):
        city, _ = self.skill("city", 1, 2)
        rush, _ = self.skill("rush", 20, 3)
        self.save("catalog", "route", "v3")
        self.save("scope", "route", "induce")
        reports = [self.save("teach", "route", x, 2 * x + 1) for x in (31, 1, 0, 30)]
        prediction = self.save("predict", "route", 15)
        plan = self.save("plan", prediction)
        lesson = self.save("learn", prediction)
        early = self.call("ask", prediction, "--native")
        self.assertEqual(early["answer"], 31)
        self.assertEqual(early["challenge"], dict(
            name="route", kind="check", input=15, outputs=[31, 65], rival=local(rush)))
        self.assertEqual(early["support"], dict(answer=reports, lesson=reports))
        self.assertEqual(early["permissions"], dict(answer=True, lesson=True, act=True))
        reply = self.call("ask", prediction, "--reply")
        for fragment in ("switch", "route(15)", "rush", "65"):
            self.assertIn(fragment, reply)
        self.assertEqual(self.call("status")["plans"], [plan])

        # Only the new observation changes the simplest explanation.
        measured = self.save("teach", "route", 15, 65)
        now = self.call("ask", "Why did you predict 31 for route of 15?")
        self.assertEqual(now["event"], early["event"])
        self.assertEqual(now["answer"], 65)
        self.assertEqual(now["state"]["stages"][0]["routes"], [dict(
            lessons=list(map(local, [city, rush, city])), cuts=[[1, 14], [15, 29]],
            thin=[False, True, False], outputs=[65])])
        self.assertEqual(now["lost"], dict(answer=measured, lesson=measured))
        self.assertEqual(self.call("probe", prediction, measured)["without"]["value"], 31)
        self.deny("execute", plan)
        self.deny("apply", lesson, 15)
        self.assertEqual(self.call("history")["events"], list(self.events.values()))

    def test_branch_selection_challenges_and_boundary_identity(self):
        self.pool()
        uncertain = self.save("predict", "route", 4)
        gap = self.call("ask", uncertain)
        self.assertEqual(gap["state"]["verdict"], "disputed")
        self.assertIsNone(gap["answer"])
        self.assertEqual(gap["challenge"], dict(name="route", input=4, outputs=[14, 32]))
        chosen = list(map(local, [self.city, self.rush, self.city]))
        self.assertEqual(gap["state"]["stages"], [dict(
            name="route", input=4, rules=[], pairs=[], binding=local(self.binding),
            scope=list(map(local, self.lessons)), expired=[], routes=[dict(
                lessons=chosen, cuts=[[2, 5], [8, 8]], thin=[False] * 3, outputs=[14, 32])])])
        # The gap is elsewhere. Point agreement still cannot authorize action.
        certain = self.save("predict", "route", 7)
        point = self.call("ask", certain)
        self.assertEqual(point["answer"], 41)
        self.assertEqual(point["permissions"], dict(answer=True, lesson=False, act=False))
        for op in ("learn", "act", "plan"):
            self.deny(op, certain)
        self.call("simulate", certain, reject=True)

        self.close_gap()
        prediction = self.save("predict", "route", 5)
        why = self.call("ask", "Why did you predict 35 for route of 5?")
        self.assertEqual(why["event"], self.events[prediction])
        self.assertEqual(why["support"], dict(answer=self.reports, lesson=self.reports))
        self.assertEqual([s["id"] for s in why["sources"]], self.lessons)
        self.assertEqual(why["state"]["stages"][0]["routes"], [dict(
            lessons=chosen, cuts=[[3, 3], [8, 8]], thin=[False] * 3, outputs=[35])])
        question = "Which lessons explain route of 5?"
        self.assertEqual(self.call("ask", question), self.call("ask", "route", 5, "--native"))
        reply = self.call("ask", question, "--reply")
        for fragment in ("rush(5)", "35"):
            self.assertIn(fragment, reply)
        probe = self.call("ask", "What would change without route of 4 for route of 5?")
        self.assertEqual(probe["omitted"], self.reports[-2])
        self.assertEqual(probe["actual_answer"], 35)
        self.assertIsNone(probe["answer"])

        self.save("teach", "route", 1, 11)
        self.assertEqual(self.call("ask", prediction)["lost"], dict(answer=None, lesson=None))
        prediction = self.save("renew", prediction)
        lesson = self.save("learn", prediction)
        plan = self.save("plan", prediction)
        for x, y in ((2, 12), (7, 41), (12, 22)):
            applied = self.save("apply", lesson, x)
            self.assertEqual(self.events[applied]["state"]["value"], y)
        # Moving a cut changes the procedure even though route(5) stays 35.
        change = self.save("correct", self.reports[-1], 29)
        stale = self.call("ask", prediction)
        self.assertEqual(stale["answer"], 35)
        self.assertEqual(stale["state"]["stages"][0]["routes"][0]["cuts"], [[2, 2], [8, 8]])
        self.assertEqual(stale["lost"], dict(answer=change, lesson=change))
        self.save("correct", change, 13)
        self.assertEqual(self.call("ask", prediction)["lost"], stale["lost"])
        self.deny("apply", lesson, 5)
        self.deny("renew", prediction)
        self.deny("execute", plan)
        self.assertEqual(self.call("history")["events"], list(self.events.values()))

    def test_an_induced_lesson_competes_with_its_own_parts(self):
        self.pool()
        self.close_gap()
        route = self.learn("route")
        self.save("catalog", "toll", "v3")
        self.save("scope", "toll", "induce")
        # Each observation also fits a primitive lesson. Only the learned
        # conditional can explain all three together with a single region.
        for x, y in ((0, 10), (4, 32), (9, 19)):
            self.save("teach", "toll", x, y)
        toll = self.learn("toll")
        stage = self.events[toll]["state"]["stages"][0]
        self.assertEqual(stage["routes"], [dict(
            lessons=[local(route)], cuts=[], thin=[False], outputs=[13])])
        self.deny("scope", "route", "induce")  # toll depends on route

        self.save("catalog", "ticket", "v3")
        self.save("scope", "ticket", self.fee, toll)
        self.examples("ticket", 210, 211, 212, 213, 232)
        prediction = self.save("predict", "ticket", 5)
        plan = self.save("plan", prediction)
        control = self.save("plan", self.save("predict", "fee", 5))
        why = self.call("explain", prediction, "--native")
        self.assertEqual(why["state"]["stages"][0]["pairs"], [dict(
            first=local(toll), second=local(self.fee), intermediate=35, value=235)])
        self.assertEqual(why["ancestry"][-2], dict(
            id=route, name="route", evidence=self.reports, scope=self.lessons,
            steps=[self.city, self.rush, self.city]))
        self.assertEqual(why["ancestry"][-1]["steps"], [route])
        self.assertEqual(self.call("ask", "What is fee of toll of 5?")["answer"], 235)
        self.assertEqual(self.call("ask", "What is toll of fee of 5?")["answer"], 215)

        ticket = self.save("learn", prediction)
        self.save("catalog", "next", "v3")
        self.save("scope", "next", "induce")  # all eight available
        _, extra = self.skill("extra", 17, 2)
        self.deny("scope", "next", "induce")  # cannot silently drop the ninth
        scope = self.call("ask", "next", 5)["state"]["stages"][0]["scope"]
        self.assertEqual(scope, list(map(local, [*self.lessons, route, toll, ticket])))

        # Even the rejected rural lesson was used to establish uniqueness.
        self.call("probe", prediction, extra[1], reject=True)
        probe = self.call("ask", "What would change without rural of 1 for ticket of 5?")
        direct = self.call("probe", prediction, self.outlying[1], "--native")
        self.assertEqual(probe["without"], direct["without"])
        self.assertEqual(probe["actual_answer"], 235)
        self.assertEqual(probe["without"]["stages"][0]["expired"], [local(toll)])
        changed = self.save("withdraw", self.outlying[1])
        for name, expired in (("route", [self.rural]), ("toll", [self.rural, route]),
                              ("ticket", [toll]), ("next", [self.rural, route, toll, ticket])):
            state = self.call("ask", name, 5)["state"]
            self.assertEqual(state["verdict"], "expired")
            self.assertEqual(state["stages"][0]["expired"], list(map(local, expired)))
        self.assertEqual(self.call("ask", prediction)["lost"]["answer"], changed)
        self.deny("apply", route, 5)
        self.deny("execute", plan)
        self.save("execute", control)

    def test_cost_counts_a_conditional_even_inside_a_pair(self):
        self.save("catalog", "early", "v4")
        self.examples("early", 1, 3, 5, 1, 3)
        self.learn("early")
        fee, _ = self.skill("fee", 20, 1)
        self.save("catalog", "rate", "v3")
        self.save("scope", "rate", "induce")
        self.examples("rate", 1, 3, 22, 23)
        rate = self.learn("rate")  # one branch decision and one calculation

        def combine(name, first, second, values):
            self.save("catalog", name, "v3")
            self.save("scope", name, first, second)
            self.examples(name, *values)
            return self.learn(name)

        a = combine("a", fee, rate, [21, 23, 42])  # fee(rate(x)), cost 3
        b = combine("b", rate, a, [23, 43, 62])  # a(rate(x)), cost 5
        self.save("catalog", "next", "v3")
        self.save("scope", "next", "induce")
        c = combine("c", a, b, [81, 83, 102])  # b(a(x)), cost 8
        pair, = self.events[c]["state"]["stages"][0]["pairs"]
        self.assertEqual(pair["path"], [23, 43, 63, 83, 103])
        # The visible path has only five results. Counting the three
        # decisions inside it leaves no room for a new conditional.
        self.deny("scope", "next", "induce")

    def test_distinct_inputs_and_names_govern_support(self):
        city, _ = self.skill("city", 10, 1)
        self.learn("city")
        self.save("catalog", "route", "v3")
        self.deny("scope", "route", "induce")  # two handles for just one name
        rush, _ = self.skill("rush", 20, 3)
        binding = self.save("scope", "route", "induce")
        self.deny("trace", "route", 1, 11)
        self.examples("route", 10, 11, 26)
        self.save("teach", "route", 2, 26)
        partial = self.save("predict", "route", 6)
        answer = self.call("ask", partial)
        self.assertEqual(answer["answer"], 38)
        self.assertEqual(answer["permissions"], dict(answer=True, lesson=False, act=False))
        stage = answer["state"]["stages"][0]
        self.assertEqual(stage["scope"], list(map(local, [city, rush])))
        self.assertEqual(stage["routes"][0]["thin"], [False, True])
        challenge = answer["challenge"]
        self.assertEqual(challenge["kind"], "fill")
        x = challenge["input"]
        self.assertGreater(x, 2)
        self.assertIn(f"route({x})", self.call("ask", partial, "--reply"))
        self.save("teach", "route", x, 3 * x + 20)
        alias, _ = self.skill("copy", 10, 1)
        fresh = self.save("predict", "route", 6)
        self.assertTrue(self.events[fresh]["state"]["act"])
        retry = self.call("scope", "route", "induce", "--op", self.events[binding]["op"])
        self.assertTrue(retry["duplicate"])
        self.assertEqual(retry["event"], self.events[binding])

        # Rebinding admits the alias. Equal predictions cannot settle which
        # of two equally short procedures should become the next lesson.
        self.save("scope", "route", "induce")
        tied = self.call("ask", "route", 6)
        self.assertEqual(tied["answer"], 38)
        self.assertFalse(tied["state"]["act"])
        self.assertFalse(tied["state"]["learn"])
        self.assertCountEqual([r["lessons"] for r in tied["state"]["stages"][0]["routes"]],
                              [[local(name), local(rush)] for name in (city, alias)])
        self.save("scope", "route", "auto")
        self.assertNotIn("routes", self.call("ask", "route", 6)["state"]["stages"][0])
        self.save("trace", "route", 1, 11)
        self.deny("scope", "route", "induce")


if __name__ == "__main__":
    unittest.main(verbosity=2)
