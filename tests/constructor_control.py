"""Recover a hidden instruction graph through one-bit tests on resettable tables."""

import unittest
from collections import deque

if __package__:
    from .evolution_trials import prepare
else:
    from evolution_trials import prepare
from cj import constructor, constructor_control, constructor_probe, engine


# Nodes 0 and 1 issue identical instructions. Their successors disagree.
# One edge even uses an instruction longer than the live grammar allows.
WORDS = (("XH", "XH"), ("XH", "XH"), ("XXXHXXXX", "HXX"), ("HXH", "HHX"))
NEXT = ((1, 2), (3, 0), (0, 3), (2, 0))


def observe(outputs, table, seed, events):
    """Literally unfold instructions, retaining a marker for the initial map."""
    path, node = [None], 0
    for event in events:
        path = [x for op in WORDS[node][event] for x in (path if op == "H" else [event])]
        node = NEXT[node][event]
    q = 0
    for x in path:
        q = seed[q] if x is None else table[q][x]
    return outputs[q]


def advance(node, image, table, event):
    """For unbounded transfers, follow each starting point individually."""
    result = []
    for q in range(len(image)):
        for symbol in WORDS[node][event]:
            q = image[q] if symbol == "H" else table[q][event]
        result.append(q)
    return NEXT[node][event], tuple(result)


def disagreement(machine, outputs, table, seed):
    """Find a shortest distinguishing experiment, or exhaust all reachable pairs."""
    start = 0, 0, tuple(seed)
    pending, seen = deque([(start, ())]), {start}
    while pending:
        (q, node, image), path = pending.popleft()
        if machine["outputs"][q] != outputs[image[0]]:
            return path
        for x in (0, 1):
            pair = (machine["transitions"][q][x], *advance(node, image, table, x))
            if pair not in seen:
                seen.add(pair)
                pending.append((pair, path + (x,)))
    return None


