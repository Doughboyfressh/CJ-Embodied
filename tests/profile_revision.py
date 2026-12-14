"""Follow one revised search through deployment, failure and withdrawal."""

import unittest

if __package__:
    from .assessment_trials import setup
    from .profile_recursive import ProfileCase
else:
    from assessment_trials import setup
    from profile_recursive import ProfileCase
from cj import engine, store


class ProfileRevision(ProfileCase):
    def prepare(self, history):
        # Defer the last three saves. All subjects already have predictions,
        # but only the first nineteen count as examples for the search.
        commands, cuts, _, _, examples = setup(history, ask_first=True)
        deferred = {ref for ref, _ in examples[-3:]}
        commands = [cmd for i, cmd in enumerate(commands, 1) if i not in deferred]

        # Obtain the initial receipts in one dual-backend replay. Every
        # later CLI process independently checks them against the journal.
        states = engine.run(commands)
        for i, command in enumerate(commands, 1):
            ref = f"{self.profile}:{i}"
            self.events[ref] = dict(id=ref, op=f"op{i}", at=None, command=command, state=states[i])
        self.path.write_bytes(store._encode(dict(profile=self.profile, events=list(self.events.values()))))
        target = commands.index(f"predict w {cuts['q']}") + 1
        pending = [ref for ref, e in self.events.items() if e["command"].startswith("predict ")][-3:]
        return f"{self.profile}:{target}", cuts, pending

    def test_retirement_survives_another_trigger_until_evidence_is_withdrawn(self):
        target, cuts, (last, failure, later) = self.prepare("psppppsspspssspsspsp" + "qp")
        p, q, r = (cuts[k] for k in "pqr")
        question = f"How did you revise the search for {target}?"
        before = self.call("ask", question)
        self.assertNotIn("revision", before["strategy"])
        self.assertIn("at least 20", before["reply"])
        self.assertEqual(before["challenge"]["input"], q)
        self.assertEqual(before["permissions"], dict(answer=False, act=False, lesson=False))

        # The twentieth lesson completes validation. The baseline would
        # still split down the middle, but the revised tree isolates p.
        lesson = self.save("learn", last)
        active = self.call("ask", question, "--native")
        strategy = active["strategy"]
        revision = strategy["revision"]
        self.assertEqual(revision["status"], "active")
        self.assertEqual(revision["program"], dict(span=2, reference="best", threshold=1, lags=[3, 4]))
        self.assertEqual(revision["fit"], dict(incumbent=10, repair=10, conditional=9, triggers=2))
        self.assertEqual(revision["validation"], dict(incumbent=8, repair=6, conditional=6, triggers=3))
        self.assertEqual([t["lesson"] for t in revision["trials"]],
                         [e["lesson"] for e in strategy["evaluation"]["episodes"][10:]])
        self.assertEqual(revision["trials"][-1]["lesson"], lesson)
        self.assertEqual(strategy["evaluation"]["weights"], [2, 1, 1, 2])
        self.assertEqual(revision["weights"], [3, 1, 1, 3])
        self.assertEqual(active["challenge"]["input"], p)
        for phrase in ("The revision is active", "baseline 8, repair 6, conditional 6",
                       "cannot authorize action or learning"):
            self.assertIn(phrase, active["reply"])
        self.deny("learn", target)
        self.deny("act", target)

        # The next solved subject uses q. In hindsight the proposed
        # search needs three questions where the baseline needed two.
        failed = self.save("learn", failure)
        retired = self.call("ask", question)
        audit = retired["strategy"]["revision"]
        self.assertEqual((audit["status"], audit["retired"]), ("retired", failed))
        self.assertEqual(audit["trials"][:-1], revision["trials"])
        self.assertEqual(audit["trials"][-1], dict(
            lesson=failed, phase="monitor", incumbent="context", path=[q, p],
            margin=1, triggered=True, repair=[p, r, q]))
        self.assertIn(failed, retired["reply"])
        self.assertIn("The revision is retired", retired["reply"])
        self.assertEqual(retired["challenge"]["input"], q)
        for prompt in (f"How would you search for {target}?", f"How did you evaluate the search for {target}?"):
            reply = self.call("ask", prompt, "--reply")
            self.assertIn("The revision is retired", reply)
            self.assertIn(failed, reply)

        # The condition fires again. Retirement still blocks deployment.
        self.save("learn", later)
        held = self.call("recall", target)
        current = held["strategy"]["revision"]
        self.assertEqual(current["program"], revision["program"])
        self.assertEqual((current["status"], current["retired"], current["margin"]), ("retired", failed, 1))
        self.assertEqual(current["weights"], held["strategy"]["evaluation"]["weights"])
        self.assertEqual(held["challenge"]["input"], r)
        for answer in (active, retired, held):
            for key in ("event", "state", "support", "permissions", "freshness", "lost"):
                self.assertEqual(answer[key], before[key])

        # Remove the new evidence in reverse order. Each read must
        # reconstruct the exact earlier decision without cached advice.
        for prediction, expected in ((later, retired), (failure, active), (last, before)):
            report = self.events[prediction]["state"]["active"][-1]
            self.save("withdraw", f"{self.profile}:{report}")
            self.assertEqual(self.call("explain", target)["strategy"], expected["strategy"])
        self.assertEqual(self.call("history")["events"], list(self.events.values()))

    def test_repeat_retires_on_mismatch_even_when_it_saves_questions(self):
        # The first twenty solutions follow a nine-lesson cycle. The next
        # solution should be p if the pattern continues.
        target, cuts, (last, cheaper, tied) = self.prepare("sppsspsps" * 2 + "spqr")
        self.save("learn", last)
        question = f"How did you revise the search for {target}?"
        active = self.call("ask", question)
        revision = active["strategy"]["revision"]
        self.assertEqual(revision["program"], dict(period=9))
        self.assertEqual(revision["status"], "active")
        self.assertIn("period 9", active["reply"])
        self.assertEqual(revision["validation"], dict(incumbent=7, repair=4, conditional=4, triggers=4))
        self.assertEqual(active["challenge"]["input"], cuts["p"])

        # Try q and r separately as the next real lesson. Both contradict
        # p, even though neither replay costs more than the baseline.
        for prediction, cost in ((cheaper, 2), (tied, 3)):
            failed = self.save("learn", prediction)
            retired = self.call("ask", question, "--native")
            audit = retired["strategy"]["revision"]
            self.assertEqual((audit["status"], audit["retired"]), ("retired", failed))
            trial = audit["trials"][-1]
            self.assertEqual((len(trial["path"]), len(trial["repair"])), (3, cost))
            self.assertIn("mismatch", retired["reply"])
            self.assertIn(failed, retired["reply"])
            self.assertEqual(retired["permissions"], dict(answer=False, act=False, lesson=False))
            report = self.events[prediction]["state"]["active"][-1]
            self.save("withdraw", f"{self.profile}:{report}")
            self.assertEqual(self.call("recall", target)["strategy"], active["strategy"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
