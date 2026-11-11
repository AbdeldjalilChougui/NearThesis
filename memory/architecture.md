---
tags:
  - memory
  - architecture
  - nearthesis
last_updated: 2026-11-11
---

# Architecture

Three offline-separable stages. Only `fetch` touches the network. `analyze` and `build` read only the committed snapshot.

```mermaid
graph LR
    A[public APIs] --> B[fetch] --> C[data/snapshot-DATE] --> D[analyze] --> E[out/analysis.json + THESIS.md + README block]
    E --> F[build] --> G[docs/ dashboard]
```

- Entry point: `nearthesis/__main__.py` (fetch, analyze, build, scenario, all), plus the `Makefile`.
- Config: `config/claims.json` (pre-registered thresholds), `config/scenarios.json`.
- Data stores: JSON files only. Each snapshot file is `{meta, data}`; `manifest.json` lists status and failures.
- External services: NEAR RPC (FastNEAR fallback), FastNEAR archival RPC, NearBlocks, DefiLlama, CoinGecko, GitHub.
- CI: `.github/workflows/ci.yml` (offline tests); `refresh.yml` (daily fetch and Pages deploy).

Modules: [[fetch]], [[analysis]], [[scenario-model]], [[dashboard]]

Back to [[index]]
