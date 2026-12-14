"""An improved search must earn its pilot, fit and validation scores in order."""

import unittest

if __package__:
    from . import assessment_wire, revision_wire, strategy_wire
else:
    import assessment_wire
    import revision_wire
    import strategy_wire


class EvolutionWire(unittest.TestCase):
    output = staticmethod(revision_wire.RevisionWire.output)
    receive = staticmethod(revision_wire.RevisionWire.receive)
    history = staticmethod(revision_wire.RevisionWire.history)
    audit = revision_wire.RevisionWire.audit
    reject_edits = revision_wire.RevisionWire.reject_edits
    options = revision_wire.RevisionWire.options
    provisional = "ppsspppsspssspspspsppsppsssp"

    def test_generator_is_chosen_on_pilot_questions_alone(self):
        commands = self.history(self.provisional)
        rows, strategy = self.audit(commands)
        evolved = strategy["evolution"]
        self.assertEqual([sum(p["costs"]) for p in evolved["pilots"]], [7, 7, 6, 6, 6, 6])
        self.assertEqual(evolved["chosen"], 2)
        self.assertEqual(evolved["fit"], [11, 8])
        self.assertEqual(evolved["status"], "provisional")
        self.assertEqual(evolved["weights"], strategy["revision"]["weights"])
        self.assertEqual(strategy["tree"]["input"], 2)
        # All six generators produce the same final program. Neither a
        # lower fit penalty nor a tied pilot score can change the winner.
        header = ":evolve:2:5:15,1,1,15:1,2,4/1,2,4/4,2,1/4,2,1/4,2,1/4,2,1/3,1,2:"
        self.reject_edits(commands, rows, header, [
            header.replace(":2:", f":{g}:") for g in ("0", "3", "5", "6", "02")
        ] + [
            header.replace(":5:", ":05:"), header.replace("15,1,1,15:", "1,1,1,3:"),
            header.replace(":5:15,1,1,15:", ":4:1,1,1,3:"),
            header.replace("1,2,4/", "", 1), header.replace("1,2,4/", "4,2,1/", 1),
            header.replace("/3,1,2:", "/4,2,1:"),  # reuse the pilot instead of retraining
            header.replace("/3,1,2:", "/3,0,2:"),  # inspect the current outcome
        ], **self.options)
        early = rows[-1].split(header)[1].split(":revision:")[0]
        first, second, *rest = early.split("/")
        self.assertEqual(first, "126;4,2;4,2;2;2")
        self.reject_edits(commands, rows, early, [
            "/".join([second, *rest]), "/".join([second, first, *rest]),
            "/".join([first, first, *rest]), early.replace("126;", "0126;"),
            # These paths still identify p. The first lag would need
            # the hidden label to take the one-question shortcut.
            early.replace(first, "126;2;4,2;2;2"), early.replace(first, "126;3,2;4,2;2;2"),
        ], **self.options)

    def test_nested_delays_consult_the_previous_generation(self):
        labels = "sppsppsppppppsspspppspssspsp"
        commands = self.history(labels)
        rows, strategy = self.audit(commands)
        evolved = strategy["evolution"]
        self.assertEqual(evolved["fit"], [11, 10, 8])
        self.assertEqual(evolved["program"], [1, 1, 3, 2, 2])
        # The seed missed at 21. The first child succeeded there, so
        # the second child at 23 must keep lag 3 instead of taking lag 2.
        self.assertEqual(evolved["trials"][3]["costs"], [2, 1, 1])
        self.assertEqual(evolved["trials"][5]["lags"], [1, 3, 3])
        self.reject_edits(commands, rows, "/1,1,3,2,2:", [
            "/1,1,3:", "/1,2,2,1,3:", "/1,1,3,1,2:", "/1,1,3,2,2,1,4:",
        ], **self.options)
        # Change only the last validation label. It may change acceptance
        # and later advice, but cannot affect which lags predicted it.
        _, other = self.audit(self.history(labels[:-1] + "s"))
        alternative = other["evolution"]
        self.assertEqual((evolved["status"], alternative["status"]), ("provisional", "rejected"))
        for key in ("pilots", "chosen", "program", "fit"):
            self.assertEqual(evolved[key], alternative[key])
        self.assertEqual(evolved["trials"][:-1], alternative["trials"][:-1])
        self.assertEqual(evolved["trials"][-1]["lags"], alternative["trials"][-1]["lags"])

    def test_validation_cannot_reselect_the_pilot_signal(self):
        commands = self.history("sspssppspppppspsppppsspppsps")
        rows, strategy = self.audit(commands)
        pilots = strategy["evolution"]["pilots"]
        self.assertEqual([sum(p["costs"]) for p in pilots[:2]], [7, 8])
        # Slow would later save one question on validation. It lost
        # the pilot, even though its pilot program is identical.
        header = ":evolve:0:1:18,1,1,12:" + "1,1,3/" * 6
        self.reject_edits(commands, rows, header + "1,2,4:", [
            header.replace(":0:1:", ":1:0:") + "1:",
        ], **self.options)

    def test_strict_wins_include_the_hypothetical_revision_and_seed(self):
        for labels, status, code in [
            ("sssppssspsspsspppsspsspppppp", "outscored", 1),
            ("psspsppsspspppssppspsssspppp", "rejected", 2),
        ]:
            with self.subTest(status=status):
                commands = self.history(labels)
                rows, strategy = self.audit(commands)
                evolved = strategy["evolution"]
                self.assertEqual(evolved["status"], status)
                trials = evolved["trials"]
                if code == 1:
                    # Even a rejected repeat remains a fit control.
                    self.assertEqual(strategy["revision"]["status"], "rejected")
                    self.assertEqual(sum(t["revision"] for t in trials[:6]), 6)
                    self.assertEqual(evolved["fit"], [9, 8, 7])
                else:
                    # On validation the grandchild only ties the seed.
                    self.assertEqual([sum(t["costs"][i] for t in trials[6:]) for i in range(3)],
                                     [6, 7, 6])
                self.reject_edits(commands, rows, f":evolve:0:{code}:3,1,1,1:", [
                    ":evolve:0:4:3,1,1,1:",
                ], **self.options)

    @staticmethod
    def monitored(labels):
        commands = strategy_wire.StrategyWire.thresholds()
        names = ["m", "n"] + ["x" + chr(97 + i // 26) + chr(97 + i % 26) for i in range(28)]
        for name in names[2:]:
            commands += [f"catalog {name} v3", f"scope {name} invent2"]
        assessment_wire.AssessmentWire.save(commands, names, labels)
        return commands

    def test_one_monitor_win_is_enough_for_only_one_control(self):
        commands = self.monitored(self.provisional + "ss")
        rows, strategy = self.audit(commands[:-5])
        pending = strategy["evolution"]
        self.assertEqual(pending["status"], "provisional")
        # After dropping its best result, the program still beats the
        # baseline but only ties the revision. Include validation losses.
        for key, expected in (("baseline", 1), ("revision", 0)):
            savings = [t[key] - t["costs"][-1] for t in pending["trials"][6:]]
            self.assertEqual(sum(savings) - max(savings), expected)
        self.reject_edits(commands[:-5], rows, ":evolve:2:5:2,1,1,2:", [
            ":evolve:2:4:1,1,1,3:",
        ], **self.options)
        _, strategy = self.audit(commands)
        promoted = strategy["evolution"]
        self.assertEqual(promoted["status"], "active")
        self.assertEqual(promoted["trials"][:-1], pending["trials"])
        self.assertEqual(promoted["program"], pending["program"])

    def test_a_single_favorable_case_cannot_authorize_an_identical_tree(self):
        commands = self.monitored("pspppssspspspspsppspspsspspsps")
        rows, strategy = self.audit(commands)
        evolved = strategy["evolution"]
        self.assertEqual(evolved["status"], "provisional")
        # Both plans give p two extra votes. A forged approval changes
        # neither the actual weights nor any of the tree witnesses.
        self.assertEqual(evolved["weights"], [3, 1, 1, 1])
        self.reject_edits(commands, rows, ":evolve:0:5:3,1,1,1:", [
            ":evolve:0:4:3,1,1,1:",
        ], **self.options)

    def test_a_provisional_rule_can_retire_before_promotion(self):
        commands = self.monitored(self.provisional + "ps")[:-5]
        _, strategy = self.audit(commands)
        evolved = strategy["evolution"]
        self.assertEqual((evolved["status"], evolved["retired"]), ("retired", 250))
        self.assertEqual(evolved["weights"], strategy["revision"]["weights"])

    def test_first_monitor_loss_survives_a_later_win(self):
        commands = self.monitored("ppppppspsspssppssssppssppsspss")
        # Neither of the two later outcomes can modify a past trial
        # or the winner chosen before monitoring began.
        _, prior = self.audit(commands[:-10])
        frozen = prior["evolution"]
        self.assertEqual(frozen["status"], "active")
        rows, strategy = self.audit(commands)
        evolved = strategy["evolution"]
        for key in ("pilots", "chosen", "program", "fit"):
            self.assertEqual(evolved[key], frozen[key])
        self.assertEqual(evolved["trials"][:-2], frozen["trials"])
        self.assertEqual(evolved["retired"], 250)
        self.assertEqual([(t["costs"][-1], t["baseline"]) for t in evolved["trials"][-2:]],
                         [(3, 2), (1, 2)])
        self.reject_edits(commands, rows, ":evolve:0:3:3,1,1,1:", [
            ":evolve:0:4:3,1,1,1:",
        ], **self.options)

    def test_monitor_must_also_compare_the_cheaper_revision(self):
        commands = self.monitored("psspppsspspppppspsssspsspsspsp")
        rows, strategy = self.audit(commands)
        evolved = strategy["evolution"]
        self.assertEqual(evolved["retired"], 255)
        last = evolved["trials"][-1]
        self.assertEqual((last["costs"][-1], last["baseline"], last["revision"]), (2, 2, 1))
        self.reject_edits(commands, rows, ":evolve:0:3:2,1,1,2:", [
            ":evolve:0:4:3,1,1,1:",
        ], **self.options)

    def test_twenty_eight_episodes_require_evidence_even_without_a_child(self):
        commands = self.history("p" * 28)
        rows, strategy = self.audit(commands)
        self.assertEqual(strategy["evolution"]["status"], "none")
        block = ":evolve:" + rows[-1].split(":evolve:")[1].split(":revision:")[0]
        self.reject_edits(commands, rows, block, ["", block + block], **self.options)
        before, earlier = self.audit(commands[:-5])
        self.assertNotIn("evolution", earlier)
        self.reject_edits(commands[:-5], before, ":revision:", [block + ":revision:"],
                          **self.options)


if __name__ == "__main__":
    unittest.main(verbosity=2)
