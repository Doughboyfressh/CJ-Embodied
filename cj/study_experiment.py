"""Choose one measurement that distinguishes rival recursive forecasts."""

from .study_primitives import predict


def experiment(series, models, *, horizon=12):
    """Maximize the number of pairs with different, defined predictions.

    Each model conditions on its own continuation of the observed prefix.
    Once a missing value breaks that continuation, the model abstains at
    every later input. Equal scores keep the earliest measurement.
    """
    if type(horizon) is not int or horizon < 0:
        raise ValueError("Expected a nonnegative forecast horizon")
    n = len(series)
    if len(models) < 2 or n >= 1000:
        return None
    histories = [list(series) for _ in models]
    best = None
    for x in range(n, min(n + horizon, 1000)):
        groups, predictions = {}, []
        resolved = separated = 0
        for i, (model, history) in enumerate(zip(models, histories)):
            y = predict(model["program"], model["order"], history) if len(history) == x else None
            predictions.append(y)
            if y is None:
                continue
            history.append(y)
            peers = groups.setdefault(y, [])
            # Each earlier forecast in another group adds one unordered pair.
            separated += resolved - len(peers)
            resolved += 1
            peers.append(i)
        if separated and (best is None or separated > best["separated"]):
            best = dict(input=x, predictions=predictions,
                        groups=[[y, groups[y]] for y in sorted(groups)],
                        separated=separated, unresolved=len(models) - resolved)
        if len(groups) == resolved:
            # Every surviving pair differs and no missing path can resume.
            break
    if best is not None:
        best["paths"] = [history[n:best["input"] + 1] for history in histories]
    return best


def evaluate(experiment, observed):
    """Compare a later measurement at the chosen input with frozen forecasts."""
    if type(observed) is not int:
        raise ValueError("Expected an integer observation")
    matching, contradicted, unknown = [], [], []
    for i, y in enumerate(experiment["predictions"]):
        if y is None:
            unknown.append(i)
        elif y == observed:
            matching.append(i)
        else:
            contradicted.append(i)
    return dict(matching=matching, contradicted=contradicted, unknown=unknown)
