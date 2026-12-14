"""Test learned question values on overlapping sets of exceptions."""

import unittest

if __package__:
    from .assessment_limits import pin, save
    from .discovery_oracle import Formula, lessons
    from .revision_limits import names
else:
    from assessment_limits import pin, save
    from discovery_oracle import Formula, lessons
    from revision_limits import names
from cj import engine


def overlapping(history, anchor):
    log = lessons(dict(a=Formula(1), b=Formula(2)))
    subjects = list(zip(names(len(history)), history))
    pin(log, [name for name, key in subjects if key == "a"])
    # A selector doubles x at its own private input and, for some
    # selectors, on a shared input. The two q inputs have the same split.
    groups = ["s", "r", "t", "u", "p", "ru", "pt", "", "q", "", "q"]
    pin(log, "pqrstu")
    for key, start in zip("pqrstu", (4, 7, 2, 1, 3, 4)):
        width = 3 if key == "s" else 5
        save(log, key, ((x, 2 * x if key in groups[x - 1] else x)
                        for x in range(start, start + width)))
    pin(log, "z")
    log.extend([f"teach z {anchor} {anchor}", "predict z 1"])
    view = len(log)
    pin(log, [name for name, key in subjects if key != "a"])
    for name, key in subjects:
        if key in "ab":
            factor = 1 if key == "a" else 2
            points = [(19, factor * 19), (20, factor * 20)]
        else:
            x = groups.index(key) + 1
            points = [(x, 2 * x), (x + 1, x + 1)]
        save(log, name, points)
    return log, view


class UtilityLimits(unittest.TestCase):
    def test_unseen_exception_after_a_single_discriminating_answer(self):
        # q follows exactly one of two conditions, r/u one solution ago
        # or p/t three solutions ago. Neither condition alone suffices.
        history = "rrttsqqttrraprqquqtsaqaauqaspap"
        for i in range(4, len(history)):
            self.assertEqual(history[i] == "q", (history[i - 1] in "ru") != (history[i - 3] in "pt"))
        self.assertNotIn("q", history[-4:])
        log, view = overlapping(history, 8)
        results = engine.run(log, view=view, audit=True)
        self.assertEqual(results[view], results[-2])
        self.assertFalse(results[-2]["act"] or results[-2]["learn"])
        plan = results[-1]["strategy"]
        report = plan["utility"]
        self.assertEqual(report["status"], "active")
        self.assertEqual(report["program"], dict(
            probes=[dict(lag=1, input=6), dict(lag=3, input=7)], alternative=9,
            counts=[2, 2, 3, 7], savings=[-1, 6, 9, -7],
            coefficients=[-42, 294, 294, -630], denominator=84))
        self.assertEqual((report["context"], report["score"]), ([1, 0], 252))
        self.assertEqual((plan["partitions"], plan["cost"], plan["depth"]), (8, 23, 4))
        x = results[-1]["challenge"]["input"]
        self.assertEqual((report["uniform"], report["input"], x), (6, 9, 9))
        # Only after the answer can CJ save q. Exercise the other
        # exception and both ends of the domain on the learned target.
        ref = save(log, "z", [(x, 2 * x)])
        log.extend(f"apply {ref} {probe}" for probe in (11, 0, 999))
        self.assertEqual(len(log), 256)
        replay = engine.run(log)
        self.assertTrue(replay[ref - 1]["act"] and replay[ref - 1]["learn"])
        self.assertEqual([item["value"] for item in replay[-3:]], [22, 0, 999])

    def test_all_eight_candidates_survive_the_anchor(self):
        # At zero the plain doubling rule also survives. The ninth split
        # is outside the context feature bank but still a possible action.
        # Doubling there leaves two candidates and needs a second step.
        log, view = overlapping("ptprtqsqttruuqsbqaquqrqsrquqapsa", 0)
        self.assertEqual(len(log), 256)
        results = engine.run(log, view=view, audit=True)
        self.assertEqual(results[view], results[-2])
        self.assertFalse(results[-2]["act"] or results[-2]["learn"])
        plan = results[-1]["strategy"]
        report = plan["utility"]
        self.assertEqual((plan["partitions"], plan["truncated"]), (9, False))
        self.assertEqual((report["status"], report["score"]), ("active", 168))
        self.assertEqual(report["weights"], [1] * 8)
        self.assertEqual((plan["tree"]["input"], plan["cost"], plan["depth"]), (9, 26, 4))
        positive, = [b["next"] for b in plan["tree"]["branches"] if b["output"] == 18]
        self.assertEqual((positive["candidates"], positive["input"]), ([2, 4], 1))


if __name__ == "__main__":
    unittest.main(verbosity=2)
