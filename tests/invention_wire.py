"""Reject invented operators detached from their observations or source lessons."""

import unittest

if __package__:
    from . import induction_wire
else:
    import induction_wire


class InventionWire(unittest.TestCase):
    # Each mutation is returned by both backends. The host must still
    # reject invalid receipts, including the first one at a new revision.
    output = staticmethod(induction_wire.InductionWire.output)
    receive = staticmethod(induction_wire.InductionWire.receive)
    reject_edits = induction_wire.InductionWire.reject_edits
    base = induction_wire.InductionWire.library(3) + ["catalog z v3", "scope z invent"]

    def test_empty_search_is_bound_to_its_mode_and_scope(self):
        rows = self.output(self.base)
        stage, = self.receive(self.base, rows)[-1]["stages"]
        self.assertEqual(stage, dict(name="z", input=0, scope=[4, 8, 12], binding=14,
                                     expired=[], rules=[], pairs=[], operators=[]))
        for mode in ("saved", "induce", "4 8 12"):
            alternative = self.base[:-1] + [f"scope z {mode}"]
            wrong_mode = self.output(alternative)
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                self.receive(alternative, rows)
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                self.receive(self.base, wrong_mode)

    def test_exceptions_must_be_witnessed_and_cannot_hide_a_hole(self):
        # The repeated observation at 3 cannot supply the missing input 2.
        commands = self.base + ["teach z 0 10", "teach z 1 11", "teach z 3 23",
                                "teach z 3 23", "predict z 3"]
        rows = self.output(commands, "--view", "19", "--audit")
        options = dict(view=19, audit=True)
        current, audit = self.receive(commands, rows, **options)[-2:]
        self.assertEqual(current["value"], 23)
        self.assertFalse(current["act"] or current["learn"])
        self.assertEqual(audit["challenge"], dict(name="z", input=2, kind="fill"))
        self.reject_edits(commands, rows, "z:2:fill", [
            "z:3:fill", "z:0:fill", "z:02:fill", "z:2:12:22", "z:2:12:22:check:8",
        ], **options)
        # Mutate the first receipt with an exception. The source lessons
        # make distinct, known claims at x=0, x=1 and x=3.
        op = "4,8..0.3.0.8.23"
        self.reject_edits(commands[:17], rows[:18], op, [
            "4,8..0.3.0.4.23", "4,12..0.3.0.12.23", "4,4..0.3.0.4.23",
            "4,8..0.0,3.0.8.23", "4,8..0.2,3.0.8.23", "4,8..0.3,3.0.8.23",
            "4,8..0.03.0.8.23", "4,8..2.3.0.8.23", "4,8.12.2.3.0.8.23",
            "8,4..0.0,1.0.8.23",  # reversing roles would use fewer exceptions
            "4,8..0.3.0.8.", "4,8..0.3.0.8.24", op + "/" + op,
        ])
        forged = rows[17].replace(op, "4,8..0.3.1.8.23").replace("|1|0|0|0|0|", "|1|1|1|0|0|")
        with self.assertRaises(ValueError):
            self.receive(commands[:17], rows[:17] + [forged])

        # At an intersection both skills fit, so assigning the input to
        # an exception would fabricate a mismatch with the default.
        crossing = self.base.copy()
        crossing[4:6] = ["teach b 0 10", "teach b 1 12"]
        crossing.extend(["teach z 0 10", "teach z 1 11", "teach z 2 12"])
        rows = self.output(crossing)
        self.receive(crossing, rows)
        self.reject_edits(crossing, rows, "4..0..1.4.12", ["4,8..0.0.1.4.12"])

    def test_tied_defaults_and_separating_measurement(self):
        commands = self.base + ["predict a 2", "predict b 2", "teach z 0 10",
                                "teach z 1 21", "predict z 0"]
        rows = self.output(commands, "--view", "19", "--audit")
        options = dict(view=19, audit=True)
        current, audit = self.receive(commands, rows, **options)[-2:]
        self.assertTrue(current["answer"])
        self.assertFalse(current["act"] or current["learn"])
        self.assertCountEqual(audit["challenge"]["outputs"], [12, 22])
        trial = rows[-1].split("|")[-1]
        self.reject_edits(commands, rows, trial, [
            "z:1:11:21", "z:2:12:32", "z:2:fill", "z:2:12:22:first",
        ], **options)
        operators = rows[18].split(":")[-1]
        first, second = operators.split("/")
        self.reject_edits(commands[:18], rows[:19], operators, [
            first + "/" + first, second + "/" + second, first + "/4..0..0.4.10",
        ])

    def test_dropping_a_tied_program_cannot_authorize_learning(self):
        # Each survivor has enough support in isolation. Deleting its rival
        # and promoting it must fail even in the first receipt of this revision.
        aliases = self.base.copy()
        aliases[4:6] = ["teach b 0 10", "teach b 1 11"]  # a and b agree
        alternates = self.base.copy()
        alternates[8:10] = ["teach c 0 20", "teach c 1 21"]  # b and c agree
        initial = ["teach z 0 10", "teach z 1 11"]
        for commands in [
            aliases + initial,
            alternates + initial + ["teach z 2 12", "teach z 3 23"],
            self.base + initial + ["teach z 2 22", "teach z 3 23"],  # complementary defaults
            # p and q select the same branch on the sampled inputs but differ at 1.
            self.predicates() + ["catalog t v3", "scope t invent", "teach t 0 30",
                                 "teach t 3 43", "teach t 4 34"],
        ]:
            rows = self.output(commands)
            proof = self.receive(commands, rows)[-1]
            operators = proof["stages"][0]["operators"]
            self.assertFalse(proof["act"] or proof["learn"])
            self.assertTrue(all(op["ready"] for op in operators))
            fields, alternatives = rows[-1].rsplit(":", 1)
            self.assertEqual(len(alternatives.split("/")), 2)
            for keep in alternatives.split("/"):
                forged = fields.replace("|1|0|0|0|0|", "|1|1|1|0|0|") + ":" + keep
                with self.subTest(operator=keep), self.assertRaises(ValueError):
                    self.receive(commands, rows[:-1] + [forged])

    def test_pair_cannot_report_the_unselected_branch_as_its_intermediate(self):
        commands = self.base + [
            "teach z 0 10", "teach z 1 11", "teach z 2 22", "predict z 0", "learn 18",
            "catalog h v3", "scope h 12 19", "teach h 0 40", "trace h 0 10", "predict h 3",
        ]
        rows = self.output(commands)
        state = self.receive(commands, rows)[-1]
        self.assertEqual(state["stages"][0]["pairs"], [
            dict(first=19, second=12, intermediate=13, value=43)])
        # z was never asked about 3. Its selected branch a already gave
        # 13 there. Substitute b(3) and change the end result to match.
        forged = rows[-1].replace("|43|", "|53|").replace("19,12,13,43", "19,12,23,53")
        with self.assertRaises(ValueError):
            self.receive(commands, rows[:-1] + [forged])

    def test_restoring_a_selector_does_not_restore_old_permissions(self):
        commands = self.base + ["teach z 0 10", "teach z 1 11", "teach z 2 22",
                                "predict z 0", "correct 17 12", "correct 19 22"]
        # Both revisions agree on z(0), but the first loses the exception.
        rows = self.output(commands, "--view", "18", "--audit")
        options = dict(view=18, audit=True)
        proofs = self.receive(commands, rows, **options)
        self.assertEqual(proofs[18]["stages"], proofs[-2]["stages"])
        self.assertEqual(proofs[-1]["lost"], dict(answer=19, lesson=19))
        self.reject_edits(commands, rows, "0|0|0|19|19|", [
            "1|1|0|0|0|", "1|0|0|0|19|", "0|0|0|20|20|",
        ], **options)
        with self.assertRaises(ValueError):
            self.receive(commands + ["renew 18"], rows[:-2])

    @staticmethod
    def scalars():
        # Scalars a, b, c, d return x+10, x+20, x+30, x+40 respectively.
        return induction_wire.InductionWire.library(3) + [
            "teach d 0 40", "teach d 1 41", "predict d 3", "learn 15"]

    @classmethod
    def predicates(cls):
        commands = cls.scalars()
        for name, exceptions in (("p", {2, 3, 6, 7}), ("q", {1, 3, 5, 7})):
            commands += [f"catalog {name} v3", f"scope {name} invent"]
            commands += [f"teach {name} {x} {x + (20 if x in exceptions else 10)}"
                         for x in range(9)]
            commands += [f"predict {name} 3", f"learn {len(commands) + 1}"]
        return commands  # lessons p=29, q=42

    def test_guarded_transfer_requires_the_unseen_joint_state(self):
        # Freeze both searches before learning either predicate. Only at
        # x=3 do p and q both select their alternate branch.
        commands = self.scalars() + ["catalog p v3", "scope p invent2",
                                     "catalog q v3", "scope q invent2"]
        for name, exceptions in (("p", {2, 3}), ("q", {1, 3})):
            commands += [f"teach {name} {x} {x + (20 if x in exceptions else 10)}"
                         for x in range(5)]
            commands += [f"predict {name} 3", f"learn {len(commands) + 1}"]
        commands += ["catalog w v3", "scope w invent2", "teach w 0 30", "teach w 1 31",
                     "teach w 2 42", "predict w 3"]
        rows = self.output(commands, "--view", "40", "--audit")
        options = dict(view=40, audit=True)
        state, audit = self.receive(commands, rows, **options)[-2:]
        self.assertEqual(state["value"], 43)
        self.assertFalse(state["act"] or state["learn"])
        self.assertEqual(audit["challenge"], dict(name="w", input=3, kind="fill"))
        self.reject_edits(commands, rows, "w:3:fill", ["", "w:4:fill", "w:3:33:43"], **options)

        # The legacy decision has consistent ready, act and learn flags.
        # Substituting it at the first guarded receipt must still fail.
        legacy = commands[:35] + ["scope w invent"] + commands[36:39]
        old = self.output(legacy)
        self.assertTrue(self.receive(legacy, old)[-1]["learn"])
        self.assertEqual(old[:-1], rows[:39])
        with self.assertRaises(ValueError):
            self.receive(commands[:39], old)

    def relation(self):
        return self.predicates() + [
            "catalog r v3", "scope r invent", "teach r 0 30", "teach r 1 41",
            "teach r 2 42", "teach r 3 33", "predict r 5",
        ]

    def test_relation_needs_two_predicates_and_four_observed_buckets(self):
        commands = self.relation()
        rows = self.output(commands)
        current = self.receive(commands, rows)[-1]
        self.assertEqual(current["stages"][0]["operators"], [
            dict(branches=[12, 16], tests=[29, 42], table=6, exceptions=[],
                 ready=True, selected=16, output=45)])
        # A matching output and a well-formed table do not prove that
        # these particular predicate lessons or all four cells were used.
        op = "12,16.29,42.6..1.12.33"
        self.reject_edits(commands[:48], rows[:49], op, [
            "12,16.42,29.6..1.12.33", "12,16.29,29.6..1.12.33",
            "12,16.4,42.6..1.12.33", "12,16.29,41.6..1.12.33",
            "12,16.29,42.6.3.1.12.33", "12,16.29,42.14..1.12.33",
            "12,16.29,42.8..1.12.33", "12,16.29,42.10..1.12.33",
            "12,16.29,42.06..1.12.33", "12,16.29.6..1.12.33",
        ])
        # Before the last observation bucket 11 was still missing. Keep
        # every other field including the observation list and input.
        early = rows[47].rsplit(":", 1)[0] + ":12,16.29,42.6..1.16.42"
        with self.assertRaises(ValueError):
            self.receive(commands[:47], rows[:47] + [early])

    def test_reused_relation_keeps_its_selection_and_dependencies(self):
        commands = self.relation() + [
            "learn 49", "catalog s v3", "scope s invent", "teach s 0 40",
            "teach s 1 31", "teach s 2 32", "teach s 3 43", "predict s 5",
        ]
        rows = self.output(commands, "--probe", "57", "19")
        options = dict(probe=(57, 19))
        current, without = self.receive(commands, rows, **options)[-2:]
        self.assertEqual(current["value"], 35)
        self.assertEqual(current["stages"][0]["operators"], [
            dict(branches=[16, 12], tests=[50], table=2, exceptions=[],
                 ready=True, selected=12, output=35)])
        self.reject_edits(commands, rows[:58], "16,12.50.2..1.12.35", [
            "16,12.50.2..1.16.35", "16,12.50.4..1.12.35", "16,12.42.2..1.12.35",
        ])
        # Omitting a measurement of p also retires q and r because both
        # compared that lesson. The probe cannot drop only one dependency.
        self.assertEqual(without["stages"][0]["expired"], [29, 42, 50])
        self.reject_edits(commands, rows, ":52:29,42,50::", [
            ":52:29,50::", ":52:29,42::", ":52:50::", ":52:4,29,42,50::",
        ], **options)
        with self.assertRaises(ValueError):
            self.receive(commands, rows[:-1] + [rows[-2]], **options)


if __name__ == "__main__":
    unittest.main(verbosity=2)
