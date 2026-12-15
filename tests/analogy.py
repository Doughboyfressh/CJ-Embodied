"""Test reuse of measured subsequences with a different choice of outputs."""

import unittest
from copy import deepcopy
from unittest.mock import patch

if __package__:
    from . import profile_relation
    from .profile_recursive import ProfileCase
else:
    import profile_relation
    from profile_recursive import ProfileCase
from cj import analogy, engine, inquiry


def expand(outputs, rows, n=60):
    """Build all states together, using only strictly earlier columns."""
    table = [[y] for y in outputs]
    for t in range(1, n):
        for state, row in enumerate(rows):
            q, r = divmod(t, len(row))
            table[state].append(table[row[r]][q])
    return table[0]


DONOR = expand([3, 7, 7, 2], [[0, 1], [1, 2, 3], [2, 1], [3, 2]])
TARGET = expand([5, 8, 8], [[0, 1, 2], [1, 0], [2, 1]])


class Analogy(unittest.TestCase):
    def test_reroot_trim_split_and_merge_with_disjoint_labels(self):
        sources = dict(signal=inquiry.analyze(DONOR))
        original = deepcopy(sources)
        shorter = analogy.analyze(TARGET[:21], sources)
        self.assertEqual((shorter["status"], shorter["forecast"]), ("pending", None))
        result = analogy.analyze(TARGET[:22], sources, native=True)
        self.assertEqual((result["status"], result["forecast"]), ("supported", TARGET[22]))
        self.assertEqual(result["model"], shorter["model"])
        self.assertEqual(result["model"], dict(outputs=[5, 8, 8], rows=[[0, 1, 2], [1, 0], [2, 1]],
                                               origins=[[0, 1], [1, 3], [2, 3]]))
        self.assertEqual((result["root"], result["states"], result["witnesses"]),
                         (1, [1, 2, 3], [0, 1, 2]))
        self.assertNotIn("axis", result)
        self.assertTrue(result["split"] and result["merged"])
        self.assertEqual(result["validation"], [
            dict(input=t, predicted=TARGET[t], actual=TARGET[t]) for t in range(10, 22)])
        self.assertEqual(sources, original)
        with patch.object(engine, "_both", return_value=b"wrong\n"), self.assertRaisesRegex(
                ValueError, "disagree"):
            analogy.analyze(TARGET[:22], sources)

    def test_either_axis_can_supply_a_subgraph_without_the_donor_grid(self):
        a = expand([0, 0, 1, 0], [[0, 1], [1, 2, 3], [2, 1], [3, 2]])
        b = expand([0, 1], [[0, 1], [1, 0]])
        grid = [[18, 4], [75, 19]]
        signal = inquiry.analyze([grid[x][y] for x, y in zip(a, b)])
        self.assertEqual(signal["status"], "supported")
        self.assertEqual(signal["model"]["grid"], grid)
        factors = signal["model"]["factors"]
        results = []
        for axis in (0, 1):
            donor = dict(signal, model=dict(factors=factors, grid=grid))
            snapshot = deepcopy(donor)
            result = analogy.analyze(TARGET[:22], dict(signal=donor))
            self.assertEqual(result.pop("axis"), axis)
            self.assertEqual(result["states"], [1, 2, 3])
            self.assertEqual(result["root"], 1)
            self.assertEqual(result["model"]["outputs"], [5, 8, 8])
            self.assertEqual(result["forecast"], TARGET[22])
            results.append(result)
            self.assertEqual(snapshot, donor)
            factors = factors[::-1]
            grid = list(map(list, zip(*grid)))
        self.assertEqual(results[0], results[1])

        # Both axes explain the first ten values of b. Choosing the second
        # at input 11 means its twelfth fresh check arrives at input 23.
        early = analogy.analyze(b[:23], dict(signal=signal), verify=False)
        self.assertEqual((early["candidates"], early["end"], early["forecast"]), (2, 12, None))
        checked = analogy.analyze(b[:24], dict(signal=signal))
        self.assertEqual((checked["axis"], checked["forecast"]), (1, b[24]))
        retired = dict(signal, status="retired")
        self.assertEqual(analogy.analyze(b[:24], dict(signal=retired))["status"], "no_fit")

    def test_future_values_cannot_bind_an_unknown_state(self):
        # Both graphs reach the fourth state first at input 11. Only the
        # second graph forces its output via a zero edge to the root.
        for child in (3, 0):
            series = expand([0, 1, 2, child], [[0, 1, 2], [1, 0], [2, 0, 0, 3], [child, 0]])
            donor = inquiry.analyze(series, verify=False)
            self.assertEqual(donor["status"], "supported")
            self.assertEqual(donor["model"]["origins"][3], [11, 12])
            r = analogy.analyze(series[:40], dict(a=donor), verify=False)
            if child == 3:
                self.assertEqual((r["status"], r["model"], r["forecast"]), ("no_fit", None, None))
            else:
                self.assertEqual((r["status"], r["witnesses"]), ("supported", [0, 1, 2, 0]))

    def test_equivalent_reduced_graphs_do_not_create_artificial_ties(self):
        first = expand([17, 43], [[0, 1], [1, 0]])
        second = expand([0, 1, 2], [[0, 1], [1, 2], [2, 1]])
        sources = dict(a=inquiry.analyze(second, verify=False), b=inquiry.analyze(first, verify=False))
        # Coalescing the outputs of 0 and 2 makes their recurrences identical.
        r = analogy.analyze(first[:22], sources, verify=False)
        self.assertEqual((r["candidates"], r["source"], r["status"]), (1, "a", "supported"))
        self.assertTrue(r["merged"])
        self.assertEqual(r["forecast"], first[22])

    def test_delayed_tie_needs_twelve_fresh_cases_and_sparse_evidence_cannot_choose(self):
        def rows(last):
            return [[0, 1], [1, 2], [2, 3], [3, 0, last]]

        sources = {k: inquiry.analyze(expand([3, 5, 7, 9], rows(v)), verify=False)
                   for k, v in (("a", 1), ("b", 3))}
        target = expand([30, 50, 70, 90], rows(3))
        tie = analogy.analyze(target[:16], sources)
        self.assertEqual((tie["remaining"], tie["status"]), (2, "ambiguous"))
        self.assertEqual(tie["experiment"], dict(input=23, separated=1, votes=[[50, 1], [90, 1]]))
        for y, status, viable in ((90, "ambiguous", 1), (9999, "challenged", 0)):
            r = analogy.analyze(target[:16], sources, sparse={23: y})
            self.assertEqual((r["status"], r["viable"], r["forecast"]), (status, viable, None))
            self.assertIsNone(r["model"])
        for n in (24, 35, 36):
            r = analogy.analyze(target[:n], sources)
            self.assertEqual((r["source"], r["end"]), ("b", 24))
            self.assertEqual([v["input"] for v in r["validation"]], list(range(24, n)))
            self.assertEqual(r["status"], "pending" if n < 36 else "supported")
            self.assertEqual(r["forecast"], None if n < 36 else target[36])

    def test_abstain_on_missing_support_constant_design_and_contradictions(self):
        source = inquiry.analyze(DONOR, verify=False)
        for status in ("retired", "challenged", "untested", "pending", "rejected"):
            result = analogy.analyze(TARGET[:22], dict(a=dict(source, status=status)))
            self.assertEqual((result["candidates"], result["forecast"]), (0, None))
        sources = dict(a=source)
        self.assertEqual(analogy.analyze([5] * 22, sources)["status"], "no_fit")
        accepted = analogy.analyze(TARGET[:22], sources)
        for prefix, sparse, status in ((TARGET[:21] + [999], {}, "rejected"),
                                       (TARGET[:22] + [999], {}, "retired"),
                                       (TARGET[:22], {26: 999}, "challenged")):
            r = analogy.analyze(prefix, sources, sparse=sparse)
            self.assertEqual(r["model"], accepted["model"])
            self.assertEqual((r["status"], r["forecast"]), (status, None))


