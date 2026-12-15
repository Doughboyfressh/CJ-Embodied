"""Find minimal sets of past observations that distinguish different targets."""

from . import program


def search(series):
    """Return every inclusion-minimal lag set of width at most five."""
    columns = program.lag_columns(series, range(1, 13))
    return list(program.projections(columns, series[12:], width=5, minimal=True))


def evidence(series, lags):
    """Witness necessity of each lag by the earliest conflicting pair it alone separates."""
    lags = tuple(lags)
    if not 1 <= len(lags) <= 5 or len(set(lags)) != len(lags) or any(
            type(lag) is not int or lag not in range(1, 13) for lag in lags):
        raise ValueError("Expected one to five distinct lags from 1 to 12")
    columns = program.lag_columns(series, lags)
    return [[lag, 12 + t, 12 + u] for lag, t, u in program.witnesses(columns, series[12:], lags)]
