"""Use the shared discovery process to ask cheaper questions on solved lesson roles."""

from . import engine, evaluation, learning, program, tactics


def _tree(bank, choices, roles):
    """Materialize every admitted reply, including branches the forecast rules out."""
    node = dict(candidates=roles)
    x = choices.get(tuple(roles))
    if x is not None:
        groups = {}
        for i in roles:
            groups.setdefault(bank[x][i - 1], []).append(i)
        node.update(input=x, branches=[dict(output=y, next=_tree(bank, choices, group))
                                      for y, group in groups.items()])
    return node


def _path(tree, role):
    path = []
    while "input" in tree:
        path.append(tree["input"])
        tree, = [b["next"] for b in tree["branches"] if role in b["next"]["candidates"]]
    if tree["candidates"] != [role]:
        raise ValueError("Practice requires an identifiable lesson role")
    return path


def improve(strategy, bank, sources, *, native=False):
    """Replay on a frozen question bank and independent, pre-episode donors.

    The caller supplies checked Origin episodes and sources. A successful
    forecast can change measurement order alone. Compare to the ordinary
    policies and their rolling winner. Leave other active inventions alone
    since their history of decisions is outside this comparison.
    """
    assessment = strategy.get("evaluation", {})
    episodes = assessment.get("episodes", ())
    if (len(episodes) < 22 or strategy.get("truncated")
            or any(isinstance(r, dict) and r.get("status") == "active"
                   for r in strategy.values())):
        return None
    lessons = [e["lesson"] for e in episodes]
    if lessons != sorted(set(lessons)):
        raise ValueError("Practice requires distinct chronological lessons")
    roles = [e["candidate"] for e in episodes]
    donors = {name: r for name, r in sources.items() if name != strategy["name"]}
    data = evaluation.read((lessons[i], i, role) for i, role in enumerate(roles))
    record = learning.discover(data, donors=donors, native=native)
    decision = record["decision"]
    if decision["status"] != "supported":
        return None
    support = decision["support"]
    # All contributors share a single untouched price window. A later
    # fitting or tie-breaking case cannot be scored for an earlier rule.
    end = max(record[k]["end"] for k in support)
    if len(roles) - end < 12:
        return None
    programs = {k: record["programs"][k] for k in support}

    def forecast(pos):
        outputs = [program.evaluate(expr, pos, roles[:pos]) for expr in programs.values()]
        status, value = evaluation.agreement(outputs)
        expected = roles[pos] if pos < len(roles) else decision["value"]
        if status != "supported" or None in outputs or value != expected:
            raise ValueError("Practice and independent execution disagree")
        return value

    review = engine._SearchReview(strategy["sources"], bank)
    indices = list(review.signatures)
    plans = {}

    def plan(weights):
        key = tuple(weights)
        if key not in plans:
            choices, forced = engine._bank_depths(bank, weights)
            tree = _tree(bank, choices, indices)
            plans[key] = tree, forced[tree["input"]]
        return plans[key]

    def prefer(role):
        # Keep a positive vote for every other possible answer.
        return [program.evaluate(["add", 1, ["mul", len(indices), ["eq", i, ["input"]]]], role)
                for i in indices]

    predicted = forecast(len(roles))
    if predicted not in indices:
        return None
    weights = prefer(predicted)
    tree, depths = plan(weights)
    prior_input = strategy["tree"]["input"]
    prior_cost = len(_path(strategy["tree"], predicted))
    if tree["input"] == prior_input or depths[predicted] >= prior_cost:
        return None

    # The rolling incumbent at t sees exactly the preceding eight prices.
    # Never score a lesson used to fit the readout or settle a tie.
    paths, validation = {}, []
    controls = dict.fromkeys((*engine._POLICIES, "rolling"), 0)
    cost = 0
    for i in range(end - 8, len(roles)):
        priors, _ = review._priors(roles[:i], lessons[i])
        actual = roles[i]
        paths[i] = {policy: _path(plan(prior)[0], actual)
                    for policy, prior in zip(engine._POLICIES, priors)}
        if i < end:
            continue
        _, winner = tactics.prices(paths, i)
        prices = {name: len(path) for name, path in paths[i].items()}
        prices["rolling"] = prices[winner]
        for name, price in prices.items():
            controls[name] += price
        role = forecast(i)
        price = plan(prefer(role))[1][actual]
        cost += price
        validation.append(dict(lesson=lessons[i], predicted=role, actual=actual,
                               cost=price, uniform=prices["uniform"], policy=winner,
                               prices=prices))
        # A later run of successes cannot rescue a failed initial test.
        if len(validation) >= 12 and cost >= min(controls.values()):
            return None

    replayed = [dict(lesson=lessons[i], paths=paths[i]) for i in range(len(roles) - 8, len(roles))]
    if replayed != assessment["trials"]:
        raise ValueError("Practice and checked policy paths disagree")
    totals, rival = tactics.compare([row["prices"] for row in validation])
    if controls != totals or cost >= totals[rival]:
        raise ValueError("Practice and executable price comparison disagree")
    for row in validation:
        row["baseline"] = row["prices"][rival]
    detail = dict(end=end, support=support, programs=programs,
                  program=programs.get("analogy", programs[support[0]]))
    if "analogy" in support:
        report = record["analogy"]
        detail.update({k: report[k] for k in ("source", "root", "axis") if k in report})
    if "composition" in support:
        report = record["composition"]
        detail["composition"] = {k: report[k] for k in ("inputs", "cost", "source") if k in report}
        if "source" in report:
            detail.setdefault("source", report["source"])
    detail.update(predicted=predicted, weights=weights, validation=validation, cost=cost,
                  controls=controls, rival=rival, baseline=controls[rival],
                  prior_input=prior_input, prior_cost=prior_cost, predicted_cost=depths[predicted])
    challenge = dict(name=strategy["name"], input=tree["input"],
                     outputs=[b["output"] for b in tree["branches"][:2]])
    return dict(tree=tree, cost=sum(weights[i - 1] * depths[i] for i in indices),
                depth=max(depths.values()), challenge=challenge, practice=detail)
