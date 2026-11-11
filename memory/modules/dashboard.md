---
tags:
  - memory
  - module
  - nearthesis
last_updated: 2026-11-11
related_files:
  - "site/index.html"
  - "site/app.js"
  - "site/style.css"
  - "site/methodology.html"
  - "nearthesis/build.py"
---

# dashboard

**Purpose:** Static, offline dashboard built into `docs/` (served by GitHub Pages from /docs, or Netlify).

## Key files
- `site/app.js`: renders everything from `window.NT_DATA`; `REG` maps each chart id to its builder, caption and table
- `site/style.css`: light/dark tokens (dataviz reference palette), toggle via `data-theme`
- `nearthesis/build.py`: copies site/ to docs/ and writes `data.js`, `data/analysis.json`, `THESIS.md`, `.nojekyll`

## Gotchas
> [!warning]
> - Never edit docs/ by hand; it is wiped on every build
> - A claim's `charts` ids must exist in `REG` and in `analysis.charts`

Uses [[analysis]] and [[scenario-model]]. See also: [[architecture]]
