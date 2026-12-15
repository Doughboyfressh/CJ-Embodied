"""Exercise a learned construction recursively and on an unrelated action."""

import itertools
import unittest

if __package__:
    from .evolution_trials import prepare
else:
    from evolution_trials import prepare
from cj import engine
from cj.constructor import ConstructionLimit, build, generations


class ConstructorBuild(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        log, _, _, _ = prepare("rrsqsrspqqqpppqssqppsspqqspqrsrrrrss", ask_first=True)
        view = log.index("predict w 2") + 1
        strategy = engine.run(log, view=view, audit=True)[-1]["strategy"]
        cls.report = strategy["constructor"]
        cls.word = cls.report["program"]["word"]
        cls.first = strategy["construction"]

    def test_repeat_requires_the_same_action_even_when_sizes_stabilize(self):
        self.assertEqual((self.report["status"], self.word), ("active", "XHHXX"))
        self.assertEqual(self.first["generations"],
                         dict(sizes=[28, 67, 7, 7, 7], stop="repeat", repeat=2))
        chain = [self.first]
        for _ in range(4):
            previous = chain[-1]
            current = build(self.word, previous["outputs"], previous["transitions"])
            self.assertEqual(current["seed"], list(range(len(previous["outputs"]))))
            chain.append(current)
        self.assertEqual([len(m["maps"]) for m in chain], [35, 82, 19, 10, 10])
        self.assertEqual([len(m["outputs"]) for m in chain], [28, 67, 7, 7, 7])

        def observe(machine):
            q = 0
            for x in (0, 1, 0):
                q = machine["transitions"][q][x]
            return machine["outputs"][q]

        self.assertEqual([observe(m) for m in chain[2:]], [1, 0, 1])
        for field in ("outputs", "transitions"):
            self.assertEqual(chain[2][field], chain[4][field])
        self.assertEqual(generations(self.word, self.first, depth=4),
                         dict(sizes=[28, 67, 7, 7], stop="depth", repeat=None))
        self.assertEqual(generations(self.word, self.first, depth=1),
                         dict(sizes=[28], stop="depth", repeat=None))

    def test_budget_counts_raw_maps_before_minimization(self):
        # The second generation reduces to 67 states only after all 82
        # transformations are known. No partial action may enter the chain.
        with self.assertRaises(ConstructionLimit):
            build(self.word, self.first["outputs"], self.first["transitions"], limit=81)
        self.assertEqual(generations(self.word, self.first, limit=81),
                         dict(sizes=[28], stop="budget", repeat=None))
        self.assertEqual(generations(self.word, self.first, limit=82),
                         self.first["generations"])

    def test_transfer_to_five_states_three_events_three_outputs(self):
        outputs = [0, 1, 2, 0, 2]
        edges = [[3, 0, 1], [3, 2, 3], [0, 1, 4], [2, 2, 2], [4, 2, 0]]
        for seed, sizes in ((None, (129, 84)), ([2, 4, 3, 0, 1], (144, 87))):
            action = build(self.word, outputs, edges, seed)
            self.assertEqual((len(action["maps"]), len(action["outputs"])), sizes)
            blocks = {tuple(h): b for h, b in zip(action["maps"], action["blocks"])}
            seen = set()
            for length in range(6):
                for path in itertools.product(range(3), repeat=length):
                    # Expand XHHXX literally into a word of base events.
                    # The optional seed acts as a fourth symbol only in
                    # this independent evaluation.
                    expanded = [] if seed is None else [3]
                    q = 0
                    for x in path:
                        expanded = [x, *expanded, *expanded, x, x]
                        q = action["transitions"][q][x]
                    result = []
                    for start in range(5):
                        state = start
                        for x in expanded:
                            state = seed[state] if x == 3 else edges[state][x]
                        result.append(state)
                    self.assertEqual(blocks[tuple(result)], q)
                    self.assertEqual(action["outputs"][q], outputs[result[0]])
                    seen.add(outputs[result[0]])
            self.assertEqual(seen, {0, 1, 2})

    def test_bad_tables_are_rejected_before_exploration(self):
        for outputs, edges in (
            ([], []), ([0], []), ([0], [[]]), ([0], [[0] * 11]),
            ([0] * 257, [[0]] * 257), ([1, 2], [[1, 0], [1]]),
            ([True], [[0]]), ([10], [[0]]), ([-1], [[0]]),
            ([1], [[False]]), ([1], [[1]]), ([1], [[-1]]),
        ):
            with self.assertRaises(ValueError):
                build(self.word, outputs, edges)

    def test_word_seed_and_map_budget_boundaries(self):
        self.assertEqual(build("HX" * 32, [9], [[0] * 10], limit=1)["outputs"], [9])
        for word in ("", "H", "HH", "XX", "XXYH", "HX" * 32 + "H", ["H", "X"]):
            with self.assertRaises(ValueError):
                build(word, [0], [[0]])
        for seed in ([], [0, 1], [1], [-1], [False], [0.0]):
            with self.assertRaises(ValueError):
                build(self.word, [0], [[0]], seed)
        for limit in (0, -1, True, 1.0):
            with self.assertRaises(ValueError):
                build(self.word, [0], [[0]], limit=limit)
            with self.assertRaises(ValueError):
                generations(self.word, self.first, depth=limit)
            with self.assertRaises(ValueError):
                generations(self.word, self.first, depth=1, limit=limit)


if __name__ == "__main__":
    unittest.main()
