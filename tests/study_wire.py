"""A study must identify all and only the subject's current final measurements."""

import unittest
from unittest.mock import patch

if __package__:
    from . import induction_wire
else:
    import induction_wire
from cj import engine


class StudyWire(unittest.TestCase):
    output = staticmethod(induction_wire.InductionWire.output)
    receive = staticmethod(induction_wire.InductionWire.receive)
    reject_edits = induction_wire.InductionWire.reject_edits

    history = [
        "teach z 10 100", "teach z 2 20", "teach z 2 20", "teach other 1 18",
        "teach z 3 9999", "correct 1 101", "correct 6 102", "withdraw 5",
        "catalog z v3", "trace z 2 20", "correct 10 22", "correct 11 23",
        "predict z 3", "recover", "teach z 2 21", "teach z 0 0",
        "teach z 999 9999", "predict other 2",
    ]
    observations = [[16, 0, 0], [2, 2, 20], [3, 2, 20], [15, 2, 21], [7, 10, 102], [17, 999, 9999]]

    def test_study_replays_every_receipt_and_keeps_duplicates(self):
        saved = engine.run(self.history)
        self.assertEqual(saved[-1]["subject"], "other")
        self.assertIn(12, saved[-2]["active"])  # final correction of a trace
        for native in (False, True):
            actual = engine.run(self.history, native=native, study="z")
            self.assertEqual(actual[:-1], saved)
            self.assertEqual(actual[-1], dict(subject="z", observations=self.observations))
        self.assertEqual(engine.run(self.history, study="other")[-1],
                         dict(subject="other", observations=[[4, 1, 18]]))

    def test_unknown_subject_and_absent_final_reports(self):
        for commands in ([], ["teach q 2 4"], ["teach z 2 4", "withdraw 1"],
                         ["catalog z v3", "trace z 2 4", "correct 2 5"]):
            with self.subTest(commands=commands):
                states = engine.run(commands, study="z")
                self.assertEqual(len(states), len(commands) + 2)
                self.assertEqual(states[-1], dict(subject="z", observations=[]))

    def test_full_journal_preserves_numeric_input_and_event_order(self):
        commands = [f"teach longname {999 - i % 128} 9999" for i in range(256)]
        actual = engine.run(commands, study="longname")[-1]
        expected = [[ref, 1000 - rank, 9999] for rank in range(128, 0, -1)
                    for ref in (rank, rank + 128)]
        self.assertEqual(actual, dict(subject="longname", observations=expected))

    def test_well_formed_substitutions_and_noncanonical_measurements(self):
        rows = self.output(self.history, "--focus", "z")
        encoded = "study|z|16,0,0/2,2,20/3,2,20/15,2,21/7,10,102/17,999,9999"
        self.assertEqual(rows[-1], encoded)
        # A complete observation list cannot excuse a forged focus point.
        other = self.output(self.history, "--query", "z 3")
        with self.assertRaises(ValueError):
            self.receive(self.history, rows[:-2] + [other[-1], encoded], study="z")
        edits = [
            "", "study|z|", encoded + "|", encoded + "/", encoded.replace("study|", "Study|"),
            encoded.replace("|z|", "|other|"), encoded.replace("/3,2,20", ""),
            encoded.replace("2,2,20/3,2,20", "3,2,20/2,2,20"),  # tied inputs use ID order
            encoded.replace("15,2,21/7,10,102", "7,10,102/15,2,21"),
            encoded.replace("3,2,20", "2,2,20"), encoded.replace("16,0,0", "16,0,00"),
            encoded.replace("7,10,102", "6,10,101"),  # superseded correction
            encoded.replace("7,10,102", "1,10,100"),  # superseded original
            encoded.replace("15,2,21", "12,2,23"),   # live corrected trace
            encoded.replace("15,2,21", "15,2,20"),   # suppressed disagreement
            encoded.replace("17,999,9999", "17,998,9999"),
            encoded.replace("17,999,9999", "17,999,10000"),
            encoded.replace("/2,2,20", "/4,1,18/2,2,20"),  # another subject
            encoded.replace("/7,10,102", "/5,3,9999/7,10,102"),  # withdrawn
        ]
        self.reject_edits(self.history, rows, encoded, edits, study="z")
        for bad in (rows[:-1], rows + rows[-1:], [rows[0], rows[4], *rows[2:]]):
            with self.assertRaises(ValueError):
                self.receive(self.history, bad, study="z")
        # A matching out-of-range journal entry cannot authorize a value
        # outside the numeric observation domain.
        forged = self.history[:-2] + ["teach z 999 10000", self.history[-1]]
        with self.assertRaises(ValueError):
            self.receive(forged, rows[:-1] + [encoded.replace("999,9999", "999,10000")], study="z")

    def test_backend_disagreement_invalidates_the_entire_read(self):
        rows = self.output(self.history, "--focus", "z")
        expected = ("\n".join(rows) + "\n").encode("ascii")
        other = expected.replace(b"7,10,102", b"7,10,101")
        with patch.object(engine, "_native", return_value="unused"), \
                patch.object(engine, "_execute", side_effect=[expected, other]), \
                self.assertRaisesRegex(ValueError, "disagree"):
            engine.run(self.history, study="z")

    def test_only_a_single_numeric_name_and_no_combined_queries(self):
        with patch.object(engine, "_execute") as execute:
            for name in (False, 0, [], "", "cube", "z/a", "UPPER", "a0", "longername", "z\n", "z 0"):
                with self.subTest(name=name), self.assertRaises(ValueError):
                    engine.run(self.history, study=name)
            for other in (dict(view=0), dict(query="z 1"), dict(preview=13),
                          dict(probe=(13, 2)), dict(audit=True), dict(view=13, audit=True)):
                with self.subTest(other=other), self.assertRaises(ValueError):
                    engine.run(self.history, study="z", **other)
            execute.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
