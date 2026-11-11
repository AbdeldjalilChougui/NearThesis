"""Small, dependency-free statistics used by the analysis. Everything is
deliberately simple so a reviewer can check it by hand."""
from __future__ import annotations

import math
from datetime import date, timedelta


def d(s: str) -> date:
    return date.fromisoformat(s)


def shift(s: str, days: int) -> str:
    return (d(s) + timedelta(days=days)).isoformat()


def window(series: dict[str, float], end: str, days: int) -> list[float]:
    """Values on the `days` calendar days ending at `end` (inclusive)."""
    out = []
    for i in range(days):
        k = shift(end, -i)
        if k in series:
            out.append(series[k])
    return out


def window_mean(series, end, days):
    w = window(series, end, days)
    return sum(w) / len(w) if w else None


def window_sum(series, end, days):
    return sum(window(series, end, days))


def pct_change(new, old):
    if new is None or old in (None, 0):
        return None
    return new / old - 1


def yoy(series, end, days=30):
    """Mean of the last `days` vs the same window 365 days earlier."""
    now = window_mean(series, end, days)
    then = window_mean(series, shift(end, -365), days)
    return {"now": now, "year_ago": then, "change": pct_change(now, then)}


def moving_average(series: dict[str, float], days: int) -> dict[str, float]:
    keys = sorted(series)
    out, acc, q = {}, 0.0, []
    for k in keys:
        q.append(series[k])
        acc += series[k]
        if len(q) > days:
            acc -= q.pop(0)
        if len(q) == days:
            out[k] = acc / days
    return out


def peak(series: dict[str, float]):
    k = max(series, key=series.get)
    return {"date": k, "value": series[k]}


def log_growth(series: dict[str, float], end: str, days: int = 365):
    """Annualised growth from an OLS fit of ln(value) on time over the window."""
    pts = [(i, math.log(series[shift(end, -i)])) for i in range(days)
           if series.get(shift(end, -i), 0) > 0]
    if len(pts) < 10:
        return None
    xs = [-i for i, _ in pts]
    ys = [y for _, y in pts]
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    return math.exp(slope * 365) - 1


def pearson(x: list[float], y: list[float]):
    n = len(x)
    if n < 3 or n != len(y):
        return None
    mx, my = sum(x) / n, sum(y) / n
    sx = math.sqrt(sum((a - mx) ** 2 for a in x))
    sy = math.sqrt(sum((b - my) ** 2 for b in y))
    if sx == 0 or sy == 0:
        return None
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / (sx * sy)


def weekly(series: dict[str, float], how: str = "sum", min_days: int = 7) -> dict[str, float]:
    """Aggregate a daily series into ISO weeks keyed by the Monday. Partial
    weeks (fewer than min_days observations) are dropped."""
    buckets: dict[str, list[float]] = {}
    for k, v in series.items():
        dd = d(k)
        monday = (dd - timedelta(days=dd.weekday())).isoformat()
        buckets.setdefault(monday, []).append(v)
    out = {}
    for k, vals in sorted(buckets.items()):
        if len(vals) >= min_days:
            out[k] = sum(vals) if how == "sum" else sum(vals) / len(vals)
    return out


def log_diff(series: dict[str, float]) -> dict[str, float]:
    keys = sorted(series)
    return {b: math.log(series[b] / series[a]) for a, b in zip(keys, keys[1:])
            if series[a] > 0 and series[b] > 0}


def lagged_correlations(lead: dict[str, float], follow: dict[str, float], max_lag: int = 8):
    """corr(lead[t], follow[t+lag]) for lag in 0..max_lag over a common, sorted
    weekly index. Positive correlation at lag>0 means `lead` moves first."""
    keys = sorted(set(lead) & set(follow))
    out = []
    for lag in range(0, max_lag + 1):
        xs, ys = [], []
        for i in range(len(keys) - lag):
            xs.append(lead[keys[i]])
            ys.append(follow[keys[i + lag]])
        out.append({"lag": lag, "r": pearson(xs, ys), "n": len(xs)})
    return out


def nakamoto(stakes: list[float], threshold: float = 1 / 3) -> int:
    """Smallest number of validators whose combined stake exceeds `threshold`."""
    total = sum(stakes)
    acc = 0.0
    for i, s in enumerate(sorted(stakes, reverse=True), 1):
        acc += s
        if acc > total * threshold:
            return i
    return len(stakes)


def top_share(stakes: list[float], n: int) -> float:
    total = sum(stakes)
    return sum(sorted(stakes, reverse=True)[:n]) / total if total else 0.0
