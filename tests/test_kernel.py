"""Check raw CJ packets on both targets against exhaustive voting and accounting."""

from itertools import product
from pathlib import Path
from random import Random
import sys
import unittest

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cj import runtime


MODELS = tuple(product(range(-1, 3), range(-1, 3), range(-2, 17), range(2)))
STATUS = (0, 0, 0, 0)


def edit(ref, *, restore=False):
    return (255 if restore else 0, *ref.to_bytes(4, "little"))


def onset(model, x, y, idle):
    a, b, c, d = model
    return min(15, max(1, a*x + b*y + c - d*idle))


def oracle(query, samples, remaining):
    x, y, idle, tick = query
    survivors = [m for m in MODELS if all(
        (t >= onset(m, u, v, i)) == observed for u, v, i, t, observed in samples)]
    times = [onset(m, x, y, idle) for m in survivors]
    if not times:
        return (0, 0 if tick == 255 else tick, -1, 0, 0, 0, 0, 0, 0, 0)
    low, high = min(times), max(times)
    votes = {t: sum(time <= t for time in times) for t in range(1, 15)}
    if tick in (0, 255):
        if low == high:
            tick = low - 1 if tick == 255 and 1 < low <= 14 else min(14, low)
        else:
            # Rank only informative actions. If none fits, retain the
            # unconstrained choice so the refusal still describes the action.
            splits = [t for t, n in votes.items() if 0 < n < len(times)]
            affordable = [t for t in splits if idle + t + 2 <= remaining]
            tick = min(affordable or splits, key=lambda t: abs(2 * votes[t] - len(times)))
    answers = {int(tick >= time) for time in times}
    prediction = answers.pop() if len(answers) == 1 else -1
    rule = survivors[0] if len(survivors) == 1 else (0, 0, 0, 0)
    return len(times), tick, prediction, low, high, votes[tick], *rule


