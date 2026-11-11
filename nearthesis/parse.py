"""Parsers: turn raw provider payloads into {YYYY-MM-DD: value} series."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

YOCTO = Decimal(10) ** 24


def yocto_to_near(v) -> float:
    """'1311369600472935731185751305144239' (or '123.000') yoctoNEAR -> NEAR float."""
    if v is None:
        return 0.0
    return float(Decimal(str(v)) / YOCTO)


def ratio(pair) -> float:
    """NEAR protocol rationals are [numerator, denominator]."""
    num, den = pair
    return num / den if den else 0.0


def ts_to_date(ts) -> str:
    """Unix seconds or milliseconds -> 'YYYY-MM-DD' (UTC)."""
    ts = float(ts)
    if ts > 1e11:
        ts /= 1000
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")


def ns_to_iso(ns) -> str | None:
    if ns is None:
        return None
    return datetime.fromtimestamp(int(ns) / 1e9, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def num(v) -> float | None:
    if v is None or v == "":
        return None
    return float(v)


NEARBLOCKS_FIELDS = {
    "txns": ("txns", num),
    "active_accounts": ("active_accounts", num),
    "new_accounts": ("new_accounts", num),
    "active_contracts": ("active_contracts", num),
    "gas_fee_near": ("gas_fee", yocto_to_near),
    "txn_fee_usd": ("txn_fee_usd", num),
    "total_supply_near": ("total_supply", yocto_to_near),
    "circulating_supply_near": ("circulating_supply", yocto_to_near),
    "price_usd": ("near_price", num),
}


def nearblocks_daily(payload: dict) -> dict[str, dict[str, float]]:
    """NearBlocks /v1/charts -> {field: {date: value}} for the fields we use."""
    out: dict[str, dict[str, float]] = {k: {} for k in NEARBLOCKS_FIELDS}
    for row in payload["charts"]:
        d = row["date"][:10]
        for key, (src, conv) in NEARBLOCKS_FIELDS.items():
            v = conv(row.get(src))
            if v is not None:
                out[key][d] = v
    # price 0 before listing is "unknown", not zero
    out["price_usd"] = {d: v for d, v in out["price_usd"].items() if v > 0}
    return out


def llama_chart(rows) -> dict[str, float]:
    """DefiLlama [[unix_ts, value], ...] -> {date: value}."""
    return {ts_to_date(ts): float(v) for ts, v in (rows or []) if v is not None}


def llama_tvl(rows) -> dict[str, float]:
    return {ts_to_date(r["date"]): float(r["tvl"]) for r in rows}


def stablecoins(rows) -> dict[str, float]:
    return {ts_to_date(r["date"]): float(r["usd"]) for r in rows if r.get("usd") is not None}


def gecko_prices(payload) -> dict[str, float]:
    return {ts_to_date(ts): float(p) for ts, p in payload["prices"]}
