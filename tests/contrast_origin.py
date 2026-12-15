"""Check old substitutions on supplied parent roles, including after a mistake."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cj import engine, relation
from tools.replay_relation import sample
from tools.replay_rewrite import expand


def frame(roles, rules):
    values = [len(roles), len(rules), *roles]
    for word in rules:
        values.extend((len(word), *word))
    return "".join(f"{v}\n" for v in values).encode("ascii")


class ContrastOrigin(unittest.TestCase):
    def check(self, roles, rules):
        expected = tuple(y for role in roles for y in rules[role])[:len(roles)]
        actual = engine._both(["--contrast"], frame(roles, rules), False)
        self.assertEqual(actual, (",".join(map(str, expected)) + "\n").encode("ascii"))
        return expected

    def test_an_early_error_can_look_like_several_later_failures(self):
        sources, series, _ = sample("broken", 7)
        pending = relation.analyze(series[:60], sources)
        old = pending["revisions"][0]["previous"][0]["grammar"]
        roles = tuple(pending["labels"].index(value) for value in series[:61])
        free = expand(old, len(roles))
        paired = self.check(roles, old)
        # The wrong role at 16 becomes a parent for positions 58–60.
        # Feeding both rules role 3 at 16 leaves only the final difference.
        self.assertEqual((free[16], roles[16]), (1, 3))
        self.assertEqual(sum(len(old[r]) for r in roles[:16]), 58)
        self.assertEqual([i for i, x in enumerate(roles) if x != free[i]], [16, 58, 59, 60])
        self.assertEqual([i for i, x in enumerate(roles) if x != paired[i]], [16, 60])
        self.assertEqual((pending["status"], pending["forecast"]), ("untested", None))
        self.assertEqual(pending["experiment"]["input"], 60)
        tested = relation.analyze(series[:61], sources)
        self.assertEqual(tested["status"], "supported")
        self.assertEqual(tested["contrasts"], [
            dict(failure=16, version=0, input=60, old=8577, predicted=2604, actual=series[60])])
        with self.assertRaisesRegex(ValueError, "disagree"):
            relation._verify_contrast(old, roles, free, True)

    def test_supplied_roles_control_both_word_length_and_content(self):
        rules = ((0, 1), (1,), (3, 2, 1), (0, 2))
        # Only roles 0 and 1 appear when this grammar runs on its own.
        self.assertEqual(self.check((0,), rules), (0,))
        free = expand(rules, 9)
        self.assertEqual(self.check(free, rules), free)
        supplied = (0, 3, 2, 1, 0, 2, 3, 1, 2)
        self.assertEqual(self.check(supplied, rules), (0, 1, 0, 2, 3, 2, 1, 1, 0))

    def test_final_forecast_can_depend_on_the_penultimate_role_but_never_itself(self):
        rules = ((0, 1), (1,))
        roles = (0,) + (1,) * 267
        original = self.check(roles, rules)
        self.assertEqual(self.check(roles[:-1] + (0,), rules), original)
        # A different penultimate parent with a different leading symbol
        # changes only the very last forecast.
        revised = self.check(roles[:-2] + (0, 1), rules)
        self.assertEqual(revised, original[:-1] + (0,))

    def test_maximum_frame_cuts_the_last_expansion_short(self):
        roles = (0,) + tuple(i % 5 for i in range(1, 268))
        rules = tuple(tuple((i + j) % 5 for j in range(6)) for i in range(5))
        self.assertEqual(len(frame(roles, rules)), 612)
        path = self.check(roles, rules)
        self.assertEqual(path[-4:], rules[roles[44]][:4])

    def test_each_runtime_rejects_malformed_frames_even_in_unused_rows(self):
        pair = ((0, 1), (1, 0))
        valid = frame((0, 1, 0), pair)
        malformed = [
            b"", b"2\n", valid[:-1], valid[:-2], b"0" + valid, b"-" + valid,
            b"1000\n" + valid[2:], valid + b"0\n", valid + b"\n", valid.replace(b"1\n", b"01\n", 1),
            frame((), pair), frame((0,) * 269, pair), frame((0,) * 268, ((0,) * 6,) * 5) + b"0\n",
            frame((0,), ((0, 0),)), frame((0,), pair * 3), frame((1, 0), pair),
            frame((0, 1, 2), pair), frame((0,), ((0,), (1,))), frame((0,), ((1, 0), (1,))),
            frame((0,), ((0, 1), ())), frame((0,), ((0, 1), (0,) * 7)), frame((0,), ((0, 1), (2,))),
        ]
        # A failure on the first backend short-circuits _both.
        for command in ([engine._DRIVER, "run-fabric", engine._SOURCE], [engine._native()]):
            for index, data in enumerate(malformed):
                with self.subTest(runtime=command[0], case=index), self.assertRaisesRegex(
                        ValueError, "Invalid|Incomplete|Missing|Oversized|Extra|Expected"):
                    engine._execute([*command, "--contrast"], data)


if __name__ == "__main__":
    unittest.main()
