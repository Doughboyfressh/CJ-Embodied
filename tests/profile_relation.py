"""Rebuild a role correspondence and its repairs from the profile journal."""

import unittest

if __package__:
    from . import profile_study
    from .profile_recursive import ProfileCase
else:
    import profile_study
    from profile_recursive import ProfileCase
from cj import store
from tools.replay_relation import sample as alignment_sample
from tools.replay_rewrite import sample


def emit(rule, history):
    """Expand only the measured parents, never a rule's own guesses."""
    labels = rule["labels"]
    return [labels[role] for y in history for role in rule["grammar"][labels.index(y)]]


class ProfileRelation(ProfileCase):
    study = profile_study.ProfileStudy.study

    def seed(self, sources, past):
        # Only measurements are saved. Every read starts a new process
        # and checks the initial receipts against the journal.
        histories = dict(sources, target=past)
        rows = [(name, x, y) for name, values in histories.items() for x, y in enumerate(values)]
        log = [f"teach {name} {x} {y}" for name, x, y in rows]
        proofs = store.engine.run(log)
        evidence = {name: [] for name in histories}
        for i, (name, x, y) in enumerate(rows, 1):
            ref = f"{self.profile}:{i}"
            evidence[name].append([ref, x, y])
            self.events[ref] = dict(id=ref, op=f"op{i}", at=None, command=log[i - 1], state=proofs[i])
        doc = dict(profile=self.profile, events=list(self.events.values()))
        self.path.write_bytes(store._encode(doc))
        self.target = evidence.pop("target")
        self.sources = evidence

    def review(self):
        result = self.study("target", self.target)
        self.assertEqual(result["study"]["sources"], self.sources)
        return result["study"]

    def measure(self, values, x):
        self.target.append([self.save("teach", "target", x, values[x]), x, values[x]])

    def test_repair_needs_fresh_checks_and_an_observation_that_distinguishes_it(self):
        sources, values, truth = sample("broken", 318002)
        self.seed(sources, values[:16])
        first = self.review()["transfer"]
        self.assertEqual((first["status"], first["forecast"]), ("supported", 8895))
        self.assertEqual(first["probe"]["input"], 16)
        self.assertNotEqual(first["forecast"], values[16])

        self.measure(values, 16)
        revised = self.review()
        prior = revised["transfer"]
        self.assertEqual(prior["grammar"], first["grammar"])
        self.assertEqual(prior["status"], "retired")
        self.assertEqual(prior["challenge"], dict(input=16, predicted=8895, actual=7831))
        self.assertIsNone(prior["forecast"])
        repair = revised["relation"]
        self.assertEqual((repair["status"], repair["end"]), ("pending", 17))
        self.assertIsNone(repair["forecast"])
        edit = repair["edit"]
        self.assertEqual((edit["input"], edit["predicted"], edit["actual"]), (16, 8895, 7831))
        self.assertEqual((edit["original"], edit["replacement"]), (2, 3))
        self.assertEqual(edit["locations"], [[3, 4]])
        self.assertEqual(edit["evidence"], [[1, 0, 4]])
        self.assertEqual(edit["variable"], first["probe"]["variable"])
        self.assertEqual(repair["bindings"], [[2], [3]])
        self.assertEqual(repair["revisions"][0]["splits"], 1)
        self.assertEqual(repair["grammar"], list(map(list, truth)))
        self.assertEqual(repair["validation"], [])

        # The error that motivated the correction cannot count as a test.
        for x in range(17, 22):
            self.measure(values, x)
        pending = self.review()["relation"]
        self.assertEqual((pending["status"], pending["forecast"]), ("pending", None))
        self.assertEqual(len(pending["validation"]), 5)
        self.measure(values, 22)
        data = self.review()
        untested = data["relation"]
        for key in ("grammar", "edit", "end"):
            self.assertEqual(untested[key], repair[key])
        self.assertEqual(untested["validation"], [
            dict(input=x, predicted=values[x], actual=values[x]) for x in range(17, 23)])
        self.assertEqual(data["transfer"]["status"], "retired")
        self.assertEqual((untested["status"], untested["forecast"]), ("untested", None))
        self.assertEqual(untested["experiment"],
                         dict(failure=16, version=0, input=26, predicted=7831, rival=8895))
        self.assertEqual(untested["contrasts"], [])
        answer = self.call("ask", "target", 23, "--native")
        self.assertEqual(answer["study"], data)
        self.assertIsNone(answer["answer"])
        self.assertIn("target(26)", answer["reply"])
        self.assertIn("withholds a forecast", answer["reply"])

        # Change only the final validation outcome, then restore it.
        wrong = self.save("correct", self.target[22][0], values[0])
        self.target[22] = [wrong, 22, values[0]]
        failed = self.review()["relation"]
        self.assertEqual(failed["status"], "rejected")
        self.assertIsNone(failed["forecast"])
        self.assertEqual([step["input"] for step in failed["revisions"]], [16, 22])
        fixed = self.save("correct", wrong, values[22])
        self.target[22] = [fixed, 22, values[22]]
        self.assertEqual(self.review()["relation"], untested)

        # Both hypotheses agree at 17..22. Without the actual disproof
        # at 16, those six measurements cannot justify a split by themselves.
        self.save("withdraw", self.target.pop(16)[0])
        without = self.review()
        self.assertEqual(without["transfer"]["forecast"], first["forecast"])
        self.assertIsNone((without.get("relation") or {}).get("edit"))

        # The requested measurement cannot silently fill the gap at 23.
        restored = self.save("teach", "target", 16, values[16])
        self.target.insert(16, [restored, 16, values[16]])
        self.measure(values, 26)
        sparse = self.review()["relation"]
        self.assertEqual((sparse["status"], sparse["forecast"]), ("untested", None))
        self.assertEqual(sparse["experiment"]["input"], 34)
        self.save("withdraw", self.target.pop()[0])

        # At 26 the split has a second observable consequence. Compare
        # both proposals using the same measured parents.
        for x in range(23, 26):
            self.measure(values, x)
        revised = self.review()["relation"]
        self.assertEqual(revised["grammar"], repair["grammar"])
        self.assertEqual((revised["status"], revised["forecast"]), ("untested", None))
        self.assertEqual(revised["experiment"], untested["experiment"])
        old, new = (emit(rule, values[:26]) for rule in (first, revised))
        self.assertEqual(old[17:26], new[17:26])
        self.assertEqual((old[26], new[26]), (8895, 7831))
        self.measure(values, 26)
        data = self.review()
        supported = data["relation"]
        self.assertEqual((supported["status"], supported["forecast"]), ("supported", values[27]))
        self.assertEqual(supported["contrasts"], [
            dict(failure=16, version=0, input=26, old=old[26], predicted=new[26], actual=values[26])])
        self.assertEqual(supported["grammar"], repair["grammar"])
        self.assertIn(f"target(27) is {values[27]}", self.call("study", "target", "--reply"))
        prediction = self.save("predict", "target", 27)
        current = self.call("recall", prediction)
        self.assertEqual(current["study"], data)
        self.assertEqual(current["permissions"], dict(answer=False, act=False, lesson=False))
        self.deny("learn", prediction)
        self.deny("act", prediction)
        self.save("withdraw", self.target.pop()[0])
        self.assertEqual(self.review()["relation"], revised)
        self.assertEqual(self.call("history")["events"], list(self.events.values()))

    def test_merge_different_source_roles_only_when_their_expansions_agree(self):
        sources, values, truth = alignment_sample("merge54", 1)
        self.seed(dict(cedar=sources["a"], elm=sources["b"]), values[:16])
        result = self.review()
        plain = result["transfer"]
        self.assertEqual(plain["status"], "no_pair")
        self.assertIsNone(plain["forecast"])
        relation = result["relation"]
        self.assertEqual((relation["status"], relation["forecast"]), ("supported", values[16]))
        self.assertEqual(relation["grammar"], truth["grammar"])
        self.assertEqual(relation["pair"], ["cedar", "elm"])
        self.assertEqual(relation["maps"], [truth["maps"]["a"], truth["maps"]["b"]])
        self.assertTrue(relation["merged"])
        self.assertEqual(relation["validation"], [
            dict(input=x, predicted=values[x], actual=values[x]) for x in range(10, 16)])

        # Roles 3 and 4 in the first source have different productions.
        # After applying the learned map every output position agrees.
        grammar = plain["sources"]["cedar"]["grammar"]
        mapping = relation["maps"][0]
        self.assertNotEqual(grammar[3], grammar[4])
        self.assertEqual(mapping[3], mapping[4])
        self.assertEqual([[mapping[x] for x in grammar[i]] for i in (3, 4)], [[3, 2], [3, 2]])
        self.assertEqual(self.call("study", "target", "--native")["study"], result)
        reply = self.call("study", "target", "--reply")
        for text in ("cedar", "elm", "roles", f"provisional forecast for target(16) is {values[16]}"):
            self.assertIn(text, reply)
        answer = self.call("ask", "What is target of 16?")
        self.assertEqual(answer["study"], result)
        self.assertIsNone(answer["answer"])
        self.assertIn(f"target(16) is {values[16]}", answer["reply"])

        # Breaking coverage of only one source removes the alignment,
        # even though neither the target nor the other source changed.
        ref, x, y = self.sources["cedar"][59]
        self.save("withdraw", ref)
        short = self.study("target", self.target)["study"]
        for key in ("sources", "transfer", "relation"):
            self.assertNotIn(key, short)
        self.assertNotIn("study", self.call("ask", "target", 16))
        replacement = self.save("teach", "cedar", x, y)
        self.sources["cedar"][59] = [replacement, x, y]
        self.assertEqual(self.review()["relation"], relation)
        self.assertEqual(self.call("history")["events"], list(self.events.values()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
