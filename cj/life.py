"""The one authoritative fold over an embodied life, including replay.

No policy snapshot is trusted. Every durable result must be reproducible
from its request and earlier events, before any caller sees it.
"""

from copy import deepcopy
import re
from uuid import uuid4
from threading import Lock

from . import continuum, fabric, mind, terra


_FIELDS = {
    "birth": {"seed", "wiring"}, "scene": {"seed"},
    "move": {"action", "word"}, "label": {"word", "ref"},
    "follow": {"name", "x", "source"},
    "import": {"subjects"}, "forget": {"ref"}, "restore": {"ref"},
}


def _word(value):
    if type(value) is not str or not value.isprintable() or not 1 <= len(value) <= 64 or value != value.strip():
        raise ValueError("Expected a printable name of 1 to 64 characters")
    return value


def _subjects(items):
    if type(items) is not list or not items:
        raise ValueError("No active numeric observations")
    names = set()
    for item in items:
        if type(item) is not dict or set(item) != {"name", "points"}:
            raise ValueError("Expected measurements only")
        name, points = item["name"], item["points"]
        if (type(name) is not str or not re.fullmatch("[a-z]{1,8}", name) or name == "cube"
                or name in names or type(points) is not list or not 1 <= len(points) <= 256):
            raise ValueError("Invalid measurement group")
        names.add(name)
        prev = -1
        for p in points:
            if (type(p) is not list or len(p) != 2 or any(type(v) is not int for v in p)
                    or not prev < p[0] <= 999 or not 0 <= p[1] <= 9999):
                raise ValueError("Expected ordered integer measurements")
            prev = p[0]
    return sorted(names)


