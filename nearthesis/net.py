"""Tiny HTTP helper: stdlib only, polite, retrying, generic User-Agent."""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request

USER_AGENT = "near-thesis-research/0.1 (+open-source research pipeline)"
_last_call: dict[str, float] = {}


class FetchError(RuntimeError):
    pass


def _host(url: str) -> str:
    return url.split("/")[2]


def _throttle(url: str, min_gap: float) -> None:
    host = _host(url)
    wait = _last_call.get(host, 0) + min_gap - time.time()
    if wait > 0:
        time.sleep(wait)
    _last_call[host] = time.time()


def request_json(url: str, body: dict | None = None, *, retries: int = 4,
                 min_gap: float = 1.0, timeout: float = 60,
                 accept_202_retry: bool = False):
    """GET (or POST JSON when body is given) and decode JSON.

    Retries on 429/5xx with exponential backoff. GitHub's stats endpoints answer
    202 while they compute; with accept_202_retry we wait and ask again.
    """
    data = json.dumps(body).encode() if body is not None else None
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    last_err = None
    for attempt in range(retries + 1):
        _throttle(url, min_gap)
        req = urllib.request.Request(url, data=data, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                status = resp.status
                raw = resp.read()
            if status == 202 and accept_202_retry:
                last_err = FetchError(f"202 (still computing) from {url}")
                time.sleep(3 * (attempt + 1))
                continue
            return json.loads(raw.decode("utf-8"))
        except urllib.error.HTTPError as e:
            last_err = FetchError(f"HTTP {e.code} from {url}")
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(2 ** attempt * 2)
                continue
            raise last_err from e
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
            last_err = FetchError(f"{type(e).__name__} from {url}: {e}")
            time.sleep(2 ** attempt)
    raise last_err or FetchError(url)


FALLBACK_RPC = {"https://rpc.mainnet.near.org": "https://rpc.mainnet.fastnear.com"}


def rpc(endpoint: str, method: str, params, _rate_retries: int = 3) -> dict:
    """NEAR JSON-RPC call. Raises FetchError on a JSON-RPC error object.
    Rate-limit errors (-429) back off and retry, then fall back to a second
    public endpoint when one is known."""
    for attempt in range(_rate_retries + 1):
        out = request_json(endpoint, {"jsonrpc": "2.0", "id": "nt", "method": method,
                                      "params": params}, min_gap=0.3)
        err = out.get("error")
        if not err:
            return out["result"]
        if err.get("code") == -429:
            time.sleep(2 * (attempt + 1))
            continue
        raise FetchError(f"RPC {method} error: {json.dumps(err)[:300]}")
    if endpoint in FALLBACK_RPC:
        return rpc(FALLBACK_RPC[endpoint], method, params, _rate_retries)
    raise FetchError(f"RPC {method}: rate limited by {endpoint}")
