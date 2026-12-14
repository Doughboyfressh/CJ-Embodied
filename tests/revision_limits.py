"""Exercise search revision in full journals and across eight-lesson boundaries."""

import unittest

if __package__:
    from .assessment_limits import pin, save
    from .discovery_oracle import Formula, lessons
else:
    from assessment_limits import pin, save
    from discovery_oracle import Formula, lessons
from cj import engine


def names(count):
    return ["w" + chr(97 + i // 26) + chr(97 + i % 26) for i in range(count)]


def journal(history, selectors, groups, width):
    """Each group lists the selectors that double the input at that column."""
    log = lessons(dict(a=Formula(1), b=Formula(2)))
    subjects = list(zip(names(len(history)), map(int, history)))
    # Save the scope for identity lessons before aliases enter the pool.
    pin(log, [name for name, c in subjects if c == 1])
    pin(log, selectors)
    for key in selectors:
        first = next(x for x, group in enumerate(groups, 1) if key in group)
        start = min(first, len(groups) - width + 1)
        save(log, key, ((x, 2 * x if key in groups[x - 1] else x)
                        for x in range(start, start + width)))
    pin(log, "z")
    log.extend(["teach z 0 0", "predict z 10"])
    view = len(log)
    pin(log, [name for name, c in subjects if c != 1])
    ids = []
    for name, c in subjects:
        if c <= 2:
            samples = [(19, 19 * c), (20, 20 * c)]
        else:
            x = groups.index(selectors[c - 3]) + 1
            samples = [(x, 2 * x), (x + 1, x + 1)]
        ids.append(save(log, name, samples))
    return log, view, ids


class RevisionLimits(unittest.TestCase):
    def strategy(self, log, view):
        results = engine.run(log, view=view, audit=True)
        self.assertEqual(results[view], results[-2])
        self.assertFalse(results[-2]["learn"] or results[-2]["act"])
        plan = results[-1]["strategy"]
        self.assertEqual(plan["tree"]["input"], results[-1]["challenge"]["input"])
        return plan

    def test_eight_candidates_nineteen_partitions_and_twenty_five_outcomes(self):
        # Each selector has five exceptions in an eleven-input window.
        # One private input per selector lets us resolve any of the eight.
        groups = "qr q ru u r qu pr qt rt qs pu p su pt s t ps st".split()
        history = "1761662712631774574748322"
        log, view, ids = journal(history, "pqrstu", groups, 11)
        log.extend([f"learn {ids[-1] - 1}"] * 4)
        self.assertEqual(len(log), 256)
        plan = self.strategy(log, view)
        self.assertEqual((plan["partitions"], plan["truncated"]), (19, False))
        baseline = plan["evaluation"]
        self.assertEqual(baseline["episodes"], [dict(lesson=i, candidate=int(c))
                                                for i, c in zip(ids, history)])
        self.assertEqual(baseline["policy"], "recent")
        self.assertEqual(baseline["weights"], [1, 3, 1, 1, 1, 1, 1, 1])
        revision = plan["revision"]
        self.assertEqual(revision["status"], "active")
        self.assertEqual(revision["program"], dict(span=2, reference="best", threshold=1, lags=[4, 6]))
        self.assertEqual(revision["fit"], dict(incumbent=18, repair=18, conditional=17, triggers=3))
        self.assertEqual(revision["validation"], dict(incumbent=13, repair=10, conditional=10, triggers=4))
        self.assertEqual(revision["weights"], [1, 1, 1, 1, 1, 1, 3, 3])
        self.assertEqual((plan["cost"], plan["depth"], plan["tree"]["input"]), (34, 4, 3))

    def test_long_overlapping_context_cannot_improve_one_question(self):
        log = lessons(dict(a=Formula(1), b=Formula(2), c=Formula(3)))
        pin(log, "z")
        log.extend(["teach z 0 0", "predict z 1"])
        view = len(log)
        subjects = names(40)
        pin(log, subjects)
        ids = [save(log, name, [(1, 2), (2, 4)]) for name in subjects]
        self.assertEqual(ids[-1], 256)
        plan = self.strategy(log, view)
        self.assertEqual(plan["evaluation"]["context"], [2] * 38)
        row = plan["revision"]
        self.assertEqual((row["status"], row["program"], row["weights"]), ("none", None, [1] * 3))
        self.assertEqual([t["lesson"] for t in row["trials"]], ids[26:])
        self.assertTrue(all(t["path"] == [1] and not t["triggered"] for t in row["trials"]))

    def test_longest_repeat_retires_on_a_mismatch_even_at_equal_cost(self):
        groups = ["p", "", "", "q", "", "", "r", "", ""]
        # At 36 outcomes, the six fit cases and the next four reproduce
        # the start of this 26-outcome sequence. The next should be 5.
        cycle = "54354535345453332454433525"
        log, view, ids = journal(cycle + cycle[:10] + "2", "pqr", groups, 3)
        live = self.strategy(log[:ids[35]], view)["revision"]
        self.assertEqual((live["status"], live["program"]), ("active", dict(period=26)))
        self.assertEqual(live["weights"], [1, 1, 1, 1, 3])
        self.assertEqual(live["fit"], dict(incumbent=16, repair=12, conditional=12, triggers=6))
        self.assertEqual(live["validation"], dict(incumbent=9, repair=8, conditional=8, triggers=4))
        stopped = self.strategy(log, view)["revision"]
        self.assertEqual((stopped["status"], stopped["retired"]), ("retired", ids[36]))
        self.assertEqual(stopped["program"], live["program"])
        self.assertTrue(all(t["triggered"] and t["margin"] is None for t in stopped["trials"]))
        monitor = stopped["trials"][-1]
        self.assertEqual(monitor["path"], monitor["repair"])
        log.append(f"withdraw {ids[36] - 3}")
        self.assertEqual(len(log), 256)
        self.assertEqual(self.strategy(log, view)["revision"], live)

    def test_refit_after_28_and_36_live_outcomes(self):
        groups = ["p", "", "", "q", "", "", "r", "", ""]
        log, view, ids = journal("232455523552434443235455225253342554", "pqr", groups, 3)
        states = {}
        for count, start, status in ((27, 10, "rejected"), (28, 18, "active"), (29, 18, "ready"),
                                     (34, 18, "active"), (35, 18, "retired"), (36, 26, "rejected")):
            with self.subTest(count=count):
                plan = self.strategy(log[:ids[count - 1]], view)
                row = states[count] = plan["revision"]
                self.assertEqual(row["status"], status)
                self.assertEqual([t["lesson"] for t in row["trials"]], ids[start:count])
                phases = ["fit"] * 6 + ["validation"] * 4 + ["monitor"] * (count - start - 10)
                self.assertEqual([t["phase"] for t in row["trials"]], phases)
                self.assertEqual(row["retired"], ids[34] if count == 35 else None)
                if status != "active":
                    self.assertEqual(row["weights"], plan["evaluation"]["weights"])
        self.assertEqual(states[28]["program"], dict(span=2, reference="best", threshold=1, lags=[2, 2]))
        for count in (29, 34, 35):
            for key in ("program", "fit", "validation"):
                self.assertEqual(states[count][key], states[28][key])
        self.assertEqual(states[36]["program"], dict(span=4, reference="history", threshold=2, lags=[3, 3]))
        # Removing the latest solve returns to the previous block and its retirement.
        log.append(f"withdraw {ids[-1] - 3}")
        self.assertEqual(self.strategy(log, view)["revision"], states[35])


if __name__ == "__main__":
    unittest.main(verbosity=2)
