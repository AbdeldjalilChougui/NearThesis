# NEAR on the Evidence

A long-term investment thesis for NEAR that you can re-run. A Python pipeline pulls public data (NEAR mainnet RPC,
NearBlocks, DefiLlama, CoinGecko, GitHub) into a dated snapshot. It then tests nine pre-registered claims against
written kill criteria and generates both [`THESIS.md`](THESIS.md) and a static dashboard in [`docs/`](docs/index.html).
No number in the thesis or on the dashboard is typed by hand.

Track: **Investment Thesis** (`thesis`), NEAR HACKATHON, November 2026.

## The problem

Most token theses are conviction with charts attached: numbers copied from dashboards, no date, no way to check them,
and no point at which the author would admit being wrong. Some of those numbers are also out of date. For NEAR, many
write-ups still quote 5% inflation and a 70% fee burn. The live protocol config says otherwise (see C2 below).

This project treats a thesis as a set of tests:

- **Claim**: a falsifiable statement (`config/claims.json`).
- **Evidence**: numbers computed from a snapshot. Each one links to its source URL and fetch time, and has a chart.
- **What would prove us wrong**: kill thresholds fixed in advance. The pipeline evaluates them on every run.
- **Risks**: what the data cannot show.

The bearish results are reported alongside the bullish ones.

## Results (snapshot committed in this repo)

<!-- results:start -->
_Generated from `data/snapshot-2026-11-11` (chain data through 2026-11-10). Re-run `python3 -m nearthesis analyze` to refresh this block._

1. Value capture lives in Intents, not gas: $53.7M of Intents fees vs $1.17M of L1 gas fees in the last year (45.9x). [C1: SUPPORTED]
2. Supply policy is tighter and verified on-chain: inflation cap 2.5% since 2025-10-29, gas burn 100% since 2026-11-04; realised net supply growth 2.51%/yr. [C2: SUPPORTED]
3. But holders are still diluted: burns + buybacks offset only 18.6% of issuance value over 90 days. [C3 (bear): SUPPORTED]
4. Usage: active accounts -75.3% and transactions -84.0% YoY (90d avg). [C4: FALSIFIED]
5. Verdict: 5 of 8 bull/neutral claims supported, 2 falsified, 1 mixed; bear claim C3 SUPPORTED. The long-term case is a bet that Intents keeps compounding: at today's price and buyback rate it needs ~$280.6B/yr of volume for value accrual to match issuance (trailing year: $32.9B); the bull scenario gets there in year 4.
<!-- results:end -->

The full scorecard, with evidence, thresholds and risks for every claim, is in [`THESIS.md`](THESIS.md).

## Try it: do X, see Y

Requirements: Python 3.10+ (standard library only, nothing to install). Node is optional: it is used only by one test,
which checks that the JavaScript model matches the Python one.

| Do | See |
|---|---|
| `python3 -m nearthesis analyze` | Works offline from the committed snapshot. Prints 9 claims with verdicts, writes `out/analysis.json` and rewrites `THESIS.md`. |
| `python3 -m nearthesis build` | Writes the static dashboard to `docs/`. |
| Open `docs/index.html` in a browser (double-click, no server needed) | Dashboard: verdict, scorecard, one section per claim (evidence, chart, data table, tests, risks), interactive scenario model, sources table with fetch times. Light and dark themes. |
| `python3 -m nearthesis scenario --name base --set intents_volume_growth=0.6 --set price_usd=6` | Year-by-year table of NEAR issued, burned and bought back, the coverage %, and the Intents volume needed to break even under your assumptions. |
| `python3 -m nearthesis fetch` | A new `data/snapshot-<UTC date>/` with one JSON file per source plus `manifest.json` (about 3 minutes, mostly GitHub stats). Then run `analyze` and `build` again. |
| `python3 -m nearthesis all` | fetch, then analyze, then build. |
| `python3 -m unittest discover -s tests -v` | 28 tests: parsers, metric math, claim logic, scenario model (worked by hand), JS/Python model parity, and an offline end-to-end run on the snapshot. |

`make all | analyze | build | test | scenario | serve` are shortcuts for the same commands.

## What NEAR's chain itself tells us (not a dashboard)

The pipeline reads economic parameters directly from NEAR mainnet:

- `EXPERIMENTAL_protocol_config` (live): `max_inflation_rate`, `burnt_gas_reward` (share of gas paid to contracts; the
  burned share is 1 minus this), `protocol_reward_rate`, epoch length.
- **Archival bisection** (`rpc_param_history`): samples the protocol config at 25 heights from genesis to tip. Whenever
  a parameter changes between two samples, it bisects down to one epoch. This finds the block, protocol version and date
  of each change: the inflation cap went from 1/20 to 1/40 at protocol v81, and the contract gas rebate went from 3/10 to
  0 at protocol v87. DefiLlama's methodology text still describes the old 70% burn, which shows why checking against the
  chain matters.
- `validators`: stake distribution, Nakamoto coefficient, staking ratio, block production.
- Block header `total_supply`, cross-checked against NearBlocks' daily supply series.

## Data sources

All are public and need no key and no payment. Requests use a generic User-Agent (`near-thesis-research/0.1`).

