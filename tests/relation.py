"""Check the evidence for translated rules, failed links and their replacements."""

import copy
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cj import correspondence, engine, relation, transfer
from tools.replay_relation import sample
from tools.replay_rewrite import expand


def rows(values):
    return [[i + 1, i, value] for i, value in enumerate(values)]


class Relation(unittest.TestCase):
    def test_change_order_and_merge_without_a_dictionary(self):
        for family in ("root4", "merge54", "merge55", "branch5"):
            with self.subTest(family=family):
                sources, y, truth = sample(family, 1)
                past = y[:16]
                prior = transfer.analyze(past, sources)
                self.assertIsNone(prior["forecast"])
                report = relation.analyze(past, sources)
                self.assertEqual(report["maps"], list(truth["maps"].values()))
                self.assertEqual(report["grammar"], truth["grammar"])
                self.assertEqual(report["path"], y[16:48])
                self.assertEqual(report["interpretations"], 1)
                for i, name in enumerate(report["pair"]):
                    mapping = report["maps"][i]
                    donor = prior["sources"][name]["grammar"]
                    image = correspondence.project(donor, mapping)
                    # For each source role the mapping and each additional
                    # expansion commute. The order of appearance can change.
                    self.assertEqual(tuple(mapping[x] for x in expand(donor, 128)),
                                     expand(image, 128))
                self.assertTrue(report["reordered"])
                self.assertEqual(len(report["merges"]), dict(merge54=1, merge55=2).get(family, 0))

    def test_equivariance_under_numeric_renaming_and_exchange_of_subjects(self):
        for family in ("merge54", "branch5", "late4", "broken"):
            s, y, _ = sample(family, 1)
            renamed = {name: [9999-x for x in s[old]] for name, old in (("aa", "b"), ("bb", "a"))}
            a = relation.analyze(y[:40], s)
            b = relation.analyze([9999-x for x in y[:40]], renamed)
            for key in ("cost", "grammar", "end", "status", "interpretations"):
                self.assertEqual(a[key], b[key])
            self.assertEqual(a["maps"], b["maps"][::-1])
            self.assertEqual([9999-x for x in a["path"]], b["path"])

    def test_a_less_compact_rival_can_be_tested(self):
        s, y, _ = sample("late4", 420001)
        r = relation.analyze(y[:16], s)
        other = r["experiment"]
        self.assertNotEqual(r["maps"], other["maps"])
        self.assertEqual(other["input"], 16)
        before, after = expand(r["grammar"], 17), expand(other["grammar"], 17)
        self.assertEqual(before[:16], after[:16])
        self.assertNotEqual(before[16], after[16])
        self.assertEqual(r["labels"][after[16]], other["rival"])
        self.assertEqual(r["labels"][before[16]], other["predicted"])

    def test_failure_can_select_another_alignment_without_an_exception(self):
        s, y, truth = sample("unrelated", 420087)
        r = relation.analyze(y[:16], s)
        self.assertEqual((r["status"], r["end"], r["edits"]), ("pending", 13, []))
        old = r["revisions"][0]["previous"][0]
        self.assertNotEqual(old["maps"], r["maps"])
        self.assertEqual(r["experiment"]["input"], 16)
        self.assertIsNone(relation.analyze(y[:18], s)["forecast"])
        admitted = relation.analyze(y[:19], s)
        self.assertEqual(admitted["grammar"], truth["grammar"])
        self.assertEqual(admitted["path"], y[19:51])
        self.assertEqual(admitted["contrasts"][0]["input"], 16)
        self.assertEqual(admitted["interpretations"], 2)

    def test_new_law_and_one_wrong_observation_agree_until_the_probe(self):
        s, changed, _ = sample("broken", 1)
        second, noise, _ = sample("glitch", 1)
        self.assertEqual(s, second)
        self.assertEqual(changed[:24], noise[:24])
        self.assertNotEqual(changed[24], noise[24])
        first = relation.analyze(noise[:16], s)
        unchecked = relation.analyze(noise[:24], s, require_contrast=False)
        self.assertEqual(unchecked["status"], "supported")
        self.assertNotEqual(unchecked["forecast"], noise[24])
        for series in (changed, noise):
            r = relation.analyze(series[:24], s)
            self.assertEqual((r["status"], r["end"]), ("untested", 17))
            self.assertEqual(len(r["validation"]), 6)
            self.assertEqual(r["experiment"]["input"], 24)
            self.assertEqual(r["experiment"]["predicted"], changed[24])
            self.assertEqual(r["experiment"]["rival"], noise[24])
            self.assertIsNone(r["forecast"])
            self.assertEqual(r["revisions"][0]["previous"][0]["grammar"], first["grammar"])
        self.assertEqual(relation.analyze(changed[:25], s)["path"], changed[25:57])
        self.assertEqual(relation.analyze(noise[:25], s)["status"], "rejected")

    def test_two_repairs_need_separate_evidence_and_surviving_measurements(self):
        s, y, _ = sample("unrelated", 420035)
        donors = {k: rows(v) for k, v in s.items()}
        r = relation.analyze(y[:40], s)
        self.assertEqual([step["input"] for step in r["edits"]], [10, 11])
        # Position 27 disproves both earlier rules but exercises only the
        # second change. Reverting just the first change calls for input 45.
        self.assertEqual([c["input"] for c in r["contrasts"]], [27, 27])
        self.assertEqual([c["input"] for c in r["split_checks"]], [27])
        self.assertEqual((r["status"], r["experiment"]["input"]), ("untested", 45))
        full = rows(y[:46])
        accepted = transfer.review(full, donors)["relation"]
        self.assertEqual(accepted["forecast"], y[46])
        self.assertEqual([c["input"] for c in accepted["split_checks"]], [45, 27])
        for position in (27, 45):
            missing = full[:position] + full[position+1:]
            withheld = transfer.review(missing, donors)["relation"]
            self.assertEqual(withheld["status"], "untested")
            self.assertIsNone(withheld["forecast"])
        self.assertEqual(transfer.review(full, donors)["relation"], accepted)

    def test_no_forecast_on_a_partial_search_or_conflicting_sparse_evidence(self):
        s, y, _ = sample("merge54", 1)
        for limit in ("COMPARISONS", "DERIVATIONS"):
            with patch.object(relation, limit, 0):
                r = relation.analyze(y[:16], s)
                self.assertEqual((r["status"], r["forecast"]), ("budget", None))
        s, y, _ = sample("branch5", 420013)
        tied = relation.analyze(y[:16], s)
        self.assertEqual(tied["status"], "ambiguous")
        vetoed = relation.analyze(y[:16], s, observed={17: 9999})
        self.assertEqual((vetoed["status"], vetoed["forecast"]), ("challenged", None))
        self.assertIn("contradict", relation.describe(vetoed))
        with self.assertRaises(ValueError):
            relation.analyze(y[:15], s)

    def test_supported_methods_that_disagree_cannot_issue_a_joint_forecast(self):
        s, y, _ = sample("merge54", 1)
        prior = transfer.analyze(y[:16], s)
        r = relation.analyze(y[:16], s, prior=prior)
        self.assertEqual(r["status"], "supported")
        # Model the case where another independently checked procedure
        # predicts a different observed label at the same input.
        local = dict(status="supported", length=16, forecast=y[0])
        self.assertNotEqual(y[0], r["forecast"])
        record = dict(relation=r, transfer=prior, report=local)
        reply = transfer.explain("example", record, "earlier answer")
        self.assertIn("disagree", reply)
        self.assertIn("withholds a forecast", reply)
        self.assertNotIn("provisional forecast", reply)

    def test_trace_omissions_tampered_edits_and_disagreement_fail_closed(self):
        sources, y, _ = sample("broken", 1)
        past = y[:24]
        prior = transfer.analyze(past, sources)
        expected = relation.analyze(past, sources, prior=prior)
        forged = relation.analyze(past, sources, prior=prior, require_contrast=False)
        forged["revisions"] = []
        for field in ("revisions", "maps", "bindings", "validation", "edits", "interventions"):
            changed = {**expected, field: []}
            with self.assertRaisesRegex(ValueError, "disagrees"):
                relation._verify(changed, past, {}, {}, prior, False)
        with self.assertRaisesRegex(ValueError, "disagrees"):
            relation._verify(forged, past, {}, {}, prior, False)
        original = engine._both
        for target in ("--align", "--contrast", "--rewrite"):
            def corrupt(args, payload, native):
                return b"extra\n" if args[0] == target else original(args, payload, native)
            with patch.object(engine, "_both", side_effect=corrupt), self.assertRaisesRegex(ValueError, "disagree"):
                relation._verify(copy.deepcopy(expected), past, {}, {}, prior, False)


if __name__ == "__main__":
    unittest.main()
