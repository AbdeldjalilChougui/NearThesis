"""Every public data source the pipeline reads. No API keys, no payments.

Each Source has a stable `name` (the snapshot file name), the public `url`
judges can open themselves, and a fetch function returning JSON-serialisable
data. Where a payload is huge we keep only the fields we use and say so in
`note` (the trim is recorded in the snapshot file's meta block).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from .net import FetchError, request_json, rpc

RPC = "https://rpc.mainnet.near.org"
# archival-rpc.mainnet.near.org is deprecated and answers -429 after a few calls
# (verified 2026-11-11); FastNEAR's free archival endpoint is used instead.
ARCHIVAL_RPC = "https://archival-rpc.mainnet.fastnear.com"
LLAMA = "https://api.llama.fi"
GECKO = "https://api.coingecko.com/api/v3"
GITHUB = "https://api.github.com"

# Peer L1s for the price-to-fees comparison: DefiLlama chain slug -> CoinGecko id.
PEERS = {
    "near": "near", "ethereum": "ethereum", "solana": "solana", "tron": "tron",
    "bsc": "binancecoin", "avalanche": "avalanche-2", "sui": "sui",
    "aptos": "aptos", "ton": "the-open-network",
}

# Repos whose weekly commit counts we track (GitHub /stats/participation).
KEY_REPOS = [
    "near/nearcore", "near/near-api-js", "near/near-sdk-rs", "near/intents",
    "near/mpc", "near/cargo-near", "near/near-cli-rs", "near/docs",
    "nearai/ironclaw", "nearai/cloud-api", "nearai/private-chat",
]
ORGS = ["near", "nearai"]


@dataclass
class Source:
    name: str
    url: str
    fetch: Callable[[], object]
    provider: str
    note: str = ""
    tags: list = field(default_factory=list)


# --------------------------------------------------------------- NEAR RPC
def _rpc_status():
    r = rpc(RPC, "status", [])
    return {k: r[k] for k in ("chain_id", "protocol_version", "latest_protocol_version",
                              "sync_info", "version") if k in r}


def _rpc_protocol_config():
    return rpc(RPC, "EXPERIMENTAL_protocol_config", {"finality": "final"})


def _rpc_block():
    return {"header": rpc(RPC, "block", {"finality": "final"})["header"]}


def _rpc_validators():
    r = rpc(RPC, "validators", [None])
    keep = ("account_id", "stake", "num_produced_blocks", "num_expected_blocks",
            "num_produced_chunks", "num_expected_chunks", "is_slashed")
    return {
        "epoch_start_height": r.get("epoch_start_height"),
        "epoch_height": r.get("epoch_height"),
        "current_validators": [{k: v.get(k) for k in keep} for v in r["current_validators"]],
        "next_validators_count": len(r.get("next_validators", [])),
    }


PARAM_KEYS = ("max_inflation_rate", "burnt_gas_reward", "protocol_reward_rate")


def _cfg_at(height: int) -> dict:
    """Protocol parameters in force at `height` (tries a few heights: some are skipped)."""
    last = None
    for h in range(height, height + 8):
        try:
            c = rpc(ARCHIVAL_RPC, "EXPERIMENTAL_protocol_config", {"block_id": h})
            return {
                "height": h,
                "protocol_version": c.get("protocol_version"),
                "max_inflation_rate": c.get("max_inflation_rate"),
                "protocol_reward_rate": c.get("protocol_reward_rate"),
                "burnt_gas_reward": c["runtime_config"]["transaction_costs"].get("burnt_gas_reward"),
            }
        except FetchError as e:
            last = e
    raise last


def _block_time(height: int) -> str:
    for h in range(height, height + 8):
        try:
            hdr = rpc(ARCHIVAL_RPC, "block", {"block_id": h})["header"]
            return hdr["timestamp_nanosec"]
        except FetchError:
            continue
    return None


def _rpc_param_history(samples: int = 24, epoch_len: int = 43200):
    """Sample the protocol config across chain history with the archival node,
    then bisect every change of an economic parameter down to one epoch.
    This verifies fee-burn and inflation rules from the chain itself instead
    of trusting docs or dashboards."""
    from .net import rpc as _rpc
    genesis = 9820210
    tip = _rpc(RPC, "block", {"finality": "final"})["header"]["height"]
    step = (tip - genesis) // samples
    heights = [genesis + 1000 + i * step for i in range(samples)] + [tip - 100]
    points = [_cfg_at(h) for h in heights]
    changes = []
    for key in PARAM_KEYS:
        for a, b in zip(points, points[1:]):
            if a[key] == b[key]:
                continue
            lo, hi = a, b
            while hi["height"] - lo["height"] > epoch_len:
                mid = _cfg_at((lo["height"] + hi["height"]) // 2)
                if mid[key] == lo[key]:
                    lo = mid
                else:
                    hi = mid
            changes.append({
                "param": key, "from": lo[key], "to": hi[key],
                "last_height_old": lo["height"], "first_height_new": hi["height"],
                "protocol_version_new": hi["protocol_version"],
                "timestamp_nanosec_new": _block_time(hi["height"]),
            })
    return {"samples": points, "changes": changes}


# --------------------------------------------------------------- DefiLlama
def _llama(path):
    return lambda: request_json(LLAMA + path)


def _llama_trim(path):
    """Summary endpoints: keep totals + daily chart, drop the per-label breakdown."""
    def f():
        d = request_json(LLAMA + path)
        keep = ("name", "slug", "gecko_id", "methodology", "methodologyURL", "total24h",
                "total7d", "total30d", "total1y", "totalAllTime", "change_1m", "totalDataChart")
        return {k: d.get(k) for k in keep}
    return f


def _llama_peer_fees():
    out = {}
    for slug in PEERS:
        try:
            d = request_json(f"{LLAMA}/summary/fees/{slug}?dataType=dailyFees")
            out[slug] = {k: d.get(k) for k in ("name", "gecko_id", "total24h", "total30d", "total1y")}
        except FetchError as e:
            out[slug] = {"error": str(e)}
    return out


def _stablecoins():
    d = request_json("https://stablecoins.llama.fi/stablecoincharts/Near")
    return [{"date": int(x["date"]),
             "usd": (x.get("totalCirculatingUSD") or {}).get("peggedUSD")} for x in d]


# --------------------------------------------------------------- CoinGecko
def _gecko_peers():
    ids = ",".join(PEERS.values())
    return request_json(f"{GECKO}/simple/price?ids={ids}&vs_currencies=usd"
                        "&include_market_cap=true&include_last_updated_at=true", min_gap=6)


def _gecko_near():
    d = request_json(f"{GECKO}/coins/near?localization=false&tickers=false"
                     "&community_data=false&developer_data=false&sparkline=false", min_gap=6)
    md = d.get("market_data", {})
    pick = ("current_price", "market_cap", "fully_diluted_valuation", "total_volume",
            "circulating_supply", "total_supply", "max_supply", "ath", "ath_date")
    return {"id": d.get("id"), "categories": d.get("categories"),
            "market_data": {k: (md.get(k, {}).get("usd") if isinstance(md.get(k), dict) and "usd" in md.get(k, {}) else md.get(k)) for k in pick},
            "last_updated": d.get("last_updated")}


def _gecko_chart():
    return request_json(f"{GECKO}/coins/near/market_chart?vs_currency=usd&days=365&interval=daily",
                        min_gap=6)


# --------------------------------------------------------------- GitHub
def _gh_orgs():
    out = {}
    for org in ORGS:
        repos = []
        for page in range(1, 8):
            batch = request_json(f"{GITHUB}/orgs/{org}/repos?per_page=100&page={page}&type=public")
            repos += [{k: r.get(k) for k in ("name", "pushed_at", "created_at", "stargazers_count",
                                             "forks_count", "archived", "fork", "language")}
                      for r in batch]
            if len(batch) < 100:
                break
        out[org] = repos
    return out


def _gh_participation():
    out = {}
    for repo in KEY_REPOS:
        try:
            d = request_json(f"{GITHUB}/repos/{repo}/stats/participation", accept_202_retry=True,
                             retries=5)
            out[repo] = {"weekly_commits_all": d.get("all")}
        except FetchError as e:
            out[repo] = {"error": str(e)}
    return out


# --------------------------------------------------------------- registry
SOURCES = [
    Source("rpc_status", RPC + " (status)", _rpc_status, "NEAR RPC"),
    Source("rpc_protocol_config", RPC + " (EXPERIMENTAL_protocol_config)", _rpc_protocol_config,
           "NEAR RPC", "Live economic parameters: inflation, fee burn, epoch length."),
    Source("rpc_block", RPC + " (block, finality=final)", _rpc_block, "NEAR RPC",
           "Header only: total_supply, gas_price, height, timestamp."),
    Source("rpc_validators", RPC + " (validators)", _rpc_validators, "NEAR RPC",
           "Current validator set with stake; per-validator fields trimmed."),
    Source("rpc_param_history", ARCHIVAL_RPC + " (EXPERIMENTAL_protocol_config by block_id)",
           _rpc_param_history, "NEAR archival RPC",
           "25 samples across history + bisection of every change to one epoch."),
    Source("nearblocks_charts", "https://api.nearblocks.io/v1/charts",
           lambda: request_json("https://api.nearblocks.io/v1/charts", min_gap=10), "NearBlocks",
           "Daily since genesis: txns, active/new accounts, gas fee, supply, price."),
    Source("llama_chain_tvl", LLAMA + "/v2/historicalChainTvl/Near", _llama("/v2/historicalChainTvl/Near"),
           "DefiLlama"),
    Source("llama_fees_near", LLAMA + "/summary/fees/near?dataType=dailyFees",
           _llama_trim("/summary/fees/near?dataType=dailyFees"), "DefiLlama"),
    Source("llama_dex_volume_near", LLAMA + "/overview/dexs/near",
           _llama_trim("/overview/dexs/near?excludeTotalDataChartBreakdown=true"), "DefiLlama"),
    Source("llama_intents_volume", LLAMA + "/summary/dexs/near-intents",
           _llama_trim("/summary/dexs/near-intents?excludeTotalDataChartBreakdown=true"), "DefiLlama"),
    Source("llama_intents_fees", LLAMA + "/summary/fees/near-intents?dataType=dailyFees",
           _llama_trim("/summary/fees/near-intents?dataType=dailyFees"), "DefiLlama"),
    Source("llama_intents_revenue", LLAMA + "/summary/fees/near-intents?dataType=dailyRevenue",
           _llama_trim("/summary/fees/near-intents?dataType=dailyRevenue"), "DefiLlama"),
    Source("llama_intents_holders_revenue", LLAMA + "/summary/fees/near-intents?dataType=dailyHoldersRevenue",
           _llama_trim("/summary/fees/near-intents?dataType=dailyHoldersRevenue"), "DefiLlama"),
    Source("llama_stablecoins_near", "https://stablecoins.llama.fi/stablecoincharts/Near", _stablecoins,
           "DefiLlama", "Kept date + total circulating USD only."),
    Source("llama_peer_fees", LLAMA + "/summary/fees/<chain>?dataType=dailyFees", _llama_peer_fees,
           "DefiLlama", "Totals only, one entry per peer chain."),
    Source("gecko_peers", GECKO + "/simple/price (market caps)", _gecko_peers, "CoinGecko"),
    Source("gecko_near", GECKO + "/coins/near", _gecko_near, "CoinGecko", "market_data USD fields only."),
    Source("gecko_near_chart", GECKO + "/coins/near/market_chart?days=365", _gecko_chart, "CoinGecko"),
    Source("github_orgs", GITHUB + "/orgs/{near,nearai}/repos", _gh_orgs, "GitHub",
           "Public repos, metadata fields only."),
    Source("github_participation", GITHUB + "/repos/<repo>/stats/participation", _gh_participation,
           "GitHub", "52 weeks of commit counts per key repo."),
]

# Sources we evaluated and deliberately do NOT use (documented in README + manifest).
NOT_USED = [
    {"name": "NEAR BigQuery public dataset", "url": "https://docs.near.org/data-infrastructure/big-query",
     "why": "Needs a Google Cloud project with billing; this pipeline must run with no keys and no payments. NearBlocks /v1/charts provides the same daily aggregates."},
    {"name": "NEAR Intents Explorer API", "url": "https://docs.near-intents.org/integration/distribution-channels/1click-api/explorer/introduction",
     "why": "Requires a partner JWT. DefiLlama's near-intents adapter (volume, fees, revenue) is used instead."},
]
