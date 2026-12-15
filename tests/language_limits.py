"""Pressure-test the learned action, its generated operations and its lifetime."""

import itertools
import unittest

if __package__:
    from .evolution_limits import ordered
    from .evolution_trials import RULES, prepare
else:
    from evolution_limits import ordered
    from evolution_trials import RULES, prepare
from cj import engine


class LanguageLimits(unittest.TestCase):
    def plan(self, log, view):
        results = engine.run(log, view=view, audit=True)
        self.assertEqual(results[view], results[-2])
        self.assertFalse(results[-2]["act"] or results[-2]["learn"])
        strategy = results[-1]["strategy"]
        self.assertEqual(strategy["tree"]["input"], results[-1]["challenge"]["input"])
        self.assertIsNone(strategy["representation"]["program"])
        self.assertIsNone(strategy["boundary"]["program"])
        return strategy

    def full(self, history):
        log, _, _, examples = prepare(history, ask_first=True)
        view = log.index("predict w 2") + 1
        # Fill the journal with duplicate saves. They cannot advance a machine.
        log.extend([log[-1]] * (256 - len(log)))
        self.assertEqual(len(log), 256)
        strategy = self.plan(log, view)
        self.assertEqual(strategy["evaluation"]["episodes"],
                         [dict(lesson=i, candidate=RULES.index(k) + 1) for i, k in examples])
        self.assertEqual(strategy["language"]["status"], "active")
        return strategy

    def test_swapping_two_solutions_changes_the_question_twelve_solutions_later(self):
        # Both histories have the same histogram, the same 35 output
        # bits, and the very same final twelve raw candidates. Only the
        # order of solutions 22 and 23 changes.
        prefix = "qrqqqsqpqpqspqqrqqpqr"
        suffix = "p" * 11 + "q"
        left, right = [self.full(prefix + pair + suffix) for pair in ("pq", "qp")]
        a, b = left["language"], right["language"]
        self.assertEqual(a["program"], b["program"])
        self.assertEqual(a["program"]["classes"], [0, 0, 1, 1])
        self.assertEqual(a["program"]["events"], [0, 1, 0, 1])
        self.assertEqual(a["program"]["transitions"], [[0, 1], [2, 2], [3, 3], [3, 0]])
        self.assertEqual(a["program"]["outputs"], [0, 1, 0, 0])
        for strategy, held in ((left, 0), (right, 3)):
            algebra = strategy["algebra"]
            self.assertFalse(algebra["commute"])
            self.assertEqual((len(algebra["maps"]), algebra["reset"]), (128, "001100"))
            self.assertEqual(algebra["memory"], dict(limit=None, starts=[0, 3], prefixes=[[], [2, 3, 1]],
                                                     loop=[1], suffix=[2], predictions=[1, 0]))
            rows = strategy["language"]["trials"]
            # From state 2 the two orders reach different states that
            # both emit zero. Eleven p's preserve the difference.
            self.assertEqual([t["state"] for t in rows[3:]], [2, 3] + [held] * 12)
            self.assertEqual([t["actual"] for t in rows[3:]], [0] * 14)
            self.assertEqual([sum(t[k] for t in rows[:10]) for k in ("cost", "baseline", "uniform")],
                             [13, 18 if held == 0 else 17, 20])
        # The final q exposes the difference. Neither group collapses
        # to a single candidate without a new observation.
        self.assertEqual((a["state"], a["predicted"], a["members"]), (1, 1, [3, 4]))
        self.assertEqual((b["state"], b["predicted"], b["members"]), (0, 0, [1, 2]))
        self.assertEqual((left["tree"]["input"], right["tree"]["input"]), (3, 1))

    def test_three_state_cycle_has_no_reset_word(self):
        for alias in "pq":
            history = "rsppqqspqpqrspppqpqrs" + alias + "p" * 12 + "q"
            strategy = self.full(history)
            # Count q and s modulo three. Every event permutes the
            # states, so no sequence can erase the starting state.
            offset = (history.count("q") + history.count("s")) % 3
            self.assertEqual(offset, 2 if alias == "p" else 0)
            self.assertEqual(strategy["algebra"], dict(
                maps=[[0, 1, 2], [1, 2, 0], [2, 0, 1]], words=["", "1", "11"],
                memory=dict(limit=None, starts=[1, 2], prefixes=[[4], [4, 2]],
                            loop=[1], suffix=[2], predictions=[0, 1]),
                append=[[0, 1], [1, 2], [2, 0]], current=offset, commute=True, reset=None))
            self.assertEqual(strategy["language"]["state"], offset)
            self.assertEqual(strategy["language"]["predicted"], int(offset == 0))

    def test_all_176_operations_compose_on_every_initial_state(self):
        strategy = self.full("pqssprqpqrqssprqqrpppqssqqssprprqpq")
        algebra = strategy["algebra"]
        table = [[0, 1], [0, 2], [3, 3], [2, 0]]
        self.assertEqual(strategy["language"]["program"]["transitions"], table)

        # Enumerate every binary word through length 13 without pruning
        # equivalent prefixes. Keep the first spelling of each map.
        first = {}
        for length in range(14):
            for word in itertools.product((0, 1), repeat=length):
                image = tuple(range(4))
                for event in word:
                    image = tuple(table[s][event] for s in image)
                first.setdefault(image, "".join(map(str, word)))
        self.assertEqual((len(first), max(map(len, first.values()))), (176, 13))
        self.assertEqual(algebra["maps"], list(map(list, first)))
        self.assertEqual(algebra["words"], list(first.values()))
        self.assertEqual(algebra["reset"], "010010")
        self.assertEqual(algebra["maps"][algebra["current"]], [1, 1, 1, 1])

        # The event-only reset needs six bits, but observing the output
        # class too reduces the required suffix to three raw solutions.
        self.assertEqual(algebra["memory"]["limit"], 3)
        for length in (2, 3):
            predictions = {}
            for start in range(4):
                for word in itertools.product((0, 1), repeat=length):
                    state, labels = start, ""
                    for event in word:
                        labels += ("rs" if state in (1, 2) else "pq")[event]
                        state = table[state][event]
                    predictions.setdefault(labels, set()).add(state in (1, 2))
            self.assertEqual(max(map(len, predictions.values())), 2 if length == 2 else 1)

        # Closure also rules out a previously unseen map at any length.
        # Compare all 30,976 products against direct function composition.
        for i, left in enumerate(first):
            for right, word in first.items():
                product = i
                for bit in word:
                    product = algebra["append"][product][int(bit)]
                self.assertEqual(algebra["maps"][product], [right[s] for s in left])

    def test_retire_then_rebuild_for_the_same_open_task(self):
        # This task orders nested switches differently from the four
        # schedules above, and reaches the end of a 256-event journal.
        log, view, episodes = ordered("13242323111111123124132312311413231141")
        self.assertEqual((len(log), episodes[-1]["lesson"]), (256, 256))

        def review(k):
            result = self.plan(log[:episodes[k - 1]["lesson"]], view)
            self.assertEqual(result["evaluation"]["episodes"], episodes[:k])
            return result["language"], len(result["algebra"]["maps"]), result["tree"]["input"]

        before, size, _ = review(28)
        self.assertEqual((before["status"], before["program"]["outputs"], size), ("active", [0, 1, 0], 13))
        failed, _, _ = review(35)
        self.assertEqual(failed["program"], before["program"])
        self.assertEqual((failed["status"], failed["retired"]), ("retired", episodes[29]["lesson"]))
        for k, root in ((36, 5), (37, 1), (38, 5)):
            new, size, question = review(k)
            self.assertEqual((new["status"], size, question), ("active", 12, root))
            self.assertEqual(new["program"]["outputs"], [0, 1, 0, 0])
            self.assertEqual(new["program"]["transitions"], [[0, 1], [3, 2], [3, 1], [1, 1]])
            self.assertEqual([r["lesson"] for r in new["trials"]], [e["lesson"] for e in episodes[26:k]])

    def test_no_binary_pair_code_for_five_candidates(self):
        log, view, _ = ordered("53222421212412232212312111111111", 5)
        log.extend([log[-1]] * (256 - len(log)))
        strategy = self.plan(log, view)
        self.assertNotIn("algebra", strategy)
        self.assertIsNone(strategy["language"]["program"])
        self.assertEqual(strategy["language"]["weights"], strategy["boundary"]["weights"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
