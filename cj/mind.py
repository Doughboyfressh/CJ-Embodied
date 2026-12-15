"""The decision process has access only to observations, motor names and past events.

A motor is an opaque port. The only built-in task is to bring the parcel to
the dock and let go. Distances, a reserve reflex and the task order are given.
No motor directions, grip command, simulated state or physics functions enter
the model. Physical feedback is the only source of motor effects.
"""

from collections import defaultdict

from . import experience, transform


def distance(pair):
    return abs(pair[0]) + abs(pair[1])


def offset(obs):
    landmark = "g" if obs["held"] else "o"
    return obs[landmark + "x"], obs[landmark + "y"]


def context(obs, port):
    return dict(port=port, loaded=obs["held"], touch=obs["contact"],
                centered=int(obs["gx"] == obs["gy"] == 0))


def shift(frame):
    # Follow the same landmark through a transition, even across a pickup.
    a, b = frame["before"], frame["after"]
    landmark = "g" if a["held"] else "o"
    return tuple(b[landmark + axis] - a[landmark + axis] for axis in "xy")


class Memory:
    """All uses of experience go through one fit, abstention and witness path."""

    def __init__(self):
        self.cases = []
        self.refs = set()
        self.rules = {}
        self.asked = {}

    def fit(self, name, rows, **limits):
        if name in self.rules:
            raise ValueError("Duplicate view of experience")
        rows = tuple(rows)
        self.rules[name] = transform.fit(rows, **limits), rows

    def read(self, name, inputs):
        rule, rows = self.rules[name]
        key = (name, tuple(sorted(inputs.items())))
        if key not in self.asked:
            if rule.status == "supported":
                self.cases.extend(transform.witnesses(rule, rows, inputs))
            self.refs.update(rule.evidence)
            self.asked[key] = rule.predict(inputs)
        return self.asked[key]

    def explain(self):
        return {name: rule.describe() for name, (rule, _) in self.rules.items()}


