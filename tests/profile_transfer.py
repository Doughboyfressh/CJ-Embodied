"""A short history can borrow a rewrite rule but never another subject's authority."""

import unittest

if __package__:
    from . import profile_study
    from .profile_recursive import ProfileCase
else:
    import profile_study
    from profile_recursive import ProfileCase
from cj import store


def sequence(role, labels, length):
    # Expand the whole previous word at once. Only the resulting labels
    # are recorded in the journal, never the roles or substitutions.
    grammar = [[0, 1, 2, 3], [role], [0, 1, 3, 3], [1, 0, role]]
    word = [0]
    while len(word) < length:
        word = [y for x in word for y in grammar[x]]
    return [labels[x] for x in word[:length]]


class ProfileTransfer(ProfileCase):
    study = profile_study.ProfileStudy.study

    def setUp(self):
        super().setUp()
        values = dict(reed=sequence(3, [512, 0, 998, 11], 16),
                      birch=sequence(2, [808, 103, 119, 27], 60),
                      ash=sequence(0, [7, 810, 9, 24], 60))
        # Interleave the subjects in descending input order so neither
        # journal order nor sorted numeric labels can supply the roles.
        rows = [(name, x, ys[x]) for x in reversed(range(60))
                for name, ys in values.items() if x < len(ys)]
        log = [f"teach {name} {x} {y}" for name, x, y in rows]
        proofs = store.engine.run(log)
        evidence = {name: [None] * len(ys) for name, ys in values.items()}
        for i, (name, x, y) in enumerate(rows, 1):
            ref = f"{self.profile}:{i}"
            evidence[name][x] = [ref, x, y]
            self.events[ref] = dict(id=ref, op=f"op{i}", at=None, command=log[i - 1], state=proofs[i])
        doc = dict(profile=self.profile, events=list(self.events.values()))
        self.path.write_bytes(store._encode(doc))
        self.target = evidence.pop("reed")
        self.sources = evidence

    def test_replay_and_source_changes_preserve_the_unanswered_decision(self):
        prediction = self.save("predict", "reed", 16)
        result = self.study("reed", self.target)
        data = result["study"]
        self.assertEqual(data["report"]["status"], "insufficient")
        self.assertEqual(data["sources"], self.sources)
        transfer = data["transfer"]
        # Both source sequences have role zero at x=16. The inferred
        # target requires role one, a valid measurement with label zero.
        self.assertEqual((transfer["status"], transfer["forecast"]), ("supported", 0))
        self.assertEqual(transfer["grammar"], [[0, 1, 2, 3], [3], [0, 1, 3, 3], [1, 0, 3]])
        self.assertEqual(transfer["baseline"]["status"], "rejected")
        self.assertEqual(transfer["pair"], ["ash", "birch"])
        self.assertEqual(transfer["bindings"], [[3]])
        self.assertEqual(transfer["template"]["examples"], [[[0], [2]]])
        self.assertEqual(transfer["links"], [
            dict(variable=-1, rule=3, slot=2, input=11, predicted=11, rival=512)])
        actual = sequence(3, [512, 0, 998, 11], 17)
        self.assertEqual(transfer["validation"], [
            dict(input=x, predicted=actual[x], actual=actual[x]) for x in range(10, 16)])
        self.assertEqual(transfer["forecast"], actual[16])
        for name, pair in (("ash", [22, 38]), ("birch", [27, 47])):
            self.assertEqual(transfer["sources"][name]["collision"], pair)
            ys = [y for _, _, y in self.sources[name]]
            left, right = pair
            self.assertEqual(ys[left - 12:left], ys[right - 12:right])
            self.assertNotEqual(ys[left], ys[right])
            self.assertEqual(ys[16], ys[0])
            self.assertIn(name, result["reply"])
        self.assertIn("provisional forecast for reed(16) is 0", result["reply"])
        self.assertEqual(self.call("study", "reed", "--native"), result)
        self.assertEqual(self.call("study", "reed", "--reply"), result["reply"])

        before = self.call("recall", prediction)
        self.assertEqual(before["study"], data)
        for args in (("reed", 16), (prediction, "--native")):
            asked = self.call("ask", *args)
            self.assertEqual(asked["study"], data)
            self.assertIsNone(asked["answer"])
            self.assertIn("provisional forecast for reed(16) is 0", asked["reply"])
            for key in ("answer", "act", "learn"):
                self.assertFalse(asked["state"][key])
        for x in (15, 17):
            self.assertNotIn("study", self.call("ask", "reed", x))
        self.deny("learn", prediction)
        self.deny("act", prediction)

        # Introduce a previously unseen label on the last source check.
        # The other subject cannot support a transfer on its own.
        source = self.sources["birch"]
        ref, x, y = source[59]
        wrong = self.save("correct", ref, 9999)
        source[59] = [wrong, x, 9999]
        failed = self.study("reed", self.target)["study"]
        self.assertEqual(failed["sources"], self.sources)
        rejected = failed["transfer"]["sources"]["birch"]
        self.assertEqual(rejected["status"], "rejected")
        self.assertEqual(rejected["challenge"], dict(input=59, predicted=y, actual=9999))
        self.assertIsNone(failed["transfer"]["forecast"])
        fixed = self.save("correct", wrong, y)
        source[59] = [fixed, x, y]
        restored = self.call("explain", prediction)["study"]
        self.assertEqual(restored["sources"], self.sources)
        self.assertEqual(restored["transfer"], transfer)

        self.save("withdraw", fixed)
        short = self.study("reed", self.target)["study"]
        self.assertNotIn("sources", short)
        self.assertNotIn("transfer", short)
        after = self.call("recall", prediction)
        self.assertNotIn("study", after)
        for key in ("event", "state", "support", "permissions", "freshness", "lost"):
            self.assertEqual(after[key], before[key])
        self.assertEqual(self.call("history")["events"], list(self.events.values()))

    def test_sparse_challenge_and_later_miss_never_refit_the_transferred_rule(self):
        def check(status, forecast=None):
            report = self.study("reed", self.target)["study"]["transfer"]
            self.assertEqual((report["status"], report["forecast"]), (status, forecast))
            return report

        original = check("supported", 0)
        # Another report at a known coordinate must not cast a second
        # vote for a role or let transfer bypass a conflict.
        duplicate = self.save("teach", "reed", 8, 512)
        disputed = self.target[:9] + [[duplicate, 8, 512]] + self.target[9:]
        conflict = self.study("reed", disputed)["study"]
        self.assertEqual(conflict["report"]["status"], "conflict")
        self.assertNotIn("transfer", conflict)
        self.save("withdraw", duplicate)

        # Compare a distant measurement without filling the gap at x=16.
        sparse = self.save("teach", "reed", 18, 512)
        self.target.append([sparse, 18, 512])
        self.assertEqual(check("challenged")["challenge"], dict(input=18, predicted=11, actual=512))
        self.save("withdraw", sparse)
        self.target.pop()
        self.assertEqual(check("supported", 0), original)

        miss = self.save("teach", "reed", 16, 777)
        self.target.append([miss, 16, 777])
        retired = check("retired")
        self.assertEqual(retired["grammar"], original["grammar"])
        self.assertEqual(retired["challenge"], dict(input=16, predicted=0, actual=777))
        fixed = self.save("correct", miss, 0)
        self.target[16] = [fixed, 16, 0]
        self.assertEqual(check("supported", 998)["grammar"], original["grammar"])
        self.assertEqual(self.call("ask", "reed", 17)["study"]["transfer"]["forecast"], 998)

        # A failed initial check must reject the proposal even when a
        # later observation agrees with the original forecast.
        broken = self.save("correct", self.target[15][0], 11)
        self.target[15] = [broken, 15, 11]
        self.assertEqual(check("rejected")["challenge"], dict(input=15, predicted=512, actual=11))
        self.assertEqual(self.call("history")["events"], list(self.events.values()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
