"""Reject a revised search that cannot be reconstructed from its witnesses."""

import unittest

if __package__:
    from . import assessment_wire, strategy_wire
else:
    import assessment_wire
    import strategy_wire


class RevisionWire(unittest.TestCase):
    output = staticmethod(assessment_wire.AssessmentWire.output)
    receive = staticmethod(assessment_wire.AssessmentWire.receive)
    audit = assessment_wire.AssessmentWire.audit
    reject_edits = assessment_wire.AssessmentWire.reject_edits
    options = assessment_wire.AssessmentWire.options
    active = "spsppssppsssssppsspp"

    @staticmethod
    def history(labels):
        commands = strategy_wire.StrategyWire.thresholds()
        names = ["m", "n"] + ["x" + chr(97 + i) for i in range(len(labels) - 2)]
        for name in names[2:]:
            commands += [f"catalog {name} v3", f"scope {name} invent2"]
        assessment_wire.AssessmentWire.save(commands, names, labels)
        return commands

    def test_deployment_keeps_the_incumbent_comparison_intact(self):
        commands = self.history(self.active)
        rows, strategy = self.audit(commands)
        self.assertEqual(strategy["evaluation"]["weights"], [1, 1, 1, 3])
        self.assertEqual(strategy["tree"]["input"], 2)
        revision = strategy["revision"]
        self.assertEqual(revision["status"], "active")
        self.assertEqual(revision["program"],
                         dict(span=4, reference="best", threshold=1, lags=[0, 5]))
        self.assertEqual(revision["fit"], dict(incumbent=9, repair=12, conditional=8, triggers=2))
        self.assertEqual(revision["validation"],
                         dict(incumbent=6, repair=5, conditional=5, triggers=4))
        header = ":revision:4,4,1,0,5:4:3,1,1,1:"
        self.reject_edits(commands, rows, header, [
            header.replace(":4:", ":04:"), header.replace(":4:", ":5:"),
            header.replace("4,4,1,0,5", "4,4,1,5,0"), header.replace("0,5:", "0,7:"),
            header.replace("4,4,1", "4,4,2"), header.replace("4,4,1", "4,04,1"),
            header.replace("3,1,1,1", "1,1,1,3"), header.replace("3,1,1,1", "3,1,1"),
            ":revision:-:0:1,1,1,3:", ":revision:4,4,1,0,5:3:1,1,1,3:",
        ], **self.options)
        # These replacements all identify s. The first changes the
        # uniform path in the earlier window, the second changes it for
        # repair (0,0), the third swaps two different lag assignments.
        self.reject_edits(commands, rows, "100;3,4;3,4;3,4;3,4/", [
            "100;2,4;3,4;3,4;3,4/",
        ], **self.options)
        self.reject_edits(commands, rows, "170;3,4;2,3,4;2,3,4;4;", [
            "170;2,4;2,3,4;2,3,4;4;", "170;3,4;4;2,3,4;2,3,4;",
        ], **self.options)

    def test_validation_cannot_promote_a_different_fit_winner(self):
        # Episode 28 starts a new block. The first fit trial needs the
        # earlier window starting at index 6, including lesson 136.
        commands = self.history("sppspspsspsssppspspssssppppp")
        rows, strategy = self.audit(commands)
        revision = strategy["revision"]
        self.assertEqual(revision["status"], "rejected")
        self.assertEqual(revision["validation"],
                         dict(incumbent=8, repair=5, conditional=8, triggers=0))
        header = ":revision:3,3,1,0,2:1:3,1,1,1:"
        # Both rules save one question on fit. Choosing the second
        # after seeing validation would save one more and appear
        # active, with exactly the same weights and tree as reported.
        self.reject_edits(commands, rows, header, [
            ":revision:3,4,1,0,4:4:3,1,1,1:", ":revision:3,3,1,0,2:3:3,1,1,1:",
        ], **self.options)
        earlier, repairs = rows[-1].split(header)[1].split(":")
        self.assertTrue(earlier.startswith("136;"))
        self.reject_edits(commands, rows, earlier, [
            earlier.split("/", 1)[1], earlier.replace("136;", "131;"),
        ], **self.options)
        first, second, *rest = repairs.split("/")
        self.reject_edits(commands, rows, repairs, [
            "/".join([second, first, *rest]), "/".join([first, first, *rest]),
            repairs.replace("196;", "0196;"), repairs.replace("196;", "191;"),
        ], **self.options)

    def test_passing_validation_does_not_mean_the_rule_fires_today(self):
        # The recent policy and the repair both assign two votes to p.
        commands = self.history("sssspsppsspssppppppp")
        rows, strategy = self.audit(commands)
        revision = strategy["revision"]
        self.assertEqual((revision["status"], revision["margin"]), ("ready", 0))
        self.reject_edits(commands, rows, ":revision:2,4,1,0,1:3:3,1,1,1:", [
            ":revision:2,4,1,0,1:4:3,1,1,1:",
        ], **self.options)

    def test_later_savings_cannot_cancel_the_first_monitor_loss(self):
        commands = self.history(self.active + "sppppsp")
        rows, strategy = self.audit(commands)
        revision = strategy["revision"]
        self.assertEqual(revision["retired"], 204)
        last = revision["trials"][-1]
        self.assertTrue(last["triggered"])
        self.assertLess(len(last["repair"]), len(last["path"]))
        # The current trigger and deployed weights are compatible with
        # an active repair. Only the monitor witnesses disprove it.
        self.reject_edits(commands, rows, ":revision:4,4,1,0,5:2:3,1,1,1:", [
            ":revision:4,4,1,0,5:4:3,1,1,1:",
        ], **self.options)

    def test_long_lags_use_previous_outcomes_even_on_validation(self):
        commands = self.history(("sppsspsps" * 3)[:20])
        rows, strategy = self.audit(commands)
        revision = strategy["revision"]
        self.assertEqual(revision["program"], dict(period=9))
        self.assertTrue(all(t["triggered"] and t["margin"] is None for t in revision["trials"]))
        header = ":revision:0,5,0,0,9:4:3,1,1,1:"
        self.reject_edits(commands, rows, header, [
            header.replace(",9:", ",09:"), header.replace(",9:", ",10:"),
            header.replace("0,5,", "1,5,"), header.replace(":4:", ":3:"),
        ], **self.options)
        # At the first validation lesson only lag 9 predicts p. Giving
        # any other lag the one-step path leaks this withheld outcome.
        row = rows[-1].split(":")[-1].split("/")[6]
        prefix, *lags = row.rsplit(";", 4)
        self.assertEqual(lags, ["4,2", "4,2", "2", "4,2"])
        self.reject_edits(commands, rows, row, [
            prefix, prefix + ";4,2;2;2;4,2", prefix + ";4,2;2;4,2;4,2",
        ], **self.options)

    def test_repeat_must_use_the_shortest_matching_period(self):
        commands = self.history("pppspppppsppssspssssssssppss")
        rows, strategy = self.audit(commands)
        self.assertEqual(strategy["revision"]["program"], dict(period=1))
        # Both periods match all six fit outcomes and fail validation.
        self.reject_edits(commands, rows, ":revision:0,5,0,0,1:1:1,1,1,3:", [
            ":revision:0,5,0,0,2:1:1,1,1,3:",
        ], **self.options)

    def test_failed_repeat_cannot_retry_a_validating_conditional_rule(self):
        commands = self.history("psssppspsspsspsspspp")
        rows, strategy = self.audit(commands)
        # Period 3 saves two questions but misses a validation outcome.
        # The conditional runner-up would validate and sit ready today.
        revision = strategy["revision"]
        self.assertEqual(revision["status"], "rejected")
        self.assertEqual(revision["validation"],
                         dict(incumbent=7, repair=5, conditional=5, triggers=4))
        self.reject_edits(commands, rows, ":revision:0,5,0,0,3:1:10,1,1,12:", [
            ":revision:3,4,1,0,5:3:10,1,1,12:",
        ], **self.options)

    def test_repeat_cannot_displace_an_equal_cost_conditional_rule(self):
        # Period 3 and the conditional rule both need six fit questions.
        # Only period 3 would pass validation, with the same weights as
        # today's incumbent. The tie must be decided before validation.
        commands = self.history("sspsppspsppsppsppspp")
        rows, strategy = self.audit(commands)
        self.assertEqual(strategy["revision"]["fit"]["conditional"], 6)
        self.reject_edits(commands, rows, ":revision:1,4,1,0,5:1:1,1,1,3:", [
            ":revision:0,5,0,0,3:4:1,1,1,3:",
        ], **self.options)

    def test_monitor_mismatch_retires_repeat_even_on_equal_paths(self):
        commands = self.history("ssspsssppsspsssppsspp")
        rows, strategy = self.audit(commands)
        revision = strategy["revision"]
        self.assertEqual(revision["retired"], 192)
        last = revision["trials"][-1]
        self.assertEqual(last["path"], last["repair"])
        self.reject_edits(commands, rows, ":revision:0,5,0,0,8:2:1,1,1,3:", [
            ":revision:0,5,0,0,8:4:1,1,1,3:",
        ], **self.options)

    def test_no_winner_still_requires_all_paths_at_twenty_episodes(self):
        commands = self.history("p" * 20)
        rows, strategy = self.audit(commands)
        self.assertIsNone(strategy["revision"]["program"])
        suffix = ":revision:" + rows[-1].split(":revision:")[1]
        self.assertTrue(suffix.startswith(":revision:-:0:21,1,1,1:"))
        self.reject_edits(commands, rows, suffix, [
            "", suffix + suffix, suffix.replace(":-:0:", ":1,0,1,0,0:1:"),
            suffix.replace(":-:0:", ":0,5,0,0,1:1:"),  # repeats but saves nothing
            suffix[:-2], suffix + ";2", suffix[:-1] + "3", suffix[:-1] + "4,2",
        ], **self.options)
        before, strategy = self.audit(commands[:-5])
        self.assertNotIn("revision", strategy)
        with self.assertRaises(ValueError):
            self.receive(commands[:-5], before[:-1] + [before[-1] + suffix], **self.options)


if __name__ == "__main__":
    unittest.main(verbosity=2)