class Mind:
    """Reconstruct the current world model from active journal experiences."""

    def __init__(self, actions, frames, labels=()):
        self.ports = tuple(a for a in actions if a != "rest")
        self.memory = Memory()
        self.samples = defaultdict(list)
        self.words = {}
        rows = defaultdict(list)
        inverse = []
        # A collision or an exhausted arm does not demonstrate a free move.
        # The actual event stays in memory, including the sound and impact.
        for frame in frames:
            a, b = frame["before"], frame["after"]
            action, ref = frame["action"], frame["seq"]
            if action == "rest" or a["energy"] < 2:
                continue
            port = self.ports.index(action)
            if b["bump"]:
                rows["impact"].append((ref, dict(hx=a["hx"], hy=a["hy"], port=port), 1))
                continue
            inputs = context(a, port)
            self.samples[action].append(frame)
            delta = shift(frame)
            for axis, change in zip("xy", delta):
                rows[axis].append((ref, {"port": port}, change))
            for channel in ("held", "energy"):
                rows[channel].append((ref, inputs, b[channel] - a[channel]))
            if not a["placed"]:
                rows["placed"].append((ref, inputs, b["placed"]))
            if distance(delta):
                inverse.append((ref, dict(x=delta[0], y=delta[1]), port))
        for name in ("x", "y", "held", "placed", "energy"):
            self.memory.fit(name, rows[name])

        # An impact excludes this exact port and position only.
        self.memory.fit("impact", rows["impact"], projection=["hx", "hy", "port"])

        # Learn how to search from completed searches. Freeze the first
        # demonstration of all four directions. No answer keys or prices
        # are available to the inverse program during its construction.
        directions = set()
        end = len(inverse)
        for i, (_, inputs, _) in enumerate(inverse, 1):
            directions.add(tuple(inputs.values()))
            if len(directions) == 4:
                end = i
                break
        self.memory.fit("inverse", inverse, validation=len(inverse) - end)
        rule = self.memory.rules["inverse"][0]
        tests = inverse[end:]
        # Count logical scalar lookups for the SAME exact requests. Each
        # forward test costs x and y. Inversion adds a port lookup before
        # checking both axes. This is neither CPU time nor cache misses.
        price = sum(2 * (port + 1) for _, _, port in tests)
        cost = 3 * len(tests)
        covered = {tuple(inputs.values()) for _, inputs, _ in tests}
        active = (rule.status == "supported" and len(covered) == 4 and cost < price)
        if active:
            # The witnesses include every validation row, even on a tick
            # where this strategy is being scored but isn't used to act.
            self.memory.read("inverse", tests[-1][1])
        self.review = dict(tests=len(tests), probes=cost, baseline=price,
                           directions=len(covered), active=active)

        # A word names a demonstrated change, never a privileged motor.
        for seq, word, frame in labels:
            code = self.words.setdefault(word, len(self.words))
            for axis, value in zip("xy", shift(frame)):
                rows[code, axis].append((seq, {}, value))
        for code in self.words.values():
            for axis in "xy":
                self.memory.fit(f"word_{code}_{axis}", rows[code, axis])

    def motion(self, action):
        if not self.samples.get(action):
            return None
        key = dict(port=self.ports.index(action))
        pair = tuple(self.memory.read(k, key) for k in "xy")
        return None if None in pair else pair

    def predict(self, obs, action):
        """An imagined change never enters the training set."""
        move = self.motion(action)
        if move is None:
            return {}
        dx, dy = move
        out = dict(gx=obs["gx"] + dx, gy=obs["gy"] + dy,
                   hx=obs["hx"] - dx, hy=obs["hy"] - dy)
        if not obs["held"]:
            out.update(ox=obs["ox"] + dx, oy=obs["oy"] + dy)
        inputs = context(obs, self.ports.index(action))
        for channel in ("held", "placed", "energy"):
            if channel == "placed" and obs["placed"]:
                continue
            delta = self.memory.read(channel, inputs)
            if delta is not None:
                value = obs[channel] + delta
                if value in (0, 1) or (channel == "energy" and value >= 0):
                    out[channel] = value
        return out

    def _inverse(self, want):
        port = self.memory.read("inverse", dict(x=want[0], y=want[1]))
        if port is not None and self.motion(self.ports[port]) == want:
            return self.ports[port]
        return None

    def word(self, word):
        if word not in self.words:
            raise ValueError("No active demonstration of that word")
        code = self.words[word]
        delta = tuple(self.memory.read(f"word_{code}_{k}", {}) for k in "xy")
        if None in delta or not distance(delta):
            raise ValueError("The demonstrations do not establish one movement")
        action = self._inverse(delta)
        if action is None:
            raise ValueError("No supported action for this word")
        return action

    def travel(self, point):
        """Compose decreasing steps. Never issue a whole imagined route."""
        route, probes = [], 0
        while distance(point):
            norms = distance(point)
            best = None
            if self.review["active"]:
                x, y = point
                want = ((-1 if x > 0 else 1), 0) if x else (0, -1 if y > 0 else 1)
                action = self._inverse(want)
                if action:
                    best = action, want
                probes += 3
            if best is None:
                for action in self.ports:
                    probes += 2
                    move = self.motion(action)
                    if move and distance((point[0]+move[0], point[1]+move[1])) < norms:
                        best = action, move
                        break
            if best is None:
                return [], probes
            action, delta = best
            route.append(action)
            point = point[0] + delta[0], point[1] + delta[1]
        return route, probes

    def _interact(self, obs):
        desired = 1 - obs["held"]
        ports = [a for a in self.ports if self.motion(a) == (0, 0)]
        untried = []
        for action in ports:
            p = self.ports.index(action)
            if any(context(f["before"], p) == context(obs, p) for f in self.samples[action]):
                if self.predict(obs, action).get("held") == desired:
                    return [action], "Repeat the observed change in grip state."
            else:
                untried.append(action)
        if untried:
            return [untried[0]], "Test a stationary control in this new contact state."
        return [], "No demonstrated control reaches the next state."

    def decide(self, obs, *, action=None, word=None):
        probes = 0
        if action is not None:
            if action not in (*self.ports, "rest"):
                raise ValueError("Unknown control")
            route, reason = [action], "Demonstrated control."
        elif word is not None:
            route, reason = [self.word(word)], f"Reproduce the demonstrated change called {word}."
        elif obs["placed"]:
            route, reason = [], "The parcel is resting at the dock."
        elif obs["energy"] < 2:
            route, reason = ["rest"], "Recover the arm's energy reserve."
        elif missing := [a for a in self.ports if a not in self.samples]:
            blocked = {a for p, a in enumerate(self.ports)
                       if self.memory.read("impact", dict(hx=obs["hx"], hy=obs["hy"], port=p))}
            fresh = [a for a in missing if a not in blocked]
            if fresh:
                route, reason = [fresh[0]], "Measure an unfamiliar motor."
            else:
                # Try a demonstrated movement away from the impact. The
                # body does not tell us the motion of a blocked port.
                retreat = [a for a in self.ports if a not in blocked and
                           self.motion(a) not in (None, (0, 0))]
                route, reason = retreat[:1], "Leave a position where the motor was blocked."
        elif distance(offset(obs)):
            route, probes = self.travel(offset(obs))
            goal = "dock" if obs["held"] else "parcel"
            reason = (f"Reduce the visual offset to the {goal}." if route else
                      "No learned movement reduces the distance.")
        else:
            route, reason = self._interact(obs)
        predicted = self.predict(obs, route[0]) if route else {}
        return dict(action=route[0] if route else None, reason=reason, plan=route,
                    predicted=predicted, evidence=sorted(self.memory.refs), probes=probes,
                    review=self.review)


