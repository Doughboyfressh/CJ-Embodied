"""Challenge recursive lesson receipts, including identical errors on both targets."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cj import engine
if __package__:
    from . import discovery_wire
else:
    import discovery_wire


class RecursiveWire(unittest.TestCase):
    # Capture a real transcript, then return its altered bytes from BOTH
    # backends. Agreement alone must never grant extra authority.
    output = staticmethod(discovery_wire.DiscoveryWire.output)
    receive = staticmethod(discovery_wire.DiscoveryWire.receive)

    base = [
        "teach scale 0 1", "teach scale 1 3", "predict scale 3", "learn 3",  # 4
        "catalog square v2", "teach square 0 0", "teach square 1 1",
        "teach square 2 4", "predict square 3", "learn 9",  # 10
        "catalog area v3", "teach area 0 1", "teach area 1 9",
        "teach area 2 25", "predict area 3", "learn 15",  # 16
    ]
    pinned = base + [
        "catalog z v3", "scope z 10 16", "teach z 0 1", "teach z 1 81",
        "teach z 2 625", "predict z 3",  # 22
    ]

    def reject_edits(self, commands, rows, old, replacements, **options):
        self.assertEqual(rows[-1].count(old), 1, rows[-1])
        for replacement in replacements:
            bad = rows[-1].replace(old, replacement)
            with self.subTest(receipt=bad), self.assertRaises(ValueError):
                self.receive(commands, rows[:-1] + [bad], **options)

    def test_cycle_cells_permissions_and_challenge(self):
        commands = ["catalog lamp v4", "teach lamp 0 8", "predict lamp 0"]
        rows = self.output(commands, "--view", "3", "--audit")
        state, _, audit = self.receive(commands, rows, view=3, audit=True)[-3:]
        self.assertEqual(state["verdict"], "partial")
        self.assertFalse(state["answer"] or state["act"] or state["learn"])
        self.assertEqual(state["stages"][0]["rules"][-3:],
                         [{"cycle": [8] + [None] * holes} for holes in (1, 2, 3)])
        self.assertEqual(audit["challenge"], dict(name="lamp", input=1, kind="fill"))
        self.reject_edits(commands, rows, "lamp:1:fill", [
            "", "lamp:0:fill", "lamp:2:fill", "lamp:01:fill", "a:1:fill", "lamp:1:2:3",
        ], view=3, audit=True)
        # Corrupt the first receipt, before a previous copy could expose it.
        self.reject_edits(commands[:2], rows[:3], "20,8,/21,8,,/22,8,,,", [
            "20,8", "20,,", "21,8,,/20,8,", "21,8,,/21,8,,", "22,10000,,,",
            "20,8,8/21,8,,", "21,3,,", "22,8,8,,", "23,8,,,,",
        ])
        self.reject_edits(commands[:2], rows[:3], "|partial|", ["|disputed|", "|missing|"])

        commands += ["teach lamp 1 3", "teach lamp 2 5", "teach lamp 3 8",
                     "teach lamp 4 3", "predict lamp 8"]
        rows = self.output(commands, "--view", "8", "--audit")
        state = self.receive(commands, rows, view=8, audit=True)[8]
        self.assertEqual(state["value"], 5)
        self.assertTrue(state["learn"])
        self.reject_edits(commands, rows[:9], "21,8,3,5", [
            "21,8,,5", "22,8,5,8,5", "20,5,5", "21,8,3,5/22,8,3,5,8",
        ])
        self.reject_edits(commands, rows, "|2,4,5,6,7|2,4,5,6,7|", [
            "|2,4,5,6|2,4,5,6,7|", "|2,4,5,6,7|2,4,5,6|",
        ], view=8, audit=True)

    def test_nested_path_binding_and_permissions(self):
        rows = self.output(self.pinned)
        state = self.receive(self.pinned, rows)[-1]
        stage = state["stages"][0]
        self.assertEqual(stage, dict(name="z", input=3, rules=[], scope=[10, 16],
                                     binding=18, expired=[], pairs=[
                                         dict(first=16, second=10, intermediate=49,
                                              value=2401, path=[7, 49, 2401])]))
        self.assertTrue(state["answer"] and state["act"] and state["learn"])
        pair = "16,10,49,2401,7,49,2401"
        self.reject_edits(self.pinned, rows, pair, [
            "16,10,49,2401", "16,10,49,2401,49,2401",
            "16,10,49,2401,3,7,49,2401", "16,10,49,2401,7,48,2401",
            "16,10,49,2401,7,49,2400", "16,10,49,2401,1000,49,2401",
            "16,10,49,2401,-1,49,2401", "16,10,49,2401,07,49,2401",
            "16,10,,2401,7,49,2401", "10,16,49,2401,7,49,2401",
            "10,16,7,2401,7,49,2401/" + pair,  # two recipes cannot grant act or learn
        ])
        self.reject_edits(self.pinned, rows, ":18:", ["", ":17:", ":19:", ":018:", ":18:16"])
        self.reject_edits(self.pinned, rows, ":10,16:", [":4,10,16:", ":10,16,17:"])
        # An ordinary pair cannot claim extra steps, even with a valid end.
        self.reject_edits(self.base, rows[:17], "4,10,7,49", ["4,10,7,49,7,49", "4,10,7,49,7,7,49"])

    def test_range_stops_at_the_first_unusable_input(self):
        # At 500 the first leaf fails. At 16 the top-level boundary fails.
        # Reverse the nesting to make a failure inside the second lesson.
        reverse = self.pinned[:18] + ["teach z 0 1", "teach z 1 9", "teach z 2 81"]
        cases = [
            (self.pinned, 500, "16,10,,,1001", None, [1001],
             ["16,10,1001,,1001", "16,10,,,999", "16,10,,,1001,2", "16,10,,,"]),
            (self.pinned, 16, "16,10,1089,,33,1089", 1089, [33, 1089],
             ["16,10,,,33,1089", "16,10,1089,,1089", "16,10,1089,,33,1089,0"]),
            (reverse, 23, "10,16,529,,529,1059", 529, [529, 1059],
             ["10,16,,,529,1059", "10,16,529,,529,999", "10,16,529,,529,1059,1"]),
        ]
        for commands, x, record, mid, path, invalid in cases:
            with self.subTest(x=x):
                query = f"z {x}"
                rows = self.output(commands, "--query", query)
                state = self.receive(commands, rows, query=query)[-1]
                self.assertEqual(state["verdict"], "range")
                self.assertFalse(state["answer"] or state["act"] or state["learn"])
                pair, = state["stages"][0]["pairs"]
                self.assertEqual((pair["intermediate"], pair["value"], pair["path"]),
                                 (mid, None, path))
                self.reject_edits(commands, rows, record, invalid, query=query)

    def test_apply_cannot_reverse_a_learned_procedure(self):
        # The scope permits both orders. The lesson authorized only one.
        # Keep well-formed paths at the original point, at a fresh point,
        # and at a point where the first leaf exceeds the input domain.
        for use, record, forgery in [
            ("apply 23", "16,10,49,2401,7,49,2401", "16,10,49,2401,8,49,2401"),
            ("apply 23 4", "16,10,81,6561,9,81,6561", "10,16,9,6561,9,81,6561"),
            ("apply 23 500", "16,10,,,1001", "10,16,1001,,1001"),
        ]:
            commands = self.pinned + ["learn 22", use]
            rows = self.output(commands)
            self.receive(commands, rows)
            engine._proof(rows[-1].replace(record, forgery), len(commands))
            self.reject_edits(commands, rows, record, [forgery])

    def test_repeated_reads_must_keep_the_original_path(self):
        # A tick has elapsed since prediction 22. Its evidence is unchanged.
        commands = self.pinned[:-1] + ["predict z 5", "act 22"]
        for args, options, index in [
            (("--view", "22", "--current"), dict(view=22), -2),
            (("--query", "@22"), dict(query="@22"), -1),
            (("--probe", "22", "1"), dict(probe=(22, 1)), -2),
        ]:
            rows = self.output(commands, *args)
            state = self.receive(commands, rows, **options)
            self.assertEqual(state[index], dict(state[22], ticks=1))
            forged = rows[index].replace(",11,121,14641", ",12,121,14641")
            self.assertNotEqual(forged, rows[index])
            rows[index] = forged
            with self.subTest(read=args), self.assertRaises(ValueError):
                self.receive(commands, rows, **options)

    def test_unused_alternative_is_a_dependency_but_not_an_execution_step(self):
        # z learns a direct formula despite considering the two-step area
        # procedure. That formula contributes one leaf to w's execution.
        commands = self.pinned[:18] + [
            "teach z 0 0", "teach z 1 7", "teach z 2 14", "predict z 3", "learn 22",
            "catalog w v3", "scope w 10 23", "teach w 0 0", "teach w 1 49",
            "teach w 2 196", "predict w 3",
        ]
        rows = self.output(commands, "--probe", "29", "1")
        current, without = self.receive(commands, rows, probe=(29, 1))[-2:]
        self.assertEqual(current["stages"][0]["pairs"], [
            dict(first=23, second=10, intermediate=21, value=441)])
        self.assertEqual(without["stages"][0]["expired"], [23])
        with self.assertRaises(ValueError):
            self.receive(commands, rows[:-1] + [rows[-2]], probe=(29, 1))
        self.reject_edits(commands, rows[:-2], "23,10,21,441", ["23,10,21,441,7,21,441"])

    def test_probe_must_expire_exactly_the_affected_branches(self):
        # The scale observation is absent from z's own evidence and from
        # square. Its only route to z is through area's source graph.
        for report, expired in [(1, [16]), (12, [16]), (6, [10, 16])]:
            with self.subTest(report=report):
                rows = self.output(self.pinned, "--probe", "22", str(report))
                options = dict(probe=(22, report))
                current, without = self.receive(self.pinned, rows, **options)[-2:]
                self.assertEqual(without["verdict"], "expired")
                self.assertEqual(without["active"], current["active"])
                self.assertEqual(without["generation"], current["generation"])
                self.assertEqual(without["stages"], [
                    dict(name="z", input=3, rules=[], scope=[10, 16],
                         pairs=[], binding=18, expired=expired)])
                self.assertFalse(without["answer"] or without["act"] or without["learn"])
                with self.assertRaises(ValueError):
                    self.receive(self.pinned, rows[:-1] + [rows[-2]], **options)
                ids = ",".join(map(str, expired))
                bad = ["", "4", "10", "16", "16,10", "10,16", "16,16"]
                self.reject_edits(self.pinned, rows, ":18:" + ids,
                                  [":18:" + other for other in bad if other != ids], **options)
                self.reject_edits(self.pinned, rows, "|expired|", ["|missing|", "|conflict|"], **options)
                self.reject_edits(self.pinned, rows, "::10,16::", [":1,0:10,16::"], **options)

    def test_only_live_branches_may_be_probed_after_a_correction(self):
        commands = self.pinned + ["correct 2 5"]
        rows = self.output(commands, "--probe", "22", "6")
        current, without = self.receive(commands, rows, probe=(22, 6))[-2:]
        self.assertEqual(current["stages"][0]["expired"], [16])
        self.assertEqual(without["stages"][0]["expired"], [10, 16])
        for dead in [1, 12, 16]:
            with self.subTest(dead=dead), self.assertRaises(ValueError):
                self.receive(commands, rows[:-1] + [rows[-2]], probe=(22, dead))
        # Replace the expired proof with its old, fully authorized version,
        # keeping the current generation to evade a simple version check.
        bad = rows[22].replace("|21|", "|23|")
        with self.assertRaises(ValueError):
            self.receive(commands, rows[:-2] + [bad], query="@22")

    def test_rebinding_identical_lessons_cannot_restore_authority(self):
        commands = self.pinned + ["learn 22", "plan 22", "scope z 10 16"]
        rows = self.output(commands, "--query", "@22")
        current = self.receive(commands, rows, query="@22")[-1]
        self.assertEqual(current["value"], 2401)
        self.assertEqual(current["stages"][0]["binding"], 25)
        for op in ["learn 22", "act 22", "plan 22", "apply 23", "execute 24", "renew 22"]:
            with self.subTest(op=op), self.assertRaises(ValueError):
                self.receive(commands + [op], rows)
        # Even copying back the old receipt wholesale must not bypass the
        # rebind. Its scope IDs, path, and numerical value remain identical.
        with self.assertRaises(ValueError):
            self.receive(commands + ["act 22"], rows[:-1] + [rows[22]])
        # Copying a previously valid status, view or audit cannot reinstate
        # the old prediction, lesson or plan either.
        for view, audit in [(0, False), (22, False), (22, True)]:
            args = "--view", str(view), "--audit" if audit else "--current"
            previous = self.output(commands[:-1], *args)
            rows = self.output(commands, *args)
            self.receive(commands, rows, view=view, audit=audit)
            with self.subTest(view=view, audit=audit), self.assertRaises(ValueError):
                self.receive(commands, rows[:-1] + previous[-1:], view=view, audit=audit)

    def test_saved_selection_and_replay_cannot_substitute_handles(self):
        # Relearning scale leaves two current handles, 4 and 17. An explicit
        # scope may name the latter. Saved selection must choose the former.
        prefix = self.base + ["learn 3", "catalog z v3"]
        saved = prefix + ["scope z saved"]
        rows = self.output(saved)
        self.assertEqual(self.receive(saved, rows)[-1]["stages"][0]["scope"], [4, 10, 16])
        self.reject_edits(saved, rows, ":4,10,16:", [":10,16,17:", ":4,10:"])
        commands = prefix + ["scope z 10 16 17"]
        rows = self.output(commands)
        self.assertEqual(self.receive(commands, rows)[-1]["stages"][0]["scope"], [10, 16, 17])
        self.reject_edits(commands, rows, ":10,16,17:", [":4,10,16:"])
        for ids in ["4 10 17", "4 10 15", "3 10 16", "4 10 10", "10 4 16"]:
            bad = rows[-1].replace(":10,16,17:", ":" + ids.replace(" ", ",") + ":")
            with self.subTest(ids=ids), self.assertRaises(ValueError):
                self.receive(prefix + ["scope z " + ids], rows[:-1] + [bad])

    def test_eight_leaf_limit_and_transitive_cycles(self):
        commands = [
            "teach a 0 0", "teach a 1 2", "predict a 1", "learn 3",  # 4
            "teach b 0 0", "teach b 1 3", "predict b 1", "learn 7",  # 8
        ]
        # c = a then b, d = c then a, e = d then a, f = e then b.
        # g's alternatives use 1, 3 and 5 leaves. The two longest together
        # just fit the budget, despite a total of nine across all sources.
        for name, scope, mid, end in [
            ("c", "4 8", 2, 6), ("d", "4 14", 6, 12), ("e", "4 20", 12, 24),
            ("f", "8 26", 24, 72), ("g", "4 20 32", 12, 864),
        ]:
            commands.extend([f"catalog {name} v3", f"scope {name} {scope}",
                             f"teach {name} 1 {end}", f"trace {name} 1 {mid}",
                             f"predict {name} 1", f"learn {len(commands) + 5}"])
        commands.append("catalog h v3")
        valid = commands + ["scope h 4 8"]
        rows = self.output(valid)
        proofs = engine.run(valid)
        self.assertEqual(self.receive(valid, rows), proofs)
        self.assertEqual(proofs[38]["stages"][0]["pairs"], [
            dict(first=20, second=32, intermediate=12, value=864,
                 path=[2, 6, 12, 24, 72, 144, 288, 864])])
        # Reject overflow before considering which pairs match, including
        # saved selection that silently drops candidates to fit the budget.
        for spec, claimed in [("26 32", "26,32"), ("4 38", "4,38"), ("saved", "4,8")]:
            bad = rows[-1].replace(":4,8:", ":" + claimed + ":")
            with self.subTest(scope=spec), self.assertRaises(ValueError):
                self.receive(commands + ["scope h " + spec], rows[:-1] + [bad])
        # Forge a well-formed five-step path c -> e -> d -> c that
        # references only earlier lessons but recursively depends on c.
        cycle = self.output(commands + ["scope c 4 8"])
        forged = cycle[-1].replace(":4,8:4,8,0,0:", ":4,26:4,26,0,0,0,0,0,0,0:")
        self.assertNotEqual(forged, cycle[-1])
        engine._proof(forged, len(commands) + 1)
        with self.assertRaises(ValueError):
            self.receive(commands + ["scope c 4 26"], cycle[:-1] + [forged])
        for command in ("scope h 26 32", "scope h 4 38", "scope h saved",
                        "scope c 4 14", "scope c 4 26", "scope h auto"):
            with self.subTest(command=command), self.assertRaises(ValueError):
                self.output(commands + [command])


if __name__ == "__main__":
    unittest.main(verbosity=2)