class KernelTests(unittest.TestCase):
    def check(self, query, events=(), *, withdrawn=()):
        payload = bytes(query) + b"".join(map(bytes, events))
        result = runtime.run("kernel", payload, backend="check")

        # Specify withdrawn IDs in each example independently of edit decoding.
        trials = {i: row for i, row in enumerate(events, 1) if row[0] not in (0, 255)}
        active = sorted(trials.keys() - set(withdrawn))
        costs = {i: row[2] + row[3] + 2 for i, row in trials.items()}
        spent = sum(costs.values())
        remaining = 512 - spent
        value = 0
        if events:
            value = events[-1][-1] if len(events) in trials else int(events[-1][0] == 255)
        summary = (len(events), len(trials), spent, remaining, costs.get(len(events), 0), value)
        lines = [summary, withdrawn, active]
        decision = None
        if query != STATUS:
            decision = oracle(query, [trials[i] for i in active], remaining)
            tick = decision[1]
            drive = max(0, tick - query[0])
            cost = tick + query[2] + 2 if tick else 0
            lines.extend([decision, (drive, cost, int(0 < cost <= remaining))])
        expected = "".join(" ".join(map(str, line)) + "\n" for line in lines)
        self.assertEqual(result, expected.encode("ascii"))
        return decision

    def test_earliest_split_and_fixed_tick_consensus(self):
        # No evidence. Ticks 7 and 8 are equally informative.
        self.assertEqual(self.check((1, 1, 0, 0))[:6], (608, 7, -1, 1, 15, 288))
        samples = [(2, 1, 4, 6, 0), (2, 1, 4, 8, 1)]
        for tick, prediction in [(6, 0), (7, -1), (8, 1)]:
            self.assertEqual(self.check((2, 1, 4, tick), samples)[2], prediction)

    def test_clamped_consensus_and_contradiction(self):
        for tick, bit, low in ((1, 1, 1), (14, 0, 15)):
            sample = (3, 3, 2, tick, bit)
            result = self.check((3, 3, 2, 0), [sample] * (512 // (tick + 4)))
            self.assertGreater(result[0], 1)
            self.assertEqual(result[1:5], (tick, bit, low, low))
            for query_tick in (0, 9):
                bad = [sample, (*sample[:4], 1 - bit)]
                self.assertEqual(self.check((1, 1, 0, query_tick), bad)[:3],
                                 (0, query_tick, -1))

    def test_one_rule_predicts_new_inputs_then_loses_support(self):
        samples = []
        for x, y, idle, first in ((1, 1, 0, 5), (2, 1, 0, 7),
                                  (1, 2, 0, 6), (1, 1, 1, 4)):
            samples.extend([(x, y, idle, first - 1, 0), (x, y, idle, first, 1)])
        query = (4, 4, 4, 10)
        unique = self.check(query, samples)
        self.assertEqual(unique, (1, 10, 1, 10, 10, 1, 2, 1, 2, 1))
        self.assertEqual(self.check(query, samples[::-1]), unique)
        self.assertEqual(self.check(query, samples[:-2])[2], -1)

    def test_varied_histories(self):
        rng = Random(97)
        for _ in range(24):
            model = rng.choice(MODELS)
            samples = []
            for _ in range(rng.randrange(1, 18)):
                x, y, idle = rng.randint(1, 4), rng.randint(1, 4), rng.randrange(5)
                t = rng.randint(1, 14)
                samples.append((x, y, idle, t, int(t >= onset(model, x, y, idle))))
            self.check((rng.randint(1, 4), rng.randint(1, 4), rng.randrange(5),
                        rng.choice((0, 255, rng.randint(1, 14)))), samples)

    def test_probe_respects_horizon_and_never_changes_an_observation(self):
        query = (1, 2, 0, 255)
        for rows, tick, answer in [
            ([], 8, -1),
            ([(1, 2, 0, 1, 1)], 1, 1),
            ([(1, 2, 0, 14, 0)], 14, 0),
            ([(1, 2, 0, 1, 0), (1, 2, 0, 2, 1)], 1, 0),
            ([(1, 2, 0, 2, 0), (1, 2, 0, 2, 1)], 0, -1),
        ]:
            self.assertEqual(self.check(query, rows)[1:3], (tick, answer))

    def test_corrections_change_votes_without_renumbering_or_refunding_trials(self):
        self.check(STATUS)
        query = (1, 1, 0, 4)
        history = [(1, 1, 0, 4, 0)] + [edit(1), edit(1, restore=True)] * 128
        history.append((1, 1, 0, 4, 1))  # Trial 258, after 256 edits.
        self.assertEqual(self.check(query, history)[0], 0)
        history.append(edit(258))
        self.check(STATUS, history, withdrawn=[258])
        self.assertEqual(self.check(query, history, withdrawn=[258])[2], 0)
        history.extend([edit(1), edit(258, restore=True)])
        self.assertEqual(self.check(query, history, withdrawn=[1])[2], 1)

    def test_select_affordable_split_or_report_the_unaffordable_action(self):
        query = (1, 1, 0, 0)
        # Spend 506, leaving six units. Forgetting a reading cannot refund it.
        history = [(1, 1, 4, 14, 1)] * 25 + [(1, 1, 0, 4, 0)]
        history.extend(edit(i) for i in range(1, 26))
        # Trial 26 rules out any split before tick 5. The best split is
        # unaffordable, so Soma must refuse it instead of sampling at tick 4.
        refused = self.check(query, history, withdrawn=range(1, 26))
        self.assertGreater(refused[1], 4)
        history.append(edit(26))
        withdrawn = range(1, 27)
        self.assertEqual(self.check(query, history, withdrawn=withdrawn)[1], 4)
        self.assertEqual(self.check((1, 1, 1, 0), history, withdrawn=withdrawn)[1], 3)
        self.assertEqual(self.check((1, 1, 0, 7), history, withdrawn=withdrawn)[1], 7)
        # Exactly exhaust the budget. No trial is affordable on the next query.
        history.append((1, 1, 0, 4, 1))
        self.check(STATUS, history, withdrawn=withdrawn)
        self.check(query, history, withdrawn=withdrawn)

    def test_budget_never_moves_an_agreed_onset_but_permits_a_probe(self):
        history = [(1, 1, 4, 14, 1)] * 24 + [(1, 1, 0, 11, 1)]
        history.extend(edit(i) for i in range(1, 26))
        history.extend([(1, 1, 0, 4, 0), (1, 1, 0, 5, 1)])
        # Six units remain. Tick 5 costs seven, the probe costs exactly six.
        for tick, expected in [(0, (5, 1)), (255, (4, 0)), (6, (6, 1))]:
            decision = self.check((1, 1, 0, tick), history, withdrawn=range(1, 26))
            self.assertEqual(decision[1:3], expected)

    def reject(self, payload, message):
        for backend in ("native", "fabric"):
            with self.subTest(size=len(payload), data=payload[-12:], backend=backend):
                with self.assertRaisesRegex(RuntimeError, message):
                    runtime.run("kernel", payload, backend=backend)

    def test_invalid_edits_fail_on_both_targets(self):
        row = (1, 1, 0, 1, 0)
        for events, error in [
            ([row, edit(0)], "expected a prior trial"),
            ([row, edit(3), row], "expected a prior trial"),
            ([row, edit(1), edit(2)], "expected a prior trial"),
            ([row, edit(0x01000001)], "expected a prior trial"),
            ([row, edit(1), edit(1)], "already withdrawn"),
            ([row, edit(1, restore=True)], "already active"),
            ([row, edit(1), edit(1, restore=True), edit(1, restore=True)], "already active"),
        ]:
            self.reject(bytes(STATUS) + b"".join(map(bytes, events)), error)

    def test_energy_limit_counts_even_withdrawn_observations(self):
        row = (1, 1, 0, 1, 0)
        history = [row] * 170 + [edit(1)]
        self.check((1, 1, 0, 0), history, withdrawn=[1])
        self.reject(bytes(STATUS) + b"".join(map(bytes, history + [row])), "energy exhausted")

    def test_malformed_requests_fail_on_both_targets(self):
        query = bytes((1, 1, 0, 0))
        row = bytes((1, 1, 0, 1, 0))
        valid = query + row
        invalid = [b"", query[:3], valid[:-1], bytes((1, 2, 0, 255, 1, 2, 0, 255, 1))]
        for pos, val in ((0, 0), (1, 5), (2, 5), (3, 15), (4, 5), (5, 0),
                         (6, 5), (7, 0), (7, 15), (8, 2)):
            invalid.append(valid[:pos] + bytes([val]) + valid[pos + 1:])
        for payload in invalid:
            self.reject(payload, "Invalid kernel")


if __name__ == "__main__":
    unittest.main()
