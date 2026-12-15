"""Test a single subject's replacement rule through independent CLI processes."""

import unittest

if __package__:
    from . import profile_study
    from .profile_recursive import ProfileCase
else:
    import profile_study
    from profile_recursive import ProfileCase


def measurement(x):
    # Define Thue–Morse by bit parity, independently of the substitution.
    return (901, 7)[bin(x).count("1") % 2]


class ProfileRewrite(ProfileCase):
    seed = profile_study.ProfileStudy.seed
    study = profile_study.ProfileStudy.study

    def review(self, rows, status, forecast=None):
        answer = self.study("pulse", rows)
        data = answer["study"]
        self.assertNotIn("transfer", data)
        self.assertNotIn("sources", data)
        self.assertIsNone(data["report"]["forecast"])
        rule = data["replacement"]
        self.assertEqual(rule["collision"], [16, 40])
        self.assertEqual((rule["status"], rule["forecast"]), (status, forecast))
        self.assertIn("Inputs 16 and 40", answer["reply"])
        if forecast is None:
            self.assertIn("withholds a forecast", answer["reply"])
        return answer

    def test_a_frozen_substitution_must_pass_twelve_further_measurements(self):
        values = [measurement(x) for x in range(60)]
        self.assertEqual(values[4:16], values[28:40])
        self.assertNotEqual(values[16], values[40])
        rows = self.seed("pulse", values[:48])
        first = self.review(rows, "pending")
        self.assertEqual(first["study"]["report"]["status"], "rejected")
        rule = first["study"]["replacement"]
        self.assertEqual(rule["grammar"], [[0, 1], [1, 0]])
        self.assertEqual(rule["labels"], [901, 7])
        self.assertEqual(rule["validation"], [])

        for x in range(48, 59):
            rows.append([self.save("teach", "pulse", x, values[x]), x, values[x]])
        pending = self.review(rows, "pending")["study"]["replacement"]
        self.assertEqual(len(pending["validation"]), 11)
        wrong = self.save("teach", "pulse", 59, 901)
        rows.append([wrong, 59, 901])
        failed = self.review(rows, "rejected")["study"]["replacement"]
        self.assertEqual(failed["grammar"], rule["grammar"])
        self.assertEqual(failed["challenge"], dict(input=59, predicted=7, actual=901))

        fixed = self.save("correct", wrong, values[59])
        rows[59] = [fixed, 59, values[59]]
        result = self.review(rows, "supported", measurement(60))
        data = result["study"]
        self.assertEqual(data["report"]["status"], "none")
        self.assertEqual(data["replacement"]["grammar"], rule["grammar"])
        self.assertEqual(data["replacement"]["validation"], [
            dict(input=x, predicted=values[x], actual=values[x]) for x in range(48, 60)])
        self.assertIn("provisional forecast for pulse(60) is 901", result["reply"])
        self.assertEqual(self.call("study", "pulse", "--native"), result)
        self.assertEqual(self.call("study", "pulse", "--reply"), result["reply"])
        asked = self.call("ask", "pulse", 60)
        self.assertEqual(asked["study"], data)
        self.assertIsNone(asked["answer"])
        self.assertFalse(any(asked["state"][k] for k in ("answer", "learn", "act")))
        self.assertEqual(self.call("history")["events"], list(self.events.values()))

    def test_collision_alone_does_not_establish_a_replacement(self):
        values = [measurement(x) for x in range(60)]
        # A change after the conflicting contexts destroys every fit in
        # the search space while preserving the same impossibility witness.
        values[47] = 901
        rows = self.seed("pulse", values)
        failed = self.review(rows, "none")["study"]["replacement"]
        self.assertEqual(failed["candidates"], 0)
        self.assertIsNone(failed["grammar"])

        fixed = self.save("correct", rows[47][0], measurement(47))
        rows[47] = [fixed, 47, measurement(47)]
        restored = self.review(rows, "supported", measurement(60))["study"]
        sparse = self.save("teach", "pulse", 64, 901)
        disputed = self.review(rows + [[sparse, 64, 901]], "challenged")["study"]
        self.assertEqual(disputed["replacement"]["challenge"],
                         dict(input=64, predicted=measurement(64), actual=901))
        self.assertEqual(disputed["replacement"]["grammar"], restored["replacement"]["grammar"])
        self.save("withdraw", sparse)
        self.assertEqual(self.call("ask", "pulse", 60)["study"], restored)

        self.save("withdraw", rows[16][0])
        short = self.study("pulse", rows[:16] + rows[17:])["study"]
        self.assertEqual(short["report"]["length"], 16)
        self.assertNotIn("replacement", short)
        self.assertNotIn("study", self.call("ask", "pulse", 60))


if __name__ == "__main__":
    unittest.main(verbosity=2)
