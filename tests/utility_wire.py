"""Verify the signed savings, deployment decision and actual question tree."""

import unittest

if __package__:
    from . import evolution_trials, revision_wire
else:
    import evolution_trials
    import revision_wire


class UtilityWire(unittest.TestCase):
    output = staticmethod(revision_wire.RevisionWire.output)
    receive = staticmethod(revision_wire.RevisionWire.receive)
    reject_edits = revision_wire.RevisionWire.reject_edits
    history = "sssrqpqqsprspsspppspqprprpspsqsr"
    model = "1,2,3,3,1,3,3,3,5,-2,3,3,-3,-90,225,225,-441,135"

    def audit(self, labels, omit_last=False):
        commands, _, _, _ = evolution_trials.prepare(labels, ask_first=True)
        view = commands.index("predict w 2") + 1
        if omit_last:
            commands = commands[:-4]  # one solved subject, keeping all scopes frozen
        rows = self.output(commands, "--view", str(view), "--audit")
        state, audit = self.receive(commands, rows, view=view, audit=True)[-2:]
        self.assertFalse(state["learn"] or state["act"])

        def reject(old, edits):
            self.reject_edits(commands, rows, old, edits, view=view, audit=True)

        return audit["strategy"], rows[-1].split("|")[-1], reject

    def test_signed_interpolation_and_exact_root_override(self):
        strategy, wire, reject = self.audit(self.history)
        report = strategy["utility"]
        self.assertEqual(report["status"], "active")
        self.assertEqual((report["context"], report["score"], report["input"]), ([0, 1], 135, 1))
        self.assertEqual(report["program"], dict(
            probes=[dict(lag=1, input=2), dict(lag=3, input=3)], alternative=1,
            counts=[3, 3, 3, 5], savings=[-2, 3, 3, -3],
            coefficients=[-90, 225, 225, -441], denominator=135))
        block = ":utility:4:1,1,1,1:" + self.model + ",1"
        reject(block, [
            "", block + block, block + ",1", block.replace(":4:", ":04:"),
            block.replace(":1,1,1,1:", ":3,1,1,1:"), block[:-1] + "2",
            block.replace("1,2,3,3,1,", "0,2,3,3,1,"),  # use the hidden outcome
            block.replace("1,2,3,3,1,", "1,2,3,3,2,"),  # uniform as its own alternative
            block.replace("3,3,3,5,", "3,3,4,4,"), block.replace("-2,3,3,-3", "-2,3,3,-2"),
            block.replace("-90,", "-090,"), block.replace("-441,", "-440,"),
            # Identical predictions, but the denominator must be the product of the counts.
            block.replace("-90,225,225,-441,135", "-10,25,25,-49,15"),
        ])
        # The schedule fixture uses answers 28 and 13. A forced root
        # may override the uniform choice only at the top.
        # Asking 3 instead of 2 on q,r,s ties cost and depth but loses the input tie.
        reject("14,2,28,13,13/2/12,3,28,13/4/8", [
            "14,3,28,28,13/6,2,28,13/2/4/8",
        ])
        forced = "15,1,28,13,13,13/1/14,2,28,13,13/2/12,3,28,13/4/8"
        uniform = "15,2,28,28,13,13/3,1,28,13/1/2/12,3,28,13/4/8"
        reject(wire, [wire.replace("w:1:28:13:search:9:3:", "w:2:28:13:search:8:2:")
                      .replace(forced, uniform)])

    def test_sign_error_rejects_even_a_cheaper_validation(self):
        prior, _, _ = self.audit(self.history[:28])
        strategy, _, reject = self.audit(self.history[:24] + "pprp")
        accepted, failed = prior["utility"], strategy["utility"]
        # Changing only validation cannot affect fitted coefficients or check paths.
        self.assertEqual((accepted["status"], failed["status"]), ("active", "rejected"))
        self.assertEqual(accepted["program"], failed["program"])
        self.assertEqual(accepted["trials"][:6], failed["trials"][:6])
        validation = failed["trials"][6:]
        self.assertEqual([sum(t[k] for t in validation) for k in ("cost", "uniform", "baseline")],
                         [7, 8, 9])
        self.assertGreater(validation[0]["gain"], 0)
        self.assertLess(validation[0]["score"], 0)
        reject(":utility:2:1,1,1,1:", [":utility:4:1,1,1,1:"])

    def test_missed_opportunity_retires_even_without_extra_questions(self):
        strategy, _, reject = self.audit(self.history[:28] + "pq")
        report = strategy["utility"]
        first = report["trials"][-2]
        self.assertEqual((first["baseline"], first["uniform"], first["cost"]), (2, 2, 2))
        self.assertEqual((first["gain"], first["score"]), (1, -81))
        self.assertEqual(report["retired"], first["lesson"])
        # Today's input and weights fit either status. The earlier sign error decides.
        reject(":utility:3:1,1,1,1:", [":utility:4:1,1,1,1:"])

    def test_matching_fit_statistics_do_not_allow_a_different_probe(self):
        strategy, _, reject = self.audit("sspppsprrpspsspppsprqqspsqss")
        self.assertEqual(strategy["utility"]["status"], "outscored")
        # No q in the fit prefix, so probes 1 and 2 agree there. Later
        # q outcomes must not decide which probe to use in that tie.
        reject(":utility:1:1,1,1,1:1,1,3,3,1,", [":utility:1:1,1,1,1:1,2,3,3,1,"])

    def test_superficially_coherent_cells_can_lack_support(self):
        for labels, program in [
            # The mean in cell 00 is negative, but one gain was positive.
            ("sssrppqqsprspsspppspqprprpsp", "1,2,3,3,1,3,3,3,5,-1,3,3,-3,-45,180,180,-396,135,2"),
            # Cell 00 has three samples but all its gains are zero.
            ("rqsrrqrqpssrqqqqppspqprprpsp", "1,2,3,2,1,3,3,4,4,0,-3,-2,3,0,-72,-144,324,144,1"),
            # Cell 11 has only one sample.
            ("rpqqqpqsrqqqppqprrspqprprpsp", "2,1,3,1,1,7,3,3,1,3,-2,-2,1,27,-69,-69,174,63,2"),
            # Both coefficients matter numerically, but only B affects the route.
            ("sprrsrqpppsssprqsqspqprprpsp", "1,2,3,2,3,5,3,3,3,-4,3,-1,2,-108,63,243,-108,135,3"),
        ]:
            with self.subTest(labels=labels):
                strategy, _, reject = self.audit(labels)
                report = strategy["utility"]
                self.assertIsNone(report["program"])
                self.assertEqual(report["trials"], [])
                weights = ",".join(map(str, report["weights"]))
                reject(f":utility:0:{weights}:-", [f":utility:1:{weights}:" + program])

    def test_existing_active_revision_precedes_utility(self):
        strategy, _, reject = self.audit("sssrqpqqsprspsspppspssqppqqq")
        self.assertEqual(strategy["revision"]["status"], "active")
        self.assertEqual(strategy["utility"]["status"], "superseded")
        self.assertEqual(strategy["utility"]["weights"], strategy["evolution"]["weights"])
        reject(":utility:5:3,1,1,1:", [":utility:4:1,1,1,1:", ":utility:4:3,1,1,1:"])

    def test_first_eligible_case_and_next_block_use_fresh_windows(self):
        labels = self.history[:28]
        before, _, reject = self.audit(labels, omit_last=True)
        self.assertNotIn("utility", before)
        claim = ":utility:4:1,1,1,1:" + self.model + ",2"
        reject(":revision:", [claim + ":revision:"])
        shifted = "pqrs" * 2 + labels
        old, _, _ = self.audit(shifted, omit_last=True)
        self.assertIsNone(old["utility"]["program"])
        fresh, _, reject = self.audit(shifted)
        self.assertEqual(fresh["utility"]["status"], "active")
        reject(claim, [":utility:0:1,1,1,1:-"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
