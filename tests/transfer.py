"""Transfer across disjoint vocabularies, including failure and selection checks."""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cj import engine, rewrite, transfer
from tools.replay_rewrite import expand, sample


class Transfer(unittest.TestCase):
    def test_a_late_link_predicts_a_symbol_both_donors_get_wrong(self):
        sources, y, truth = sample("late4", 318002)
        r = transfer.analyze(y[:16], sources)
        self.assertTrue(r["distinct"])
        self.assertEqual(r["grammar"], list(map(list, truth)))
        self.assertEqual(r["path"], y[16:])
        self.assertEqual(r["links"][0]["input"], 16)
        self.assertEqual(r["links"][0]["predicted"], y[16])
        self.assertEqual(y[16], y[4])
        for name, values in sources.items():
            self.assertFalse(set(values) & set(y))
            self.assertNotEqual(rewrite.canonical(values)[0][16], rewrite.canonical(y)[0][16])
            self.assertEqual(len(r["sources"][name]["validation"]), 12)
        # A simple alternative breaks a single learned equality. It
        # matches the whole 16-symbol target history and then diverges.
        probe = r["links"][0]
        alt = list(map(list, truth))
        alt[probe["rule"]][probe["slot"]] = r["labels"].index(probe["rival"])
        self.assertEqual(expand(alt, 16), expand(truth, 16))
        self.assertNotEqual(expand(alt, 17), expand(truth, 17))

    def test_constant_broken_equality_is_undetectable_until_the_probe(self):
        sources, good, _ = sample("late4", 318002)
        other_sources, broken, _ = sample("broken", 318002)
        self.assertEqual(sources, other_sources)
        self.assertEqual(good[:16], broken[:16])
        self.assertNotEqual(good[16], broken[16])
        r = transfer.analyze(broken[:16], sources)
        self.assertEqual(r["probe"]["input"], 16)
        self.assertEqual(r["probe"]["predicted"], good[16])
        explanation = transfer.explain("signal", dict(transfer=r, report=dict(
            status="insufficient", length=16)), "insufficient measurements")
        self.assertIn("Changing just one occurrence", explanation)
        failed = transfer.analyze(broken[:17], sources)
        self.assertEqual(failed["status"], "retired")
        self.assertEqual(failed["grammar"], r["grammar"])
        self.assertIsNone(failed["forecast"])

    def test_a_word_longer_than_either_example_and_an_unseen_spelling(self):
        sources, y, truth = sample("elastic4", 318049)
        r = transfer.analyze(y[:16], sources)
        self.assertEqual(r["template"]["examples"], [[[0], [2, 3]]])
        self.assertEqual(r["template"]["elastic"], [-1])
        self.assertEqual(r["bindings"], [[1, 1, 2]])
        self.assertEqual([p["input"] for p in r["links"]], [12, 13, 14])
        self.assertEqual(r["grammar"], list(map(list, truth)))
        self.assertEqual(r["path"], y[16:])
        # In addition to changing every name, reverse the order of the
        # two sources. Neither names nor numeric magnitude can help.
        changed = {new: [9999 - v for v in sources[old]] for new, old in (("a", "b"), ("z", "a"))}
        d = transfer.analyze([9999 - v for v in y[:16]], changed)
        for key in ("status", "grammar", "bindings"):
            self.assertEqual(d[key], r[key])
        self.assertEqual(d["path"], [9999 - v for v in r["path"]])

    def test_unobserved_word_does_not_count_as_evidence_for_an_empty_one(self):
        g = ((0, 1, 2, 3), (2, 0, 3, 1, 2, 0), (0, 1, 0, 2, 3, 0), (2, 0, 1, 2))
        h = (*g[:3], (1, 3, 0, 1, 2))
        a, b = expand(g, 60), expand(h, 60)
        self.assertEqual(a[:16], b[:16])
        self.assertNotEqual(a[16], b[16])
        self.assertFalse(transfer.instantiate(transfer.generalize(g, h), a[:10]))
        self.assertIsNone(transfer.analyze(a[:16], dict(a=a, b=b))["forecast"])

    def test_co_shortest_rules_disagree_and_the_deciding_case_cannot_validate(self):
        sources, y, truth = sample("elastic4", 318038)
        first = transfer.analyze(y[:16], sources, single=True)
        self.assertNotEqual(first["path"], y[16:])
        r = transfer.analyze(y[:16], sources)
        self.assertEqual((r["status"], r["remaining"]), ("ambiguous", 2))
        self.assertEqual(r["experiment"]["input"], 18)
        self.assertEqual(r["experiment"]["separated"], 1)
        # The first two measured values cannot settle the tie.
        for n in (17, 18):
            self.assertEqual(transfer.analyze(y[:n], sources)["experiment"], r["experiment"])
        for n in range(19, 26):
            result = transfer.analyze(y[:n], sources)
            self.assertEqual(result["end"], 19)
            self.assertEqual(result["grammar"], list(map(list, truth)))
            self.assertEqual([v["input"] for v in result["validation"]], list(range(19, n)))
            if n < 25:
                self.assertEqual(result["status"], "pending")
                self.assertIsNone(result["forecast"])
        self.assertEqual(result["forecast"], y[25])
        # Replaying a later failure must never pick a different survivor.
        wrong = y[:24] + [y[25] if y[25] != y[24] else y[26]]
        self.assertNotEqual(wrong[-1], y[24])
        failed = transfer.analyze(wrong, sources)
        self.assertEqual(failed["status"], "rejected")
        self.assertEqual(failed["grammar"], result["grammar"])

    def test_sparse_result_cannot_choose_or_validate_any_rival(self):
        sources, y, _ = sample("coupled5", 318024)
        r = transfer.analyze(y[:16], sources)
        i = r["experiment"]["input"]
        self.assertEqual(i, 26)
        for value, count, status in ((y[i], 1, "ambiguous"), (9999, 0, "challenged")):
            result = transfer.analyze(y[:16], sources, observed={i: value})
            self.assertEqual((result["viable"], result["status"]), (count, status))
            self.assertIsNone(result["experiment"])
            self.assertIsNone(result["forecast"])
            self.assertIsNone(result["grammar"])

    def test_need_a_witness_and_two_independent_rules(self):
        sources, y, _ = sample("late4", 318000)
        quiet = transfer.analyze(y[:16], sources)
        self.assertTrue(all(r["status"] == "supported" and r["collision"] is None
                            for r in quiet["sources"].values()))
        self.assertEqual(quiet["status"], "no_pair")
        sources, y, _ = sample("elastic4", 318049)
        a = sources["a"]
        copies = transfer.analyze(y[:16], dict(a=a, b=[9999 - v for v in a]))
        self.assertTrue(copies["sources"]["a"]["collision"])
        self.assertIsNone(copies["forecast"])
        with self.assertRaises(ValueError):
            transfer.analyze(y[:15], sources)
        with self.assertRaises(ValueError):
            transfer.discover(a[:47])

    def test_test_evidence_cannot_change_an_unambiguous_design(self):
        sources, y, _ = sample("late4", 318002)
        good = transfer.analyze(y[:16], sources)
        for i in range(10, 17):
            changed = y[:i] + [9999] + y[i+1:17]
            self.assertNotEqual(9999, y[i])
            result = transfer.analyze(changed, sources)
            for k in ("template", "bindings", "pair", "grammar", "links", "end"):
                self.assertEqual(result[k], good[k])
            self.assertEqual(result["challenge"]["input"], i)
            self.assertEqual(result["status"], "rejected" if i < 16 else "retired")
            self.assertIsNone(result["forecast"])

    def test_both_executors_must_confirm_the_result_and_witness(self):
        sources, y, _ = sample("late4", 318002)
        report = transfer.analyze(y[:16], sources)
        transfer._verify(y[:16], {}, report, False)
        with self.assertRaisesRegex(ValueError, "disagree"):
            transfer._verify(y[:16], {}, {**report, "forecast": -1}, True)
        donor = report["sources"]["b"]
        self.assertEqual(donor["collision"], [18, 55])
        with self.assertRaisesRegex(ValueError, "witness"):
            transfer._verify(sources["b"], {}, {**donor, "collision": None}, False)
        with patch.object(engine, "_both", return_value=b"bad\n"), self.assertRaisesRegex(ValueError, "disagree"):
            transfer._verify(y[:16], {}, report, False)
        report["validation"][0]["predicted"] = -1
        with self.assertRaisesRegex(ValueError, "validation"):
            transfer._verify(y[:16], {}, report, True)


if __name__ == "__main__":
    unittest.main()
