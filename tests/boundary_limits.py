"""Exercise learned arity and polynomial checks on full journals."""

import unittest

if __package__:
    from .assessment_limits import save
    from .boundary_trials import hypotheses, number
    from .evolution_limits import ordered
    from .utility_limits import overlapping
else:
    from assessment_limits import save
    from boundary_trials import hypotheses, number
    from evolution_limits import ordered
    from utility_limits import overlapping
from cj import engine


class BoundaryLimits(unittest.TestCase):
    def plan(self, log, view):
        self.assertEqual(len(log), 256)
        results = engine.run(log, view=view, audit=True)
        self.assertEqual(results[view], results[-2])
        self.assertFalse(results[-2]["act"] or results[-2]["learn"])
        plan = results[-1]["strategy"]
        self.assertEqual(results[-1]["challenge"]["input"], plan["tree"]["input"])
        self.assertIsNone(plan["representation"]["program"])
        report = plan["boundary"]
        episodes = plan["evaluation"]["episodes"]
        labels = [e["candidate"] - 1 for e in episodes[:18]]
        lessons = [e["lesson"] for e in episodes[:18]]
        _, best = min(hypotheses(labels, lessons, len(report["weights"])), default=(None, None))
        self.assertEqual(report["program"], best)
        return plan

    def eight(self, history):
        log, view, episodes = ordered(history, 8)
        # Repeating a save does not add independent evidence.
        log += [f"learn {episodes[-1]['lesson'] - 1}"] * 4
        plan = self.plan(log, view)
        self.assertEqual(plan["evaluation"]["episodes"], episodes)
        return plan

    def unseen(self, plan, bits, members):
        report = plan["boundary"]
        self.assertEqual(report["status"], "active")
        self.assertEqual(report["operands"], bits)
        self.assertEqual(report["members"], members)
        self.assertEqual(report["program"]["counts"][number(bits)], 0)
        self.assertNotIn(bits, [r["operands"] for r in report["trials"]])
        self.assertTrue(all(r["predicted"] == r["actual"] for r in report["trials"]))
        return report["program"]

    def test_four_inputs_with_an_interaction_and_partial_recovery(self):
        plan = self.eight("36668216646556772625631247386334")
        p = self.unseen(plan, [1, 1, 0, 1], [4, 7])
        self.assertEqual(p["classes"], [0, 0, 0, 1, 0, 0, 1, 0])
        # Both factors of term 3 are true on the live context. Removing
        # that interaction reverses the prediction.
        self.assertEqual(p["lags"], [3, 4, 5, 6])
        self.assertEqual((p["degree"], p["terms"]), (2, [0, 3, 4, 8]))
        self.assertEqual(p["counts"].count(1), 12)
        self.assertEqual(p["recoverable"], 8)
        self.assertEqual(p["checks"], [[1, 3, 4, 6, 8, 10, 13, 15]])
        self.assertEqual(plan["boundary"]["weights"], [1, 1, 1, 9, 1, 1, 9, 1])
        self.assertEqual((plan["cost"], plan["depth"], plan["tree"]["input"]), (65, 4, 5))

    def test_five_inputs_and_unseen_contexts_in_both_windows(self):
        plan = self.eight("65211171111114137861162216568165")
        p = self.unseen(plan, [1, 0, 1, 0, 1], [1, 7])
        self.assertEqual(p["classes"], [0, 1, 1, 1, 1, 1, 0, 1])
        self.assertEqual(p["lags"], [1, 3, 4, 5, 6])
        self.assertEqual((p["degree"], p["terms"]), (1, [0, 1, 2, 4, 8, 16]))
        self.assertEqual((p["counts"].count(2), p["counts"].count(1)), (2, 8))
        self.assertEqual((p["recoverable"], len(p["checks"])), (10, 13))
        rows = plan["boundary"]["trials"]
        for window, inferred in ((rows[:6], 6), (rows[6:10], 2), (rows[10:], 3)):
            self.assertEqual(sum(t["inferred"] for t in window), inferred)
        self.assertEqual(plan["boundary"]["weights"], [9, 1, 1, 1, 1, 1, 9, 1])
        self.assertEqual((plan["cost"], plan["depth"], plan["tree"]["input"]), (58, 4, 9))

    def test_six_necessary_inputs_but_no_independent_check(self):
        # u occurs every seventh time. Each one-hot context and the
        # all-zero context disagree, so omitting any lag loses information.
        history = "apqrstutppqsqustqqrsuapqrstupqr"
        bits = [int(c == "u") for c in history]
        contexts = [number(bits[t - lag] for lag in range(1, 7)) for t in range(6, len(bits))]
        self.assertEqual(set(contexts[:12]), {0, 1, 2, 4, 8, 16, 32})
        self.assertEqual(bits[6:], [int(x == 0) for x in contexts])
        # Even a perfect continuation offers only seven distinct examples
        # to determine seven coefficients. Holding any one out loses rank.
        log, view = overlapping(history, 8)
        plan = self.plan(log + [f"learn {len(log) - 1}"] * 6, view)
        self.assertEqual(plan["boundary"]["status"], "none")
        self.assertIsNone(plan["boundary"]["program"])
        self.assertEqual(plan["boundary"]["weights"], plan["representation"]["weights"])

    def test_predict_an_absent_rule_then_save_only_after_an_answer(self):
        history = "sqqqauqapqrqtuqqttprqqqaqrrutaa"
        self.assertNotIn("q", history[-6:])
        log, view = overlapping(history, 8)
        plan = self.plan(log + [f"learn {len(log) - 1}"] * 6, view)
        p = self.unseen(plan, [0] * 5, [3])
        self.assertEqual((p["lags"], p["terms"]), ([1, 2, 3, 5, 6], [0, 1, 2, 4, 8, 16]))
        self.assertEqual((p["recoverable"], len(p["checks"])), (11, 28))
        x = plan["tree"]["input"]
        self.assertEqual((plan["utility"]["uniform"], x), (6, 9))
        # On a fresh branch of the same history, q doubles the answer at
        # this input. Test its other exception and both ends of the domain.
        ref = save(log, "z", [(x, 2 * x)])
        log.extend(f"apply {ref} {probe}" for probe in (11, 0, 999))
        self.assertEqual(len(log), 256)
        replay = engine.run(log)
        self.assertTrue(replay[ref - 1]["act"] and replay[ref - 1]["learn"])
        self.assertEqual([r["value"] for r in replay[-3:]], [22, 0, 999])


if __name__ == "__main__":
    unittest.main(verbosity=2)
