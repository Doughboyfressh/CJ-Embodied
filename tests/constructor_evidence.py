"""Verify the state lower bound without consulting a learned transition table."""

import unittest
from itertools import combinations, product

if __package__:
    from .evolution_limits import ordered
    from .evolution_trials import prepare, RULES
else:
    from evolution_limits import ordered
    from evolution_trials import prepare, RULES
from cj import engine
from cj.constructor_evidence import evidence


def witnesses(events, outputs, positions):
    """Compare literal event prefixes, stopping at the first output disagreement."""
    result = []
    for a, b in combinations(positions, 2):
        i, j = a - 17, b - 17
        for n in range(len(outputs) - j):
            if events[i:i + n] == events[j:j + n] and outputs[i + n] != outputs[j + n]:
                result.append([a, b, n])
                break
        else:
            return None
    return result


def brute(events, outputs):
    """Try every subset in decreasing order of size, breaking ties by position."""
    positions = range(17, 17 + len(outputs))
    for n in range(len(outputs), -1, -1):
        for subset in combinations(positions, n):
            splits = witnesses(events, outputs, subset)
            if splits is not None:
                return dict(positions=list(subset), splits=splits)


class ConstructorEvidence(unittest.TestCase):
    def test_all_short_binary_traces(self):
        for n in range(7):
            for bits in product((0, 1), repeat=2 * n):
                x, y = bits[:n], bits[n:]
                self.assertEqual(evidence(x, y), brute(x, y), (x, y))
        with self.assertRaises(ValueError):
            evidence([0, 1], [0])

    def test_last_observed_output_can_force_every_position_apart(self):
        y = [0] * 25 + [1]
        x = [0] * 26
        proof = evidence(x, y)
        self.assertEqual(proof["positions"], list(range(17, 43)))
        self.assertEqual(proof["splits"], witnesses(x, y, proof["positions"]))
        self.assertIn([17, 18, 24], proof["splits"])
        self.assertEqual(evidence(x[:-1] + [1], y), proof)
        self.assertEqual(evidence(x[:-1], y[:-1]), dict(positions=[17], splits=[]))

    def check_trace(self, log, view, candidates):
        strategy = engine.run(log, view=view, audit=True)[-1]["strategy"]
        report, built = strategy["constructor"], strategy["construction"]
        source = report["program"]["source"]
        x = [source["events"][i] for i in candidates[17:]]
        y = [source["classes"][i] for i in candidates[17:]]
        self.assertEqual(built["design_evidence"], brute(x[:9], y[:9]))
        proof = built["evidence"]
        positions = proof["positions"]
        self.assertEqual(positions, sorted(set(positions)))
        self.assertTrue(all(17 <= i < len(candidates) for i in positions))
        required = witnesses(x, y, positions)
        self.assertIsNotNone(required)
        self.assertEqual(proof["splits"], required)
        # Only an exact fit must realize every observed distinction.
        if all(t["actual"] == t["predicted"] for t in report["trials"]):
            q = built["blocks"][0]
            states = []
            for t, (event, actual) in enumerate(zip(x, y), 17):
                self.assertEqual(built["outputs"][q], actual)
                if t in positions:
                    states.append(q)
                q = built["transitions"][q][event]
            self.assertEqual(len(set(states)), len(positions))
            self.assertLessEqual(len(positions), len(built["outputs"]))
        return report, built

    def test_ten_distinctions_witnessed_in_a_seventeen_state_machine(self):
        log, view, episodes = ordered("14344333423313243331313312431413344443")
        for count in (36, 37, 38):
            prefix = log[:episodes[count - 1]["lesson"]]
            choices = [row["candidate"] - 1 for row in episodes[:count]]
            report, built = self.check_trace(prefix, view, choices)
            self.assertEqual(report["status"], "active")
            self.assertEqual(len(built["outputs"]), 17)
            self.assertEqual(len(built["design_evidence"]["positions"]), 8)
            self.assertEqual(built["evidence"]["positions"], [*range(17, 25), 30, 31])
            self.assertEqual(len(built["evidence"]["splits"]), 45)

    def test_failed_model_cannot_erase_observed_distinctions(self):
        def replay(history):
            log, _, _, _ = prepare(history)
            return self.check_trace(log, len(log), [RULES.index(k) for k in history])

        history = "sqrqrqrpqqqqpsppsqqpqprqrqprppspqpsp"
        good, active = replay(history)
        bad, failed = replay(history[:26] + "r" * 9 + "q")
        self.assertEqual((good["status"], bad["status"]), ("active", "outscored"))
        self.assertEqual(good["program"], bad["program"])
        self.assertEqual(active["design_evidence"], failed["design_evidence"])
        self.assertEqual(active["outputs"], failed["outputs"])
        self.assertEqual(len(active["outputs"]), 6)
        self.assertEqual(len(active["evidence"]["positions"]), 5)
        self.assertEqual(len(failed["evidence"]["positions"]), 14)


if __name__ == "__main__":
    unittest.main(verbosity=2)
