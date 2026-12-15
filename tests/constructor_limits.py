"""Verify the size of a generated action and the evidence for needing it."""

import itertools
import unittest

if __package__:
    from .evolution_limits import ordered
    from .evolution_trials import RULES, prepare
else:
    from evolution_limits import ordered
    from evolution_trials import RULES, prepare
from cj import engine


class ConstructorLimits(unittest.TestCase):
    def plan(self, log, view, episodes):
        results = engine.run(log, view=view, audit=True)
        self.assertEqual(results[view], results[-2])
        self.assertFalse(results[-2]["act"] or results[-2]["learn"])
        strategy = results[-1]["strategy"]
        self.assertEqual(strategy["tree"]["input"], results[-1]["challenge"]["input"])
        self.assertEqual(strategy["evaluation"]["episodes"], episodes)
        for earlier in ("representation", "boundary", "language"):
            self.assertIsNone(strategy[earlier]["program"])
        self.assertEqual(strategy["constructor"]["status"], "active")
        return strategy

    def full(self, history):
        log, _, _, examples = prepare(history, ask_first=True)
        view = log.index("predict w 2") + 1
        # Duplicate saves fill the journal without advancing the learned rule.
        log.extend([log[-1]] * (256 - len(log)))
        self.assertEqual(len(log), 256)
        episodes = [dict(lesson=i, candidate=RULES.index(k) + 1) for i, k in examples]
        return self.plan(log, view, episodes)

    def check_action(self, strategy, word, reachable, minimum):
        report, action = strategy["constructor"], strategy["construction"]
        source = report["program"]["source"]
        self.assertEqual(report["program"]["word"], word)
        edges, outputs = source["transitions"], source["outputs"]
        self.assertEqual(len(outputs), 4)
        labels = [r["candidate"] - 1 for r in strategy["evaluation"]["episodes"]]
        events = [source["events"][k] for k in labels]

        def walk(q, path):
            for x in path:
                q = edges[q][x]
            return q

        def step(h, x):
            # Trace each source state separately through the old history
            # function and event. Never use the reported quotient to do it.
            result = []
            for q in range(len(outputs)):
                for symbol in word:
                    q = h[q] if symbol == "H" else edges[q][x]
                result.append(q)
            return tuple(result)

        seed = tuple(walk(q, events[:17]) for q in range(len(outputs)))
        self.assertEqual(action["seed"], list(seed))
        seen, todo = set(), [seed]
        while todo:
            h = todo.pop()
            if h not in seen:
                seen.add(h)
                todo.extend(step(h, x) for x in (0, 1))
        maps = list(map(tuple, action["maps"]))
        self.assertCountEqual(maps, seen)
        self.assertEqual(len(maps), reachable)
        self.assertEqual(len(action["blocks"]), reachable)
        block = dict(zip(maps, action["blocks"]))
        self.assertEqual(set(block.values()), set(range(minimum)))
        for field in ("outputs", "transitions", "signatures"):
            self.assertEqual(len(action[field]), minimum)

        # Congruence gives an upper bound. To prove no further merge is
        # possible, replay every distinguishing suffix on every raw map.
        self.assertEqual(action["probes"][0], "")
        for h, b in block.items():
            self.assertEqual(action["outputs"][b], outputs[h[0]])
            self.assertEqual(action["transitions"][b], [block[step(h, x)] for x in (0, 1)])
            bits = []
            for probe in action["probes"]:
                v = h
                for x in probe:
                    v = step(v, int(x))
                bits.append(str(outputs[v[0]]))
            self.assertEqual("".join(bits), action["signatures"][b])
        self.assertEqual(len(set(action["signatures"])), minimum)

        h = seed
        for k, x in zip(labels[17:], events[17:]):
            self.assertEqual(outputs[h[0]], source["classes"][k])
            h = step(h, x)
        self.assertEqual(report["map"], list(h))
        self.assertEqual(action["current"], block[h])
        self.assertEqual(report["predicted"], outputs[h[0]])

    def check_observations(self, strategy, positions, stop):
        # This lower bound uses observations only, under the fixed source
        # coding. Equal states on an equal event prefix must give equal
        # outputs. Find a witnessed contradiction for every pair of starts.
        source = strategy["constructor"]["program"]["source"]
        labels = [r["candidate"] - 1 for r in strategy["evaluation"]["episodes"][:stop]]
        x = [source["events"][i] for i in labels]
        y = [source["classes"][i] for i in labels]
        for i, j in itertools.combinations(positions, 2):
            self.assertTrue(any(x[i:i+d] == x[j:j+d] and y[i+d] != y[j+d]
                                for d in range(stop - j)), (i, j))

    def test_distinguish_all_68_generated_maps(self):
        self.check_action(self.full("pqssprqpqrqssprqqrppqssrqqqsqpqrqsss"), "XHX", 68, 68)

    def test_last_event_changes_future_reachability_without_changing_outcomes(self):
        prefix = "rsqqrsqqrsprppsrsqrssqrsqsrssqrrrsr"
        left, right = [self.full(prefix + label) for label in "sr"]
        a, b = left["constructor"], right["constructor"]
        self.assertEqual(a["program"], b["program"])
        for key in ("actual", "predicted", "map"):
            self.assertEqual([t[key] for t in a["trials"]], [t[key] for t in b["trials"]])
        self.assertEqual((left["tree"]["input"], right["tree"]["input"]), (1, 3))

        # Sixty-four states are reachable from the original seed. Which
        # ones can still be reached after deployment depends on the event.
        for strategy, size in ((left, 4), (right, 52)):
            self.check_action(strategy, "XXHX", 64, 64)
            action = strategy["construction"]
            seen, todo = set(), [action["current"]]
            while todo:
                q = todo.pop()
                if q not in seen:
                    seen.add(q)
                    todo.extend(action["transitions"][q])
            self.assertEqual(len(seen), size)

    def test_same_source_and_seed_give_different_actions(self):
        prefix = "prsrrsssrqsspsqrsr"
        left = self.full(prefix + "srpssssqrsssqrspsr")
        right = self.full(prefix + "sssssrpprsspsqsspr")
        self.assertEqual(left["constructor"]["program"]["source"],
                         right["constructor"]["program"]["source"])
        self.assertEqual(left["construction"]["seed"], right["construction"]["seed"])
        self.check_action(left, "HXHHH", 22, 21)
        self.check_action(right, "XHXXHHH", 12, 12)
        self.check_observations(left, [21, 22, 23, 24, 25, 27, 28, 29, 30], 36)
        self.assertEqual((left["tree"]["input"], right["tree"]["input"]), (3, 1))

    def test_observed_lower_bound_meets_the_generated_upper_bound(self):
        log, view, episodes = ordered("23324423324412144144311141124143111241")
        strategy = self.plan(log, view, episodes)
        # The action reproduces the whole trace from position 17 using
        # nine states. The trace already requires nine before monitoring.
        self.check_action(strategy, "HXXHXX", 9, 9)
        self.check_observations(strategy, [17, 19, 21, 22, 23, 24, 28, 30, 32], 36)
        trials = strategy["constructor"]["trials"]
        self.assertEqual([sum(t[k] for t in trials) for k in ("cost", "baseline", "uniform")],
                         [15, 24, 24])

    def test_nested_alternatives_require_eight_states_before_validation(self):
        log, view, episodes = ordered("14344333423313243331313312431413344443")
        self.assertEqual((len(log), episodes[-1]["lesson"]), (256, 256))
        final = self.plan(log, view, episodes)
        self.check_observations(final, range(17, 25), 26)
        self.check_observations(final, [*range(17, 25), 30, 31], 36)
        report = final["constructor"]
        self.assertEqual(report["program"]["source"]["classes"], [0, 1, 0, 1])
        self.assertEqual(report["program"]["source"]["events"], [0, 0, 1, 1])
        for count, costs in ((36, [13, 20, 20]), (37, [14, 21, 22]), (38, [16, 24, 24])):
            end = episodes[count - 1]["lesson"]
            strategy = final if count == 38 else self.plan(log[:end], view, episodes[:count])
            self.check_action(strategy, "HHXXHX", 18, 17)
            self.assertEqual(strategy["tree"]["input"], 5)
            self.assertEqual(strategy["constructor"]["program"], report["program"])
            trials = strategy["constructor"]["trials"]
            self.assertEqual(trials, report["trials"][:count - 26])
            self.assertEqual([sum(t[k] for t in trials) for k in ("cost", "baseline", "uniform")],
                             costs)


if __name__ == "__main__":
    unittest.main()
