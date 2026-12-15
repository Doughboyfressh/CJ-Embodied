"""An exhaustive teacher-side check of memory depth and learned parity relations."""

import itertools
import random
import sys
import unittest
from functools import reduce
from operator import xor

if __package__:
    from . import representation_trials as old
else:
    import representation_trials as old
from cj import engine

RULES = old.RULES


def number(bits):
    return sum(bit << i for i, bit in enumerate(bits))


def separations(trace):
    """Group histories directly, independent of any algebra or evidence score."""
    for arity in range(1, 7):
        solved = False
        for lags in itertools.combinations(range(1, 7), arity):
            rows = [tuple(trace[t - j] for j in lags) for t in range(6, 18)]
            if set(rows[i] for i, y in enumerate(trace[6:]) if y).isdisjoint(
                    rows[i] for i, y in enumerate(trace[6:]) if not y):
                solved = True
                yield lags, rows
        if solved:
            return


def polynomial(points, arity):
    """Try every polynomial. Flipping one output simulates removing its entire context."""
    xs = sorted(points)
    target = number(points[x] for x in xs)
    for degree in range(1, arity + 1):
        terms = [t for t in range(1 << arity) if bin(t).count("1") <= degree]
        if len(terms) >= len(xs):
            return None
        # Each entry records a full output vector for one coefficient assignment.
        choices = [0]
        for t in terms:
            column = number((x & t) == t for x in xs)
            choices += [other ^ column for other in choices]
        if choices.count(target) != 1:
            continue
        index = choices.index(target)
        active = [t for i, t in enumerate(terms) if index & (1 << i)]
        # If a polynomial agrees everywhere else and gives the opposite
        # value here, the retained observations cannot force this output.
        recoverable = {x for i, x in enumerate(xs) if target ^ (1 << i) not in choices}
        if not recoverable:
            return None
        # Check every subset directly. Odd sizes cannot cancel the constant.
        features = {x: number((x & t) == t for t in terms) for x in xs}
        checks = []
        for size in range(2, len(xs) + 1, 2):
            for group in itertools.combinations(xs, size):
                if not reduce(xor, (features[x] for x in group)):
                    if not any(set(c).issubset(group) for c in checks):
                        checks.append(list(group))
        assert recoverable == set(itertools.chain.from_iterable(checks))
        assert all(sum(points[x] for x in check) % 2 == 0 for check in checks)
        return degree, active, len(recoverable), sorted(checks)


def hypotheses(labels, lessons, n=4):
    """Enumerate explanations using only the six warm-up and twelve fit cases."""
    for tail in itertools.product((0, 1), repeat=n - 1):
        classes = (0, *tail)
        trace = [classes[i] for i in labels]
        if not 2 <= sum(trace[6:]) <= 10:
            continue
        for lags, rows in separations(trace):
            if len(lags) < 3 or len(set(labels[6 - lags[-1]:])) != n:
                continue
            contexts = list(map(number, rows))
            points = dict(zip(contexts, trace[6:]))
            fit = polynomial(points, len(lags))
            if not fit:
                continue
            degree, terms, recoverable, checks = fit
            witnesses = []
            for index in range(len(lags)):
                ablated = [r[:index] + r[index + 1:] for r in rows]
                witnesses.append(next([lessons[i], lessons[j]]
                                      for i, j in itertools.combinations(range(6, 18), 2)
                                      if ablated[i - 6] == ablated[j - 6] and trace[i] != trace[j]))
            counts = [contexts.count(i) for i in range(1 << len(lags))]
            rank = len(lags), degree, -recoverable, -len(points), sum(1 << (j - 1) for j in lags), classes
            yield rank, dict(classes=list(classes), lags=list(lags), degree=degree, terms=terms,
                             recoverable=recoverable, counts=counts, checks=checks, witnesses=witnesses)