class ConstructorControl(unittest.TestCase):
    def test_a_confirmed_fixed_update_can_hide_a_controller(self):
        log, *_ = prepare("qrrpqrppsqrppsqsspspqpqpprqqqsprppqq")
        strategy = engine.run(log, view=len(log), audit=True)[-1]["strategy"]
        self.assertEqual(strategy["constructor"]["status"], "active")
        word = strategy["constructor"]["program"]["word"]
        self.assertEqual(word, "XH")
        first = constructor_probe.experiment(word)
        self.assertEqual(observe(first["outputs"], first["transitions"],
                                 range(len(first["outputs"])), first["events"]), 1)

        calls = []

        def bit(outputs, table, seed, events):
            calls.append(tuple(events))
            return observe(outputs, table, seed, events)

        program = constructor_control.discover(word, bit)
        self.assertEqual(program["queries"], len(calls))
        self.assertEqual(max(map(len, calls)), 6)
        self.assertEqual(program["histories"], len(set(calls)))
        self.assertEqual(len(set(calls)), 126)
        self.assertEqual(program["horizon"], 2)
        self.assertEqual(len(program["words"]), 4)
        # Compare all reachable pairs of instruction states, allowing renaming.
        pairs = [(0, 0)]
        for q, node in pairs:
            self.assertEqual(tuple(program["words"][q]), WORDS[node])
            for pair in zip(program["transitions"][q], NEXT[node]):
                if pair not in pairs:
                    pairs.append(pair)
        self.assertEqual(len(pairs), 4)

        # Transfer without further queries. The last seed is neither the
        # identity nor a permutation. The entire process sees one bit at a time.
        for table, start, witness in (
                ([(1, 2), (0, 0), (2, 0)], None, (0, 0, 0, 1, 0)),
                ([(0, 2), (2, 3), (1, 1), (3, 0)], None, (1, 0, 1, 1)),
                ([(0, 2), (4, 3), (1, 4), (3, 2), (0, 4)], [2, 1, 0, 0, 4], (0, 1, 0, 0, 1))):
            outputs = [i % 2 for i in range(len(table))]
            seed = range(len(table)) if start is None else start
            fixed = constructor.build(word, outputs, table, start)
            self.assertEqual(disagreement(fixed, outputs, table, seed), witness)
            learned = constructor_control.build(program, outputs, table, start)
            self.assertIsNone(disagreement(learned, outputs, table, seed))
        self.assertEqual(len(calls), program["queries"])
        self.assertEqual(engine.run(log, view=len(log), audit=True)[-1]["strategy"], strategy)

    def test_successor_evidence_determines_the_minimum_depth(self):
        def ordinary(outputs, table, seed, events):
            q = seed[0]
            for x in events:
                q = table[q][x]
            return outputs[q]

        self.assertIsNone(constructor_control.discover("HX", ordinary, depth=1))
        one = constructor_control.discover("HX", ordinary, depth=2)
        self.assertEqual(one["words"], [["HX", "HX"]])
        self.assertEqual(one["transitions"], [[0, 0]])
        self.assertEqual((one["horizon"], one["queries"]), (1, 6))

        # Node 3 first appears after two events. Testing its successors
        # takes one more event, followed by two levels of instructions.
        self.assertIsNone(constructor_control.discover("XH", observe, depth=4))
        shallow = constructor_control.discover("XH", observe, depth=5)
        deep = constructor_control.discover("XH", observe, depth=6)
        # Extend only a failed design, reusing every answer. As soon as
        # the graph is complete, stop before any validation observation.
        self.assertEqual(constructor_control.discover("XH", observe, depth=4, extend_to=8), shallow)
        self.assertEqual(constructor_control.discover("XH", observe, depth=6, extend_to=8), deep)
        for invalid in (5, 9, True):
            with self.assertRaises(ValueError):
                constructor_control.discover("XH", observe, extend_to=invalid)
        for key in ("horizon", "words", "transitions"):
            self.assertEqual(shallow[key], deep[key])

    def test_a_future_disagreement_can_reject_but_never_refit_the_graph(self):
        program = constructor_control.discover("XH", observe, depth=5)
        self.assertEqual(constructor_control.validate(program, observe),
                         dict(status="passed", queries=64, events=None))

        def change(outputs, table, seed, events):
            answer = observe(outputs, table, seed, events)
            return 1 - answer if events == [0, 0, 1, 0, 0, 1] else answer

        self.assertEqual(constructor_control.validate(program, change),
                         dict(status="rejected", queries=10, events=[0, 0, 1, 0, 0, 1]))
        self.assertEqual(constructor_control.validate(dict(program, limit=2), observe)["status"], "budget")
        self.assertEqual(program, constructor_control.discover("XH", change, depth=5))

    def test_same_map_and_event_can_require_different_answers(self):
        table = [(0, 2), (2, 3), (1, 1), (3, 0)]
        outputs = [0, 1, 0, 1]
        seed = tuple(range(4))
        program = constructor_control.discover("XH", observe)
        learned = constructor_control.build(program, outputs, table)
        with self.assertRaises(constructor.ConstructionLimit):
            constructor_control.build(program, outputs, table, limit=95)
        self.assertEqual(len(learned["maps"]), 96)
        for first, answer in ((0, 1), (1, 0)):
            node, image, q = 0, seed, 0
            for x in (first, 1, 0):
                node, image = advance(node, image, table, x)
                q = learned["transitions"][q][x]
            self.assertEqual(image, (1, 2, 3, 0))
            self.assertEqual(observe(outputs, table, seed, [first, 1, 0, 1]), answer)
            self.assertEqual(learned["outputs"][learned["transitions"][q][1]], answer)

    def test_missing_or_inconsistent_evidence_cannot_be_compiled(self):
        self.assertIsNone(constructor_control.discover("XH", observe, depth=1))
        self.assertIsNone(constructor_control.discover("XH", observe, limit=8))

        def forget(outputs, table, seed, events):
            # Drop the preceding expansion entirely at the third step.
            return observe(outputs, table, seed, events if len(events) < 3 else events[-1:])

        self.assertIsNone(constructor_control.discover("XH", forget))
        for answer in (None, True, -1, 2, "0"):
            with self.assertRaises(ValueError):
                constructor_control.discover("XH", lambda *_: answer)


if __name__ == "__main__":
    unittest.main()
