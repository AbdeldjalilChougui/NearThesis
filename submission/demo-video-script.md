# Demo video script (2 minutes 20 seconds)

Record the screen at 1440x900 with a terminal on the left and a browser on the right. Use a large terminal font. No music is needed. Keep it to 2:20 or less, which is the X upload limit for non-Premium accounts.

| # | Time | Screen | Voice-over (read as written or adapt) |
|---|---|---|---|
| 1 | 0:00 to 0:12 | Dashboard hero (light theme), slow scroll to the KPI tiles | "This is NEAR on the Evidence: a long-term thesis for NEAR where every claim is a test you can re-run, built at NEAR HACKATHON." |
| 2 | 0:12 to 0:35 | Terminal: `python3 -m nearthesis fetch` (show it already running, or cut to the end), then `ls data/snapshot-*/` and `head -c 300` of one file showing `meta.url` and `fetched_at` | "One command pulls public data with no API keys: NEAR mainnet RPC, an archival node, NearBlocks, DefiLlama, CoinGecko and GitHub. Every file in the snapshot records where it came from and when." |
| 3 | 0:35 to 0:50 | Terminal: `python3 -m nearthesis analyze`, with the 9 verdict lines printing | "Analyze is fully offline. It tests nine claims against thresholds written in advance in claims.json, then writes THESIS.md and the dashboard data." |
| 4 | 0:50 to 1:10 | Browser: C2 card with the net-supply-growth chart showing the step from 5% to 2.5% | "Monetary policy is read from the chain itself. An archival bisection finds the exact protocol upgrades: the inflation cap was halved at v81 and the gas burn went to 100% at v87. Many dashboards still say 70%." |
| 5 | 1:10 to 1:30 | Browser: C1 card (Intents volume bars, fees 45.9x gas) | "The bull case: value capture has moved to NEAR Intents. Intents fees were about 46 times L1 gas fees over the last year." |
| 6 | 1:30 to 1:50 | Browser: C3 monthly bars (orange issuance vs tiny blue and green), then C4 with the red FALSIFIED badge | "And the bear case, given the same weight. Burns and buybacks cover under a fifth of issuance, and daily active accounts are down 75% year over year. Our usage-growth claim is falsified, and the dashboard says so." |
| 7 | 1:50 to 2:08 | Browser: Model section. Drag the Intents-growth slider to about +60%, then toggle the Bull preset, then show the sensitivity table | "The scenario model asks when value accrual catches up with issuance. Move the sliders, or run the same model from the CLI with your own assumptions. A test keeps the Python and JavaScript versions identical." |
| 8 | 2:08 to 2:20 | Toggle dark theme; scroll to the Sources table; end on the repo README | "Sources, fetch times and methodology are all public. Clone it, run it, and tell us which kill criterion you would add. Thanks, NEAR." |

Recording checklist:
- Run `python3 -m nearthesis build` first, then open `docs/index.html` directly (`file://` works).
- If `fetch` takes too long on camera, start it before recording and cut to the finished output.
- Export as MP4 (H.264) at 1080p.
