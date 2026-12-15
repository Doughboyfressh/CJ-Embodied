"""Test learned index recurrences and joint forecasts across profile restarts."""

import unittest

if __package__:
    from . import profile_study
    from .profile_recursive import ProfileCase
else:
    import profile_study
    from profile_recursive import ProfileCase


def signal(x):
    # Count overlapping 11s by marking every adjacent pair of set bits.
    return (9001, 0)[bin(x & (x >> 1)).count("1") % 2]


def expand(model, length):
    """Build all states in increasing input order using only earlier columns."""
    table = [[label] for label in model["outputs"]]
    for x in range(1, length):
        for state, row in enumerate(model["rows"]):
            quotient, remainder = divmod(x, len(row))
            table[state].append(table[row[remainder]][quotient])
    return table


class ProfileLearning(ProfileCase):
    seed = profile_study.ProfileStudy.seed
    study = profile_study.ProfileStudy.study

    def check_decision(self, data, status, value, **votes):
        self.assertEqual(data["decision"], dict(status=status, value=value,
                                                support=list(votes), forecasts=votes))

    def test_six_directions_split_into_two_independent_coordinates(self):
        directions = [0]
        while len(directions) < 256:
            directions = [turn for h in directions for turn in (h, (h + 1) % 6, (h - 1) % 6, h)]
        rows = self.seed("coast", directions[:96])
        result = self.study("coast", rows)
        data = result["study"]
        self.assertEqual(data["replacement"]["collision"], [16, 40])
        self.assertEqual(data["replacement"]["status"], "none")
        self.assertEqual(data["report"]["status"], "none")
        self.check_decision(data, "supported", directions[96], framework=0)
        self.assertIn("two coordinates", result["reply"])
        self.assertEqual(self.call("study", "coast", "--native"), result)

        # Check each coordinate separately, then reassemble all 256
        # readings, including the 160 never shown to the learner.
        model = data["framework"]["model"]
        grid = model["grid"]
        self.assertEqual(grid, [[0, 4, 2], [3, 1, 5]])
        a, b = model["factors"]
        self.assertEqual(list(map(len, a["rows"])), [2, 2])
        self.assertEqual(list(map(len, b["rows"])), [4, 4, 4])
        first, second = (expand(m, 256)[0] for m in (a, b))
        self.assertEqual(first, [bin(x).count("1") % 2 for x in range(256)])
        self.assertEqual(second, [h % 3 for h in directions])
        self.assertEqual([grid[i][j] for i, j in zip(first, second)], directions)

        # The first sparse report changes only the first coordinate,
        # the second only the second. Repairing one exposes the other.
        wrong = self.save("teach", "coast", 106, 1)
        later = self.save("teach", "coast", 107, 3)
        rows.extend([[wrong, 106, 1], [later, 107, 3]])
        for x, actual in ((106, 1), (107, 3)):
            stopped = self.study("coast", rows)["study"]
            self.check_decision(stopped, "withheld", None)
            self.assertEqual(stopped["framework"]["model"], model)
            self.assertEqual(stopped["framework"]["challenge"],
                             dict(input=x, predicted=directions[x], actual=actual))
            if x == 106:
                fixed = self.save("correct", wrong, directions[x])
                rows[-2] = [fixed, x, directions[x]]
        self.save("withdraw", later)
        rows.pop()
        restored = self.study("coast", rows)["study"]
        self.assertEqual(restored["framework"], data["framework"])
        self.assertEqual(restored["decision"], data["decision"])
        self.assertEqual(self.call("ask", "coast", 96)["study"], restored)
        self.assertEqual(self.call("history")["events"], list(self.events.values()))

    def test_hidden_states_forecast_even_when_the_correct_label_is_zero(self):
        rows = self.seed("signal", [signal(x) for x in range(59)])
        pending = self.study("signal", rows)["study"]
        self.check_decision(pending, "withheld", None)
        rows.append([self.save("teach", "signal", 59, signal(59)), 59, signal(59)])
        result = self.study("signal", rows)
        data = result["study"]
        self.assertEqual(data["report"]["status"], "none")
        self.assertEqual(data["replacement"]["collision"], [16, 48])
        self.assertIsNone(data["replacement"]["forecast"])
        framework = data["framework"]
        self.assertEqual((framework["status"], framework["forecast"]), ("supported", 0))
        self.check_decision(data, "supported", 0, framework=0)
        self.assertEqual(framework["validation"], [
            dict(input=x, predicted=signal(x), actual=signal(x)) for x in range(48, 60)])

        # A hidden state describes a subsequence of the measurements.
        # Verify those subsequences beyond the journal's last observation.
        model = framework["model"]
        table = expand(model, 128)
        self.assertEqual(len(table), 4)
        self.assertEqual(len(model["origins"]), len(table))
        self.assertEqual(model["origins"][0], [0, 1])
        for row, (offset, stride) in zip(table, model["origins"]):
            self.assertEqual(row, [signal(offset + stride * x) for x in range(len(row))])
        # The shared initial label does not determine the rest of either
        # subsequence. Each distinction must cite actual measurements.
        self.assertEqual([w["states"] for w in framework["distinctions"]], [[0, 1], [2, 3]])
        for witness in framework["distinctions"]:
            a, b = witness["states"]
            q = witness["quotient"]
            self.assertEqual(table[a][0], table[b][0])
            self.assertNotEqual(table[a][q], table[b][q])
            self.assertEqual(witness["values"], [table[a][q], table[b][q]])
            self.assertEqual(witness["values"], [rows[x][2] for x in witness["inputs"]])

        self.assertIn("hidden states", result["reply"])
        self.assertIn("provisional forecast for signal(60) is 0", result["reply"])
        self.assertEqual(self.call("study", "signal", "--native"), result)
        self.assertEqual(self.call("study", "signal", "--reply"), result["reply"])
        answer = self.call("ask", "signal", 60)
        self.assertEqual(answer["study"], data)
        self.assertIsNone(answer["answer"])
        prediction = self.save("predict", "signal", 60)
        before = self.call("recall", prediction)
        self.assertEqual(before["study"], data)
        self.assertEqual(before["permissions"], dict(answer=False, act=False, lesson=False))
        self.deny("learn", prediction)
        self.deny("act", prediction)

        # A sparse contradiction must block the forecast, even though it
        # cannot fill the missing measurements at inputs 60 through 63.
        wrong = self.save("teach", "signal", 64, 0)
        stopped = self.study("signal", rows + [[wrong, 64, 0]])["study"]
        self.check_decision(stopped, "withheld", None)
        self.assertEqual(stopped["framework"]["challenge"],
                         dict(input=64, predicted=signal(64), actual=0))
        self.assertEqual(stopped["framework"]["model"], model)
        self.assertIsNone(stopped["framework"]["forecast"])
        fixed = self.save("correct", wrong, signal(64))
        corrected = self.study("signal", rows + [[fixed, 64, signal(64)]])["study"]
        self.assertEqual(corrected["decision"], data["decision"])
        self.assertEqual(corrected["framework"]["model"], model)
        self.assertEqual(self.call("explain", prediction)["study"], corrected)
        self.save("withdraw", fixed)
        self.assertEqual(self.call("recall", prediction)["study"], data)
        self.assertEqual(self.call("history")["events"], list(self.events.values()))

    def test_disagreeing_families_need_evidence_and_can_reverse_after_a_correction(self):
        # Both the lag rule and the three-state recurrence pass all twelve
        # checks. They agree through 61 but predict opposite values at 62.
        values = list(map(int, "11000011111111110000111100111111000000110011110011001100110011"))
        rows = self.seed("logic", values[:60])
        agreed = self.study("logic", rows)
        self.check_decision(agreed["study"], "supported", 1, report=1, framework=1)
        experiment = dict(input=62, forecasts=dict(report=0, framework=1))
        self.assertEqual(agreed["study"]["experiment"], experiment)
        self.assertIn("Measure logic(62) next", agreed["reply"])
        for x in (60, 61):
            rows.append([self.save("teach", "logic", x, values[x]), x, values[x]])
        disputed = self.study("logic", rows)
        data = disputed["study"]
        self.assertEqual(data["experiment"], experiment)
        self.check_decision(data, "conflict", None, report=0, framework=1)
        model = data["framework"]["model"]
        self.assertEqual(sorted(map(len, model["rows"])), [2, 3, 4])
        self.assertEqual(expand(model, 64)[0], values + [1, 1])
        self.assertEqual([(a["uniform"], a["visible"], a["fits"])
                          for a in data["framework"]["attempts"]],
                         [(True, True, 0), (True, False, 0), (False, True, 0), (False, False, 1)])
        self.assertIn("withholds a forecast", disputed["reply"])
        self.assertNotIn("provisional forecast", disputed["reply"])
        self.assertEqual(self.call("ask", "logic", 62)["study"], data)

        first = self.save("teach", "logic", 62, 1)
        one = self.study("logic", rows + [[first, 62, 1]])["study"]
        self.check_decision(one, "supported", 1, framework=1)
        self.assertEqual(one["report"]["status"], "retired")

        corrected = self.save("correct", first, 0)
        zero = self.study("logic", rows + [[corrected, 62, 0]])["study"]
        self.check_decision(zero, "supported", 0, report=0)
        self.assertEqual(zero["framework"]["challenge"], dict(input=62, predicted=1, actual=0))

        # Disagreement in the measurements is a different situation.
        # No family should see a version with either report suppressed.
        other = self.save("teach", "logic", 62, 1)
        both = self.study("logic", rows + [[corrected, 62, 0], [other, 62, 1]])["study"]
        self.check_decision(both, "conflict", None)
        self.assertNotIn("framework", both)
        self.save("withdraw", other)
        self.assertEqual(self.call("ask", "logic", 63)["study"], zero)
        self.save("withdraw", corrected)
        self.assertEqual(self.study("logic", rows)["study"], data)


if __name__ == "__main__":
    unittest.main(verbosity=2)
