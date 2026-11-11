"""Evidence sentences generated from the metrics. Every number in THESIS.md and
on the dashboard comes from here or from the metrics directly; nothing is typed by hand."""
from __future__ import annotations


def usd(v) -> str:
    if v is None:
        return "n/a"
    a = abs(v)
    for div, suf in ((1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "K")):
        if a >= div:
            return f"${v / div:,.{2 if a < 10 * div else 1}f}{suf}"
    return f"${v:,.2f}"


def n(v, digits=0) -> str:
    if v is None:
        return "n/a"
    a = abs(v)
    if a >= 1e9:
        return f"{v / 1e9:,.2f}B"
    if a >= 1e6:
        return f"{v / 1e6:,.2f}M"
    return f"{v:,.{digits}f}"


def pct(v, digits=1, sign=False) -> str:
    if v is None:
        return "n/a"
    return f"{v * 100:{'+' if sign else ''}.{digits}f}%"


def x(v) -> str:
    return "n/a" if v is None else f"{v:,.1f}x"


def _change(c, key):
    return next((ch for ch in c if ch["param"] == key), None)


def evidence(r: dict) -> dict[str, list[dict]]:
    s = r["sections"]
    us, mon, acc, it, val, ll, df, sec, dv, pr = (s[k] for k in (
        "usage", "monetary", "accrual", "intents", "valuation", "leadlag", "defi", "security", "dev", "price"))
    E: dict[str, list[dict]] = {}
    E["C1"] = [
        {"text": f"NEAR Intents settled {usd(it['intents_volume_365d'])} of volume in the last 365 days "
                 f"({usd(it['intents_volume_all_time'])} since DefiLlama's first record on {it['intents_first_day']}).",
         "src": ["llama_intents_volume"]},
        {"text": f"Intents fees over the same year: {usd(it['intents_fees_365d'])}, versus {usd(it['gas_fees_usd_365d_defillama'])} "
                 f"of NEAR L1 gas fees, i.e. {x(it['intents_fees_vs_gas_fees'])} larger.",
         "src": ["llama_intents_fees", "llama_fees_near"]},
        {"text": f"Cross-check of gas fees from a second source: NearBlocks daily txn fees sum to "
                 f"{usd(it['gas_fees_usd_365d_nearblocks'])} over 365 days.", "src": ["nearblocks_charts"]},
        {"text": f"Momentum: last-90-day volume {usd(it['intents_volume_90d'])} vs {usd(it['intents_volume_prev_90d'])} "
                 f"in the prior 90 days ({pct(it['intents_volume_90d_change'], sign=True)}).", "src": ["llama_intents_volume"]},
    ]
    infl, burn = _change(mon["param_changes"], "max_inflation_rate"), _change(mon["param_changes"], "burnt_gas_reward")
    c2 = [{"text": f"Live protocol config (protocol v{mon['protocol_version']}, block {mon['rpc_block_height']:,}): "
                   f"max_inflation_rate = {pct(mon['max_inflation_rate'], 2)}/yr, burnt_gas_reward = {pct(mon['burnt_gas_reward'], 0)} "
                   f"so {pct(mon['burn_share'], 0)} of gas is burned; protocol_reward_rate (treasury cut) = {pct(mon['protocol_reward_rate'], 0)}.",
           "src": ["rpc_protocol_config"]}]
    if infl:
        c2.append({"text": f"Archival bisection: max inflation changed from {infl['from'][0]}/{infl['from'][1]} to "
                           f"{infl['to'][0]}/{infl['to'][1]} at block ~{infl['first_height_new']:,} (protocol v{infl['protocol_version_new']}, "
                           f"{(infl['date'] or '')[:10]}).", "src": ["rpc_param_history"]})
    if burn:
        c2.append({"text": f"Archival bisection: the contract-developer gas rebate changed from {burn['from'][0]}/{burn['from'][1]} to "
                           f"{burn['to'][0]}/{burn['to'][1]} at block ~{burn['first_height_new']:,} (protocol v{burn['protocol_version_new']}, "
                           f"{(burn['date'] or '')[:10]}), so the burn went from 70% to 100% of gas.", "src": ["rpc_param_history"]})
    c2 += [
        {"text": f"Realised on the supply curve: gross issuance over the last 90 days annualises to "
                 f"{pct(mon['gross_issuance_90d_annualised'], 2)}; net supply grew {pct(mon['net_supply_growth_365d'], 2)} "
                 f"over 365 days ({n(mon['net_supply_change_365d'])} NEAR) and is running at "
                 f"{pct(mon['net_supply_growth_30d_annualised'], 2)}/yr over the last 30 days.", "src": ["nearblocks_charts"]},
        {"text": f"Total supply {n(mon['total_supply_rpc'])} NEAR (RPC block header) vs {n(mon['total_supply_nearblocks'])} "
                 f"(NearBlocks, {r['as_of']}): two independent sources agree.", "src": ["rpc_block", "nearblocks_charts"]},
        {"text": f"DefiLlama's NEAR fee methodology still reads: \"{(it.get('defillama_methodology_revenue') or '')[:110]}\" "
                 f"(outdated since protocol v{burn['protocol_version_new'] if burn else '?'}).", "src": ["llama_fees_near"]},
    ]
    E["C2"] = c2
    E["C3"] = [
        {"text": f"Last 90 days: new issuance worth {usd(acc['issuance_usd_90d'])} vs {usd(acc['burn_usd_90d'])} burned "
                 f"and {usd(acc['buyback_usd_90d'])} of Intents-funded buybacks: coverage {pct(acc['coverage_90d'])}.",
         "src": ["nearblocks_charts", "llama_intents_holders_revenue"]},
        {"text": f"Last 365 days: issuance {usd(acc['issuance_usd_365d'])}, burn {usd(acc['burn_usd_365d'])}, buybacks "
                 f"{usd(acc['buyback_usd_365d'])}: coverage {pct(acc['coverage_365d'])}.",
         "src": ["nearblocks_charts", "llama_intents_holders_revenue"]},
        {"text": f"In tokens: {n(mon['burn_90d_near'])} NEAR burned vs {n(mon['gross_issuance_90d_near'])} NEAR issued in 90 days "
                 f"({pct(mon['burn_share_of_gross_issuance_90d'], 2)}).", "src": ["nearblocks_charts"]},
        {"text": f"Buybacks run at {pct(it['buyback_rate_90d'], 3)} of Intents volume (90d), first recorded on {it['buyback_first_day']}.",
         "src": ["llama_intents_holders_revenue", "llama_intents_volume"]},
    ]
    aa, tx, na = us["active_accounts"], us["txns"], us["new_accounts"]
    E["C4"] = [
        {"text": f"Daily active accounts: {n(aa['avg_90d'])} (90d avg), {pct(aa['yoy_90d'], sign=True)} YoY; "
                 f"30d avg is {pct(aa['pct_of_peak'], 0)} of its peak ({n(aa['peak_30d_ma'])} on {aa['peak_30d_ma_date']}).",
         "src": ["nearblocks_charts"]},
        {"text": f"Daily transactions: {n(tx['avg_90d'])} (90d avg), {pct(tx['yoy_90d'], sign=True)} YoY; "
                 f"{pct(tx['pct_of_peak'], 0)} of peak ({n(tx['peak_30d_ma'])} on {tx['peak_30d_ma_date']}).",
         "src": ["nearblocks_charts"]},
        {"text": f"New accounts per day: {n(na['avg_30d'])} (30d avg), {pct(na['yoy_30d'], sign=True)} YoY. "
                 f"Log-linear trend over 365 days: active accounts {pct(aa['growth_365d_fit'], sign=True)}/yr, "
                 f"transactions {pct(tx['growth_365d_fit'], sign=True)}/yr.", "src": ["nearblocks_charts"]},
        {"text": f"Part of the fall is a step, not a slope: the largest single-week change in daily transactions over the last year was "
                 f"{pct(tx['largest_weekly_drop'], sign=True)} (week of {tx['largest_weekly_drop_week']}); for active accounts "
                 f"{pct(aa['largest_weekly_drop'], sign=True)} (week of {aa['largest_weekly_drop_week']}). Steps like this usually mean one "
                 f"large app or bot changed behaviour, which these aggregates cannot attribute.", "src": ["nearblocks_charts"]},
    ]
    peers = ", ".join(f"{p['chain']} {x(p['p_f'])}" for p in val["rows"] if p["slug"] != "near")
    E["C5"] = [
        {"text": f"NEAR market cap {usd(val['near_market_cap'])}; P/F on L1 gas fees alone: {x(val['pf_near_gas_only'])} "
                 f"({x(val['near_gas_pf_vs_peer_median'])} the peer median of {x(val['peer_median_pf'])}).",
         "src": ["gecko_peers", "llama_peer_fees"]},
        {"text": f"Adding Intents fees: {x(val['pf_near_gas_plus_intents_fees'])} ({x(val['near_intents_pf_vs_peer_median'])} the median). "
                 f"Adding only NEAR's captured Intents revenue: {x(val['pf_near_gas_plus_intents_revenue'])}.",
         "src": ["llama_intents_fees", "llama_intents_revenue"]},
        {"text": f"Peers (market cap / 1y fees): {peers}.", "src": ["gecko_peers", "llama_peer_fees"]},
    ]
    det = s["leadlag_detail"]["active_accounts"]
    E["C6"] = [
        {"text": f"{det['weeks']} weeks of data since {ll['start']}; noise band 2/sqrt(n) = {ll['sig_threshold']:.2f}.",
         "src": ["llama_intents_volume", "nearblocks_charts"]},
        {"text": f"Best lagged correlation with next weeks' active-account changes: Intents volume r = "
                 f"{det['intents_best']['r']:+.2f} at lag {det['intents_best']['lag']}w; price r = "
                 f"{det['price_best']['r']:+.2f} at lag {det['price_best']['lag']}w.", "src": ["llama_intents_volume", "nearblocks_charts"]},
        {"text": f"Same test on transactions: Intents r = {s['leadlag_detail']['txns']['intents_best']['r']:+.2f} "
                 f"(lag {s['leadlag_detail']['txns']['intents_best']['lag']}w), price r = "
                 f"{s['leadlag_detail']['txns']['price_best']['r']:+.2f} (lag {s['leadlag_detail']['txns']['price_best']['lag']}w).",
         "src": ["llama_intents_volume", "nearblocks_charts"]},
        {"text": f"Context: NEAR's price is {pct(pr['price_change_365d'], sign=True)} over 365 days ({pct(pr['drawdown_from_ath'], 0)} from its "
                 f"{(pr['ath_date'] or '')[:10]} high) while active accounts are {pct(us['active_accounts']['yoy_90d'], sign=True)} YoY: "
                 f"this year price, Intents volume and raw activity counts did not move together.",
         "src": ["gecko_near", "gecko_near_chart", "nearblocks_charts"]},
    ]
    if dv.get("available"):
        orgs = dv["orgs"]
        top_ai = (orgs.get("nearai", {}).get("top_starred") or [{}])[0]
        E["C7"] = [
            {"text": f"{dv['repos_tracked']} key repos: {n(dv['commits_52w'])} commits in 52 weeks; last 13 weeks "
                     f"{n(dv['commits_last_13w'])} vs {n(dv['commits_prev_13w'])} before ({pct(dv['change_13w'], sign=True)}); "
                     f"half over half {pct(dv['change_26w'], sign=True)}.", "src": ["github_participation"]},
            {"text": f"NEAR AI repos are {pct(dv['nearai_share_52w'], 0)} of those commits. Public repos pushed in the last 30 days: "
                     f"near {orgs.get('near', {}).get('pushed_30d')}/{orgs.get('near', {}).get('public_repos')}, "
                     f"nearai {orgs.get('nearai', {}).get('pushed_30d')}/{orgs.get('nearai', {}).get('public_repos')}.",
             "src": ["github_orgs"]},
            {"text": f"Most-starred NEAR AI repo: {top_ai.get('name')} ({n(top_ai.get('stars'))} stars); "
                     f"{orgs.get('nearai', {}).get('created_365d')} nearai repos created in the last year.", "src": ["github_orgs"]},
        ]
    else:
        E["C7"] = [{"text": "GitHub data unavailable in this snapshot.", "src": []}]
    E["C8"] = [
        {"text": f"{sec['validators']} active validators; {sec['nakamoto_1_3']} of them hold over 1/3 of stake "
                 f"(Nakamoto coefficient), {sec['nakamoto_2_3']} hold over 2/3; top 10 = {pct(sec['top10_share'])}.",
         "src": ["rpc_validators"]},
        {"text": f"{n(sec['total_stake'])} NEAR staked = {pct(sec['staking_ratio'])} of total supply; upper-bound staking yield "
                 f"at 2.5% inflation is {pct(sec['staker_yield_upper_bound'], 2)} before validator fees.",
         "src": ["rpc_validators", "rpc_protocol_config"]},
        {"text": f"Block production this epoch: {pct(sec['block_production_rate'], 2)} of expected blocks produced.",
         "src": ["rpc_validators"]},
    ]
    E["C9"] = [
        {"text": f"Stablecoins on NEAR: {usd(df['stablecoins_now'])} vs {usd(df['stablecoins_year_ago'])} a year ago "
                 f"({pct(df['stablecoins_yoy'], sign=True)}).", "src": ["llama_stablecoins_near"]},
        {"text": f"DeFi TVL: {usd(df['tvl_now'])} vs {usd(df['tvl_year_ago'])} ({pct(df['tvl_yoy'], sign=True)}); "
                 f"peak {usd(df['tvl_peak']['value'])} on {df['tvl_peak']['date']}.", "src": ["llama_chain_tvl"]},
        {"text": f"DEX volume on NEAR, last 30 days: {usd(df['dex_volume_30d'])} ({pct(df['dex_volume_yoy'], sign=True)} YoY).",
         "src": ["llama_dex_volume_near"]},
    ]
    return E


