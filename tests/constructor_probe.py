"""A source can answer a diagnostic with just a bit. Keep it out of fitting."""

import itertools
import unittest

if __package__:
    from .constructor_trials import WORDS, old
else:
    from constructor_trials import WORDS, old
from cj import constructor, constructor_probe, engine


def run(outputs, table, path):
    q = 0
    for event in path:
        q = table[q][event]
    return outputs[q]


def expand(word, events):
    """Literally substitute earlier events, with no access to probe internals."""
    path = []
    for e in events:
        path = [v for s in word for v in (path if s == "H" else [e])]
    return path


def source(word):
    return lambda outputs, table, events: run(outputs, table, expand(word, events))


class ConstructorProbe(unittest.TestCase):
    def test_all_240_live_words_are_separable_by_one_yes_or_no_test_each(self):
        self.assertEqual(len(WORDS), 240)
        for word in WORDS:
            data = constructor_probe.experiment(word)
            self.assertLessEqual(len(data["outputs"]), 18)
            matches = [other for other in WORDS if source(other)(data["outputs"],
                                                                 data["transitions"], data["events"])]
            self.assertEqual(matches, [word])
            # Also run the reduced table, starting at generated state zero.
            graph = constructor.build(word, data["outputs"], data["transitions"])
            self.assertEqual(run(graph["outputs"], graph["transitions"], data["events"]), 1)

    def test_the_audit_proposes_a_test_but_never_supplies_its_answer(self):
        log, *_ = old.prepare("rrsqsrspqqqpppqssqppsspqqspqrsrrrrss")
        strategy = engine.run(log, view=len(log), audit=True)[-1]["strategy"]
        data = strategy["construction"]["experiment"]
        self.assertEqual(data, constructor_probe.experiment("XHHXX"))
        self.assertEqual(data["events"], [0, 1])
        self.assertEqual(len(data["outputs"]), 11)
        self.assertEqual(constructor_probe.identify("XHHXX", source("XHHXX")),
                         dict(word="XHHXX", queries=1, stop="match"))
        self.assertEqual(constructor_probe.identify("HXX", source("XHX"))["word"], "XHX")
        self.assertEqual(strategy, engine.run(log, view=len(log), audit=True)[-1]["strategy"])

    def test_recover_larger_updates_without_a_candidate_list(self):
        # Every eight-letter mixed update lies outside the live grammar.
        for letters in itertools.product("HX", repeat=8):
            if len(set(letters)) != 2:
                continue
            hidden = "".join(letters)
            report = constructor_probe.identify("XH", source(hidden))
            self.assertEqual(report["word"], hidden)
            self.assertEqual(report["stop"], "recovered")
            self.assertLessEqual(report["queries"], 4 + 2 * len(expand(hidden, [0, 1])))
        # A much longer instruction can still have a short diagnostic.
        word = "H" * 62 + "XH"
        learned = constructor_probe.identify("XHX", source(word))
        self.assertEqual(learned["word"], word)
        self.assertEqual(constructor_probe.identify("XHX", source(word), limit=63)["stop"], "budget")
        labels, table = [1, 2, 0], [[0, 2, 1], [2, 0, 2], [1, 1, 0]]
        machine = constructor.build(learned["word"], labels, table)
        for seq in itertools.product(range(3), repeat=3):
            self.assertEqual(run(machine["outputs"], machine["transitions"], seq),
                             source(word)(labels, table, seq))

    def test_refuse_impossible_paths_exhausted_budgets_and_invalid_answers(self):
        for path in ([], [0], [1], [0, 1, 1]):
            report = constructor_probe.identify("XH", lambda y, t, _: run(y, t, path))
            self.assertIsNone(report["word"])
            self.assertEqual(report["stop"], "inconsistent")
        for invalid in (-1, 2, None, True, "1"):
            with self.assertRaises(ValueError):
                constructor_probe.identify("XH", lambda *_: invalid)
        for budget in (0, True, 65):
            with self.assertRaises(ValueError):
                constructor_probe.identify("XH", source("HX"), limit=budget)
        for word in ("X", "HY", "HX" * 8, "HX" * 40):
            with self.assertRaises(ValueError):
                constructor_probe.experiment(word)

    def test_a_single_confirmation_cannot_establish_uniformity_across_tables(self):
        def changing(y, t, events):
            return source("HXX" if len(t) > 2 else "XHX")(y, t, events)

        result = constructor_probe.identify("HXX", changing)
        self.assertEqual(result["stop"], "match")
        table, labels = [[0, 1], [0, 0]], [0, 1]
        self.assertNotEqual(source(result["word"])(labels, table, [0, 1]),
                            changing(labels, table, [0, 1]))


if __name__ == "__main__":
    unittest.main()
