"""analyze: snapshot -> out/analysis.json (metrics, charts, claims, scenarios) + THESIS.md.

Rules this module follows:
- Reads only the snapshot (offline, reproducible).
- Every metric carries the snapshot source names it came from.
- No hand-typed numbers: thresholds live in config/claims.json, assumptions in
  config/scenarios.json, everything else is computed here.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from statistics import median

from . import parse, stats
from .claims import evaluate_claims
from .scenario import run_all, sensitivity
from .snapshot import ROOT, Snapshot, utc_now
from .sources import PEERS

OUT = ROOT / "out"


# ----------------------------------------------------------------- inputs
def load_inputs(snap: Snapshot) -> dict:
    nb = parse.nearblocks_daily(snap.data("nearblocks_charts"))
    as_of = max(nb["txns"])
    cfg = snap.data("rpc_protocol_config")
    inp = {
        "snap": snap,
        "as_of": as_of,
        "nb": nb,
        "cfg": cfg,
        "header": snap.data("rpc_block")["header"],
        "validators": snap.data("rpc_validators"),
        "param_history": snap.data("rpc_param_history") if snap.has("rpc_param_history") else None,
        "tvl": parse.llama_tvl(snap.data("llama_chain_tvl")),
        "fees_near": snap.data("llama_fees_near"),
        "dex_near": snap.data("llama_dex_volume_near"),
        "intents_vol": snap.data("llama_intents_volume"),
        "intents_fees": snap.data("llama_intents_fees"),
        "intents_rev": snap.data("llama_intents_revenue"),
        "intents_hold": snap.data("llama_intents_holders_revenue"),
        "stables": parse.stablecoins(snap.data("llama_stablecoins_near")),
        "peer_fees": snap.data("llama_peer_fees"),
        "gecko_peers": snap.data("gecko_peers"),
        "gecko_near": snap.data("gecko_near"),
        "gecko_prices": parse.gecko_prices(snap.data("gecko_near_chart")),
        "gh_orgs": snap.data("github_orgs") if snap.has("github_orgs") else None,
        "gh_part": snap.data("github_participation") if snap.has("github_participation") else None,
    }
    for k in ("fees_near", "dex_near", "intents_vol", "intents_fees", "intents_rev", "intents_hold"):
        inp[k + "_daily"] = parse.llama_chart(inp[k]["totalDataChart"])
    return inp


def _burn_share_by_date(inp) -> tuple[callable, dict | None]:
    """Fraction of gas that is burned on a given date, from on-chain history:
    1 - burnt_gas_reward (the share that used to be paid to contract owners)."""
    now = 1 - parse.ratio(inp["cfg"]["runtime_config"]["transaction_costs"]["burnt_gas_reward"])
    change = None
    ph = inp["param_history"]
    if ph:
        for c in ph["changes"]:
            if c["param"] == "burnt_gas_reward" and c.get("timestamp_nanosec_new"):
                change = {**c, "date": parse.ns_to_iso(c["timestamp_nanosec_new"])[:10],
                          "burn_share_before": 1 - parse.ratio(c["from"]),
                          "burn_share_after": 1 - parse.ratio(c["to"])}
    if not change:
        return (lambda day: now), None
    return (lambda day: change["burn_share_after"] if day >= change["date"]
            else change["burn_share_before"]), change


# ----------------------------------------------------------------- sections
def usage(inp) -> dict:
    nb, end = inp["nb"], inp["as_of"]
    out = {}
    for key in ("txns", "active_accounts", "new_accounts", "active_contracts"):
        s = nb[key]
        ma30 = stats.moving_average(s, 30)
        y30 = stats.yoy(s, end, 30)
        y90 = stats.yoy(s, end, 90)
        pk = stats.peak(ma30)
        out[key] = {
            "last_day": s[end], "avg_30d": y30["now"], "avg_30d_year_ago": y30["year_ago"],
            "yoy_30d": y30["change"], "avg_90d": y90["now"], "yoy_90d": y90["change"],
            "growth_365d_fit": stats.log_growth(s, end, 365),
            "peak_30d_ma": pk["value"], "peak_30d_ma_date": pk["date"],
            "pct_of_peak": y30["now"] / pk["value"] if pk["value"] else None,
        }
    # Was the decline gradual or a step? Largest week-over-week drop in the last year.
    for key in ("txns", "active_accounts"):
        wk = stats.weekly({k: v for k, v in nb[key].items() if k > stats.shift(end, -372)}, "mean")
        ks = sorted(wk)
        drops = [(wk[b] / wk[a] - 1, b) for a, b in zip(ks, ks[1:]) if wk[a] > 0]
        worst = min(drops) if drops else (None, None)
        out[key]["largest_weekly_drop"] = worst[0]
        out[key]["largest_weekly_drop_week"] = worst[1]
    return out


def monetary(inp) -> dict:
    cfg, nb, end = inp["cfg"], inp["nb"], inp["as_of"]
    burn_share_on, change = _burn_share_by_date(inp)
    supply = nb["total_supply_near"]
    start365, start90, start30 = (stats.shift(end, -n) for n in (365, 90, 30))
    s_end = supply[end]
    burn = {day: v * burn_share_on(day) for day, v in nb["gas_fee_near"].items()}
    burn365 = stats.window_sum(burn, end, 365)
    burn90 = stats.window_sum(burn, end, 90)
    net365 = s_end - supply[start365]
    net90 = s_end - supply[start90]
    net30 = s_end - supply[start30]
    gross90 = net90 + burn90
    # rolling 30-day annualised net supply growth, sampled weekly for the chart
    keys = sorted(supply)
    roll = {}
    for i in range(30, len(keys), 7):
        a, b = supply[keys[i - 30]], supply[keys[i]]
        roll[keys[i]] = (b / a) ** (365 / 30) - 1
    changes = []
    for c in (inp["param_history"] or {}).get("changes", []):
        changes.append({**c, "date": parse.ns_to_iso(c.get("timestamp_nanosec_new"))})
    header = inp["header"]
    return {
        "protocol_version": cfg["protocol_version"],
        "max_inflation_rate": parse.ratio(cfg["max_inflation_rate"]),
        "protocol_reward_rate": parse.ratio(cfg["protocol_reward_rate"]),
        "burnt_gas_reward": parse.ratio(cfg["runtime_config"]["transaction_costs"]["burnt_gas_reward"]),
        "burn_share": 1 - parse.ratio(cfg["runtime_config"]["transaction_costs"]["burnt_gas_reward"]),
        "epoch_length_blocks": cfg["epoch_length"],
        "num_blocks_per_year": cfg["num_blocks_per_year"],
        "total_supply_rpc": parse.yocto_to_near(header["total_supply"]),
        "rpc_block_height": header["height"],
        "rpc_block_time": parse.ns_to_iso(header["timestamp_nanosec"]),
        "total_supply_nearblocks": s_end,
        "circulating_supply": nb["circulating_supply_near"].get(end),
        "net_supply_change_365d": net365,
        "net_supply_growth_365d": net365 / supply[start365],
        "net_supply_growth_30d_annualised": (s_end / supply[start30]) ** (365 / 30) - 1,
        "net_supply_change_30d": net30,
        "burn_365d_near": burn365,
        "burn_90d_near": burn90,
        "gross_issuance_90d_near": gross90,
        "gross_issuance_90d_annualised": (gross90 / supply[start90]) * 365 / 90,
        "burn_share_of_gross_issuance_90d": burn90 / gross90 if gross90 else None,
        "param_changes": changes,
        "burn_share_change": change,
        "rolling_net_growth": roll,
        "_burn_daily": burn,
    }


def accrual(inp, mon) -> dict:
    """USD value created for stakers (issuance) vs absorbed (burn + buybacks)."""
    nb, end = inp["nb"], inp["as_of"]
    price = nb["price_usd"]
    supply = nb["total_supply_near"]
    keys = sorted(supply)
    issuance_usd, burn_usd = {}, {}
    for a, b in zip(keys, keys[1:]):
        if b not in price:
            continue
        burned = mon["_burn_daily"].get(b, 0.0)
        issuance_usd[b] = (supply[b] - supply[a] + burned) * price[b]
        burn_usd[b] = burned * price[b]
    buyback = inp["intents_hold_daily"]
    end = llama_end(inp)
    out = {"window_end": end}
    for n in (90, 365):
        iss = stats.window_sum(issuance_usd, end, n)
        brn = stats.window_sum(burn_usd, end, n)
        bb = stats.window_sum(buyback, end, n)
        out[f"issuance_usd_{n}d"] = iss
        out[f"burn_usd_{n}d"] = brn
        out[f"buyback_usd_{n}d"] = bb
        out[f"coverage_{n}d"] = (brn + bb) / iss if iss else None
    # monthly bars for the chart (last 18 full + current months)
    monthly: dict[str, dict] = {}
    for series, label in ((issuance_usd, "issuance"), (burn_usd, "burn"), (buyback, "buyback")):
        for day, v in series.items():
            if day > end:
                continue
            m = day[:7]
            monthly.setdefault(m, {"issuance": 0.0, "burn": 0.0, "buyback": 0.0})[label] += v
    months = sorted(monthly)[-18:]
    out["monthly"] = {m: monthly[m] for m in months}
    return out


def llama_end(inp) -> str:
    """DefiLlama's daily series can lag NearBlocks by a day; windows over
    DefiLlama data end at the last day both sources have."""
    return min(inp["as_of"], max(inp["intents_vol_daily"]), max(inp["fees_near_daily"]))


def fees_and_intents(inp) -> dict:
    end = llama_end(inp)
    nb = inp["nb"]
    vol, fees, rev, hold = (inp[k + "_daily"] for k in ("intents_vol", "intents_fees", "intents_rev", "intents_hold"))
    gas_llama = inp["fees_near_daily"]
    v90 = stats.window_sum(vol, end, 90)
    v90_prev = stats.window_sum(vol, stats.shift(end, -90), 90)
    hold90 = stats.window_sum(hold, end, 90)
    first_buyback = min((d for d, v in hold.items() if v > 0), default=None)
    return {
        "gas_fees_usd_365d_defillama": stats.window_sum(gas_llama, end, 365),
        "window_end": end,
        "gas_fees_usd_365d_nearblocks": stats.window_sum(nb["txn_fee_usd"], end, 365),
        "gas_fees_usd_30d_defillama": stats.window_sum(gas_llama, end, 30),
        "defillama_methodology_revenue": inp["fees_near"]["methodology"].get("Revenue"),
        "intents_first_day": min(vol),
        "intents_volume_365d": stats.window_sum(vol, end, 365),
        "intents_volume_90d": v90,
        "intents_volume_prev_90d": v90_prev,
        "intents_volume_90d_change": stats.pct_change(v90, v90_prev),
        "intents_volume_30d": stats.window_sum(vol, end, 30),
        "intents_volume_all_time": sum(vol.values()),
        "intents_fees_365d": stats.window_sum(fees, end, 365),
        "intents_revenue_365d": stats.window_sum(rev, end, 365),
        "intents_holders_revenue_365d": stats.window_sum(hold, end, 365),
        "intents_holders_revenue_90d": hold90,
        "intents_fee_rate": stats.window_sum(fees, end, 365) / stats.window_sum(vol, end, 365),
        "buyback_rate_90d": hold90 / v90 if v90 else 0.0,
        "buyback_first_day": first_buyback,
        "intents_fees_vs_gas_fees": stats.window_sum(fees, end, 365) / max(stats.window_sum(gas_llama, end, 365), 1),
        "intents_methodology": inp["intents_hold"]["methodology"],
    }


def valuation(inp, fi) -> dict:
    gp, pf = inp["gecko_peers"], inp["peer_fees"]
    rows = []
    for slug, gid in PEERS.items():
        f = pf.get(slug, {})
        mc = (gp.get(gid) or {}).get("usd_market_cap")
        if not mc or not f.get("total1y"):
            continue
        rows.append({"chain": f.get("name", slug), "slug": slug, "market_cap": mc,
                     "fees_1y": f["total1y"], "p_f": mc / f["total1y"]})
    near = next(r for r in rows if r["slug"] == "near")
    peers = [r for r in rows if r["slug"] != "near"]
    med = median(r["p_f"] for r in peers)
    with_intents = near["market_cap"] / (near["fees_1y"] + fi["intents_fees_365d"])
    with_rev = near["market_cap"] / (near["fees_1y"] + fi["intents_revenue_365d"])
    return {
        "rows": sorted(rows, key=lambda r: r["p_f"]),
        "near_market_cap": near["market_cap"],
        "pf_near_gas_only": near["p_f"],
        "pf_near_gas_plus_intents_fees": with_intents,
        "pf_near_gas_plus_intents_revenue": with_rev,
        "peer_median_pf": med,
        "near_gas_pf_vs_peer_median": near["p_f"] / med,
        "near_intents_pf_vs_peer_median": with_intents / med,
    }


def lead_lag(inp) -> dict:
    """Does weekly Intents volume move before weekly network usage? Compare with price."""
    nb, end = inp["nb"], inp["as_of"]
    start = inp["intents_vol_daily"] and min(d for d, v in inp["intents_vol_daily"].items() if v > 1e6)
    clip = lambda s: {d: v for d, v in s.items() if start <= d <= end}
    vol = stats.log_diff(stats.weekly(clip(inp["intents_vol_daily"]), "sum"))
    price = stats.log_diff(stats.weekly(clip(nb["price_usd"]), "mean"))
    out = {"start": start, "targets": {}}
    for target in ("active_accounts", "txns"):
        tgt = stats.log_diff(stats.weekly(clip(nb[target]), "mean"))
        iv = stats.lagged_correlations(vol, tgt, 8)
        pr = stats.lagged_correlations(price, tgt, 8)
        n = iv[1]["n"] if len(iv) > 1 else 0
        best = lambda rows: max((r for r in rows if r["lag"] >= 1 and r["r"] is not None),
                                key=lambda r: abs(r["r"]), default={"lag": None, "r": 0})
        out["targets"][target] = {"intents": iv, "price": pr, "weeks": n,
                                  "sig_threshold": 2 / math.sqrt(n) if n else None,
                                  "intents_best": best(iv), "price_best": best(pr)}
    a = out["targets"]["active_accounts"]
    out["intents_best_abs_r"] = abs(a["intents_best"]["r"])
    out["price_best_abs_r"] = abs(a["price_best"]["r"])
    out["sig_threshold"] = a["sig_threshold"]
    return out


def defi(inp) -> dict:
    end = inp["as_of"]
    tvl, st, dex = inp["tvl"], inp["stables"], inp["dex_near_daily"]

    def last_on_or_before(s, day):
        ks = [k for k in s if k <= day]
        return s[max(ks)] if ks else None
    t_now, t_ago = last_on_or_before(tvl, end), last_on_or_before(tvl, stats.shift(end, -365))
    s_now, s_ago = last_on_or_before(st, end), last_on_or_before(st, stats.shift(end, -365))
    d30 = stats.window_sum(dex, end, 30)
    d30_ago = stats.window_sum(dex, stats.shift(end, -365), 30)
    return {"tvl_now": t_now, "tvl_year_ago": t_ago, "tvl_yoy": stats.pct_change(t_now, t_ago),
            "tvl_peak": stats.peak(tvl),
            "stablecoins_now": s_now, "stablecoins_year_ago": s_ago,
            "stablecoins_yoy": stats.pct_change(s_now, s_ago),
            "dex_volume_30d": d30, "dex_volume_30d_year_ago": d30_ago,
            "dex_volume_yoy": stats.pct_change(d30, d30_ago)}


def security(inp, mon) -> dict:
    vals = inp["validators"]["current_validators"]
    stakes = [parse.yocto_to_near(v["stake"]) for v in vals]
    prod = sum(v.get("num_produced_blocks") or 0 for v in vals)
    exp_ = sum(v.get("num_expected_blocks") or 0 for v in vals)
    ranked = sorted(((parse.yocto_to_near(v["stake"]), v["account_id"]) for v in vals), reverse=True)
    total = sum(stakes)
    return {"validators": len(vals), "total_stake": total,
            "staking_ratio": total / mon["total_supply_rpc"],
            "nakamoto_1_3": stats.nakamoto(stakes, 1 / 3),
            "nakamoto_2_3": stats.nakamoto(stakes, 2 / 3),
            "top10_share": stats.top_share(stakes, 10),
            "block_production_rate": prod / exp_ if exp_ else None,
            "staker_yield_upper_bound": mon["max_inflation_rate"] * (1 - mon["protocol_reward_rate"])
            * mon["total_supply_rpc"] / total,
            "top_validators": [{"account_id": a, "stake": s, "share": s / total} for s, a in ranked[:20]]}


def dev(inp) -> dict:
    part, orgs, as_of = inp["gh_part"], inp["gh_orgs"], inp["as_of"]
    if not part:
        return {"available": False}
    weeks = 52
    per_repo, total = {}, [0] * weeks
    by_org = {"near": [0] * weeks, "nearai": [0] * weeks}
    for repo, v in part.items():
        w = v.get("weekly_commits_all")
        if not w:
            continue
        per_repo[repo] = {"commits_52w": sum(w), "commits_last_13w": sum(w[-13:]),
                          "commits_prev_13w": sum(w[-26:-13])}
        for i, c in enumerate(w[-weeks:]):
            total[i] += c
            by_org[repo.split("/")[0]][i] += c
    last13, prev13 = sum(total[-13:]), sum(total[-26:-13])
    last26, prev26 = sum(total[-26:]), sum(total[:26])
    org_stats = {}
    for org, repos in (orgs or {}).items():
        live = [r for r in repos if not r["archived"] and not r["fork"]]
        cut30, cut90 = stats.shift(as_of, -30), stats.shift(as_of, -90)
        org_stats[org] = {
            "public_repos": len(live),
            "pushed_30d": sum(1 for r in live if (r["pushed_at"] or "")[:10] >= cut30),
            "pushed_90d": sum(1 for r in live if (r["pushed_at"] or "")[:10] >= cut90),
            "created_365d": sum(1 for r in live if (r["created_at"] or "")[:10] >= stats.shift(as_of, -365)),
            "top_starred": sorted(({"name": r["name"], "stars": r["stargazers_count"]} for r in live),
                                  key=lambda r: -r["stars"])[:5],
        }
    return {"available": True, "repos_tracked": len(per_repo), "per_repo": per_repo,
            "weekly_total": total, "weekly_by_org": by_org,
            "commits_52w": sum(total), "commits_last_13w": last13, "commits_prev_13w": prev13,
            "change_13w": stats.pct_change(last13, prev13),
            "change_26w": stats.pct_change(last26, prev26),
            "nearai_share_52w": sum(by_org["nearai"]) / sum(total) if sum(total) else None,
            "orgs": org_stats}


def price_section(inp) -> dict:
    g = inp["gecko_near"]["market_data"]
    p = inp["gecko_prices"]
    last = max(p)
    year_ago = stats.shift(last, -365)
    ya = p.get(year_ago) or p[min(p)]
    return {"price": g.get("current_price"), "market_cap": g.get("market_cap"),
            "fdv": g.get("fully_diluted_valuation"), "ath": g.get("ath"), "ath_date": g.get("ath_date"),
            "drawdown_from_ath": (g["current_price"] / g["ath"] - 1) if g.get("ath") else None,
            "price_change_365d": p[last] / ya - 1, "last_updated": inp["gecko_near"].get("last_updated")}


# ----------------------------------------------------------------- charts
def _weekly_chart(series: dict, start: str, how="mean") -> dict:
    w = stats.weekly({k: v for k, v in series.items() if k >= start}, how)
    return {"labels": list(w), "values": [round(v, 2) for v in w.values()]}


def charts(inp, mon, acc, val, ll, sec, dv) -> dict:
    nb, end = inp["nb"], inp["as_of"]
    since = "2022-01-01"
    c = {
        "active_accounts": _weekly_chart(nb["active_accounts"], since),
        "txns": _weekly_chart(nb["txns"], since),
        "new_accounts": _weekly_chart(nb["new_accounts"], since),
        "intents_volume": _weekly_chart(inp["intents_vol_daily"], ll["start"] or "2024-12-01", "sum"),
        "net_supply_growth": {"labels": [k for k in mon["rolling_net_growth"] if k >= "2021-01-01"],
                              "values": [round(v * 100, 3) for k, v in mon["rolling_net_growth"].items()
                                         if k >= "2021-01-01"]},
        "accrual_monthly": {"labels": list(acc["monthly"]),
                            "issuance": [round(m["issuance"]) for m in acc["monthly"].values()],
                            "burn": [round(m["burn"]) for m in acc["monthly"].values()],
                            "buyback": [round(m["buyback"]) for m in acc["monthly"].values()]},
        "pf": {"labels": [r["chain"] for r in val["rows"]], "values": [round(r["p_f"], 1) for r in val["rows"]],
               "extra": [{"label": "NEAR incl. Intents fees", "value": round(val["pf_near_gas_plus_intents_fees"], 1)}]},
        "leadlag": {"lags": [r["lag"] for r in ll["targets"]["active_accounts"]["intents"]],
                    "intents": [r["r"] for r in ll["targets"]["active_accounts"]["intents"]],
                    "price": [r["r"] for r in ll["targets"]["active_accounts"]["price"]],
                    "threshold": ll["sig_threshold"]},
        "tvl": _weekly_chart(inp["tvl"], since),
        "stablecoins": _weekly_chart(inp["stables"], since),
        "stake": {"labels": [v["account_id"] for v in sec["top_validators"]],
                  "values": [round(v["share"] * 100, 2) for v in sec["top_validators"]]},
        "price": _weekly_chart(nb["price_usd"], since),
    }
    if dv.get("available"):
        c["commits"] = {"labels": [f"w-{51 - i}" if i < 51 else "this week" for i in range(52)],
                        "near": dv["weekly_by_org"]["near"], "nearai": dv["weekly_by_org"]["nearai"]}
    return c


# ----------------------------------------------------------------- scenarios
def baseline_assumptions(inp) -> dict:
    mon = monetary(inp)
    fi = fees_and_intents(inp)
    return {
        "years": 5,
        "supply_near": mon["total_supply_rpc"],
        "inflation_rate": mon["gross_issuance_90d_annualised"],
        "gas_fees_usd": fi["gas_fees_usd_365d_defillama"],
        "gas_fee_growth": 0.0,
        "burn_share": mon["burn_share"],
        "intents_volume_usd": fi["intents_volume_365d"],
        "intents_volume_growth": 0.0,
        "buyback_rate": fi["buyback_rate_90d"],
        "price_usd": inp["nb"]["price_usd"][inp["as_of"]],
        "price_growth": 0.0,
    }


# ----------------------------------------------------------------- run
def flatten(prefix, obj, out):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if not k.startswith("_"):
                flatten(f"{prefix}.{k}" if prefix else k, v, out)
    elif isinstance(obj, (int, float)) and not isinstance(obj, bool):
        out[prefix] = obj
    return out


def run(snap_path: Path, scenarios_path: Path, claims_path: Path, out_dir: Path = OUT,
        report_path: Path = ROOT / "THESIS.md") -> dict:
    snap = Snapshot(snap_path)
    inp = load_inputs(snap)
    us = usage(inp)
    mon = monetary(inp)
    acc = accrual(inp, mon)
    fi = fees_and_intents(inp)
    val = valuation(inp, fi)
    ll = lead_lag(inp)
    df = defi(inp)
    sec = security(inp, mon)
    dv = dev(inp)
    pr = price_section(inp)
    mon_public = {k: v for k, v in mon.items() if not k.startswith("_") and k != "rolling_net_growth"}
    sections = {"usage": us, "monetary": mon_public, "accrual": {k: v for k, v in acc.items() if k != "monthly"}, "intents": fi, "valuation": val,
                "leadlag": {k: v for k, v in ll.items() if k != "targets"}, "defi": df,
                "security": {k: v for k, v in sec.items() if k != "top_validators"},
                "dev": {k: v for k, v in dv.items() if k not in ("weekly_total", "weekly_by_org")},
                "price": pr}
    metrics = flatten("", sections, {})
    claims_cfg = json.loads(Path(claims_path).read_text())
    claims = evaluate_claims(claims_cfg, metrics)
    base = baseline_assumptions(inp)
    sc_cfg = json.loads(Path(scenarios_path).read_text())
    scen = run_all(base, sc_cfg)
    sens = sensitivity(base, [-0.25, 0.0, 0.25, 0.5, 1.0, 2.0], [0.5, 1.0, 2.0, 4.0], base["years"])
    files = {name: {k: v for k, v in m.items()} for name, m in snap.manifest["files"].items()}
    result = {
        "generated_at": utc_now(),
        "snapshot": snap.path.name,
        "as_of": inp["as_of"],
        "sources": files,
        "not_used": snap.manifest.get("not_used", []),
        "sections": {**sections, "leadlag_detail": ll["targets"],
                     "top_validators": sec["top_validators"]},
        "metrics": metrics,
        "claims": claims,
        "scenarios": {"baseline": base, "results": scen, "sensitivity": sens,
                      "config": sc_cfg},
        "charts": charts(inp, mon, acc, val, ll, sec, dv),
    }
    from .narrative import evidence, verdict_lines
    ev = evidence(result)
    for c in result["claims"]:
        c["evidence"] = ev.get(c["id"], [])
    result["verdict"] = verdict_lines(result)
    out_dir.mkdir(exist_ok=True)
    (out_dir / "analysis.json").write_text(json.dumps(result, indent=1, default=str))
    from .report import update_readme, write_report
    write_report(result, report_path)
    if report_path == ROOT / "THESIS.md":
        update_readme(result, ROOT / "README.md")
    return result
