"""Pre-registered claims: each one is tested against the metrics on every run.

config/claims.json holds, per claim:
  support: conditions that must ALL hold for the claim to be SUPPORTED
  kill:    falsification thresholds; if ANY holds the claim is FALSIFIED
Condition: {"metric": "<flat metric key>", "op": "<|<=|>|>=", "value": <number>
            | "ref": "<other metric>", "times": <multiplier, default 1>, "label": "..."}
Verdicts: FALSIFIED > SUPPORTED (all support true) > MIXED (some) > NOT SUPPORTED.
"""
from __future__ import annotations

import operator

OPS = {"<": operator.lt, "<=": operator.le, ">": operator.gt, ">=": operator.ge}


def check(cond: dict, metrics: dict) -> dict:
    actual = metrics.get(cond["metric"])
    if "ref" in cond:
        ref = metrics.get(cond["ref"])
        target = None if ref is None else ref * cond.get("times", 1)
    else:
        target = cond["value"]
    ok = None if actual is None or target is None else OPS[cond["op"]](actual, target)
    return {**cond, "actual": actual, "target": target, "holds": ok}


def verdict(support: list[dict], kill: list[dict]) -> str:
    if any(k["holds"] for k in kill):
        return "FALSIFIED"
    known = [s["holds"] for s in support if s["holds"] is not None]
    if not known:
        return "NO DATA"
    if all(known) and len(known) == len(support):
        return "SUPPORTED"
    if any(known):
        return "MIXED"
    return "NOT SUPPORTED"


def evaluate_claims(cfg: dict, metrics: dict) -> list[dict]:
    out = []
    for c in cfg["claims"]:
        sup = [check(x, metrics) for x in c.get("support", [])]
        kil = [check(x, metrics) for x in c.get("kill", [])]
        out.append({**{k: v for k, v in c.items() if k not in ("support", "kill")},
                    "support": sup, "kill": kil, "verdict": verdict(sup, kil)})
    return out
