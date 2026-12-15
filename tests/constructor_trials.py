"""Check synthesized update words by simulating the whole syntax in parallel."""

import itertools
import random
import sys
import unittest
from functools import lru_cache

if __package__:
    from . import language_trials as language
else:
    import language_trials as language
from cj import engine

old = language.old
RULES = old.RULES
WORDS = ["".join(w) for width in range(2, 8)
         for w in itertools.product("HX", repeat=width) if len(set(w)) == 2]
ALL = (1 << len(WORDS)) - 1
# Each bit denotes a *spelling*. Two words can act identically on the
# observed machine while meaning different things on another machine.
MASKS = [(sum(1 << i for i, w in enumerate(WORDS) if w[pos:pos + 1] == "H"),
          sum(1 << i for i, w in enumerate(WORDS) if w[pos:pos + 1] == "X"))
         for pos in range(7)]


def shortest(source, events, actual):
    """Simulate all words with bit-set relations on source states."""
    edges, outputs = source["transitions"], source["outputs"]
    states = range(len(outputs))
    identity = [[ALL if i == j else 0 for j in states] for i in states]
    initial = list(states)
    for event in events[:17]:
        initial = [edges[q][event] for q in initial]
    history = [identity[q] for q in initial]
    alive = ALL
    for event, target in zip(events[17:25], actual[18:26]):
        # history[i][j] names the words whose previous expansion maps
        # state i to j. A finished word stays at its current destination.
        rows = identity
        for h, x in MASKS:
            after = []
            for row in rows:
                result = [bits & ~(h | x) for bits in row]
                for q, bits in enumerate(row):
                    result[edges[q][event]] |= bits & x
                    for j, previous in enumerate(history[q]):
                        result[j] |= bits & h & previous
                after.append(result)
            rows = after
        history = rows
        alive &= sum(history[0][j] for j in states if outputs[j] == target)
        if not alive:
            return []
    fits = [w for i, w in enumerate(WORDS) if alive & (1 << i)]
    return [w for w in fits if len(w) == len(fits[0])]


def trace(source, word, labels):
    """Expand the word as a nested sequence of actions, sharing subcalls."""
    edges, outputs = source["transitions"], source["outputs"]
    events = [source["events"][k] for k in labels]

    @lru_cache(None)
    def apply(t, q):
        if t == 0:
            return q
        for symbol in ("HX" if t <= 17 else word):
            q = apply(t - 1, q) if symbol == "H" else edges[q][events[t - 1]]
        return q

    q = 0
    for t, event in enumerate(events, 1):
        q = edges[q][event]
        if t >= 18:
            yield t, event, [apply(t, i) for i in range(len(outputs))], outputs[q]


def fit(labels, lessons):
    """Use 26 local solutions, with the previous review's own source gates."""
    assert len(labels) == len(lessons) == 26
    models = language.hypotheses(labels[:18], lessons[:18])
    if len(models) != 1:
        return None
    if (next(old.hypotheses(labels[:18], 4), None) is not None
            or next(language.earlier.hypotheses(labels[:18], lessons[:18]), None) is not None):
        return None
    source = models[0]
    actual = [source["classes"][k] for k in labels]
    events = [source["events"][k] for k in labels]
    if len(set(events[17:25])) < 2 or len(set(actual[18:])) < 2:
        return None
    choices = shortest(source, events, actual)
    if len(choices) != 1 or choices[0] == "HX":
        return None
    # HX would be a shortest fit if ordinary composition never failed.
    word = choices[0]
    design = [dict(lesson=lessons[t], event=x, map=h, actual=actual[t], ordinary=y)
              for t, x, h, y in trace(source, word, labels[:25])]
    assert all(source["outputs"][row["map"][0]] == row["actual"] for row in design)
    assert any(row["ordinary"] != row["actual"] for row in design)
    return dict(source=source, word=word, design=design)


