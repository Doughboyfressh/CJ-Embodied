"""Transport public events to CJ and route his actions to a private Terra setup."""

import json
from pathlib import Path

from .journal import Journal
from .runtime import run

SCENES = ("grip", "lamp", "instant", "broken", "bypass")
_STATUS = bytes(4)
_EDITS = {"forget": 0, "restore": 255}


def trial(scene, x, y, idle=0, tick=0, bias=2, *, probe=False):
    """A laboratory setup. Only x, y, idle and tick go to the learner."""
    return dict(kind="probe" if probe else "trial", scene=scene, x=x, y=y,
                idle=idle, tick=tick, bias=bias)


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _integer(name, value, low, high):
    _require(type(value) is int and low <= value <= high, f"{name} must be {low}..{high}")


def _kernel(backend, history, query=_STATUS):
    """Decode CJ's view of the complete history, optionally with a plan."""
    try:
        lines = run("kernel", query + history, backend=backend).splitlines()
    except RuntimeError as exc:
        if str(exc).startswith(("Continuum:", "Soma:")):
            raise ValueError(str(exc)) from exc
        raise
    _require(len(lines) == (3 if query == _STATUS else 5), "Incomplete kernel result")
    revision, trials, spent, remaining, cost, value = map(int, lines[0].split())
    withdrawn = list(map(int, lines[1].split()))
    refs = list(map(int, lines[2].split()))
    _require(5 * revision == len(history) and trials == len(withdrawn) + len(refs)
             and min(spent, remaining, cost) >= 0 and value in (0, 1),
             "Invalid history result")
    status = dict(revision=revision, trials=trials, spent=spent, remaining=remaining,
                  withdrawn=withdrawn)
    if query == _STATUS:
        return status, cost, value

    n, selected, answer, lo, hi, votes, *rule = map(int, lines[3].split())
    drive, cost, allowed = map(int, lines[4].split())
    forced = query[3] if query[3] != 255 else 0
    _require(len(rule) == 4 and 0 <= votes <= n <= 608 and answer in (-1, 0, 1)
             and 0 <= selected <= 14 and (not forced or selected == forced)
             and ((n and selected and 1 <= lo <= hi <= 15) or
                  (n == lo == hi == 0 and selected == forced and answer == -1)),
             "Invalid kernel decision")
    _require(0 <= drive <= 13 and allowed in (0, 1) and cost >= 0
             and (not allowed or (selected and 0 < cost <= remaining)),
             "Invalid body plan")
    decision = dict(models=n, tick=selected or None, prediction=None if answer < 0 else answer,
                    onset=[lo, hi] if n else None, votes=dict(yes=votes, no=n-votes),
                    rule=rule if n == 1 else None, evidence=refs)
    return dict(status=status, decision=decision,
                body=dict(drive=drive, cost=cost, allowed=bool(allowed)))


class State:
    """Keep only the public event bytes. CJ reconstructs body and memory together."""

    def __init__(self, *, backend="fabric"):
        self.backend = backend
        self._history = b""

    def fork(self):
        """Share an immutable prefix for a disposable experiment."""
        branch = State(backend=self.backend)
        branch._history = self._history
        return branch

    def status(self):
        return _kernel(self.backend, self._history)[0]

    @property
    def revision(self):
        return self.status()["revision"]

    @property
    def spent(self):
        return self.status()["spent"]

    def plan(self, x, y, idle=0, tick=0, *, probe=False):
        """Preview CJ's decision and motor output without contacting Terra."""
        _integer("x", x, 1, 4)
        _integer("y", y, 1, 4)
        _integer("idle", idle, 0, 4)
        _integer("tick", tick, 0, 14)
        _require(not (probe and tick), "A probe selects its own tick")
        return _kernel(self.backend, self._history, bytes((x, y, idle, 255 if probe else tick)))

    def decide(self, x, y, idle=0, tick=0, *, probe=False):
        return self.plan(x, y, idle, tick, probe=probe)["decision"]

    def _measure(self, scene, x, y, idle, tick, bias, probe):
        _require(scene in SCENES, "Unknown scenario")
        _integer("bias", bias, 0, 5)
        plan = self.plan(x, y, idle, tick, probe=probe)
        decision, body = plan["decision"], plan["body"]
        when = decision["tick"]
        _require(when is not None, "Contradictory evidence. No automatic action.")
        _require(body["allowed"], "Not enough energy for this trial")
        packet = bytes((SCENES.index(scene), bias, x, y, when, body["drive"]))
        signal = run("terra", packet, backend=self.backend)
        _require(signal in (b"\x00", b"\x01"), "Invalid world signal")

        history = self._history + bytes((x, y, idle, when)) + signal
        status, cost, reading = _kernel(self.backend, history)
        _require(cost == body["cost"] and reading == signal[0], "Inconsistent trial receipt")
        self._history = history
        return dict(decision=decision, drive=body["drive"], reading=reading, cost=cost,
                    spent=status["spent"])

    def apply(self, request):
        """Advance only after CJ accepts the complete event."""
        kind = request.get("kind")
        if kind in ("trial", "probe"):
            _require(request.keys() == {"kind", "scene", "x", "y", "idle", "tick", "bias"},
                     "Unexpected trial fields")
            return self._measure(request["scene"], request["x"], request["y"],
                                 request["idle"], request["tick"], request["bias"],
                                 kind == "probe")
        if kind in ("forget", "restore"):
            _require(request.keys() == {"kind", "ref"}, "Unexpected revision fields")
            ref = request["ref"]
            _integer("ref", ref, 1, 0xffffffff)
            history = self._history + bytes([_EDITS[kind]]) + ref.to_bytes(4, "little")
            status, cost, active = _kernel(self.backend, history)
            _require(cost == 0, "Invalid correction receipt")
            self._history = history
            return dict(ref=ref, active=bool(active), spent=status["spent"])
        raise ValueError("Unknown request")


class Session:
    """Verify historical choices and responses, including on idempotent retries."""

    def __init__(self, path: Path, *, backend="fabric"):
        self.journal = Journal(path)
        self.backend = backend

    def _replay(self, events):
        state = State(backend=self.backend)
        # Older timing journals predate explicit motor receipts. Reconstruct
        # drive for that prefix, then require it on every subsequent trial.
        has_drive = False
        for event in events:
            actual = state.apply(event["request"])
            if "drive" in event["result"]:
                has_drive = True
            if not has_drive:
                actual.pop("drive", None)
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