def forecast(points, x=None, *, donor=None):
    """Freeze the representation and terms before testing the unseen suffix."""
    memory = Memory()
    if not isinstance(points, (list, tuple)) or (
            donor is not None and not isinstance(donor, (list, tuple))):
        raise ValueError("Expected ordered measurements")
    if x is None:
        x = len(points)
    if type(x) is not int or not 0 <= x <= 9999:
        raise ValueError("Expected an integer measurement index")

    def measure(name, data, at, prior=None):
        rows, query, base, span = experience.changes(data, at)
        if len(data) < 3 or any(i == at for i, _ in data):
            raise ValueError("Need fresh measurements and an unmeasured input")
        minimum = 48 if prior is not None else 96
        sequence = (at == len(data) and len(data) >= minimum
                    and all(i == k for k, (i, _) in enumerate(data)))
        if donor is not None and not sequence:
            raise ValueError(f"Transfer needs {minimum} consecutive observations for {name}")
        end = minimum * 3 // 4 if sequence else len(data) - 1
        if prior is None:
            # One cell suffices for a steady change. Otherwise a distinct
            # index per change could never answer a fresh index. Only the
            # first end - 1 changes belong to the design prefix.
            changes = not sequence or len({v for _, _, v in rows[:end - 1]}) == 1
            projection = None
        else:
            changes, projection = prior
        if not changes:
            rows, query = experience.examples(data)
            base, span = 0, 1
        memory.fit(name, rows, validation=len(data) - end, projection=projection)
        rule = memory.rules[name][0]
        value = memory.read(name, query)
        return rule, None if value is None else base + span * value, changes

    prior = None
    if donor is not None:
        source, prediction, changes = measure("source", donor, len(donor))
        if prediction is None or len(source.alternatives) != 1:
            raise ValueError("No independently validated source expression")
        prior = changes, source.terms
    rule, value, _ = measure("value", points, x, prior)
    return dict(input=x, value=value,
                status="provisional" if value is not None else "withheld",
                terms=list(rule.terms), validation=rule.validation), memory.cases
