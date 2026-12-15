"""Replay the active evidence once. Only the resulting decision may be used.

A journal contains observations and Origin witnesses, never executable input
from a profile. Rebuild every expression from those witnesses. A profile with
no stored programs therefore needs neither a conversion nor a second log.
"""

import hashlib
import json
from copy import copy
from dataclasses import dataclass

from . import engine, evaluation, learning, program, recipes


def _permissions(mask):
    return dict(answer=bool(mask & 1), act=bool(mask & 2), lesson=bool(mask & 4))


def _mask(state):
    return int(state["answer"]) + 2 * state["act"] + 4 * state["learn"]


def _reduce(stage, record, ceiling, native, verified, conflict):
    """Fold runnable alternatives. Missing cells never become a positive vote."""
    outputs = set(stage["outputs"])
    ordinary_status, ordinary = evaluation.agreement(outputs)
    claims = {}
    if record:
        prefix = evaluation.read(record["observations"]).prefix
        claims = {name: program.evaluate(expr, stage["input"], prefix)
                  for name, expr in record["programs"].items()}
        if claims != record["decision"]["forecasts"]:
            raise ValueError("Executable choices disagree with their validation")
        conflict |= record["report"]["status"] == "conflict"
    blocked = ordinary_status == "conflict" or conflict
    if None in outputs:
        # Missing evidence precludes authority, but any definite dissent
        # amongst the other alternatives still counts.
        blocked |= bool(claims and any(v is not None and v != claim
                                       for v in outputs for claim in claims.values()))
        ordinary = None
    mask = ceiling if ordinary is not None else 0
    # An executable intermediate can participate in a composition without
    # granting authority for the whole expression.
    status, value = evaluation.agreement([ordinary, *claims.values()], blocked=blocked)
    if status == "supported":
        status = "accepted" if mask else "provisional"
    else:
        mask = 0

    # Origin already applied offer() to every ordinary alternative. When a
    # learned expression joins, check the combined fold on both backends.
    if claims or conflict:
        present = ordinary is not None
        wire = [int(present), 2000000 + ordinary if present else 0,
                (ceiling or 1) if present else 0, int(blocked), len(claims), *claims.values()]
        payload = "".join(f"{v}\n" for v in wire).encode("ascii")
        expected = "accepted" if present and value is not None else status
        access = (ceiling or 1) if expected == "accepted" else 0
        check = f"{expected}|{'' if value is None else value}|{access}\n"
        # The reduction is pure. A plan, its lesson and its prediction
        # often ask for exactly the same reduction in this one replay.
        if payload not in verified:
            verified[payload] = engine._both(["--resolve"], payload, native)
        if verified[payload] != check.encode("ascii"):
            raise ValueError("Origin and executable proposals disagree")
    return dict(name=stage["name"], input=stage["input"], status=status, value=value,
                ordinary=ordinary, forecasts=claims, permissions=_permissions(mask))


@dataclass
class Outcome:
    state: dict
    decision: dict
    evidence: dict | None = None
    record: dict | None = None

    @property
    def veto(self):
        return self.decision["status"] == "conflict"