def oracle(past, examples, prior, weights, superseded, blocked=False, *, score_recovery=True):
    """Audit one proposal using independent trees in the four-schedule setting."""
    begin = 18 + 8 * ((len(past) - 28) // 8)
    labels = [RULES.index(k) for k in past]
    ids = [i for i, _ in examples]
    model = None
    if not blocked:
        choices = hypotheses(labels[begin - 18:begin], ids[begin - 18:begin])
        if not score_recovery:
            # Ablation removes only the score for reconstructing whole contexts.
            choices = ((rank[:2] + rank[3:], p) for rank, p in choices)
        _, model = min(choices, default=(None, None))
    report = dict(status="none", program=model, weights=list(weights), operands=[],
                  predicted=None, members=[], retired=None, trials=[])
    if model is None:
        return report

    states = [model["classes"][i] for i in labels]
    rows = report["trials"]
    for t in range(begin, len(past) + 1):
        bits = [states[t - lag] for lag in model["lags"]]
        x = number(bits)
        y = sum(x & term == term for term in model["terms"]) % 2
        members = [i + 1 for i, v in enumerate(model["classes"]) if v == y]
        proposed = [5 if i + 1 in members else 1 for i in range(4)]
        if t == len(past):
            report.update(operands=bits, predicted=y, members=members)
            break
        phase = "check" if t < begin + 6 else "validation" if t < begin + 10 else "monitor"
        rows.append(dict(lesson=ids[t], phase=phase, operands=bits, predicted=y, actual=states[t],
                         inferred=not model["counts"][x], cost=len(old.paths(tuple(proposed))[labels[t]]),
                         baseline=prior[t - begin]["baseline"], uniform=2))

    for window, rejection in ((rows[:6], "outscored"), (rows[6:10], "rejected")):
        totals = [sum(row[k] for row in window) for k in ("cost", "uniform", "baseline")]
        if any(r["actual"] != r["predicted"] for r in window) or totals[0] >= min(totals[1:]):
            report["status"] = rejection
            return report
    for row in rows[10:]:
        if row["predicted"] != row["actual"] or row["cost"] > min(2, row["baseline"]):
            report.update(status="retired", retired=row["lesson"])
            return report
    if superseded:
        report["status"] = "superseded"
    else:
        report.update(status="active", weights=proposed)
    return report


def forecast(past, examples, *, score_recovery=True):
    _, revision = old.forecast(RULES, past, old.CUTS, [ref for ref, _ in examples])
    evo, _ = old.lineage(RULES, past, revision)
    active = "active" in (revision["status"], evo["status"])
    utility = old.utility(past, evo["trials"], evo["weights"], active)
    active = active or utility["status"] == "active"
    rep = old.oracle(past, examples, RULES, evo["trials"], utility["weights"], active)
    report = oracle(past, examples, evo["trials"], rep["weights"], active, rep["program"] is not None,
                    score_recovery=score_recovery)
    return report, rep, utility


class BoundaryTrials(unittest.TestCase):
    extra_cases = 0
    switching = "pspspqqprsprqrrrrqssspqqpqqsprqrpppq"

    def check_extrapolation(self, past, examples, expected, actual):
        model = expected["program"]
        if expected["status"] != "active":
            self.assertNotIn("extrapolation", actual)
            return
        states = [model["classes"][RULES.index(k)] for k in past]
        begin = 18 + 8 * ((len(past) - 28) // 8)
        rows = {examples[t][0]: (number(states[t - j] for j in model["lags"]), states[t])
                for t in range(begin - 12, len(past))}
        today = number(expected["operands"])
        if any(x == today for x, _ in rows.values()):
            self.assertNotIn("extrapolation", actual)
            return

        proof = actual["extrapolation"]
        self.assertEqual(set(proof), {"lessons", "degree", "terms"})
        lessons, degree, terms = proof["lessons"], proof["degree"], proof["terms"]
        self.assertEqual(lessons, sorted(set(lessons)))
        self.assertTrue(set(lessons).issubset(rows))
        contexts = [rows[i][0] for i in lessons]
        self.assertEqual(len(set(contexts)), len(contexts))
        self.assertEqual(sum(rows[i][1] for i in lessons) % 2, expected["predicted"])

        # Every polynomial of lower degree must give the same output here.
        # Check the certificate on every monomial, including the constant.
        limit = 1 << len(model["lags"])
        self.assertGreater(degree, model["degree"])
        for mask in range(limit):
            if bin(mask).count("1") < degree:
                self.assertEqual(sum(x & mask == mask for x in contexts) % 2, int(today & mask == mask))

        # A single counterexample at this degree proves the bound is tight.
        self.assertEqual(terms, sorted(set(terms)))
        self.assertTrue(all(0 <= term < limit for term in terms))
        self.assertEqual(max(bin(term).count("1") for term in terms), degree)

        def alternative(context):
            return sum(context & term == term for term in terms) % 2

        for x, y in rows.values():
            self.assertEqual(alternative(x), y)
        self.assertEqual(alternative(today), 1 - expected["predicted"])

    def check(self, past, examples, value, audit):
        report, previous, utility = forecast(past, examples)
        plan = audit["strategy"]
        self.assertEqual(plan["representation"], previous)
        actual = plan["boundary"]
        self.check_extrapolation(past, examples, report, actual)
        self.assertEqual({k: v for k, v in actual.items() if k != "extrapolation"}, report)
        bank = {x: [value(k, x) for k in RULES] for x in (1, 2, 3)}
        choices = old.trees([1, 2, 3, 4], bank, report["weights"])
        forced = utility["input"] if utility["status"] == "active" else None
        rank, tree = min((r, t) for r, t in choices if forced is None or t["input"] == forced)
        self.assertEqual((plan["cost"], plan["depth"], plan["tree"]), (rank[0], rank[1], tree))
        self.assertEqual(audit["challenge"]["input"], tree["input"])
        return actual

    def run_case(self, past):
        log, _, value, examples = old.prepare(past)
        audit = engine.run(log, view=len(log), audit=True)[-1]
        return self.check(past, examples, value, audit)

    def test_extrapolation_ends_when_the_context_repeats(self):
        # With only one missing point in a four-bit truth table, changing
        # its value alone requires the quartic term and all 15 witnesses.
        full = self.run_case("rpqspqssssqpsqsppqrppsspqssp")
        self.assertEqual(full["extrapolation"]["degree"], 4)
        self.assertEqual(len(full["extrapolation"]["lessons"]), 15)

        # This three-bit context is absent throughout fit and validation.
        # The first monitor observation supplies it for the next prediction.
        history = "qppspsprspsqqpqsrqprqpssrsrp"
        first = self.run_case(history)
        repeated = self.run_case(history + "s")
        self.assertEqual(first["extrapolation"]["degree"], 3)
        self.assertEqual(repeated["status"], "active")
        self.assertEqual(repeated["operands"], first["operands"])
        self.assertEqual(repeated["program"]["counts"][number(repeated["operands"])], 0)
        self.assertEqual(repeated["trials"][-1]["operands"], repeated["operands"])
        self.assertNotIn("extrapolation", repeated)

    def test_four_inputs_and_an_unseen_switch_setting(self):
        past = self.switching[:28]
        # The teacher uses C to choose between A == D and B != D.
        # Neither that interpretation nor its inputs enter the journal.
        states = [int(k in "rs") for k in self.switching]
        for t in range(6, len(states)):
            a, b, c, d = (states[t - i] for i in (1, 2, 3, 6))
            self.assertEqual(states[t], (b != d) if c else (a == d))
        # Even raw candidate IDs at any two delays give contradictions.
        for pair in itertools.combinations(range(1, 7), 2):
            self.assertTrue(any(states[i] != states[j] and all(past[i - k] == past[j - k] for k in pair)
                                for i, j in itertools.combinations(range(6, 18), 2)))
        log, ids, value, examples = old.prepare(past)
        state, audit = engine.run(log, view=len(log), audit=True)[-2:]
        self.assertFalse(state["act"] or state["learn"])
        report = self.check(past, examples, value, audit)
        self.assertEqual(report["status"], "active")
        model = report["program"]
        self.assertEqual(model["classes"], [0, 0, 1, 1])
        self.assertEqual(model["lags"], [1, 2, 3, 6])
        self.assertEqual(model["terms"], [0, 1, 4, 5, 6, 8])
        self.assertEqual(model["checks"], [[0, 2, 4, 6, 9, 11, 13, 15]])
        self.assertEqual((model["recoverable"], sum(bool(n) for n in model["counts"])), (8, 12))
        self.assertEqual(report["operands"], [1, 0, 0, 0])
        self.assertEqual(model["counts"][1], 0)
        self.assertNotIn(report["operands"], [t["operands"] for t in report["trials"]])
        self.assertEqual(report["members"], [1, 2])
        self.assertEqual([sum(t[k] for t in report["trials"]) for k in ("cost", "baseline", "uniform")],
                         [14, 20, 20])
        self.assertEqual(audit["challenge"]["input"], 1)
        # A common state does not merge the two rules. The first real
        # measurement distinguishes p from q, even when both were favored.
        for truth, remaining in ((self.switching[28], "p"), ("q", "qrs")):
            branch = log + [f"teach w 1 {value(truth, 1)}"]
            solved = engine.run(branch, view=len(log), audit=True)[-2]
            self.assertEqual([op["branches"] for op in solved["stages"][0]["operators"]],
                             [[ids[k]] for k in remaining])

    def test_independent_choices_of_degree_and_arity(self):
        for past, lags, degree, terms in (
            ("pqprspqpspppqrqpsrrqqppsppsr", [1, 2, 6], 1, [1, 2, 4]),
            ("qprpqsprppsprrrppppsrpsrrqpp", [1, 4, 6], 2, [0, 1, 2, 5]),
            ("prrsrqqsrprpsrpsrqqqsqpqpqqs", [1, 3, 4, 5, 6], 1, [0, 1, 2, 4, 8, 16]),
        ):
            with self.subTest(past=past):
                report = self.run_case(past)
                self.assertEqual(report["status"], "active")
                model = report["program"]
                self.assertEqual((model["lags"], model["degree"], model["terms"]), (lags, degree, terms))
                if len(lags) == 5:
                    self.assertEqual((model["recoverable"], len(model["checks"])), (12, 48))
                    self.assertFalse(model["counts"][number(report["operands"])])
                    self.assertNotIn(report["operands"], [t["operands"] for t in report["trials"]])

    def test_same_open_task_uses_fewer_inputs_after_refitting(self):
        history = "pqppqqrrsqrrqqqspsssprsqqqsprrrpsrpp"
        log, _, value, examples = old.prepare(history, ask_first=True)
        view = log.index("predict w 2") + 1
        first = None
        for n in (27, 28, 35, 36):
            prefix = log[:examples[n - 1][0]]
            audit = engine.run(prefix, view=view, audit=True)[-1]
            if n == 27:
                self.assertNotIn("boundary", audit["strategy"])
                continue
            report = self.check(history[:n], examples[:n], value, audit)
            self.assertEqual(report["status"], "active")
            if n == 28:
                first = report
                self.assertEqual(report["program"]["lags"], [1, 2, 3, 5])
            elif n == 35:
                self.assertEqual(report["program"], first["program"])
                self.assertEqual(report["trials"][:10], first["trials"])
            else:
                self.assertEqual(report["program"]["lags"], [2, 4, 5])
                self.assertEqual(report["trials"][0]["lesson"], examples[26][0])

    def test_held_out_failures_cannot_change_the_polynomial(self):
        history = self.switching
        model = self.run_case(history[:32])["program"]
        for t, status in ((18, "outscored"), (27, "rejected"), (28, "retired")):
            k = "p" if history[t] in "rs" else "s"
            past = history[:t] + k + history[t + 1:32]
            report = self.run_case(past)
            self.assertEqual(report["program"], model)
            self.assertEqual(report["status"], status)
            if t == 28:
                self.assertEqual(report["retired"], report["trials"][10]["lesson"])

    def test_low_support_and_prior_methods(self):
        # A cubic on three inputs has eight coefficients. Observing all
        # eight points leaves no distinct context to test the fit against.
        cubic = "rqrrrsqqrqqprrrsqpspqqsssspp"
        bits = [int(k in "rs") for k in cubic]
        truth = {number(bits[t - k] for k in (1, 2, 4)): bits[t] for t in range(6, 18)}
        self.assertEqual((len(truth), sum(truth.values()) % 2), (8, 1))
        self.assertEqual(self.run_case(cubic)["status"], "none")

        # Even when deeper solutions exist, a fitted pair takes priority.
        past = "pqsqsqqpsssqqqrprprssrpspqsp"
        self.assertTrue(list(hypotheses([RULES.index(k) for k in past[:18]], range(18))))
        self.assertEqual(self.run_case(past)["status"], "none")
        self.assertEqual(self.run_case("qpqpqpppqrpsqpspprpprrpqspsp")["status"], "superseded")

    def test_predicting_held_out_contexts_breaks_a_fit_tie(self):
        # Two linear laws fit all twelve rows over seven contexts each.
        # Omitting just the recovery score selects an earlier lag mask.
        past = "pqprpsssssqpqssrsprrprssqprq"
        chosen = self.run_case(past)
        examples = old.prepare(past)[3]
        control, _, _ = forecast(past, examples, score_recovery=False)
        for report in (chosen, control):
            model = report["program"]
            self.assertEqual((len(model["lags"]), model["degree"]), (4, 1))
            self.assertEqual(sum(map(bool, model["counts"])), 7)
        self.assertEqual(chosen["program"]["lags"], [1, 3, 4, 6])
        self.assertEqual(control["program"]["lags"], [1, 2, 3, 6])

        def scores(report):
            return (report["status"], report["program"]["recoverable"],
                    sum(t["predicted"] == t["actual"] for t in report["trials"]),
                    sum(t["cost"] for t in report["trials"]))

        self.assertEqual(scores(chosen), ("active", 7, 10, 16))
        self.assertEqual(scores(control), ("outscored", 6, 7, 20))

    def test_unselected_histories(self):
        rng = random.Random(19111)
        for _ in range(3 + self.extra_cases):
            lags = rng.sample(range(1, 7), rng.randint(3, 5))
            terms = rng.sample(range(1 << len(lags)), rng.randint(2, 7))
            bits = [rng.randrange(2) for _ in range(6)]
            while len(bits) < 36:
                context = number(bits[-lag] for lag in lags)
                bits.append(sum(context & term == term for term in terms) % 2)
            groups = rng.choice((("p", "qrs"), ("pq", "rs"), ("pqr", "s")))
            past = "".join(rng.choice(groups[x]) for x in bits[:rng.randint(28, 36)])
            self.run_case(past)


if __name__ == "__main__":
    if "--full" in sys.argv:
        sys.argv.remove("--full")
        BoundaryTrials.extra_cases = 40
    unittest.main(verbosity=2)
