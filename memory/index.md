---
tags:
  - memory
  - index
  - nearthesis
last_updated: 2026-11-11
---

# NearThesis (NEAR on the Evidence)

Re-runnable NEAR investment thesis for the NEAR HACKATHON (thesis track, deadline 2026-11-14 23:59 UTC): public data goes into a snapshot, claims are tested against kill criteria, and the pipeline generates THESIS.md and a static dashboard.

## Stack
- Python 3.10+ standard library only (`python3 -m nearthesis ...`)
- Static HTML/JS dashboard with vendored Chart.js 4.4.1; built into `docs/`
- Tests: `python3 -m unittest discover -s tests` (Node is optional, used only for the JS parity test)

## Map
- [[architecture]]: how fetch → analyze → build fits together
- [[decisions]]: why things were built this way
- [[log]]: recent changes, newest first
- [[modules]]: base view of all module notes

## Modules
- [[fetch]]: endpoints, HTTP/RPC client, snapshot store
- [[analysis]]: metrics, claims, evidence text, THESIS.md
- [[scenario-model]]: issuance vs burn + buyback projection (Python + JS)
- [[dashboard]]: site template and docs/ build

## To revisit
- Commit snapshot, push and make the repo public (left to the human)
- Host docs/ (Pages or Netlify), record the video, post on X
