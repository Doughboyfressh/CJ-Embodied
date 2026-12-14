"""Exercise learned state and operation tables at the journal limits."""

import unittest

if __package__:
    from .assessment_limits import save
    from .evolution_limits import ordered
    from .utility_limits import overlapping
else:
    from assessment_limits import save
    from evolution_limits import ordered
    from utility_limits import overlapping
from cj import engine


class RepresentationLimits(unittest.TestCase):
    def strategy(self, log, view):
        results = engine.run(log, view=view, audit=True)
        self.assertEqual(results[view], results[-2])
        self.assertFalse(results[-2]["act"] or results[-2]["learn"])
        plan = results[-1]["strategy"]
        self.assertEqual(results[-1]["challenge"]["input"], plan["tree"]["input"])
        return plan

    def test_eight_candidates_two_different_branches_share_a_state(self):
        log, view, episodes = ordered("81133525644746728764364841327528", 8)
        # Fill the journal without adding evidence to the 32 distinct solves.
        log.extend([f"learn {episodes[-1]['lesson'] - 1}"] * 4)
        self.assertEqual(len(log), 256)
        plan = self.strategy(log, view)
        self.assertEqual(plan["evaluation"]["episodes"], episodes)
        report = plan["representation"]
        self.assertEqual(report["status"], "active")
        self.assertEqual(report["program"], dict(
            classes=[0, 1, 0, 2, 2, 0, 1, 2], lags=[1, 5],
            table=[[0, 2, 1], [1, 0, 2], [2, 1, 0]],
            counts=[[2, 0, 2], [0, 0, 3], [3, 1, 1]]))
        trials = report["trials"]
        self.assertEqual([t["lesson"] for t in trials], [e["lesson"] for e in episodes[18:]])
        self.assertEqual([t["operands"] for t in trials if t["inferred"]], [[0, 1], [0, 1]])
        self.assertEqual([t["cost"] for t in trials], [2, 3, 2, 2, 3, 2, 3, 2, 2, 2, 3, 3, 2, 2])
        self.assertTrue(all(t["baseline"] == t["uniform"] == 3 for t in trials))
        # The reverse order, (1, 0), has never appeared. The inferred
        # result favors both candidates despite opposite answers at x=11.
        self.assertNotIn([1, 0], [t["operands"] for t in trials])
        self.assertEqual((report["operands"], report["predicted"], report["members"]),
                         ([1, 0], 1, [2, 7]))
        self.assertEqual(report["weights"], [1, 9, 1, 1, 1, 1, 9, 1])
        self.assertEqual((plan["cost"], plan["depth"], plan["tree"]["input"]), (60, 5, 11))
        children = {b["output"]: b["next"] for b in plan["tree"]["branches"]}
        self.assertIn(7, children[11]["candidates"])
        self.assertIn(2, children[22]["candidates"])
        self.assertEqual((children[11]["input"], children[22]["input"]), (9, 13))

    def test_two_distinct_aliases_predict_an_unseen_pair_then_transfer(self):
        history = "taqsqprutssprqquaaqaaqauqtupuuu"
        self.assertNotIn("q", history[-6:])
        self.assertEqual((history[-4], history[-5]), ("p", "u"))
        log, view = overlapping(history, 8)
        plan = self.strategy(log, view)
        report = plan["representation"]
        self.assertEqual(report["status"], "active")
        self.assertEqual(report["program"], dict(
            classes=[0, 1, 2, 0, 0, 0, 1], lags=[4, 5],
            table=[[2, 0, 1], [1, 2, 0], [0, 1, 2]],
            counts=[[2, 3, 1], [2, 0, 1], [3, 0, 0]]))
        self.assertNotIn([1, 1], [t["operands"] for t in report["trials"]])
        self.assertEqual((report["operands"], report["predicted"], report["members"]),
                         ([1, 1], 2, [3]))
        self.assertEqual(report["weights"], [1, 1, 8, 1, 1, 1, 1])
        x = plan["tree"]["input"]
        self.assertEqual((plan["utility"]["uniform"], x), (6, 9))
        # Only a real answer can save the q rule. Exercise its other
        # exception and the domain endpoints without teaching any of them.
        ref = save(log, "z", [(x, 2 * x)])
        log.extend(f"apply {ref} {probe}" for probe in (11, 0, 999))
        self.assertEqual(len(log), 256)
        replay = engine.run(log)
        self.assertTrue(replay[ref - 1]["act"] and replay[ref - 1]["learn"])
        self.assertEqual([item["value"] for item in replay[-3:]], [22, 0, 999])

    def test_candidate_must_participate_in_the_chosen_lags(self):
        history = "81133525644746728764364841327528"
        history = history[:18].replace("8", "6") + history[18:]
        self.assertIn("8", history[18:])
        log, view, _ = ordered(history, 8)
        plan = self.strategy(log, view)
        self.assertEqual(plan["representation"], dict(
            status="none", weights=plan["utility"]["weights"], program=None,
            operands=[], predicted=None, members=[], trials=[], retired=None))
        # Restore just the first occurrence. The (1, 5) operation in the
        # full example would still fit, but cannot reach that candidate.
        # A different operation with a six-step lag can use the evidence.
        log, view, _ = ordered("8" + history[1:], 8)
        report = self.strategy(log, view)["representation"]
        self.assertEqual(report["program"]["lags"], [3, 6])
        self.assertEqual(report["program"]["classes"], [0, 1, 2, 2, 0, 1, 1, 1])
        self.assertEqual(report["status"], "outscored")

    def test_non_cancellative_operation_requires_all_nine_pairs_in_fit(self):
        history = "15568773343423788386561385854313"
        log, view, _ = ordered(history, 8)
        plan = self.strategy(log, view)
        report = plan["representation"]
        self.assertEqual(report["status"], "active")
        self.assertEqual(report["program"], dict(
            classes=[0, 1, 2, 1, 2, 2, 0, 0], lags=[4, 6],
            table=[[2, 1, 1], [2, 0, 1], [0, 1, 1]],
            counts=[[1, 1, 1], [2, 1, 2], [1, 2, 1]]))
        self.assertFalse(any(t["inferred"] for t in report["trials"]))
        self.assertEqual((report["operands"], report["members"]), ([2, 1], [2, 4]))
        self.assertEqual((plan["cost"], plan["depth"], plan["tree"]["input"]), (58, 4, 5))

        # Keep all twelve fit outcomes. Changing two earlier solutions
        # removes the only fit witness for (0, 1). Both (0, 1) and (0, 2)
        # return 1, so cancellation cannot recover that missing entry.
        log, view, episodes = ordered(history[:4] + "51" + history[6:], 8)
        classes = report["program"]["classes"]
        trace = [classes[e["candidate"] - 1] for e in episodes]
        pairs = [(trace[t - 4], trace[t - 6]) for t in range(6, len(trace))]
        self.assertEqual(len(set(pairs[:12])), 8)
        self.assertNotIn((0, 1), pairs[:12])
        self.assertIn((0, 1), pairs[12:])
        self.assertEqual(trace[6:], [report["program"]["table"][i][j] for i, j in pairs])
        self.assertIsNone(self.strategy(log, view)["representation"]["program"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
