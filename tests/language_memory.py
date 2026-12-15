"""Check the exact history required by a learned action on legal solutions."""

import itertools
import unittest
from collections import Counter

if __package__:
    from .evolution_trials import prepare
else:
    from evolution_trials import prepare
from cj import algebra, cli, engine


def suffix_limit(program):
    """Track sets of possible states for all endings of one length at a time."""
    outputs = program["outputs"]
    edges = program["transitions"]
    candidates = list(zip(program["classes"], program["events"]))
    # Every state is reachable, so an empty ending excludes none of them.
    endings = frozenset([frozenset(range(len(outputs)))])
    seen = set()
    while any(len({outputs[q] for q in states}) > 1 for states in endings):
        if endings in seen:
            return None  # The same sets and their ambiguity will recur.
        seen.add(endings)
        endings = frozenset(
            frozenset(edges[q][event] for q in states if outputs[q] == group)
            for states in endings for group, event in candidates)
    return len(seen)


def small_machines():
    """Enumerate every labelled reachable minimal machine on two or three states."""
    for size in (2, 3):
        for table in itertools.product(range(size), repeat=2 * size):
            edges = list(zip(table[::2], table[1::2]))
            reachable = {0}
            for _ in range(size - 1):
                reachable |= {r for q in reachable for r in edges[q]}
            if len(reachable) != size:
                continue
            for outputs in itertools.product((0, 1), repeat=size):
                # With at most three states and two outputs, an equivalent
                # pair is exactly a pair agreeing now and after either event.
                signatures = {(outputs[q], outputs[a], outputs[b])
                              for q, (a, b) in enumerate(edges)}
                if len(signatures) != size:
                    continue
                codes = ([0, 0, 1, 1], [0, 1, 0, 1], [0, 1, 1, 0])
                for groups in codes:
                    events = min(code for code in codes if code != groups)
                    yield dict(classes=groups, events=events, outputs=outputs, transitions=edges)