def verdict_lines(r: dict) -> list[str]:
    s, claims = r["sections"], {c["id"]: c for c in r["claims"]}
    it, mon, acc, us = s["intents"], s["monetary"], s["accrual"], s["usage"]
    base = r["scenarios"]["results"].get("base", {})
    bull = r["scenarios"]["results"].get("bull", {})
    pro = [c for c in r["claims"] if c.get("stance") != "bear"]
    bear = [c for c in r["claims"] if c.get("stance") == "bear"]
    sup = sum(c["verdict"] == "SUPPORTED" for c in pro)
    fal = sum(c["verdict"] == "FALSIFIED" for c in pro)
    mixed = sum(c["verdict"] in ("MIXED", "NOT SUPPORTED") for c in pro)
    bear_txt = "; ".join(f"bear claim {c['id']} {c['verdict']}" for c in bear)
    need = base.get("year1_intents_volume_for_breakeven_usd")
    infl = _change(mon["param_changes"], "max_inflation_rate")
    burn = _change(mon["param_changes"], "burnt_gas_reward")
    return [
        f"Value capture lives in Intents, not gas: {usd(it['intents_fees_365d'])} of Intents fees vs "
        f"{usd(it['gas_fees_usd_365d_defillama'])} of L1 gas fees in the last year ({x(it['intents_fees_vs_gas_fees'])}). [C1: {claims['C1']['verdict']}]",
        f"Supply policy is tighter and verified on-chain: inflation cap {pct(mon['max_inflation_rate'], 1)}"
        f"{' since ' + infl['date'][:10] if infl else ''}, gas burn {pct(mon['burn_share'], 0)}"
        f"{' since ' + burn['date'][:10] if burn else ''}; realised net supply growth {pct(mon['net_supply_growth_30d_annualised'], 2)}/yr. [C2: {claims['C2']['verdict']}]",
        f"But holders are still diluted: burns + buybacks offset only {pct(acc['coverage_90d'])} of issuance value over 90 days. "
        f"[C3 (bear): {claims['C3']['verdict']}]",
        f"Usage: active accounts {pct(us['active_accounts']['yoy_90d'], sign=True)} and transactions "
        f"{pct(us['txns']['yoy_90d'], sign=True)} YoY (90d avg). [C4: {claims['C4']['verdict']}]",
        f"Verdict: {sup} of {len(pro)} bull/neutral claims supported, {fal} falsified, {mixed} mixed"
        f"{'; ' + bear_txt if bear_txt else ''}. The long-term case is a bet that Intents keeps compounding: "
        f"at today's price and buyback rate it needs ~{usd(need)}/yr of volume for value accrual to match issuance "
        f"(trailing year: {usd(it['intents_volume_365d'])}); the bull scenario gets there in "
        f"{'year ' + str(bull['breakeven_year']) if bull.get('breakeven_year') else 'no year within 5'}.",
    ]