def oracle(past, examples, prior, weights, superseded, blocked=False):
    """Predict before each answer arrives and price both candidate groups."""
    start = 8 * ((len(past) - 36) // 8)
    labels = [RULES.index(k) for k in past[start:]]
    ids = [ref for ref, _ in examples[start:]]
    model = None if blocked else fit(labels[:26], ids[:26])
    report = dict(status="none", weights=list(weights), program=model, map=[],
                  predicted=None, members=[], retired=None, trials=[])
    if model is None:
        return report
    source = model["source"]
    rows = report["trials"]
    for t, _, h, y in trace(source, model["word"], labels):
        if t < 26:
            continue
        prediction = source["outputs"][h[0]]
        proposed = [5 if c == prediction else 1 for c in source["classes"]]
        if t == len(labels):
            report.update(map=h, predicted=prediction, members=[i for i, w in enumerate(proposed, 1) if w == 5])
            break
        phase = "check" if t < 32 else "validation" if t < 36 else "monitor"
        rows.append(dict(lesson=ids[t], phase=phase, map=h, predicted=prediction,
                         actual=source["classes"][labels[t]], ordinary=y,
                         cost=len(old.paths(tuple(proposed))[labels[t]]),
                         baseline=prior[t - 26]["baseline"], uniform=2))

    for window, rejection in ((rows[:6], "outscored"), (rows[6:10], "rejected")):
        cost, baseline, uniform = (sum(r[key] for r in window) for key in ("cost", "baseline", "uniform"))
        if any(r["predicted"] != r["actual"] for r in window) or cost >= min(baseline, uniform):
            report["status"] = rejection
            return report
    for row in rows[10:]:
        if row["predicted"] != row["actual"] or row["cost"] > min(row["baseline"], row["uniform"]):
            report.update(status="retired", retired=row["lesson"])
            return report
    if superseded:
        report["status"] = "superseded"
    else:
        report.update(status="active", weights=proposed)
    return report


def forecast(past, examples):
    assert len(past) >= 36
    _, revision = old.forecast(RULES, past, old.CUTS, [ref for ref, _ in examples])
    evolution, _ = old.lineage(RULES, past, revision)
    trials = evolution["trials"]
    active = "active" in (revision["status"], evolution["status"])
    utility = old.utility(past, trials, evolution["weights"], active)
    active = active or utility["status"] == "active"
    rep = old.oracle(past, examples, RULES, trials, utility["weights"], active)
    boundary = language.earlier.oracle(past, examples, trials, rep["weights"], active, rep["program"] is not None)
    blocked = rep["program"] is not None or boundary["program"] is not None
    machine = language.oracle(past, examples, trials, boundary["weights"], active, blocked)
    result = oracle(past, examples, trials, machine["weights"], active, blocked or machine["program"] is not None)
    return result, machine, boundary, rep, utility


class ConstructorTrials(unittest.TestCase):
    extra_cases = 0
    expansion = "sqrqrqrpqqqqpsppsqqpqprqrqprppspqpsp"
    sequence = "ppsssrpprqpprqqpqrrpssrqsrpqpsssrpqp"

    def run_case(self, past):
        log, _, value, examples = old.prepare(past)
        expected, machine, boundary, rep, utility = forecast(past, examples)
        audit = engine.run(log, view=len(log), audit=True)[-1]
        plan = audit["strategy"]
        self.assertEqual(plan["constructor"], expected)
        self.assertEqual("construction" in plan, expected["program"] is not None)
        self.assertEqual(plan["language"], machine)
        self.assertEqual({k: v for k, v in plan["boundary"].items() if k != "extrapolation"}, boundary)
        self.assertEqual(plan["representation"], rep)
        self.assertEqual(plan["utility"], utility)
        bank = {x: [value(k, x) for k in RULES] for x in (1, 2, 3)}
        forced = utility["input"] if utility["status"] == "active" else None
        options = old.trees([1, 2, 3, 4], bank, expected["weights"])
        rank, tree = min((r, t) for r, t in options if forced is None or t["input"] == forced)
        self.assertEqual((plan["cost"], plan["depth"], plan["tree"]), (rank[0], rank[1], tree))
        self.assertEqual(audit["challenge"]["input"], tree["input"])
        return expected

    def test_reusing_a_failed_machine_as_an_action_on_every_state(self):
        history = self.expansion
        log, _, _, examples = old.prepare(history, ask_first=True)
        view = log.index("predict w 2") + 1
        before = engine.run(log[:examples[34][0]], view=view, audit=True)[-1]["strategy"]
        self.assertNotIn("constructor", before)
        self.assertEqual(before["language"]["status"], "outscored")
        after = engine.run(log, view=view, audit=True)[-1]["strategy"]
        self.assertEqual(after["constructor"], forecast(history, examples)[0])
        model = after["constructor"]["program"]
        self.assertEqual(model["source"], before["language"]["program"])
        self.assertEqual(model["word"], "HXHH")

        # Check actual string expansion while tractable. Continue via
        # the function semantics when it outgrows a literal simulation.
        bits = [RULES.index(c) % 2 for c in history]
        expanded = bits[:17]
        for x, row in zip(bits[17:], model["design"][:6]):
            expanded = expanded + [x] + expanded + expanded
            image = [0, 1, 2]
            for bit in expanded:
                image = [model["source"]["transitions"][i][bit] for i in image]
            self.assertEqual(row["map"], image)
        report = self.run_case(history)
        self.assertEqual(report["status"], "active")
        rows = report["trials"]
        self.assertEqual(sum(r["actual"] == r["ordinary"] for r in rows), 2)
        self.assertEqual(sum(r["actual"] == r["predicted"] for r in rows), 10)
        self.assertEqual([sum(r[key] for r in rows) for key in ("cost", "baseline", "uniform")],
                         [12, 20, 20])

    def test_both_orders_and_full_word_budget(self):
        for history, word, states in (("qrrpqrppsqrppsqsspspqpqpprqqqsprppqq", "XH", 4),
                                      ("rpsrqsrrpssrrprrprsssrsrprsssssssrqr", "XXHXXXX", 3)):
            result = self.run_case(history)
            self.assertEqual(result["status"], "active")
            self.assertEqual(result["program"]["word"], word)
            self.assertEqual(len(result["map"]), states)

    def test_relabeling_preserves_accuracy_but_can_remove_the_cost_gain(self):
        for names, code, status in zip(("pqrs", "prqs", "psqr"), language.CODES,
                                       ("active", "outscored", "active")):
            result = self.run_case(self.expansion.translate(str.maketrans("pqrs", names)))
            model = result["program"]
            self.assertEqual(model["word"], "HXHH")
            self.assertEqual(model["source"]["classes"], list(code))
            self.assertTrue(all(r["actual"] == r["predicted"] for r in result["trials"]))
            self.assertEqual(result["status"], status)

    def test_last_design_event_and_held_out_data_cannot_refit_the_word(self):
        past = self.sequence
        learned = self.run_case(past)
        self.assertEqual(learned["status"], "active")
        self.assertEqual(learned["program"]["word"], "XHXX")
        for t, replacement, status in ((25, "s", "outscored"), (26, "r", "outscored"),
                                       (32, "p", "rejected")):
            result = self.run_case(past[:t] + replacement + past[t + 1:])
            self.assertEqual(result["program"], learned["program"])
            self.assertEqual(result["status"], status)
            if t == 25:
                self.assertNotEqual(result["trials"][0]["predicted"], learned["trials"][0]["predicted"])
        for k, image, bit in (("r", [1, 1, 1], 0), ("s", [2, 2, 2], 1)):
            result = self.run_case(past + k)
            self.assertEqual((result["status"], result["map"], result["predicted"]), ("active", image, bit))
        retired = self.run_case(past + "p")
        self.assertEqual(retired["status"], "retired")
        self.assertEqual(retired["retired"], retired["trials"][-1]["lesson"])
        prior = self.run_case("qqpspsprprqpsqpsprrrrsqqqppqqpqpqpqp")
        self.assertEqual(prior["status"], "superseded")

    def test_even_perfect_later_evidence_cannot_break_a_design_tie(self):
        history = "ppsssrpprqpprqqpqrqsssssrpqqprpqprqr"
        labels = [RULES.index(k) for k in history]
        source, = language.hypotheses(labels[:18], range(18))
        xs = [source["events"][k] for k in labels]
        ys = [source["classes"][k] for k in labels]
        choices = shortest(source, xs, ys)
        self.assertEqual(choices, ["HXX", "XHX"])
        scores = [sum(source["outputs"][h[0]] == ys[t]
                      for t, _, h, _ in trace(source, word, labels[:-1]) if t >= 26)
                  for word in choices]
        self.assertEqual(scores, [10, 3])
        self.assertIsNone(self.run_case(history)["program"])

    def test_unique_word_still_needs_a_contradiction_diversity_and_no_earlier_fit(self):
        prefix = "qrpprsprqprspppqpp"
        source, = language.hypotheses([RULES.index(k) for k in prefix], range(18))
        for continuation, word, x_count, y_count in (
                ("pqrrrpprsprqrprsrp", "HX", 2, 2),
                ("prppprprpprrprrrpp", "XH", 2, 1),
                ("qpqpqpqpprprppprrr", "HXX", 1, 2),
                ("qrpprprpprprppprrr", "HXX", 2, 2)):
            past = prefix + continuation
            labels = [RULES.index(k) for k in past]
            xs = [source["events"][k] for k in labels]
            ys = [source["classes"][k] for k in labels]
            self.assertEqual(shortest(source, xs, ys), [word])
            self.assertEqual((len(set(xs[17:25])), len(set(ys[18:26]))), (x_count, y_count))
            if word != "HX" and x_count == y_count == 2:
                # A current boundary fit has priority even when outscored.
                self.assertEqual(fit(labels[:26], range(26))["word"], word)
                self.assertEqual(forecast(past, old.prepare(past)[-1])[2]["status"], "outscored")
            self.assertIsNone(self.run_case(past)["program"])

    def test_unselected_continuations(self):
        rng = random.Random(812)
        for _ in range(3 + self.extra_cases):
            # These first 18 labels identify a known source. Sample the
            # subsequent generator and inputs without filtering for success.
            past = rng.choice((self.sequence, self.expansion))[:18]
            if past == self.sequence[:18]:
                outputs, edges = (0, 0, 1), ((1, 0), (2, 2), (0, 2))
            else:
                outputs, edges = (1, 0, 0), ((1, 1), (2, 0), (0, 2))
            word = rng.choice(WORDS)
            image = [0, 1, 2]
            for t in range(rng.choice((35, 36))):
                x = RULES.index(past[t]) % 2
                column = [row[x] for row in edges]
                new = [0, 1, 2]
                for symbol in ("HX" if t < 17 else word):
                    action = image if symbol == "H" else column
                    new = [action[q] for q in new]
                image = new
                if t >= 17:
                    past += RULES[2 * outputs[image[0]] + rng.randrange(2)]
            with self.subTest(word=word, past=past):
                self.run_case(past)


if __name__ == "__main__":
    if "--full" in sys.argv:
        sys.argv.remove("--full")
        ConstructorTrials.extra_cases = 40
    unittest.main(verbosity=2)
