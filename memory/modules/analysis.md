---
tags:
  - memory
  - module
  - nearthesis
last_updated: 2026-11-11
related_files:
  - "nearthesis/analyze.py"
  - "nearthesis/claims.py"
  - "nearthesis/narrative.py"
  - "nearthesis/report.py"
  - "nearthesis/parse.py"
  - "nearthesis/stats.py"
---

# analysis

**Purpose:** Snapshot → metrics → claim verdicts, evidence sentences, chart series → `out/analysis.json`, `THESIS.md`, and the README results block.

## Main functions
- `analyze.run(snap, scenarios, claims, out_dir, report_path)`: the full analysis
- Section functions: usage, monetary, accrual, fees_and_intents, valuation, lead_lag, defi, security, dev, price_section
- `claims.evaluate_claims(cfg, metrics)`: the verdict logic
- `narrative.evidence()` and `verdict_lines()`: all prose that contains numbers

## Gotchas
> [!warning]
> - Claim metric keys are flattened section paths (for example `usage.active_accounts.yoy_90d`); renaming a field breaks claims.json
> - DefiLlama windows end at `llama_end()` (DefiLlama can lag NearBlocks by a day)
> - The burn share per day switches at the bisected `burnt_gas_reward` change date

Uses [[fetch]] output; feeds [[scenario-model]] and [[dashboard]]. See also: [[decisions]]