class LanguageMemory(unittest.TestCase):
    def check(self, program, proof):
        outputs = program["outputs"]
        edges = program["transitions"]
        limit = proof["limit"]
        self.assertEqual(limit, suffix_limit(program))
        self.assertEqual(sorted(proof["predictions"]), [0, 1])
        self.assertEqual(len(proof["prefixes"]), 2)
        self.assertEqual(len(proof["starts"]), 2)
        self.assertEqual(bool(proof["loop"]), limit is None)
        if limit is not None:
            self.assertEqual(len(proof["suffix"]), limit - 1)

        def walk(q, candidates):
            for candidate in candidates:
                self.assertIn(candidate, range(1, 5))
                self.assertEqual(program["classes"][candidate - 1], outputs[q])
                q = edges[q][program["events"][candidate - 1]]
            return q

        for start, prefix, prediction in zip(proof["starts"], proof["prefixes"], proof["predictions"]):
            self.assertEqual(walk(0, prefix), start)
            # Exhaust all shorter paths, independent of the order used to
            # choose the prefix. Either event is legal from every state.
            frontier = {0}
            for _ in prefix:
                self.assertNotIn(start, frontier)
                frontier = {r for q in frontier for r in edges[q]}
            # Each side must return to its own starting state. A loop that
            # merely swaps the two cannot certify these fixed predictions.
            self.assertEqual(walk(start, proof["loop"]), start)
            self.assertEqual(outputs[walk(start, proof["suffix"])], prediction)

    def test_every_small_machine_and_grouping(self):
        counts = Counter()
        for program in small_machines():
            proof = algebra.memory(program)
            self.check(program, proof)
            counts[proof["limit"]] += 1
        self.assertEqual(counts, {1: 72, 2: 4296, None: 1872})

    def test_four_states_can_need_four_solutions_or_a_long_loop(self):
        for table, limit in (([[2, 3], [0, 0], [2, 1], [0, 1]], 4),
                             ([[1, 1], [2, 1], [3, 0], [2, 1]], None)):
            program = dict(classes=[0, 1, 1, 0], events=[0, 0, 1, 1],
                           outputs=[0, 0, 0, 1], transitions=table)
            proof = algebra.memory(program)
            self.check(program, proof)
            self.assertEqual(proof["limit"], limit)
            if limit is None:
                self.assertGreaterEqual(len(proof["loop"]), 4)

    def test_journal_proofs_and_explanations(self):
        def review(history):
            log = prepare(history)[0]
            return engine.run(log, view=len(log), audit=True)[-1]["strategy"]

        for history, limit, wording in (
                ("qqpsprprpsqqqqprprprpspspspr", 1, "the most recent solution alone"),
                ("psqsqqpspqrqsprpqsprppqsprqr", 3, "the last 3 solutions"),
                ("prqqqqqpqqqqqprpssssrpsssrpr", None, "no fixed number of recent solutions"),
                ("pppppqpppppqrpqqsrpqqsrpppqp", None, "no fixed number of recent solutions")):
            plan = review(history)
            self.assertEqual(plan["language"]["status"], "active")
            proof = plan["algebra"]["memory"]
            self.check(plan["language"]["program"], proof)
            self.assertEqual(proof["limit"], limit)
            reply = cli.algebra_note(plan["algebra"])
            self.assertIn(f"Within this machine, {wording}", reply)
            if limit is None:
                self.assertIn(f'repeat alternatives {proof["loop"]}', reply)
                self.assertIn(f'then follow {proof["suffix"]}', reply)

        # The proof belongs to a specific fitted machine. It says nothing
        # about whether that machine actually predicts future solutions.
        rejected = review("pppppqpppppqrpqqsrpqqsrpppqr")
        self.assertEqual(rejected["language"]["status"], "rejected")
        self.assertIsNone(rejected["algebra"]["memory"]["limit"])
        self.check(rejected["language"]["program"], rejected["algebra"]["memory"])
        ambiguous = review("pprsqrrrsprrsqrrsprrrrrsprrs")
        self.assertIsNone(ambiguous["language"]["program"])
        self.assertNotIn("algebra", ambiguous)

    def test_frozen_machine_designs_a_paired_test_without_observing_it(self):
        history = "pqrrrssrrrsrppppppppqsrqrssr"
        answers = []
        for fork, predicted, question in (("r", 0, 1), ("s", 1, 3)):
            log, _, _, lessons = prepare(history + fork + "sssssr", ask_first=True)
            view = log.index("predict w 2") + 1
            prefix = log[:lessons[27][0]]
            before = engine.run(prefix, view=view, audit=True)[-1]
            self.assertFalse(any(before["permissions"].values()))
            answers.append(before)
            strategy = before["strategy"]
            self.assertEqual(len(strategy["evaluation"]["episodes"]), 28)
            self.assertEqual(strategy["algebra"]["experiment"],
                             dict(choices=[3, 4], suffix=[4, 4, 4, 4, 4, 3], predictions=[0, 1]))
            after = engine.run(log, view=view, audit=True)[-1]
            self.assertFalse(any(after["permissions"].values()))
            final = after["strategy"]
            self.assertEqual(final["language"]["program"], strategy["language"]["program"])
            self.assertEqual(final["language"]["status"], "active")
            self.assertEqual(final["language"]["predicted"], predicted)
            self.assertEqual(after["challenge"]["input"], question)
            self.assertNotIn("experiment", final["algebra"])
            self.assertEqual(engine.run(prefix, view=view, audit=True)[-1], before)
        self.assertEqual(answers[0], answers[1])

    def test_pair_search_can_abstain_and_cannot_propose_after_failure(self):
        for past, status in (("qqpsprprpsqqqqprprprpspspspr", "active"),
                             ("pqrrrssrrrsrppppppppqsrqrssr" + "p", "retired")):
            log = prepare(past)[0]
            plan = engine.run(log, view=len(log), audit=True)[-1]["strategy"]
            self.assertEqual(plan["language"]["status"], status)
            self.assertNotIn("experiment", plan["algebra"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
