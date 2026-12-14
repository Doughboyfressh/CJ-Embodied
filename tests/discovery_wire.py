"""Reject malformed discovery receipts even if both backends agree."""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cj import engine


class DiscoveryWire(unittest.TestCase):
    # Two independently learned, current skills. Either order matches z.
    base = ["teach a 0 0", "teach a 1 3", "predict a 7", "learn 3",
            "teach b 0 0", "teach b 1 4", "predict b 7", "learn 7",
            "catalog z v3", "teach z 1 12", "teach z 2 24"]
    history = base + ["teach z 0 0", "predict z 7"]

    @staticmethod
    def output(commands, *args):
        payload = ("\n".join(commands) + "\n").encode("ascii")
        return engine._execute([engine._native(), "--engine", *args], payload).decode().splitlines()

    @staticmethod
    def receive(commands, rows, **options):
        raw = ("\n".join(rows) + "\n").encode("ascii")
        with patch.object(engine, "_native", return_value="unused"), \
                patch.object(engine, "_execute", return_value=raw):
            return engine.run(commands, **options)

    def test_canonical_scope_pairs_and_authority(self):
        header = "discovery-v1|12|0|value|z|7|84|10,11,12|1|0|0|0|0|"
        stage = "z:7::4,8:4,8,21,84/8,4,28,84"
        state = engine._proof(header + stage, 13)
        self.assertEqual(state["stages"][0]["scope"], [4, 8])
        self.assertFalse(state["act"])
        bad = [
            "z:7:", "z:7::", "z:7::4,8:", "z:7::4,8:4,8,21,84",
            stage.replace("4,8:", "8,4:"), stage.replace("4,8:", "4,4,8:"),
            stage.replace("4,8:", "4,8,13:"), stage.replace("4,8:", "4,8,9,10,11:"),
            stage.replace("4,8,21", "4,4,21"), stage.replace("4,8,21", "4,9,21"),
            stage.replace("4,8,21", "04,8,21"), stage.replace("21,84", "21,85"),
            stage.replace("21,84", "21,"), stage.replace("21,84", "1000,84"),
            stage.replace("21,84", "1000,"), stage.replace("21,84", "-1006993,"),
            stage + "/8,4,28,84", "z:7::4,8:8,4,28,84/4,8,21,84",
        ]
        for invalid in bad:
            with self.subTest(stage=invalid), self.assertRaises(ValueError):
                engine._proof(header + invalid, 13)
        for flags in ("1|1|1", "1|1|0", "1|0|1", "0|0|0"):
            with self.subTest(flags=flags), self.assertRaises(ValueError):
                engine._proof(header.replace("|1|0|0|0|0|", f"|{flags}|0|0|") + stage, 13)
        for challenge in ("z:1:3:3:first", "z:1:3:1000:first", "z:1:3:4:extra", "a:1:3:4:first"):
            with self.subTest(challenge=challenge), self.assertRaises(ValueError):
                engine._challenge(challenge, state)
        self.assertEqual(engine._challenge("z:1:3:4:first", state),
                         dict(name="z", input=1, outputs=[3, 4], kind="first"))

    def test_invalid_range_limit_and_mixed_stage_receipts(self):
        prefix = "discovery-v1|12|0|range|z|7||10,11|0|0|0|0|0|z:7::"
        self.assertIsNone(engine._proof(prefix + "4,8:4,8,-1,", 13)["stages"][0]["pairs"][0]["value"])
        limit = prefix.replace("|range|", "|limit|")
        self.assertEqual(engine._proof(limit + "2,4,6,8,10:", 13)["verdict"], "limit")
        mixed = "affine-v1/discovery-v1|12|0|value|f/z|7|1|10,11|1|1|1|0|0|z:7::4,8:4,8,21,84;f:84:0,1"
        self.assertTrue(engine._proof(mixed, 13)["learn"])
        for row in (prefix + "4,8:4,8,21,84", prefix + "4,8:4,8,21,",
                    limit + "4,8:", limit + "1,2,3,4,5,6:", limit + "2,4,6,8,10:4,8,21,84",
                    mixed.replace("f:84", "f:85"), mixed.replace("21,84", "1002,"),
                    mixed.replace("affine-v1/discovery-v1", "discovery-v1/affine-v1")):
            with self.subTest(row=row), self.assertRaises(ValueError):
                engine._proof(row, 13)

    def test_matching_backend_errors_cannot_rebind_lessons(self):
        # Substitute an observation or prediction with a plausible numeric
        # value instead of a lesson. The wire shape alone would accept this.
        rows = self.output(self.history)
        self.assertEqual(self.receive(self.history, rows)[-1]["value"], 84)
        for first in ("1", "3"):
            bad = rows[-1].replace("4,8", first + ",8").replace("/8,4,", "/8," + first + ",")
            with self.subTest(first=first), self.assertRaisesRegex(ValueError, "lesson references"):
                self.receive(self.history, rows[:-1] + [bad])
        # Probe an endpoint, then substitute another valid, in-range
        # reference only in the hypothetical branch.
        rows = self.output(self.history, "--probe", "13", "12")
        self.receive(self.history, rows, probe=(13, 12))
        bad = rows[-1].replace("4,8", "3,8").replace("/8,4,", "/8,3,")
        with self.assertRaisesRegex(ValueError, "lesson references"):
            self.receive(self.history, rows[:-1] + [bad], probe=(13, 12))

    def test_indirect_probe_cannot_retain_or_invent_an_eligible_source(self):
        rows = self.output(self.history, "--probe", "13", "1")
        current, branch = self.receive(self.history, rows, probe=(13, 1))[-2:]
        self.assertEqual(branch["stages"][0]["scope"], [8])
        self.assertEqual(branch["active"], current["active"])
        # Supplying the real proof as the hypothetical proof would retain
        # source 4 after removing its first report.
        with self.assertRaisesRegex(ValueError, "lesson references"):
            self.receive(self.history, rows[:-1] + [rows[-2]], probe=(13, 1))
        # An earlier prediction of the same subject is not an observation.
        with self.assertRaisesRegex(ValueError, "Unrelated evidence"):
            self.receive(self.history, rows, probe=(13, 3))

    def test_matching_backend_errors_cannot_authorize_ambiguous_or_stale_uses(self):
        rows = self.output(self.history)
        for op in ("act", "plan", "learn"):
            with self.subTest(op=op), self.assertRaisesRegex(ValueError, "source permission"):
                self.receive(self.history + [f"{op} 13"], rows + rows[-1:])
        # A trace selects one procedure. Correcting it changes only the
        # order and the hidden step. Both still produce the same final 84.
        commands = self.history + ["trace z 1 3", "predict z 7", "plan 15", "learn 15", "correct 14 4"]
        rows = self.output(commands, "--query", "@15")
        for op in ("act 15", "plan 15", "learn 15", "execute 16", "apply 17"):
            with self.subTest(op=op), self.assertRaisesRegex(ValueError, "Stale source"):
                self.receive(commands + [op], rows)
        preview = rows[-1].split("|")
        preview[11] = "1"
        with self.assertRaisesRegex(ValueError, "Stale source"):
            self.receive(commands, rows + ["|".join(preview)], preview=15)

    def test_matching_backend_errors_cannot_claim_continuity(self):
        commands = self.history + ["trace z 1 3", "predict z 7"]
        rows = self.output(commands, "--view", "15", "--audit")
        self.assertTrue(self.receive(commands, rows, view=15, audit=True)[-1]["usable"])
        for record in ("4,8,22,84", "8,4,28,84"):
            forged = rows[-3].replace("4,8,21,84", record)
            with self.subTest(record=record), self.assertRaisesRegex(ValueError, "recipe continuity"):
                self.receive(commands, rows[:-3] + [forged] + rows[-2:], view=15, audit=True)
            with self.subTest(record=record), self.assertRaisesRegex(ValueError, "recipe continuity"):
                self.receive(commands + ["renew 15"], rows[:-3] + [forged])


if __name__ == "__main__":
    unittest.main(verbosity=2)
