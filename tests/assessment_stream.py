"""Solve each task using only earlier tasks solved in the very same run."""

import sys
import unittest

if __package__:
    from .assessment_trials import RULES, POLICIES, four_switches, pin, preferences, save, trees
else:
    from assessment_trials import RULES, POLICIES, four_switches, pin, preferences, save, trees
from cj import engine


def fixed_question(method, past, remaining, cuts, outcome):
    """Hold one policy fixed, rebuilding its tree after each real report."""
    eligible = "".join(k for k in past if k in remaining)
    votes = preferences(eligible)[1][method]
    weights = [1 + votes.count(k) for k in remaining]
    questions = {cuts[k]: [outcome(r, cuts[k]) for r in remaining] for k in remaining[:-1]}
    choices = list(range(1, len(remaining) + 1))
    return min(trees(choices, questions, weights), key=lambda item: item[0])[1]["input"]


class AssessmentStream(unittest.TestCase):
    methods = ("adaptive",)
    cases = (
        # Total extra measurements in adaptive, uniform, history, recent, context order.
        ("p" * 8 + "s" * 8, (22, 32, 27, 21, 23)),
        ("s" * 8 + "p" * 8, (21, 32, 26, 20, 22)),
        ("ps" * 8, (23, 32, 26, 32, 21)),
        ("sp" * 8, (22, 32, 32, 32, 21)),
    )

    def solve(self, sequence, method, seed):
        log, cuts, outcome, ids = four_switches(seed)
        names = ["m" + chr(97 + i) for i in range(len(sequence))]
        pin(log, names, "invent2")
        solved, policies, counts = "", [], []
        saved = []
        for name, hidden in zip(names, sequence):
            # Both initial observations are identical in all four worlds.
            for x in (0, 998):
                log.append(f"teach {name} {x} {outcome('p', x)}")
            log.append(f"predict {name} {cuts['q']}")
            view = len(log)
            remaining = RULES
            while True:
                state, audit = engine.run(log, view=view, audit=True)[-2:]
                ops = state["stages"][0]["operators"]
                self.assertEqual([op["tests"] for op in ops], [[ids[k]] for k in remaining])
                if len(log) == view:
                    review = audit["strategy"].get("evaluation")
                    if len(solved) >= 3:
                        self.assertEqual([e["lesson"] for e in review["episodes"]], saved)
                    else:
                        self.assertIsNone(review)
                    policies.append(review["policy"] if review else "history")
                if len(remaining) == 1:
                    self.assertTrue(state["learn"] and state["act"])
                    self.assertEqual(remaining, hidden)
                    counts.append(len(log) - view)
                    saved.append(save(log, name))
                    solved += remaining
                    break
                self.assertFalse(state["learn"] or state["act"])
                x = (audit["challenge"]["input"] if method == "adaptive" else
                     fixed_question(method, solved, remaining, cuts, outcome))
                y = outcome(hidden, x)
                log.append(f"teach {name} {x} {y}")
                group = "".join(k for k in remaining if outcome(k, x) == y)
                self.assertTrue(0 < len(group) < len(remaining))
                remaining = group
        # Probe each saved rule on both sides. The odd inputs are fresh
        # and at least one separates the solution from a competing rule.
        expected = []
        for name, ref, k in zip(names, saved, solved):
            probes = (cuts[k] - 1, cuts[k] + 1)
            measured = {int(c.split()[2]) for c in log if c.startswith(f"teach {name} ")}
            self.assertTrue(measured.isdisjoint(probes))
            self.assertTrue(any(outcome(k, x) != outcome(other, x) for x in probes for other in RULES))
            for x in probes:
                log.append(f"apply {ref} {x}")
                expected.append(outcome(k, x))
        answers = engine.run(log)[-len(expected):]
        self.assertEqual([r["value"] for r in answers], expected)
        return counts, policies

    def test_change_search_without_changing_the_teacher(self):
        for i, (sequence, totals) in enumerate(self.cases):
            for method, expected in zip(self.methods, totals):
                with self.subTest(sequence=sequence, method=method):
                    counts, choices = self.solve(sequence, method, i)
                    self.assertEqual(sum(counts), expected)
                    if i < 2:
                        self.assertEqual(choices, ["history"] * 11 + ["recent"] * 5)
                    else:
                        self.assertEqual(choices[-8:], ["context"] * 8)
                    if len(self.methods) > 1:
                        print(sequence, method, sum(counts), counts, flush=True)


if __name__ == "__main__":
    if "--full" in sys.argv:
        sys.argv.remove("--full")
        AssessmentStream.methods = ("adaptive", *POLICIES)
    unittest.main(verbosity=2)