class Replay:
    """One disposable workspace per checked journal, including its counterfactuals."""

    def __init__(self, profile, size, native):
        self.native = native
        self.events = [dict(id=f"{profile}:{i}" if profile else i) for i in range(1, size + 1)]
        self.reviews = {}
        self.verified = {}
        self.watched = set()
        self.loss = {}
        self.parents = {}
        self.original = {}
        self.states = {}
        self.current = None

    def _review(self, name, x, history, explicit=False):
        if not explicit and (x < 16 or x > len(history.active)):
            return None, None
        rows = engine._measurements(name, history)
        covered = {row[1] for row in rows}
        if x in covered or not all(i in covered for i in range(x)):
            return None, None
        evidence = engine._sequence_evidence(name, rows, history)
        if not explicit and x < 48 and "sources" not in evidence:
            return None, None
        # IDs are immutable inside this replay. The set changes even on a
        # correction back to the very same number.
        key = (name, tuple(r[0] for r in rows), tuple(
            (k, tuple(r[0] for r in donor)) for k, donor in evidence.get("sources", {}).items()))
        if key not in self.reviews:
            self.reviews[key] = learning.review(evidence, self.events, native=self.native)
        return evidence, self.reviews[key]

    def _extend(self, name, x, first, record, history, stop):
        """Apply the current outer expressions to a provisional inner value.

        Reuse a complete, still-current recipe from the same prefix. There
        is no fabricated observation, no second journal replay and no way
        to acquire permission by composing predictions.
        """
        programs = []
        for i in range(stop, 0, -1):
            prior = history.proofs[i]
            if prior.get("subject") == name and not history.revisions(prior, i):
                programs = recipes.replay(prior, history.proofs)[0]["programs"]
                break
        series = evaluation.read(record["observations"]).prefix
        inner = list(record["programs"].values())
        outputs = [program.evaluate(program.compose(outer, expr), first["input"], series)
                   for outer in programs for expr in inner]
        if set(outputs) != {program.evaluate(expr, x) for expr in programs}:
            raise ValueError("Composed execution disagrees with its stages")
        return dict(name=name, input=x, programs=programs, outputs=outputs)

    def decide(self, state, history, stop, *, explicit=False, omitted=None):
        if omitted is not None:
            history = copy(history)
            history.active = {k: v for k, v in history.active.items() if k != omitted}
        stages = recipes.replay(state, history.proofs)
        names = state.get("subject", "cube").split("/")[::-1]
        parts, record, evidence = [], None, None
        inherited = False
        for index, stage in enumerate(stages):
            last = index + 1 == len(names)
            rows, study = self._review(stage["name"], stage["input"], history, explicit)
            if study:
                record, evidence = study, rows
            ceiling = _mask(state) if last else int(index + 1 < len(stages))
            conflict = False
            if stage["name"] != "cube" and not stage["programs"]:
                observations = engine._measurements(stage["name"], history)
                conflict = evaluation.read(observations).conflict is not None
            part = _reduce(stage, study, ceiling, self.native, self.verified, conflict)
            # Bind the actual executable choices to their evidence without
            # copying an entire training series into every journal entry.
            inputs = [state["active"], stage["programs"]]
            if part["forecasts"]:
                inputs.extend([rows["observations"], rows.get("sources", {}), study["programs"]])
            data = json.dumps(inputs, sort_keys=True, separators=(",", ":")).encode("ascii")
            part["basis"] = hashlib.sha256(data).hexdigest()
            parts.append(part)
            if part["status"] == "conflict":
                break
            if not last and len(stages) == index + 1:
                x = part["value"]
                if (study and part["forecasts"] and x is not None and 0 <= x <= 999
                        and omitted is None):
                    stages.append(self._extend(names[index + 1], x, stage, study, history, stop))
                    inherited = True
                else:
                    break
        status, value = part["status"], part["value"]
        if status != "conflict" and (len(parts) != len(names) or
                                     (not state["answer"] and not (inherited or part["forecasts"]))):
            status, value = "withheld", None
        if status == "accepted" and "subject" not in state:
            value = state["verdict"]
        if status == "conflict" and state["answer"]:
            state = dict(state, answer=False, act=False, learn=False, value=None, verdict="disputed")
        decision = dict(status=status, value=value, permissions=_permissions(_mask(state)), stages=parts)
        return Outcome(state, decision, evidence, record)

    def observe(self, history, number, op, words):
        """Remember the first contrary result, including indirect donor edits."""
        state = history.proofs[number]
        if history.changes.get(number):
            for ref in list(self.watched):
                original = history.proofs[ref]
                if history.revisions(original, ref, hard=True):
                    self.watched.remove(ref)  # An irreversible Origin barrier already retired it.
                elif self.decide(original, history, number).veto:
                    self.loss[ref] = number
                    self.watched.remove(ref)
            # Edges run strictly backwards. One pass retires all nested
            # scopes and plans whose inputs depended on a vetoed lesson.
            for ref, parents in self.parents.items():
                losses = [self.loss[p] for p in parents if p in self.loss]
                if losses:
                    self.loss.setdefault(ref, min(losses))
                    self.watched.discard(ref)
        outcome = self.decide(state, history, number)
        use = op in ("renew", "apply", "learn", "plan", "act", "execute")
        source = int(words[0]) if use else None
        if use or op == "predict":
            parents = {n for s in state.get("stages", ()) for n in s.get("scope", ())}
            if source:
                parents.add(source)
            if parents:
                self.parents[number] = parents
        lost = self.restrict(outcome, history, source)
        if lost or (state["answer"] and outcome.veto):
            self.loss[number] = lost or number
        elif (op in ("predict", "renew", "apply", "learn", "plan") and state["answer"]
              and any(16 <= s["input"] <= 256 for s in state.get("stages", ()))):
            self.watched.add(number)
        self.original[number] = outcome.decision
        self.states[number] = outcome.state
        self.current = outcome

    def restrict(self, outcome, history, ref=None):
        """Do not reuse a vetoed lesson, including through another frozen scope."""
        scope = [n for stage in outcome.state.get("stages", ()) for n in stage.get("scope", ())]
        refs = history._ancestry(scope)
        if ref:
            refs.add(ref)
        losses = [self.loss[n] for n in refs if n in self.loss]
        if losses:
            lost = min(losses)
            outcome.decision.update(lost=self.events[lost - 1]["id"])
            if outcome.state["answer"] and not outcome.veto:
                outcome.state = dict(outcome.state, answer=False, act=False, learn=False,
                                     verdict="disputed", value=None)
                outcome.decision.update(status="conflict", value=None, permissions=_permissions(0))
            return lost
        return None
