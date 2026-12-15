"""Replay the single history, crossing a narrow boundary to each Origin guest."""

import json
from pathlib import Path

from .journal import Journal
from .runtime import run

SCENES = ("grip", "lamp", "instant", "broken", "bypass")
ENERGY = 512
MAX_TRIALS = 256


def trial(scene, x, y, idle=0, tick=0, bias=2, *, probe=False):
    """A laboratory setup. Only x, y, idle and tick go to the learner."""
    return dict(kind="probe" if probe else "trial", scene=scene, x=x, y=y,
                idle=idle, tick=tick, bias=bias)


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _integer(name, value, low, high):
    _require(type(value) is int and low <= value <= high, f"{name} must be {low}..{high}")


class State:
    """Derived session state. Replay is the only way to recover it from disk."""

    def __init__(self, *, backend="fabric"):
        self.backend = backend
        self.revision = 0
        self.spent = 0
        self._samples = {}
        self._withdrawn = set()

    def status(self):
        return dict(revision=self.revision, trials=len(self._samples), spent=self.spent,
                    remaining=ENERGY-self.spent, withdrawn=sorted(self._withdrawn))

    def decide(self, x, y, idle=0, tick=0, *, probe=False):
        _integer("x", x, 1, 4)
        _integer("y", y, 1, 4)
        _integer("idle", idle, 0, 4)
        _integer("tick", tick, 0, 14)
        _require(not (probe and tick), "A probe selects its own tick")
        refs = [seq for seq in self._samples if seq not in self._withdrawn]
        data = bytes((x, y, idle, 255 if probe else tick)) + b"".join(self._samples[seq] for seq in refs)
        fields = run("kernel", data, backend=self.backend).split()
        _require(len(fields) == 10, "Incomplete kernel result")
        n, selected, answer, lo, hi, votes, *rule = map(int, fields)
        _require(0 <= votes <= n <= 608 and answer in (-1, 0, 1)
                 and 0 <= selected <= 14 and (not tick or selected == tick)
                 and ((n and selected and 1 <= lo <= hi <= 15) or
                      (n == lo == hi == 0 and selected == tick and answer == -1)),
                 "Invalid kernel result")
        return dict(models=n, tick=selected or None, prediction=None if answer < 0 else answer,
                    onset=[lo, hi] if n else None, votes=dict(yes=votes, no=n-votes),
                    rule=rule if n == 1 else None, evidence=refs)

    def _measure(self, scene, x, y, idle, tick, bias, probe):
        _require(scene in SCENES, "Unknown scenario")
        _integer("bias", bias, 0, 5)
        _require(len(self._samples) < MAX_TRIALS, "Trial limit reached")
        decision = self.decide(x, y, idle, tick, probe=probe)
        when = decision["tick"]
        _require(when is not None, "Contradictory evidence. No automatic action.")
        _require(self.spent + idle + when + 2 <= ENERGY, "Not enough energy for this trial")
        # The world sees the chosen action only after the prediction is frozen.
        packet = bytes((SCENES.index(scene), bias, x, y, idle, when))
        result = run("terra", packet, backend=self.backend)
        _require(len(result) == 2 and result[0] in (0, 1) and result[1] == idle+when+2,
                 "Invalid world receipt")
        reading, cost = result
        self._samples[self.revision+1] = bytes((x, y, idle, when, reading))
        self.spent += cost
        return dict(decision=decision, reading=reading, cost=cost, spent=self.spent)

    def apply(self, request):
        """Execute one request on a disposable reconstruction of this life."""
        kind = request.get("kind")
        if kind in ("trial", "probe"):
            _require(request.keys() == {"kind", "scene", "x", "y", "idle", "tick", "bias"},
                     "Unexpected trial fields")
            result = self._measure(request["scene"], request["x"], request["y"],
                                   request["idle"], request["tick"], request["bias"],
                                   kind == "probe")
        elif kind in ("forget", "restore"):
            _require(request.keys() == {"kind", "ref"}, "Unexpected revision fields")
            ref = request["ref"]
            _require(type(ref) is int and ref in self._samples, "Expected a trial reference")
            if kind == "forget":
                _require(ref not in self._withdrawn, "Already withdrawn")
                self._withdrawn.add(ref)
            else:
                _require(ref in self._withdrawn, "Already active")
                self._withdrawn.remove(ref)
            result = dict(ref=ref, active=kind == "restore", spent=self.spent)
        else:
            raise ValueError("Unknown request")
        self.revision += 1
        return result


class Session:
    """Verify historical choices and responses, including on idempotent retries."""

    def __init__(self, path: Path, *, backend="fabric"):
        self.journal = Journal(path)
        self.backend = backend

    def _replay(self, events):
        state = State(backend=self.backend)
        for event in events:
            actual = state.apply(event["request"])
            # Structured equality in Python would confuse 0 with False.
            if json.dumps(actual, sort_keys=True) != json.dumps(event["result"], sort_keys=True):
                raise ValueError(f"Replay disagreement at event {event['seq']}")
        return state

    def read(self):
        return self._replay(self.journal.read())

    def why(self, ref):
        events = self.journal.read()
        state = self._replay(events)
        _integer("event", ref, 1, len(events))
        event = events[ref-1]
        used = event["result"].get("decision", {}).get("evidence", [])
        removed = state.status()["withdrawn"]
        return dict(event=event, withdrawn_since=[seq for seq in used if seq in removed])

    def commit(self, request, *, op=None, expected=None):
        return self.journal.append(request, lambda state, req: state.apply(req),
                                   op=op, expected=expected, replay=self._replay)
