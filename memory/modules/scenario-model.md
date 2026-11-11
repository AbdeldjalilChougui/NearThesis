---
tags:
  - memory
  - module
  - nearthesis
last_updated: 2026-11-11
related_files:
  - "nearthesis/scenario.py"
  - "site/model.js"
  - "config/scenarios.json"
---

# scenario-model

**Purpose:** A 5-year projection of NEAR issued vs burned plus bought back. Gives coverage %, the breakeven year, and the Intents volume needed to break even.

## Main functions
- `project(a)`: the per-year model; `resolve(baseline, spec)` handles "baseline" and `{x_baseline}`
- `sensitivity()`: grid of Intents growth × price multiple
- `cli_run()`: `python3 -m nearthesis scenario --set k=v`

## Gotchas
> [!warning]
> - `site/model.js` must stay identical to `project()`; `tests/test_scenario.py` checks parity through Node
> - A higher price lowers coverage (each dollar buys fewer NEAR); buybacks are not burned

Used by [[analysis]] and [[dashboard]]. See also: [[decisions]]
