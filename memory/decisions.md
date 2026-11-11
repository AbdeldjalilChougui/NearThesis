---
tags:
  - memory
  - decisions
  - nearthesis
last_updated: 2026-11-11
---

# Decisions

Newest first.

## 2026-11-11 — Claims are tests with kill criteria, evaluated by code
- **Decision:** Each claim lives in `config/claims.json` with support and kill conditions on flat metric keys. A triggered kill test always gives FALSIFIED.
- **Why:** The track is judged on evidence. Bearish results (C3 dilution, C4 usage collapse, C6 lead-lag) stay visible, not edited out.
- **Rejected:** Hand-written thesis prose, which drifts from the data.
- Affects: [[analysis]]

## 2026-11-11 — Verify economics from the chain, not docs
- **Decision:** Read `EXPERIMENTAL_protocol_config` live and bisect its history on the archival RPC.
- **Why:** Live config showed 2.5% inflation (v81) and a 100% burn (v87), while DefiLlama still says 70%.
- **Rejected:** `archival-rpc.mainnet.near.org`, which is deprecated and returns -429 after a few calls; FastNEAR is used instead.
- Affects: [[fetch]]

## 2026-11-11 — Stdlib Python, vendored Chart.js, data.js embed
- **Decision:** No pip or npm dependencies. The dashboard embeds the analysis as `data.js` so `file://` works.
- **Why:** Judges (including AI screeners) must be able to run it in one or two commands, offline.
- **Rejected:** pandas, a JS bundler, and fetch() of JSON (fails on file://).
- Affects: [[dashboard]]

## 2026-11-11 — Free sources only
- **Decision:** NearBlocks `/v1/charts` replaces the NEAR BigQuery dataset (needs billing), and DefiLlama's near-intents adapter replaces the Intents Explorer API (needs a partner JWT).
- Affects: [[fetch]]

Back to [[index]]