| Snapshot file | Source | Used for | Status on 2026-11-11 |
|---|---|---|---|
| `rpc_status`, `rpc_protocol_config`, `rpc_block`, `rpc_validators` | `https://rpc.mainnet.near.org` (falls back to `rpc.mainnet.fastnear.com` when rate-limited) | live economics, supply, validators | ok |
| `rpc_param_history` | `https://archival-rpc.mainnet.fastnear.com` | dated parameter changes | ok |
| `nearblocks_charts` | `https://api.nearblocks.io/v1/charts` | daily txns, active/new accounts, gas fees, supply, price since genesis | ok |
| `llama_chain_tvl`, `llama_stablecoins_near`, `llama_dex_volume_near` | DefiLlama | TVL, stablecoin supply, DEX volume on NEAR | ok |
| `llama_fees_near`, `llama_peer_fees` | DefiLlama `summary/fees` | NEAR and peer-L1 fees | ok |
| `llama_intents_volume`, `llama_intents_fees`, `llama_intents_revenue`, `llama_intents_holders_revenue` | DefiLlama `near-intents` adapter | Intents volume, fees, captured revenue, buybacks | ok |
| `gecko_peers`, `gecko_near`, `gecko_near_chart` | CoinGecko public API | market caps, price, all-time high | ok |
| `github_orgs`, `github_participation` | GitHub REST API (unauthenticated) | repo activity in `near` and `nearai`, weekly commits for 11 key repos | ok |

Evaluated but **not used**:

- `archival-rpc.mainnet.near.org`: deprecated. It returned a `-429` "endpoint is deprecated" error after a few calls, so FastNEAR's archival endpoint is used instead.
- NEAR BigQuery public dataset: needs a billed Google Cloud project. NearBlocks provides the same daily aggregates for free.
- NEAR Intents Explorer API: needs a partner JWT. The DefiLlama adapter is used instead.

Every snapshot file has the form `{"meta": {"source", "provider", "url", "fetched_at", "note"}, "data": ...}`. A source
that fails is recorded in `manifest.json` with its error. It does not stop the run.

## Methodology (short)

Full version: [`docs/methodology.html`](docs/methodology.html).

- **YoY**: mean of the last 90 (or 30) days compared with the same window one year earlier. **Trend**: OLS on ln(value) over 365 days, annualised.
- **Burn**: daily gas fee × the burned share in force on that day (switched at the bisected change block).
- **Gross issuance**: change in supply + burn. **Coverage**: (USD burned + USD of Intents buybacks) / USD issued, summed day by day at that day's price.
- **P/F**: market cap / trailing-year fees. NEAR is computed on gas alone and also with Intents fees added.
- **Lead-lag**: weekly log changes; Pearson r between the leader (Intents volume or price) and active accounts 0 to 8 weeks later; noise band 2/√n.
- **Claims**: SUPPORTED if all support tests hold, FALSIFIED if any kill test holds (kill wins over support), otherwise MIXED or NOT SUPPORTED.
- **Scenario model** (`nearthesis/scenario.py`, mirrored in `site/model.js`): over 5 years, compares NEAR issued with NEAR burned and bought back, under growth assumptions from `config/scenarios.json` or `--set`.

## Repository layout

```
nearthesis/        pipeline (stdlib only)
  sources.py       every endpoint, with trimming notes
  net.py           HTTP + JSON-RPC client: retries, throttling, fallback
  snapshot.py      writes and reads data/snapshot-*/
  parse.py stats.py           parsers and small statistics
  analyze.py       metrics, charts, claims, scenarios -> out/analysis.json
  claims.py        claim evaluation
  narrative.py     evidence sentences built from the metrics
  scenario.py      issuance vs value-accrual model and its CLI
  report.py build.py          THESIS.md and docs/
config/            claims.json (pre-registered thresholds), scenarios.json
data/snapshot-*/   committed raw data with provenance
site/              dashboard template (vendored Chart.js 4.4.1)
docs/              built dashboard (GitHub Pages / Netlify)
tests/             unittest suite
submission/        hackathon form text, X post, demo script, screenshots
memory/            project notes (Obsidian vault)
```

## Deploying the dashboard

`docs/` is plain static files.

- **GitHub Pages**: Settings → Pages → Deploy from branch → `main` / `/docs`. Alternatively, enable
  `.github/workflows/refresh.yml`, which fetches fresh data every day at 06:15 UTC, re-tests the claims and deploys `docs/`
  (Pages source: GitHub Actions).
- **Netlify**: drag and drop `docs/`, or set the publish directory to `docs` with no build command.

## Limitations

- NearBlocks activity counts cannot separate bots from people, and part of the usage drop is a step change that these aggregates cannot attribute to a specific app.
- Intents figures come from DefiLlama's adapter, not from the official Explorer API.
- Chain "fees" are defined differently on each chain; P/F is a rough lens.
- The lead-lag test uses under two years of weekly data across 9 lags, so it is weak evidence either way.
- GitHub `/stats/participation` counts only commits on the default branch.
- Not investment advice.

## Built during NEAR HACKATHON

All code, data and text in this repository were created during the hackathon, from 2026-11-11 to 2026-11-14. There is
no earlier codebase. Third-party code: Chart.js 4.4.1 (MIT), vendored unchanged in `site/vendor/`. The repository was
built with AI coding assistance (Claude Code). Data belongs to its providers, listed above.

### Other entry by the same author

The same author also entered **SunSwarm** (AI Swarms track), a separate, independent project, as the rules ask (Q-015): https://github.com/AbdeldjalilChougui/SunSwarm

## License

MIT. See [LICENSE](LICENSE).
