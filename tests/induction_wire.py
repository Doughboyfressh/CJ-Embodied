"""Check the identity, evidence and permissions of induced programs on replay."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cj import engine
if __package__:
    from . import discovery_wire
else:
    import discovery_wire


class InductionWire(unittest.TestCase):
    # Both targets return the same edited transcript. Consensus cannot
    # replace the checks that tie each result to its question and sources.
    output = staticmethod(discovery_wire.DiscoveryWire.output)
    receive = staticmethod(discovery_wire.DiscoveryWire.receive)

    def reject_edits(self, commands, rows, old, edits, **options):
        self.assertEqual(rows[-1].count(old), 1, rows[-1])
        for edit in edits:
            bad = rows[-1].replace(old, edit)
            self.assertNotEqual(bad, rows[-1])
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                self.receive(commands, rows[:-1] + [bad], **options)

    @staticmethod
    def library(count):
        # Distinct outputs make it unambiguous which saved lesson explains
        # each reading at the same input. Lesson IDs are 4, 8, 12, ...
        commands = []
        for i, name in enumerate("abc"[:count], 1):
            commands.extend([f"teach {name} 0 {10*i}", f"teach {name} 1 {10*i + 1}",
                             f"predict {name} 3", f"learn {4*i - 1}"])
        return commands

    def test_cut_intervals_and_outputs_belong_to_the_evidence(self):
        commands = self.library(3) + [
            "catalog z v3", "scope z induce", "teach z 1 11", "teach z 2 12",
            "teach z 4 24", "teach z 5 25", "teach z 6 16", "teach z 7 17",
            "predict z 3",
        ]
        rows = self.output(commands, "--view", "21", "--audit")
        options = dict(view=21, audit=True)
        state, audit = self.receive(commands, rows, **options)[-2:]
        self.assertEqual(state["verdict"], "disputed")
        self.assertEqual(state["stages"], [
            dict(name="z", input=3, scope=[4, 8, 12], binding=14, expired=[],
                 rules=[], pairs=[], routes=[
                     dict(lessons=[4, 8, 4], cuts=[[2, 3], [5, 5]],
                          thin=[False] * 3, outputs=[13, 23])])])
        self.assertEqual(audit["challenge"], dict(name="z", input=3, outputs=[13, 23]))
        self.reject_edits(commands, rows, "z:3:13:23", [
            "z:2:13:23", "z:3:13:13", "z:3:13:24", "z:3:13:23:first", "z:3:fill", "b:3:13:23",
        ], **options)
        # At the very first endpoint, b and c already have different
        # observed values for x=1 even though both were learned at x=3.
        self.reject_edits(commands[:15], rows[:16], "4..1.11", ["8..1.11", "12..1.11"])
        # Change the first appearance of this evidence revision. The cuts
        # must match the edges of the observed groups, including both ends.
        self.reject_edits(commands[:-1], rows[:21], "4,8,4.2,3,5,5.0,0,0.17", [
            "4,8,4.2,2,5,5.0,0,0.17", "4,8,4.1,3,5,5.1,0,0.17",
            "4,8,4.2,3,3,5.0,0,0.17", "4,8,4.2,3,5,4.0,0,0.17",
            "4,8,4.2,3,5,5.0,1,0.17", "4,8,4.2,3,5,5.0,0,2.17",
            "4,8,8.2,3,5,5.0,0,0.17", "4,9,4.2,3,5,5.0,0,0.17",
        ])
        # At x=3 each candidate output is known from the original lesson,
        # even though z has no observation there and the verdict is unchanged.
        self.reject_edits(commands, rows[:22], ".13,23", [
            ".13", ".13,23,13", ".013,23", ".23,13", ".13,24", ".13,13", ".13,",
        ])
        for command in ("teach z 7 27", "trace z 7 17"):
            with self.subTest(command=command), self.assertRaises(ValueError):
                self.receive(commands[:19] + [command], rows[:21])

    def test_hidden_switch_check_uses_the_supported_gap_and_known_rival(self):
        # Duplicating 15 does not qualify the larger gap (9, 15).
        # The two eligible gaps tie, so test the earlier one at x=3.
        commands = self.library(3) + ["catalog z v3", "scope z induce"]
        commands += [f"teach z {x} {x + 10}" for x in (9, 15, 1, 5, 15, 0)]
        commands.append("predict z 3")
        rows = self.output(commands, "--view", "21", "--audit")
        state, audit = self.receive(commands, rows, view=21, audit=True)[-2:]
        self.assertTrue(state["learn"] and state["act"])
        self.assertEqual(audit["challenge"], dict(name="z", input=3, outputs=[13, 23],
                                                  kind="check", rival=8))
        self.reject_edits(commands, rows, "z:3:13:23:check:8", [
            "z:2:12:22:check:8", "z:7:17:27:check:8", "z:12:22:32:check:8",
            "z:3:13:23:check:4", "z:3:13:23:check:9", "z:3:13:23:check:08",
            "z:3:14:23:check:8", "z:3:13:24:check:8", "z:3:13:23:check:12",
            "z:3:13:33:check:12", "z:3:23:13:check:8", "z:3:13:23:check", "z:3:13:23",
        ], view=21, audit=True)

    def test_interior_check_skips_agreement_before_testing_another_gap(self):
        # a is constant. The cycle b agrees at 2 and 3. In (1, 6) try
        # 4 after 3. In (1, 4) no point separates them, so move to (4, 7).
        base = [
            "teach a 0 10", "teach a 1 10", "predict a 9", "learn 3",
            "catalog b v4", "teach b 0 20", "teach b 1 20", "teach b 2 10",
            "teach b 3 10", "predict b 9", "learn 10",
        ]
        for points, x in [((0, 1, 6, 7), 4), ((0, 1, 4, 7, 8), 5)]:
            commands = base + [f"predict b {x}", "catalog z v3", "scope z induce"]
            commands += [f"teach z {i} 10" for i in points] + [f"predict z {x}"]
            n = len(commands)
            rows = self.output(commands, "--view", str(n), "--audit")
            audit = self.receive(commands, rows, view=n, audit=True)[-1]
            self.assertEqual(audit["challenge"], dict(name="z", input=x, outputs=[10, 20],
                                                      kind="check", rival=11))
            # The separate prediction of b(x) makes both values known.
            self.reject_edits(commands, rows, f"z:{x}:10:20:check:11", [
                "z:3:10:20:check:11", f"z:{x}:10:21:check:11", f"z:{x+1}:10:20:check:11",
            ], view=n, audit=True)

    def test_agreement_does_not_authorize_a_tie_gap_or_singleton(self):
        base = self.library(2) + ["catalog z v3", "scope z induce", "teach z 1 11"]
        aliases = base.copy()
        aliases[4:6] = ["teach b 0 10", "teach b 1 11"]
        for case, commands in [
            ("tie", aliases + ["teach z 2 12"]),
            ("gap", base + ["teach z 2 12", "teach z 4 24", "teach z 5 25"]),
            ("singleton", base + ["teach z 2 22", "teach z 3 23"]),
        ]:
            commands = commands + ["predict z 0"]
            rows = self.output(commands)
            state = self.receive(commands, rows)[-1]
            with self.subTest(case=case):
                self.assertEqual(state["value"], 10)
                self.assertFalse(state["act"] or state["learn"])
                self.reject_edits(commands, rows, "|1|0|0|0|0|", [
                    "|1|1|1|0|0|", "|1|1|0|0|0|", "|1|0|1|0|0|",
                ])
                self.reject_edits(commands, rows, "|0|10|", ["|0|11|"])
                if case == "tie":
                    routes = rows[-1].split(":")[-1].split("/")
                    self.assertCountEqual(routes, ["4..0.10", "8..0.10"])
                    self.reject_edits(commands, rows, "/".join(routes), [
                        "/".join(reversed(routes)), "4..0.10/4..0.10",
                        "4..0.10/4,8.1,1.1,1.10", "4..0.10/8..0.11",
                    ])
                if case == "singleton":
                    rows = self.output(commands, "--view", "14", "--audit")
                    audit = self.receive(commands, rows, view=14, audit=True)[-1]
                    self.assertEqual(audit["challenge"], dict(name="z", input=0, kind="fill"))
                    self.reject_edits(commands, rows, "z:0:fill", [
                        "z:1:fill", "z:4:fill", "z:0:10:20",
                    ], view=14, audit=True)

    def test_omission_changes_distinct_support_and_keeps_unused_rivals(self):
        commands = self.library(3) + [
            "catalog z v3", "scope z induce", "teach z 1 11", "teach z 2 12",
            "teach z 3 23", "teach z 4 24", "teach z 4 24", "predict z 5",
        ]
        rows = self.output(commands, "--probe", "20", "17")
        options = dict(probe=(20, 17))
        current, without = self.receive(commands, rows, **options)[-2:]
        self.assertTrue(current["learn"] and current["act"])
        self.assertEqual(without["value"], 25)
        self.assertFalse(without["learn"] or without["act"])
        self.reject_edits(commands, rows, "4,8.2,3.0,1.25", [
            "4,8.2,3.0,0.25", "4,8.2,2.0,1.25", "4,8.2,3.1,0.25",
        ], **options)
        self.reject_edits(commands, rows, "|15,16,18,19|", [
            "|15,16,17,18,19|", "|15,16,18|", "|15,16,17,19|",
        ], **options)
        # Both receipts still select the immutable b(5).
        forged = rows[-1].replace("|25|", "|26|").replace(".25", ".26")
        engine._proof(forged, len(commands))
        self.reject_edits(commands, rows, rows[-1], [forged], **options)
        # Omitting a report from c must expire the pool, even though only
        # a and b occur in the unique winning program.
        rows = self.output(commands, "--probe", "20", "9")
        options = dict(probe=(20, 9))
        without = self.receive(commands, rows, **options)[-1]
        self.assertEqual(without["verdict"], "expired")
        self.assertEqual(without["stages"][0]["expired"], [12])
        self.reject_edits(commands, rows, ":14:12:", [
            ":14:4:", ":14:8,12:", ":14::", ":14:12", ":14:12:4,8.2,2.0,0.25",
        ], **options)
        with self.assertRaises(ValueError):
            self.receive(commands, rows[:-1] + [rows[-2]], **options)

    def test_same_handles_do_not_make_bindings_interchangeable(self):
        prefix = self.library(3) + ["learn 3", "catalog z v3"]  # a has handles 4 and 13
        commands = prefix + ["scope z induce", "teach z 1 11", "teach z 2 12",
                             "predict z 5", "learn 18", "plan 18", "scope z induce"]
        rows = self.output(commands, "--query", "@18")
        state = self.receive(commands, rows, query="@18")[-1]
        self.assertEqual(state["value"], 15)
        self.assertEqual(state["stages"][0]["binding"], 21)
        self.reject_edits(commands[:15], rows[:16], ":4,8,12::15::", [
            ":8,12,13::15::", ":4,8,12,13::15::", ":4,8::15::", ":4,8,12::15:",
        ])
        with self.assertRaises(ValueError):
            self.receive(prefix + ["scope z saved"], rows[:16])
        for op in ("renew 18", "apply 19", "execute 20", "act 18", "learn 18"):
            with self.subTest(op=op), self.assertRaises(ValueError):
                self.receive(commands + [op], rows)

    def test_regaining_a_route_cannot_erase_a_loss(self):
        commands = self.library(2) + [
            "catalog z v3", "scope z induce", "teach z 1 11", "teach z 2 12",
            "teach z 3 23", "teach z 4 24", "predict z 5",  # 15
            "withdraw 12", "teach z 2 12",
        ]
        rows = self.output(commands, "--view", "15", "--audit")
        options = dict(view=15, audit=True)
        proofs = self.receive(commands, rows, **options)
        self.assertEqual(proofs[15]["stages"], proofs[-2]["stages"])
        self.assertEqual(proofs[-1]["lost"], dict(answer=16, lesson=16))
        self.reject_edits(commands, rows, "0|0|0|16|16|", [
            "1|1|0|0|0|", "1|0|0|0|16|", "0|0|0|17|17|",
        ], **options)
        self.reject_edits(commands, rows, "|11,13,14,17|11,13,14,17|", [
            "|11,13,14|11,13,14,17|", "|11,13,14,17|11,13,14|",
        ], **options)
        with self.assertRaises(ValueError):
            self.receive(commands + ["renew 15"], rows[:-2])

    def test_range_inside_a_conditional_stops_the_surrounding_procedure(self):
        # c(x) = b(a(x)), z selects a up to 1 and c thereafter. z(500)
        # cannot finish because c's internal step would call b with 1000.
        prefix = [
            "teach a 0 0", "teach a 1 2", "predict a 3", "learn 3",
            "teach b 0 1", "teach b 1 4", "predict b 3", "learn 7",
            "catalog c v3", "scope c 4 8", "teach c 1 7", "trace c 1 2",
            "predict c 2", "learn 13",
            "catalog z v3", "scope z induce", "teach z 0 0", "teach z 1 2",
            "teach z 2 13", "teach z 3 19", "predict z 5", "learn 21",
        ]
        for extra, query, record, invalid in [
            ([], "z 500", "4,14.1,1.0,0.", ["4,14.1,1.0,0.1000", "4,14.1,1.0,0.,"]),
            (["scope w 4 22", "teach w 1 4", "trace w 1 2"], "w 500", "22,4,,",
             ["22,4,500,", "22,4,,1", "22,4,,,1000"]),
            (["scope w 4 22", "teach w 1 13", "trace w 1 2"], "w 250", "4,22,500,",
             ["4,22,,", "4,22,500,,500,", "4,22,500,1000"]),
            (["scope w 14 22", "teach w 1 43", "trace w 1 7"], "w 84", "14,22,505,,168,505,",
             ["14,22,505,,168,505", "14,22,505,,168,,", "14,22,505,,168,505,,"]),
        ]:
            with self.subTest(query=query):
                commands = prefix + (["catalog w v3"] + extra if extra else [])
                rows = self.output(commands, "--query", query)
                state = self.receive(commands, rows, query=query)[-1]
                self.assertEqual(state["verdict"], "range")
                self.assertFalse(state["answer"] or state["act"] or state["learn"])
                self.reject_edits(commands, rows, record, invalid, query=query)


if __name__ == "__main__":
    unittest.main(verbosity=2)
