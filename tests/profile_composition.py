"""Exercise learned combinations on a public finite sequence and its corrections."""

import unittest
from unittest.mock import patch

if __package__:
    from . import profile_study
    from .profile_recursive import ProfileCase
else:
    import profile_study
    from profile_recursive import ProfileCase

from cj import engine, program, store
from tools.challenges.second import binary_partitions


PUBLIC = list(binary_partitions())
PREFIX = PUBLIC[:96]
NO_USES = dict(answer=False, act=False, lesson=False)


def oracle(size):
    """Multiply the generating polynomials, independently of the inferred rule."""
    counts = [1]
    power = 1
    while power < size:
        # Each coefficient counts the choices of zero, one or two copies
        # of this power of two. Discard degrees beyond the required range.
        expanded = [0] * min(size, len(counts) + 2 * power)
        for i, count in enumerate(counts):
            for j in (i, i + power, i + 2 * power):
                if j < len(expanded):
                    expanded[j] += count
        counts = expanded
        power *= 2
    return [count % 3 for count in counts]


class ProfileComposition(ProfileCase):
    seed = profile_study.ProfileStudy.seed
    study = profile_study.ProfileStudy.study

    def provisional(self, result, expected=PUBLIC[96]):
        decision = result["decision"]
        self.assertEqual((decision["status"], decision["value"]), ("provisional", expected))
        self.assertEqual(decision["permissions"], NO_USES)
        self.assertIsNone(result.get("answer"))

    def test_frozen_expression_passes_4000_unseen_inputs_and_survives_restart(self):
        rows = self.seed("parts", PREFIX)
        study = self.study("parts", rows)
        self.provisional(study)
        data = study["study"]
        candidate = data["composition"]
        self.assertEqual((candidate["status"], candidate["forecast"]), ("supported", PUBLIC[96]))
        self.assertEqual(candidate["inputs"], [[0, 1], [1, 2], [2, 2]])
        self.assertEqual(candidate["end"], 72)
        self.assertEqual(candidate["cost"], 19)  # Three inputs plus sixteen cells.
        self.assertEqual(candidate["validation"], [
            dict(input=i, predicted=PUBLIC[i], actual=PUBLIC[i]) for i in range(72, 96)])
        self.assertEqual(data["decision"]["forecasts"], dict(composition=PUBLIC[96]))
        # Extend the public example without giving the profile a single
        # additional observation. The only feedback is the program's output.
        expected = oracle(4096)
        self.assertEqual(expected[:len(PUBLIC)], PUBLIC)
        expr = data["programs"]["composition"]
        self.assertEqual(program.rollout(expr, PREFIX, 4000), expected[96:])

        asked = self.call("ask", "parts", 96, "--native")
        self.assertEqual(asked["study"], data)
        self.assertEqual(asked["decision"], study["decision"])
        self.assertIsNone(asked["answer"])
        saved = self.save("predict", "parts", 96)
        event = self.events[saved]
        self.assertEqual(event["decision"], asked["decision"])
        recalled = self.call("recall", saved)
        self.assertEqual(recalled["original_decision"], event["decision"])
        self.assertEqual(recalled["study"], data)
        self.assertEqual(recalled["decision"], event["decision"])
        self.assertEqual(recalled["permissions"], NO_USES)
        self.assertFalse(recalled["usable"])
        self.deny("act", saved)
        self.deny("learn", saved)
        self.deny("plan", saved)
        self.call("simulate", saved, reject=True)

    def test_sparse_veto_conflicting_reports_and_withdrawal(self):
        rows = self.seed("parts", PREFIX)
        original = self.study("parts", rows)["study"]
        # An out-of-order observation can refute a rule. It cannot
        # replace the final held-out test after that test is withdrawn.
        x = 103
        wrong = (PUBLIC[x] + 1) % 3
        sparse = self.save("teach", "parts", x, wrong)
        veto = self.call("ask", "parts", 96)
        self.assertIsNone(veto["decision"]["value"])
        self.assertNotIn("composition", veto["study"]["programs"])
        fixed = self.save("correct", sparse, PUBLIC[x])
        again = self.study("parts", rows + [[fixed, x, PUBLIC[x]]])
        self.provisional(again)
        self.assertEqual(again["study"]["programs"], original["programs"])

        # A duplicate of the correct result cannot outvote a contradiction.
        self.save("teach", "parts", x, PUBLIC[x])
        disputed = self.save("teach", "parts", x, wrong)
        conflict = self.call("study", "parts")
        self.assertEqual(conflict["decision"]["status"], "conflict")
        self.assertEqual(conflict["study"]["programs"], {})
        self.save("withdraw", disputed)
        self.save("withdraw", rows[-1][0])
        partial = self.call("study", "parts")
        self.assertNotIn("composition", partial["study"]["programs"])
        self.assertIsNone(partial["decision"]["value"])
        self.save("teach", "parts", 95, PUBLIC[95])
        self.provisional(self.call("ask", "parts", 96))

    def test_disagreeing_origin_result_stops_publication(self):
        self.seed("parts", PREFIX)
        before = self.path.read_bytes()
        both = engine._both

        def substitute(args, payload, native):
            if args == ["--combine"]:
                return f"{(PUBLIC[96] + 1) % 3}\n".encode("ascii")
            return both(args, payload, native)

        with patch.object(engine, "_both", side_effect=substitute):
            with self.assertRaises(ValueError):
                store.resolve(self.path, "predict", ["parts", "96"], op="blocked")
        self.assertEqual(self.path.read_bytes(), before)

    def seed_prior(self, commands):
        old = engine.run(commands, profile=self.profile, legacy=len(commands))
        for i, command in enumerate(commands, 1):
            ref = f"{self.profile}:{i}"
            self.events[ref] = dict(id=ref, op=f"op{i}", at=None, command=command,
                                    state=old.recorded[i], decision=old.original[i])
        self.path.write_bytes(store._encode(dict(profile=self.profile, events=list(self.events.values()))))
        return list(self.events)

    def test_prior_decision_stays_verifiable_after_new_search_is_enabled(self):
        commands = [f"teach parts {x} {y}" for x, y in enumerate(PREFIX)]
        saved = self.seed_prior(commands + ["predict parts 96"])[-1]
        prior = self.events[saved]["decision"]
        self.assertEqual(prior["status"], "withheld")
        # The digest was recorded before the new search was introduced.
        self.assertEqual(prior["stages"][0]["basis"],
                         "3f85a3fe195039a4540db34f9dd450887621d6cfb3b854a5281856d52ad6e9cb")
        current = self.call("recall", saved)
        self.assertEqual(current["original_decision"], prior)
        self.provisional(current)
        fresh = self.save("predict", "parts", 96)
        self.assertEqual(self.events[fresh]["mechanism"], 1)
        self.assertEqual(self.events[fresh]["decision"], current["decision"])
        self.assertEqual(self.call("history")["events"], list(self.events.values()))
        self.assertEqual(self.call("recall", saved, "--native")["original_decision"], prior)

    def test_transfer_reuses_the_inputs_but_must_learn_different_cells(self):
        # The same three inputs work on a two-label parity process.
        # Its readout differs from the original three-label recurrence.
        target = list(map(int, "101110011100"))
        for x in range(12, 72):
            target.append(1 ^ target[x - 1] ^ target[x // 2] ^ (x % 2))
        commands = [f"teach parts {x} {y}" for x, y in enumerate(PREFIX)]
        commands.extend(f"teach bits {x} {y}" for x, y in enumerate(target[:48]))
        refs = self.seed_prior(commands)
        result = self.call("ask", "bits", 48)
        self.provisional(result, target[48])
        record = result["study"]
        candidate = record["composition"]
        self.assertEqual(candidate["source"], "parts")
        self.assertEqual(candidate["end"], 36)
        self.assertEqual(candidate["inputs"], [[0, 1], [1, 2], [2, 2]])
        self.assertEqual(len(candidate["validation"]), 12)
        self.assertEqual(program.rollout(record["programs"]["composition"], target[:48], 24),
                         target[48:])
        self.save("withdraw", refs[95])
        lost = self.call("study", "bits")
        self.assertNotIn("composition", lost["study"]["programs"])
        self.assertIsNone(lost["decision"]["value"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