class ProfileAnalogy(ProfileCase):
    seed = profile_relation.ProfileRelation.seed

    def test_recover_one_coordinate_from_a_single_compound_signal(self):
        # The first twelve-lag collision in the joint measurements occurs
        # at 71 and 78. Neither coordinate is separately recorded.
        a = expand([0, 0, 1, 0], [[0, 1], [1, 2, 3], [2, 1], [3, 2]], 79)
        b = expand([0, 1], [[0, 0, 0, 1], [1, 0, 0]], 79)
        grid = [[18, 4], [75, 19]]
        self.seed(dict(signal=[grid[x][y] for x, y in zip(a, b)]), TARGET[:22])
        result = self.call("ask", "target", 22)
        record = result["study"]
        self.assertEqual(record["donors"]["signal"]["model"]["grid"], [[18, 75], [4, 19]])
        transfer = record["analogy"]
        self.assertEqual((transfer["source"], transfer["axis"], transfer["root"]), ("signal", 1, 1))
        self.assertEqual(transfer["states"], [1, 2, 3])
        self.assertEqual(record["decision"]["value"], TARGET[22])
        self.assertIn("coordinate 1 of signal", result["reply"])
        self.assertIsNone(result["answer"])

    def test_one_real_donor_and_loss_of_its_support(self):
        self.seed(dict(signal=DONOR), TARGET[:22])
        result = self.call("study", "target")
        data = result["study"]
        self.assertEqual(data["donors"]["signal"]["status"], "supported")
        r = data["analogy"]
        self.assertEqual((r["source"], r["root"], r["forecast"]), ("signal", 1, TARGET[22]))
        self.assertEqual(data["decision"]["value"], TARGET[22])
        self.assertEqual(result["permissions"], dict(answer=False, act=False, lesson=False))
        self.assertEqual(self.call("ask", "target", 22, "--native")["study"], data)
        original = self.sources["signal"][59][0]
        wrong = self.save("correct", original, 999)
        self.assertNotIn("analogy", self.call("study", "target")["study"])
        fixed = self.save("correct", wrong, DONOR[59])
        self.assertEqual(self.call("study", "target")["study"]["analogy"], r)
        self.save("withdraw", fixed)
        lost = self.call("study", "target")["study"]
        self.assertNotIn("analogy", lost)
        self.assertIsNone(lost["decision"]["value"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
