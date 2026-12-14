"""Check what survives an evidence change through independent CLI processes."""

import json
from pathlib import Path
import subprocess
import tempfile
import unittest

DRIVER = Path(__file__).resolve().parents[1] / "cj.sh"


class ProfileSupport(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "profile.json"
        self.events = {}
        self.profile = self.call("init")["profile"]

    def call(self, *args, write=False, reject=False):
        before = self.path.read_bytes() if self.path.exists() else None
        proc = subprocess.run([DRIVER, self.path, *map(str, args)], capture_output=True, timeout=60)
        if before is not None and not write:
            self.assertEqual(before, self.path.read_bytes(), args)
        if reject:
            self.assertGreater(proc.returncode, 0, args)
            self.assertEqual(proc.stdout, b"", args)
            self.assertTrue(proc.stderr, args)
            self.assertNotIn(b"Traceback", proc.stderr)
            return
        self.assertEqual(proc.returncode, 0, (args, proc.stderr))
        if "--reply" in args:
            return proc.stdout.decode().strip()
        reply = json.loads(proc.stdout)
        self.assertEqual(reply["revision"], len(self.events) + int(write))
        return reply

    def append(self, *args):
        n = len(self.events) + 1
        reply = self.call(*args, "--op", f"op{n}", write=True)
        self.assertFalse(reply["duplicate"])
        event = reply["event"]
        self.assertEqual(event["state"], reply["state"])
        self.assertEqual(event["id"], f"{self.profile}:{n}")
        self.events[event["id"]] = event
        return event["id"]

    def deny(self, *args):
        self.call(*args, "--op", "denied", reject=True)

    def inspect(self, prediction, *, answer_lost=None, lesson_lost=None, act=False):
        why = self.call("explain", prediction, "--native")
        self.assertEqual(why["event"], self.events[prediction])
        self.assertEqual(why["lost"], {"answer": answer_lost, "lesson": lesson_lost})
        self.assertEqual(why["permissions"],
                         dict(answer=answer_lost is None, lesson=lesson_lost is None, act=act))
        self.assertIs(why["usable"], act)
        recall = self.call("recall", prediction)
        for key in ("event", "state", "freshness", "permissions", "lost", "support", "usable", "challenge"):
            self.assertEqual(recall[key], why[key], key)
        return why

    def probe(self, prediction, evidence):
        result = self.call("probe", prediction, evidence)
        self.assertEqual(result["event"], self.events[prediction])
        self.assertEqual(result["omitted"], evidence)
        real, hypothetical = result["state"], result["without"]
        n = int(evidence.split(":")[1])
        self.assertIn(n, real["active"])
        self.assertEqual(hypothetical["active"], [i for i in real["active"] if i != n])
        for field in ("ticks", "score", "generation", "epoch", "catalog", "subject", "input"):
            self.assertEqual(hypothetical.get(field), real.get(field), field)
        return hypothetical

    def ask_saved(self, prediction, *question):
        direct = self.call("ask", *question)
        why = self.call("explain", prediction)
        saved = self.call("ask", prediction)
        phrase = f"What about {prediction}?"
        self.assertEqual(saved, self.call("ask", phrase, "--native"))
        self.assertEqual(saved["event"], self.events[prediction])
        for key, value in why.items():
            self.assertEqual(saved[key], value, key)
        for key in ("question", "answer", "state"):
            self.assertEqual(saved[key], direct[key], key)
        return saved

    def test_saved_question_uses_the_applied_input_and_current_reasoning(self):
        self.append("teach", "scale", 0, 0)
        rate = self.append("teach", "scale", 1, 2)
        self.append("teach", "cost", 0, 1)
        self.append("teach", "cost", 1, 4)
        original = self.append("predict", "cost/scale", 2)
        lesson = self.append("learn", original)
        applied = self.append("apply", lesson, 9)
        renewed = self.append("renew", applied)
        self.append("teach", "other", 9, 99)
        self.assertEqual(self.ask_saved(original, "cost/scale", 2)["answer"], 13)
        current = self.ask_saved(applied, "cost/scale", 9)
        self.assertEqual(current["lineage"], [lesson, original])
        self.assertEqual(current["answer"], 55)
        self.assertEqual(current["freshness"], "current")

        changed = self.append("correct", rate, 4)
        stale = self.ask_saved(renewed, "cost/scale", 9)
        self.assertEqual(stale["lineage"], [applied, lesson, original])
        self.assertEqual(stale["event"]["state"]["value"], 55)
        self.assertEqual(stale["answer"], 109)
        self.assertEqual(stale["lost"]["answer"], changed)
        self.assertFalse(stale["permissions"]["act"])
        reply = self.call("ask", f"What about {renewed}?", "--reply")
        self.assertIn("stale", reply.lower())
        self.assertIn("109", reply)
        self.deny("renew", renewed)
        self.assertEqual(self.call("history")["events"], list(self.events.values()))

    def test_saved_stream_question_can_withhold_a_previous_answer(self):
        self.append("observe", "marble", "sinks")
        self.append("observe", "metal", "sinks")
        cube = self.append("predict")
        self.assertEqual(self.ask_saved(cube)["answer"], "floats")
        self.append("catalog", "v2")
        stale = self.ask_saved(cube)
        self.assertEqual(stale["event"]["state"]["verdict"], "floats")
        self.assertEqual(stale["state"]["verdict"], "disputed")
        self.assertIsNone(stale["answer"])
        self.assertIn("stale", self.call("ask", cube, "--reply").lower())

    def test_saved_question_cannot_retarget_or_append(self):
        report = self.append("teach", "cost", 1, 3)
        prediction = self.append("predict", "cost", 1)
        plan = self.append("plan", prediction)
        for ref in (report, plan, "0" * 32 + ":2", self.profile + ":4", self.profile + ":02", "2"):
            self.call("ask", ref, reject=True)
            self.call("ask", f"What about {ref}?", reject=True)
        self.call("ask", prediction, 2, reject=True)
        self.call("ask", f"What about {prediction}?", 2, reject=True)
        self.call("ask", prediction, "--at", plan, reject=True)
        self.call("ask", prediction, "--op", "no-write", reject=True)

    def test_one_withdrawal_has_three_different_consequences(self):
        one = self.append("teach", "cost", 1, 3)
        four = self.append("teach", "cost", 4, 12)
        exact = self.append("predict", "cost", 1)
        derived = self.append("predict", "cost", 6)
        lesson = self.append("learn", exact)
        plan = self.append("plan", exact)
        before = self.inspect(exact, act=True)
        self.assertEqual(before["support"], dict(answer=[one], lesson=[one, four]))
        self.assertEqual(self.events[derived]["state"]["value"], 18)
        exact_branch = self.probe(exact, four)
        self.assertEqual(exact_branch["value"], 3)
        self.assertFalse(exact_branch["learn"])
        self.assertEqual(self.probe(derived, four)["verdict"], "disputed")

        withdrawal = self.append("withdraw", four)
        kept = self.inspect(exact, lesson_lost=withdrawal)
        self.assertEqual(kept["freshness"], "stale")
        self.assertEqual(kept["support"], dict(answer=[one], lesson=[]))
        self.assertEqual(kept["state"]["value"], 3)
        lost = self.inspect(derived, answer_lost=withdrawal, lesson_lost=withdrawal)
        self.assertEqual(lost["support"], dict(answer=[], lesson=[]))
        self.assertEqual(lost["state"]["verdict"], "disputed")
        self.deny("renew", derived)
        self.deny("act", exact)
        self.deny("execute", plan)
        self.deny("apply", lesson)
        self.call("simulate", exact, reject=True)

        self.deny("renew", exact, "--at", plan)
        renewed = self.append("renew", exact, "--at", withdrawal)
        self.assertEqual(self.inspect(renewed, lesson_lost=renewed, act=True)["lineage"], [exact])
        self.deny("learn", renewed)
        self.append("act", renewed)
        retry = self.call("renew", exact, "--at", withdrawal, "--op", self.events[renewed]["op"])
        self.assertTrue(retry["duplicate"])
        self.assertEqual(retry["event"], self.events[renewed])
        self.assertEqual(retry["state"]["ticks"], 1)
        self.assertEqual(self.probe(renewed, one)["verdict"], "missing")
        # Restoring the rule cannot promote either stale handle to a lesson.
        self.append("teach", "cost", 4, 12)
        self.inspect(exact, lesson_lost=withdrawal)
        self.inspect(renewed, lesson_lost=renewed)
        self.deny("learn", renewed)
        self.deny("execute", plan)
        self.assertEqual(self.call("history")["events"], list(self.events.values()))

    def test_an_alternate_proof_can_replace_an_entire_witness(self):
        a = self.append("teach", "rate", 0, 1)
        b = self.append("teach", "rate", 1, 3)
        original = self.append("predict", "rate", 4)
        c = self.append("teach", "rate", 2, 5)
        d = self.append("teach", "rate", 3, 7)
        self.append("withdraw", a)
        self.append("withdraw", b)
        why = self.inspect(original)
        self.assertEqual(why["support"], dict(answer=[c, d], lesson=[c, d]))
        self.assertEqual(why["state"]["value"], 9)
        self.deny("act", original)
        current = self.append("renew", original)
        lesson = self.append("learn", current)
        applied = self.append("apply", lesson, 6)
        self.assertEqual(self.events[applied]["state"]["value"], 13)
        self.assertEqual(self.call("explain", applied)["lineage"], [lesson, current, original])

    def test_equal_final_value_cannot_hide_a_changed_intermediate(self):
        a = self.append("teach", "inner", 0, 0)
        b = self.append("teach", "inner", 1, 1)
        c = self.append("teach", "flat", 0, 7)
        self.append("teach", "flat", 1, 7)
        fixed = self.append("predict", "flat/inner", 0)
        changed = self.append("predict", "flat/inner", 2)
        branch = self.probe(changed, b)
        self.assertEqual(branch["verdict"], "disputed")
        self.assertEqual(len(branch["stages"]), 1)
        correction = self.append("correct", b, 2)
        # Both questions still yield 7. Only inner(0) is unchanged.
        kept = self.inspect(fixed, lesson_lost=correction)
        self.assertEqual(kept["support"]["answer"], [a, c])
        self.assertTrue(kept["state"]["learn"])
        lost = self.inspect(changed, answer_lost=correction, lesson_lost=correction)
        self.assertEqual(lost["state"]["value"], 7)
        self.assertEqual(lost["state"]["stages"][1]["input"], 4)
        self.append("correct", correction, 1)
        self.inspect(changed, answer_lost=correction, lesson_lost=correction)
        self.deny("renew", changed)
        self.inspect(fixed, lesson_lost=correction)
        fresh = self.append("renew", fixed)
        switch = self.append("catalog", "inner", "v2")
        mixed = self.inspect(fresh, answer_lost=switch, lesson_lost=switch)
        self.assertEqual(mixed["state"]["catalog"], "affine-v1/curve-v1")
        self.assertEqual(mixed["state"]["value"], 7)
        self.assertEqual(mixed["challenge"], dict(name="inner", input=2, outputs=[2, 4]))

    def test_transient_conflict_and_initially_withheld_answers(self):
        self.append("teach", "fee", 0, 0)
        self.append("teach", "fee", 1, 3)
        original = self.append("predict", "fee", 4)
        conflict = self.append("teach", "fee", 1, 9)
        withheld = self.append("predict", "fee", 4)
        self.assertEqual(self.probe(withheld, conflict)["value"], 12)
        self.append("withdraw", conflict)
        for decision, first_loss in ((original, conflict), (withheld, withheld)):
            why = self.inspect(decision, answer_lost=first_loss, lesson_lost=first_loss)
            self.assertEqual(why["state"]["value"], 12)
            self.deny("renew", decision)
        fresh = self.append("predict", "fee", 4)
        recovery = self.append("recover")
        self.inspect(fresh, answer_lost=recovery, lesson_lost=recovery)
        self.deny("renew", fresh)

    def test_stream_witness_and_catalog_fence(self):
        irrelevant = self.append("observe", "ball", "floats")
        marble = self.append("observe", "marble", "sinks")
        metal = self.append("observe", "metal", "sinks")
        original = self.append("predict")
        self.assertEqual(self.probe(original, metal)["verdict"], "disputed")
        self.assertEqual(self.probe(original, irrelevant)["verdict"], "floats")
        self.append("withdraw", irrelevant)
        why = self.inspect(original)
        self.assertEqual(why["support"], dict(answer=[marble, metal], lesson=[marble, metal]))
        self.append("renew", original)
        rival = self.append("catalog", "v2")
        self.append("catalog", "v1")
        self.inspect(original, answer_lost=rival, lesson_lost=rival)
        self.deny("renew", original)
        # Red is the sole surviving rule under both catalogs. Crossing
        # catalog versions still retires this prediction and its lesson.
        self.append("correct", metal, "floats")
        stable = self.append("predict")
        switch = self.append("catalog", "v2")
        after = self.inspect(stable, answer_lost=switch, lesson_lost=switch)
        self.assertEqual(after["state"]["rules"], ["red-v1"])
        self.deny("renew", stable)

    def test_scoped_catalog_rival_and_discriminating_example(self):
        zero = self.append("teach", "rate", 0, 0)
        two = self.append("teach", "rate", 2, 6)
        original = self.append("predict", "rate", 2)
        self.append("catalog", "rates", "v2")
        self.assertIsNone(self.inspect(original, act=True)["challenge"])
        switch = self.append("catalog", "rate", "v2")
        self.deny("catalog", "rate", "v2")
        # Even an unchanged answer at an observation cannot cross a catalog change.
        old = self.inspect(original, answer_lost=switch, lesson_lost=switch)
        self.assertEqual(old["support"], dict(answer=[two], lesson=[]))
        self.assertEqual(old["state"]["value"], 6)
        self.deny("renew", original)

        # 3*x and x*x+x agree at 0 and 2. The first distinguishing input is 1.
        prediction = self.append("predict", "rate", 4)
        rival = self.inspect(prediction, answer_lost=prediction, lesson_lost=prediction)
        self.assertEqual(rival["state"]["catalog"], "curve-v1")
        self.assertEqual(rival["state"]["verdict"], "disputed")
        self.assertEqual(rival["state"]["stages"][0]["rules"],
                         [dict(slope=3, intercept=0), dict(square=1, slope=1, intercept=0)])
        self.assertEqual(rival["challenge"], dict(name="rate", input=1, outputs=[3, 2]))
        one = self.append("teach", "rate", 1, 2)
        resolved = self.inspect(prediction, answer_lost=prediction, lesson_lost=prediction)
        self.assertIsNone(resolved["challenge"])
        self.assertEqual(resolved["state"]["value"], 20)
        self.assertEqual(resolved["support"], dict(answer=[zero, two, one], lesson=[zero, two, one]))
        self.assertEqual(self.probe(prediction, one)["verdict"], "disputed")
        self.deny("renew", prediction)
        fresh = self.append("predict", "rate", 4)
        self.append("renew", fresh)
        back = self.append("catalog", "rate", "v1")
        self.assertEqual(self.inspect(fresh, answer_lost=back, lesson_lost=back)["state"]["verdict"],
                         "conflict")

    def test_probe_cannot_hide_wrong_or_retired_sources(self):
        old = self.append("teach", "fee", 2, 5)
        current = self.append("correct", old, 7)
        other = self.append("teach", "fees", 2, 7)
        prediction = self.append("predict", "fee", 2)
        foreign = "0" * 32
        for p, e in ((prediction, old), (prediction, other), (prediction, prediction),
                     (current, prediction), (prediction, foreign + ":2"), (foreign + ":4", current)):
            self.call("probe", p, e, reject=True)
        self.call("probe", prediction, current, "--op", "write", reject=True)
        self.deny("renew", current)
        self.deny("renew", foreign + ":4")
        self.deny("renew", prediction, 3)
        # Omitting the correction must leave the original value retired.
        self.assertEqual(self.probe(prediction, current)["verdict"], "missing")


if __name__ == "__main__":
    unittest.main(verbosity=2)
