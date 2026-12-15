"""Check repeated-variable splits against whole generations of substitutions."""

import sys
import unittest
from copy import deepcopy
from itertools import product
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cj import transfer
from cj.relation_repair import repairs
from tools.replay_rewrite import expand, sample


def propose(report, prefix):
    return repairs(report["grammar"], report["template"], report["bindings"], prefix)


class RelationRepair(unittest.TestCase):
    def test_one_broken_link_can_reconstruct_a_stationary_family(self):
        sources, series, truth = sample("broken", 318002)
        prior = transfer.analyze(series[:16], sources)
        original = deepcopy(prior)
        self.assertEqual(propose(prior, series[:16]), ())
        (grammar, edit), = propose(prior, series[:17])
        self.assertEqual(edit, dict(variable=-1, offset=0, rule=3, slot=4, source=3,
                                   input=16, predicted=prior["forecast"], actual=series[16],
                                   original=2, replacement=3, locations=[[3, 4]],
                                   linked=2, limited=False, evidence=[[1, 0, 4]]))
        self.assertEqual(grammar, truth)
        self.assertEqual([prior["labels"][x] for x in expand(grammar, len(series))], series)
        self.assertEqual(prior, original)
        # A later observation cannot retroactively choose this repair.
        self.assertEqual(propose(prior, series[:18]), ())
        self.assertEqual(propose(prior, series[:16] + [9999]), ())

    def test_relabeling_and_constant_errors_do_not_authorize_a_split(self):
        sources, series, _ = sample("switch", 318000)
        prior = transfer.analyze(series[:16], sources)
        self.assertEqual(prior["status"], "supported")
        self.assertNotEqual(prior["forecast"], series[16])
        self.assertEqual(propose(prior, series[:17]), ())
        sources, series, _ = sample("late4", 318002)
        prior = transfer.analyze(series[:16], sources)
        # This constant happens to have the variable's role. Replacing it
        # would explain the mismatch, but no learned equality permits that.
        self.assertEqual(series[11], series[4])
        self.assertEqual(propose(prior, series[:11] + [series[0]]), ())

    def test_elastic_segment_only_splits_the_disproved_offset(self):
        sources, series, truth = sample("elastic4", 318049)
        prior = transfer.analyze(series[:16], sources)
        self.assertEqual(prior["bindings"], [[1, 1, 2]])
        for offset in range(3):
            t = 12 + offset
            (grammar, edit), = propose(prior, series[:t] + [series[0]])
            self.assertEqual(edit["locations"], [[3, 1 + offset]])
            self.assertEqual(edit["offset"], offset)
            self.assertEqual(edit["evidence"], [[1, offset, 4 + offset]])
            expected = list(truth[3])
            expected[1 + offset] = 0
            self.assertEqual(grammar, (*truth[:3], tuple(expected)))

    def test_equal_bindings_do_not_merge_distinct_variables(self):
        def family(a, b):
            return ((0, 1, 2, 3), (a, b, 3, 0, 0, 0), (a, b, a), (b, b))

        template = transfer.generalize(family(0, 1), family(1, 0))
        prefix = expand(family(2, 2), 10)
        (grammar, bindings), = transfer.instantiate(template, prefix)
        self.assertEqual(bindings, [[2], [2]])
        proposals = repairs(grammar, template, bindings, prefix + (1,))
        self.assertEqual([edit["locations"] for _, edit in proposals],
                         [[[2, 0]], [[2, 0], [2, 2]]])
        # Seeing the same production again does not make its single
        # variable occurrence into two independently editable locations.
        singleton = ((0, 1, 2, 3), (1,), (1, 2, 3), (0, 1))
        template = transfer.generalize(singleton, (singleton[0], (2,), *singleton[2:]))
        path = expand(singleton, 11)
        self.assertEqual(path[4], path[10])
        self.assertEqual(repairs(singleton, template, [[1]], path[:10] + (0,)), ())

    def test_each_unseen_copy_can_join_either_side_of_the_split(self):
        def family(v, width):
            return ((0, 1, 2, 3), (v, 2, 2, 3, 0, 0), (v,) * width, (v, v))

        def candidates(width):
            template = transfer.generalize(family(0, width), family(1, width))
            (grammar, bindings), = transfer.instantiate(template, prefix[:10])
            return repairs(grammar, template, bindings, prefix)

        prefix = expand(family(2, 4), 10) + (1,)
        # Independent exhaustive search over all assignments of the original
        # and replacement roles, including assignments that invalidate input 4.
        expected = set()
        for a, *tail in product((1, 2), repeat=7):
            grammar = ((0, 1, 2, 3), (a, 2, 2, 3, 0, 0), tuple(tail[:4]), tuple(tail[4:]))
            if expand(grammar, 11) == prefix:
                expected.add(grammar)
        proposals = candidates(4)
        self.assertEqual(len(proposals), 32)
        self.assertEqual({g for g, _ in proposals}, expected)
        edits = [e["locations"] for _, e in proposals]
        self.assertEqual(edits, sorted(edits, key=lambda x: (len(x), x)))
        self.assertTrue(all(not edit["limited"] for _, edit in proposals))
        # A seventh movable slot triggers the declared local-only fallback.
        (grammar, edit), = candidates(5)
        self.assertEqual(expand(grammar, 11), prefix)
        self.assertTrue(edit["limited"])
        self.assertEqual(edit["locations"], [[2, 0]])

    def test_first_emission_at_28_can_split_but_a_later_replay_cannot(self):
        def family(v):
            return ((0, 1, 2, 3, 4), (v, 3, 2, 1, 4, 2), (3, 0, 4, 1, 2, 4),
                    (0, 2, 1, 3, 4, 0), (1, 0, 4, 3, 0, v))

        original = family(2)
        template = transfer.generalize(family(0), family(1))
        path = expand(original, 256)
        (grammar, bindings), = transfer.instantiate(template, path[:10])
        (changed, edit), = repairs(grammar, template, bindings, path[:28] + (4,))
        self.assertEqual(edit["evidence"], [[1, 0, 5]])
        self.assertEqual(edit["locations"], [[4, 5]])
        self.assertEqual(changed, (*original[:4], family(4)[4]))
        # Locate a later use of precisely that slot by counting whole words.
        again = path.index(4, 5)
        t = sum(len(original[r]) for r in path[:again]) + 5
        self.assertEqual(path[t], 2)
        self.assertEqual(repairs(grammar, template, bindings, path[:t] + (4,)), ())

    def test_a_second_split_requires_a_witness_from_the_new_binding(self):
        def family(v):
            return ((0, 1, 2, 3), (v, 2, 2, 3, 0, 0), (v, v, v), (v,))

        template = transfer.generalize(family(0), family(1))
        prefix = expand(family(2), 10) + (1,)
        first = repairs(family(2), template, [[2]], prefix)
        revised = next(g for g, edit in first if edit["locations"] == [[2, 0], [2, 1], [2, 2]])
        # The old binding describes a different grammar. The new copies
        # can split again only with the record of what changed.
        self.assertEqual(repairs(revised, template, [[2]], prefix + (0,)), ())
        template["words"][2] = [-2, -2, -2]
        second = repairs(revised, template, [[2], [1]], prefix + (0,))
        self.assertEqual([g[2] for g, _ in second], [(1, 0, 1), (1, 0, 0)])
        for _, edit in second:
            self.assertEqual(edit["variable"], -2)
            self.assertEqual(edit["evidence"], [[2, 0, 10]])


if __name__ == "__main__":
    unittest.main(verbosity=2)
