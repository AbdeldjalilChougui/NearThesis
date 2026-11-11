"""Issuance vs value-accrual scenario model.

Question it answers: under stated assumptions, when (if ever) do fee burns
plus Intents-funded buybacks absorb the NEAR that staking issuance creates?

Per year y (1..years), starting from values measured in the snapshot:
  issuance_near  = supply_start * inflation_rate
  gas_usd        = gas_fees_usd   * (1 + gas_fee_growth)        ** y
  burn_near      = gas_usd * burn_share / price_y
  intents_usd    = intents_volume_usd * (1 + intents_volume_growth) ** y
  buyback_near   = intents_usd * buyback_rate / price_y
  coverage       = (burn_near + buyback_near) / issuance_near
  float_dilution = (issuance_near - burn_near - buyback_near) / supply_start
  supply_end     = supply_start + issuance_near - burn_near   (buybacks are not burned)
  price_y        = price_usd * (1 + price_growth) ** (y - 1)

The same function is mirrored in site/model.js for the dashboard sliders;
tests/test_scenario.py checks the two agree.
"""
from __future__ import annotations

import json
from pathlib import Path

ASSUMPTION_KEYS = ("years", "supply_near", "inflation_rate", "gas_fees_usd", "gas_fee_growth",
                   "burn_share", "intents_volume_usd", "intents_volume_growth", "buyback_rate",
                   "price_usd", "price_growth")


def project(a: dict) -> dict:
    missing = [k for k in ASSUMPTION_KEYS if k not in a]
    if missing:
        raise ValueError(f"missing assumptions: {missing}")
    supply = float(a["supply_near"])
    rows = []
    breakeven = None
    cum_issued = cum_absorbed = 0.0
    for y in range(1, int(a["years"]) + 1):
        price = a["price_usd"] * (1 + a["price_growth"]) ** (y - 1)
        issuance = supply * a["inflation_rate"]
        gas_usd = a["gas_fees_usd"] * (1 + a["gas_fee_growth"]) ** y
        burn = gas_usd * a["burn_share"] / price
        intents_usd = a["intents_volume_usd"] * (1 + a["intents_volume_growth"]) ** y
        buyback = intents_usd * a["buyback_rate"] / price
        coverage = (burn + buyback) / issuance if issuance else float("inf")
        rows.append({
            "year": y, "price_usd": price, "supply_start": supply, "issuance_near": issuance,
            "gas_fees_usd": gas_usd, "burn_near": burn, "intents_volume_usd": intents_usd,
            "buyback_near": buyback, "coverage": coverage,
            "float_dilution": (issuance - burn - buyback) / supply,
        })
        cum_issued += issuance
        cum_absorbed += burn + buyback
        if breakeven is None and coverage >= 1:
            breakeven = y
        supply = supply + issuance - burn
    first = rows[0]
    needed = (first["issuance_near"] * first["price_usd"] - first["gas_fees_usd"] * a["burn_share"])
    needed_volume = needed / a["buyback_rate"] if a["buyback_rate"] > 0 else None
    return {
        "assumptions": {k: a[k] for k in ASSUMPTION_KEYS},
        "years": rows,
        "breakeven_year": breakeven,
        "final_coverage": rows[-1]["coverage"],
        "cumulative_net_dilution": (cum_issued - cum_absorbed) / a["supply_near"],
        "year1_intents_volume_for_breakeven_usd": needed_volume,
    }


def resolve(baseline: dict, overrides: dict) -> dict:
    """Scenario values may be numbers, 'baseline' (use measured value), or
    {'x_baseline': k} (k times the measured value)."""
    a = dict(baseline)
    for k, v in overrides.items():
        if k.startswith("_"):
            continue
        if k not in ASSUMPTION_KEYS:
            raise ValueError(f"unknown assumption {k!r}; valid: {ASSUMPTION_KEYS}")
        if v == "baseline":
            continue
        if isinstance(v, dict) and "x_baseline" in v:
            a[k] = baseline[k] * v["x_baseline"]
        else:
            a[k] = v
    return a


def run_all(baseline: dict, scenarios: dict) -> dict:
    return {name: {"label": spec.get("_label", name), "why": spec.get("_why", ""),
                   **project(resolve(baseline, spec))}
            for name, spec in scenarios.items() if not name.startswith("_")}


def sensitivity(baseline: dict, growths: list[float], price_mults: list[float], years: int = 5):
    """Year-N coverage over a grid of Intents growth x price multiple."""
    grid = []
    for g in growths:
        row = []
        for m in price_mults:
            a = dict(baseline, intents_volume_growth=g, price_usd=baseline["price_usd"] * m,
                     years=years)
            row.append(project(a)["final_coverage"])
        grid.append(row)
    return {"intents_growth": growths, "price_multiple": price_mults, "years": years,
            "coverage": grid}


# --------------------------------------------------------------- CLI
def _parse_value(v: str):
    try:
        return json.loads(v)
    except json.JSONDecodeError:
        return v


def _baseline(args) -> dict:
    from .snapshot import ROOT
    out = ROOT / "out" / "analysis.json"
    if out.exists() and not args.snapshot:
        return json.loads(out.read_text())["scenarios"]["baseline"]
    from .analyze import load_inputs, baseline_assumptions
    from .snapshot import Snapshot, latest_snapshot
    snap = Snapshot(Path(args.snapshot) if args.snapshot else latest_snapshot())
    return baseline_assumptions(load_inputs(snap))


def cli_run(args) -> dict:
    baseline = _baseline(args)
    scenarios = json.loads(Path(args.scenarios).read_text())
    overrides = dict(kv.split("=", 1) for kv in args.set)
    overrides = {k: _parse_value(v) for k, v in overrides.items()}
    names = [args.name] if args.name else [n for n in scenarios if not n.startswith("_")]
    results = {}
    for n in names:
        spec = {**scenarios[n], **overrides}
        results[n] = project(resolve(baseline, spec))
    if not args.json:
        print("Baseline measured from snapshot:")
        for k in ASSUMPTION_KEYS:
            print(f"  {k:<24} {baseline[k]:,.6g}")
        if overrides:
            print(f"Overrides: {overrides}")
        for n, r in results.items():
            print(f"\n== {n}: breakeven year = {r['breakeven_year'] or 'none within horizon'}; "
                  f"final coverage {r['final_coverage']:.1%}; cumulative net dilution "
                  f"{r['cumulative_net_dilution']:.2%}")
            print(f"   {'yr':>2} {'price':>8} {'issued NEAR':>14} {'burned':>12} {'bought back':>12} {'coverage':>9}")
            for y in r["years"]:
                print(f"   {y['year']:>2} {y['price_usd']:>8.2f} {y['issuance_near']:>14,.0f} "
                      f"{y['burn_near']:>12,.0f} {y['buyback_near']:>12,.0f} {y['coverage']:>9.1%}")
            v = r["year1_intents_volume_for_breakeven_usd"]
            if v:
                print(f"   Intents volume needed in year 1 for full coverage: ${v/1e9:,.1f}B")
    return results