class Life:
    """Derived views are disposable. Withdrawal changes evidence, never physics."""

    def __init__(self):
        self.world = None
        self.frames = []
        self.labels = {}
        self.imports = {}
        self.withdrawn = set()
        self.revision = 0
        self._cases = []

    def _active(self, ref):
        return ref not in self.withdrawn

    def _model(self):
        active = {f["seq"]: f for f in self.frames if self._active(f["seq"])}
        labels = [(seq, word, active[ref]) for seq, (word, ref) in self.labels.items()
                  if self._active(seq) and ref in active]
        return mind.Mind(terra.ACTIONS, active.values(), labels)

    def _choose(self, action=None, word=None):
        if word is not None:
            _word(word)
            if action is not None:
                raise ValueError("Choose a control or a word")
        model = self._model()
        decision = model.decide(terra.sense(self.world), action=action, word=word)
        self._cases.extend(model.memory.cases)
        return decision

    def _verify(self):
        cases, self._cases = self._cases, []
        fabric.verify(cases)

    def decide(self, action=None, word=None):
        decision = self._choose(action, word)
        self._verify()
        return decision

    def subjects(self):
        return {s["name"]: (ref, s["points"]) for ref, subjects in self.imports.items()
                if self._active(ref) for s in subjects}

    def _forecast(self, name, x, source):
        available = self.subjects()
        if (type(name) is not str or name not in available or
                (source is not None and (type(source) is not str or source not in available))):
            raise ValueError("No active measurements for that subject")
        if source == name:
            raise ValueError("Transfer requires two different subjects")
        ref, points = available[name]
        donor = available[source][1] if source is not None else None
        result, cases = mind.forecast(points, x, donor=donor)
        evidence = {ref}
        if source is not None:
            evidence.add(available[source][0])
        return dict(result, name=name, source=source, evidence=sorted(evidence)), cases

    def forecast(self, name, x=None, source=None):
        result, cases = self._forecast(name, x, source)
        fabric.verify(cases)
        return result

    def _anticipate(self, name, x, source):
        # A forecast can only select an explicitly demonstrated word. Verify
        # the measurement and motor witnesses together before publication.
        forecast, cases = self._forecast(name, x, source)
        if forecast["value"] is None:
            raise ValueError("No supported forecast for this movement")
        decision = self._choose(word=f"{name}={forecast['value']}")
        self._cases.extend(cases)
        decision["forecast"] = forecast
        decision["evidence"] = sorted(set(decision["evidence"]) | set(forecast["evidence"]))
        return decision

    def anticipate(self, name, x=None, source=None):
        decision = self._anticipate(name, x, source)
        self._verify()
        return decision

    def status(self):
        return dict(revision=self.revision, senses=terra.sense(self.world), moves=len(self.frames),
                    withdrawn=sorted(self.withdrawn), subjects=sorted(self.subjects()),
                    words=sorted(self._model().words))

    def _advance(self, request):
        seq = self.revision + 1
        k = request.get("kind")
        if k not in _FIELDS or set(request) != _FIELDS[k] | {"kind"}:
            raise ValueError("Invalid life request")
        if (k == "birth") != (seq == 1):
            raise ValueError("Expected exactly one birth")
        ref = request.get("ref")
        if "ref" in request and (type(ref) is not int or not 0 < ref < seq):
            raise ValueError("Expected an earlier evidence reference")
        if k in ("birth", "scene"):
            wiring = request["wiring"] if k == "birth" else self.world.wiring
            if type(wiring) is not str:
                raise ValueError("Expected four motor letters")
            self.world = terra.new(request["seed"], wiring=wiring)
            result = dict(senses=terra.sense(self.world))
        elif k in ("move", "follow"):
            if k == "follow":
                decision = self._anticipate(request["name"], request["x"], request["source"])
            else:
                decision = self._choose(request["action"], request["word"])
            if decision["action"] is None:
                raise ValueError(decision["reason"])
            before = terra.sense(self.world)
            self.world = terra.step(self.world, decision["action"])
            after = terra.sense(self.world)
            errors = {key: after[key]-v for key, v in decision["predicted"].items() if v != after[key]}
            result = dict(seq=seq, before=before, after=after, errors=errors, **decision)
            self.frames.append(result)
        elif k == "label":
            word = _word(request["word"])
            if not self._active(ref) or not any(f["seq"] == ref and mind.distance(mind.shift(f))
                                                for f in self.frames):
                raise ValueError("A word needs an active demonstration of movement")
            self.labels[seq] = word, ref
            result = dict(word=word, demonstration=ref)
        elif k == "import":
            names = _subjects(request["subjects"])
            if set(names) & self.subjects().keys():
                raise ValueError("Withdraw the previous measurements before replacing them")
            self.imports[seq] = request["subjects"]
            result = dict(subjects=names, measurements=sum(len(s["points"]) for s in self.imports[seq]))
        else:
            if ref not in self.labels and ref not in self.imports and not any(f["seq"] == ref for f in self.frames):
                raise ValueError("Expected a movement, demonstration or import")
            if k == "forget":
                if not self._active(ref):
                    raise ValueError("Already withdrawn")
                self.withdrawn.add(ref)
            else:
                if self._active(ref):
                    raise ValueError("Already active")
                if ref in self.imports and self.subjects().keys() & set(_subjects(self.imports[ref])):
                    raise ValueError("Conflicting measurement groups")
                self.withdrawn.remove(ref)
            result = dict(ref=ref, active=self._active(ref))
        self.revision = seq
        return result


class Session:
    """Only cache an already verified prefix. Publish a new state after sync."""

    def __init__(self, path):
        self.path = path
        self._lock = Lock()
        self._head = None
        self._life = None

    def _replay(self, events):
        if events[-1]["hash"] == self._head:
            return
        life = Life()
        for row in events:
            actual = life._advance(row["request"])
            if not continuum.same(actual, row["result"]):
                raise ValueError(f"Replay disagrees at event {row['seq']}")
        life._verify()
        self._life, self._head = life, events[-1]["hash"]

    def read(self):
        with self._lock:
            self._replay(continuum.read(self.path))
            return deepcopy(self._life)

    def commit(self, request, op=None, expected=None):
        with self._lock:
            return self._commit(request, op, expected)

    def _commit(self, request, op, expected):
        next_life = None

        def derive(events, req):
            nonlocal next_life
            next_life = deepcopy(self._life) if events else Life()
            result = next_life._advance(req)
            next_life._verify()
            return result

        events, event, duplicate = continuum.append(
            self.path, request, uuid4().hex if op is None else op, derive,
            expected=expected, verify_all=self._replay)
        if not duplicate:
            self._life, self._head = next_life, events[-1]["hash"]
        return deepcopy(event)
