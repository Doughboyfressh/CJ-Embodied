"""Exhaust finite actions independently of the learner's prefix merging."""

import itertools
import random
import sys
import unittest
from functools import lru_cache

if __package__:
    from . import boundary_trials as earlier
else:
    import boundary_trials as earlier
from cj import engine

old = earlier.old
RULES = earlier.RULES
CODES = ((0, 0, 1, 1), (0, 1, 0, 1), (0, 1, 1, 0))


@lru_cache(None)
def graphs(m):
    """Index every transition map, including unreachable and nonminimal maps."""
    # Interpret a table number as 2m digits in base m, low digit first.
    # Bit i of index[e][q] says whether table i sends edge e to state q.
    count = m ** (2 * m)
    index = []
    for e in range(2 * m):
        width = m ** e
        block = "0" * ((m - 1) * width) + "1" * width
        zero = int(block * (count // len(block)), 2)
        index.append([zero << (q * width) for q in range(m)])
    return (1 << count) - 1, index


def matches(m, x, y):
    """Simulate all tables in parallel, without building a machine from the trace."""
    alive, index = graphs(m)
    here = [alive] + [0] * (m - 1)
    emitted = [[0] * m for _ in range(2)]
    crossed = [0] * (2 * m)
    for t, bit in enumerate(y):
        for q, group in enumerate(here):
            # A state cannot emit both bits. Keep one representative of
            # each renaming by requiring q-1 to appear before q.
            alive &= ~(group & emitted[1 - bit][q])
            if q:
                alive &= ~group | emitted[0][q - 1] | emitted[1][q - 1]
            emitted[bit][q] |= group
        if not alive:
            return
        if t == len(y) - 1:
            break  # The destination of the final event is still hidden.
        after = [0] * m
        for q, group in enumerate(here):
            edge = 2 * q + x[t]
            crossed[edge] |= group
            for r, mask in enumerate(index[edge]):
                after[r] |= group & mask
        here = after
    for mask in crossed:
        alive &= mask
    while alive:
        i = alive.bit_length() - 1
        alive ^= 1 << i
        yield tuple(i // m ** e % m for e in range(2 * m))


def describe(edges, classes, events, x, y, conflict):
    """Find the support and all shortest distinguishing words by direct testing."""
    path = [0]
    for event in x[:-1]:
        path.append(edges[2 * path[-1] + event])
    m = len(edges) // 2
    outputs = [y[path.index(a)] for a in range(m)]
    transitions = [list(edges[i:i + 2]) for i in range(0, len(edges), 2)]
    steps = list(zip(path, x[:-1]))
    counts = [[steps.count((a, b)) for b in (0, 1)] for a in range(m)]

    def result(q, word):
        for event in word:
            q = transitions[q][event]
        return outputs[q]

    words = [w for k in range(m) for w in itertools.product((0, 1), repeat=k)]
    distinctions = [[a, b, list(next(w for w in words if result(a, w) != result(b, w)))]
                    for a, b in itertools.combinations(range(m), 2)]
    return dict(classes=list(classes), events=list(events), outputs=outputs, transitions=transitions,
                counts=counts, conflict=conflict, distinctions=distinctions)


def hypotheses(labels, lessons):
    """Return every smallest machine matching the eighteen design solutions."""
    if len(set(labels)) != 4:
        return []
    choices = []
    for classes in CODES:
        y = [classes[i] for i in labels]
        if not 2 <= sum(y[6:]) <= 10:
            continue
        conflict = next(([lessons[i], lessons[j]] for i, j in itertools.combinations(range(6, 18), 2)
                         if y[i - 6:i] == y[j - 6:j] and y[i] != y[j]), None)
        if conflict:
            # The other event code merely swaps the columns of each state
            # emitting one, so these are the three inequivalent choices.
            events = min(c for c in CODES if c != classes)
            choices.append((classes, events, [events[i] for i in labels], y, conflict))
    for m in (2, 3, 4):
        models = [describe(edges, *choice) for choice in choices
                  for edges in matches(m, choice[2], choice[3])]
        if models:
            return models
    return []


def oracle(past, examples, prior, weights, superseded, blocked=False):
    """Score the unique replacement on every held-out solution and the next task."""
    start = 8 * ((len(past) - 28) // 8)
    labels = [RULES.index(k) for k in past[start:]]
    ids = [ref for ref, _ in examples[start:]]
    models = [] if blocked else hypotheses(labels[:18], ids[:18])
    model = models[0] if len(models) == 1 else None
    report = dict(status="none", weights=list(weights), program=model, state=None, predicted=None,
                  members=[], retired=None, trials=[])
    if model is None:
        return report
    classes = model["classes"]
    states = [0]
    for label in labels:
        states.append(model["transitions"][states[-1]][model["events"][label]])
    rows = report["trials"]
    for t in range(18, len(states)):
        prediction = model["outputs"][states[t]]
        proposed = [5 if c == prediction else 1 for c in classes]
        if t == len(labels):
            members = [i for i, w in enumerate(proposed, 1) if w == 5]
            report.update(state=states[t], predicted=prediction, members=members)
            break
        phase = "check" if t < 24 else "validation" if t < 28 else "monitor"
        rows.append(dict(lesson=ids[t], phase=phase, state=states[t], predicted=prediction,
                         actual=classes[labels[t]], cost=len(old.paths(tuple(proposed))[labels[t]]),
                         baseline=prior[t - 18]["baseline"], uniform=2))

    def correct(row):
        return row["predicted"] == row["actual"]

    for window, rejection in ((rows[:6], "outscored"), (rows[6:10], "rejected")):
        gains = [sum(row[key] - row["cost"] for row in window) for key in ("baseline", "uniform")]
        if not all(map(correct, window)) or min(gains) <= 0:
            report["status"] = rejection
            return report
    for row in rows[10:]:
        if not correct(row) or row["cost"] > min(row["baseline"], row["uniform"]):
            report.update(status="retired", retired=row["lesson"])
            return report
    if superseded:
        report["status"] = "superseded"
    else:
        report.update(status="active", weights=proposed)
    return report


def forecast(past, examples):
    _, revision = old.forecast(RULES, past, old.CUTS, [ref for ref, _ in examples])
    evolution, _ = old.lineage(RULES, past, revision)
    trials = evolution["trials"]
    active = "active" in (revision["status"], evolution["status"])
    utility = old.utility(past, trials, evolution["weights"], active)
    active = active or utility["status"] == "active"
    rep = old.oracle(past, examples, RULES, trials, utility["weights"], active)
    boundary = earlier.oracle(past, examples, trials, rep["weights"], active, rep["program"] is not None)
    blocked = rep["program"] is not None or boundary["program"] is not None
    replacement = oracle(past, examples, trials, boundary["weights"], active, blocked)
    return replacement, boundary, rep, utility


class LanguageTrials(unittest.TestCase):
    extra_cases = 0
    sequence = "pppppqpppppqrpqqsrpqqsrpppqpqrppqqrp"

    def check_algebra(self, past, model, algebra):
        """Verify action on every starting state, closure and minimal spellings."""
        edges = model["transitions"]
        words, maps = algebra["words"], algebra["maps"]

        def effect(word):
            image = list(range(len(edges)))
            for bit in word:
                image = [edges[q][int(bit)] for q in image]
            return image

        def rank(word):
            return len(word), word

        self.assertEqual(words[0], "")
        self.assertEqual(words, sorted(set(words), key=rank))
        self.assertEqual(maps, list(map(effect, words)))
        self.assertEqual(len(maps), len(set(map(tuple, maps))))
        self.assertEqual(len(algebra["append"]), len(words))
        for word, row in zip(words, algebra["append"]):
            self.assertEqual(len(row), 2)
            for bit, target in zip("01", row):
                # Every one-event extension has a representative at least
                # as short and early. Inductively this holds for all words.
                self.assertEqual(maps[target], effect(word + bit))
                self.assertLessEqual(rank(words[target]), rank(word + bit))
        reset = next((word for word, image in zip(words, maps) if len(set(image)) == 1), None)
        self.assertEqual(algebra["reset"], reset)
        self.assertEqual(algebra["commute"], effect("01") == effect("10"))
        start = 8 * ((len(past) - 28) // 8)
        events = [model["events"][RULES.index(k)] for k in past[start:]]
        self.assertEqual(maps[algebra["current"]], effect(events))

    def run_case(self, past):
        log, _, value, examples = old.prepare(past)
        expected, boundary, rep, utility = forecast(past, examples)
        audit = engine.run(log, view=len(log), audit=True)[-1]
        plan = audit["strategy"]
        self.assertEqual(plan["language"], expected)
        if expected["program"]:
            self.check_algebra(past, expected["program"], plan["algebra"])
        else:
            self.assertNotIn("algebra", plan)
        self.assertEqual(plan["representation"], rep)
        self.assertEqual({k: v for k, v in plan["boundary"].items() if k != "extrapolation"}, boundary)
        bank = {x: [value(k, x) for k in RULES] for x in (1, 2, 3)}
        forced = utility["input"] if utility["status"] == "active" else None
        options = old.trees([1, 2, 3, 4], bank, expected["weights"])
        rank, tree = min((r, t) for r, t in options if forced is None or t["input"] == forced)
        self.assertEqual((plan["cost"], plan["depth"], plan["tree"]), (rank[0], rank[1], tree))
        self.assertEqual(audit["challenge"]["input"], tree["input"])
        return expected

    def test_same_six_raw_solutions_force_opposite_outputs(self):
        past = self.sequence[:28]
        self.assertEqual(past[:6], past[6:12])
        self.assertEqual((past[6], past[12]), ("p", "r"))
        result = self.run_case(past)
        self.assertEqual(result["status"], "active")
        model = result["program"]
        self.assertEqual(model["conflict"], [111, 135])
        self.assertEqual(model["outputs"], [0, 0, 1])
        self.assertEqual(model["classes"], [0, 0, 1, 1])
        self.assertEqual(model["events"], [0, 1, 0, 1])
        self.assertEqual(model["counts"], [[6, 2], [5, 2], [1, 1]])
        self.assertIn([0, 1, [1]], model["distinctions"])
        # In this machine, q takes 0 to 1, p preserves both 0 and 1,
        # and q distinguishes them. Thus p^k q and q p^k q give opposite
        # forecasts for arbitrarily large k, despite an identical suffix.
        self.assertEqual(model["transitions"], [[0, 1], [1, 2], [0, 2]])
        rows = result["trials"]
        totals = [[sum(r[key] for r in group) for key in ("cost", "baseline", "uniform")]
                  for group in (rows[:6], rows[6:])]
        self.assertEqual(totals, [[9, 12, 12], [5, 7, 8]])

    def test_earlier_event_changes_the_plan_after_eleven_identical_solutions(self):
        suffix = "p" * 10 + "q"
        left, right = (self.sequence[:23] + k + suffix for k in "pq")
        self.assertEqual([c in "pq" for c in left], [c in "pq" for c in right])
        self.assertEqual(left[-11:], right[-11:])
        for past, state, members, answer, question in (
                (left, 1, [1, 2], "p", 1), (right, 2, [3, 4], "s", 3)):
            result = self.run_case(past)
            self.assertEqual((result["status"], result["state"], result["members"]),
                             ("active", state, members))
            # Deliver the actual response to CJ's first question and check
            # that the planner still needs a measurement to identify a rule.
            log, ids, value, _ = old.prepare(past)
            audit = engine.run(log, view=len(log), audit=True)[-1]
            self.assertEqual(audit["challenge"]["input"], question)
            self.assertFalse(any(audit["permissions"].values()))
            branch = log + [f"teach w {question} {value(answer, question)}"]
            solved = engine.run(branch, view=len(log), audit=True)[-2]
            self.assertEqual([op["branches"] for op in solved["stages"][0]["operators"]],
                             [[ids[answer]]])

    def test_sizes_and_distinguishing_words(self):
        two = self.run_case("qqpsprprpsqqqqprprprpspspspr")
        self.assertEqual(two["status"], "active")
        self.assertEqual(two["program"]["transitions"], [[1, 0], [0, 0]])
        four = self.run_case("psqsqqpspqrqsprpqsprppqsprqr")
        self.assertEqual(four["status"], "active")
        self.assertEqual(four["program"]["transitions"], [[1, 0], [2, 2], [2, 3], [2, 0]])
        self.assertIn([1, 3, [1, 0]], four["program"]["distinctions"])

    def test_all_three_partitions_and_prediction_alone_is_insufficient(self):
        for order, code, status in (("pqrs", CODES[0], "active"), ("prqs", CODES[1], "outscored"),
                                    ("psqr", CODES[2], "active")):
            past = self.sequence[:28].translate(str.maketrans(RULES, order))
            result = self.run_case(past)
            model = result["program"]
            self.assertEqual(model["classes"], list(code))
            self.assertEqual(model["transitions"], [[0, 1], [1, 2], [0, 2]])
            self.assertTrue(all(t["predicted"] == t["actual"] for t in result["trials"]))
            self.assertEqual(result["status"], status)
            if status == "outscored":
                self.assertEqual([row["cost"] for row in result["trials"]], [2] * 10)

    def test_later_evidence_cannot_choose_between_four_minimum_fits(self):
        past = "pprsqrrrsprrsqrrsprrrrrsprrs"
        labels = [RULES.index(k) for k in past]
        models = hypotheses(labels[:18], range(18))
        scores = []
        for model in models:
            q = score = 0
            for i, label in enumerate(labels):
                if i >= 18:
                    score += model["outputs"][q] == model["classes"][label]
                q = model["transitions"][q][model["events"][label]]
            scores.append(score)
        self.assertEqual(sorted(scores), [8, 9, 9, 10])
        result = self.run_case(past)
        self.assertEqual(result["status"], "none")
        self.assertIsNone(result["program"])

    def test_failure_windows_and_priority(self):
        past = self.sequence[:32]
        learned = self.run_case(past)
        self.assertEqual(learned["status"], "active")
        for t, status in ((18, "outscored"), (27, "rejected"), (28, "retired")):
            result = self.run_case(past[:t] + "r" + past[t + 1:])
            self.assertEqual(result["program"], learned["program"])
            self.assertEqual(result["status"], status)
            if status == "retired":
                self.assertEqual(result["retired"], result["trials"][10]["lesson"])
        prior = self.run_case("prqrqsrpsrpssrpssssrpssssrps")
        self.assertEqual(prior["status"], "superseded")

    def test_unselected_teachers(self):
        rng = random.Random(78101)
        for _ in range(3 + self.extra_cases):
            m = rng.randint(2, 4)
            outputs = rng.choices(range(2), k=m)
            edges = rng.choices(range(m), k=2 * m)
            names = rng.sample(RULES, 4)
            q = 0
            history = []
            for event in rng.choices(range(2), k=rng.randint(28, 36)):
                history.append(names[2 * outputs[q] + event])
                q = edges[2 * q + event]
            self.run_case("".join(history))


if __name__ == "__main__":
    if "--full" in sys.argv:
        sys.argv.remove("--full")
        LanguageTrials.extra_cases = 40
    unittest.main(verbosity=2)
