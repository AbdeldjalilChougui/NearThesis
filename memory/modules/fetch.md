---
tags:
  - memory
  - module
  - nearthesis
last_updated: 2026-11-11
related_files:
  - "nearthesis/sources.py"
  - "nearthesis/net.py"
  - "nearthesis/snapshot.py"
---

# fetch

**Purpose:** Download every public source into `data/snapshot-<UTC date>/` with provenance metadata.

## Key files
- `nearthesis/sources.py`: the `SOURCES` registry (name, URL, fetch function, trim note), `PEERS`, `KEY_REPOS`, and `NOT_USED`
- `nearthesis/net.py`: `request_json` (per-host throttle, retry on 429/5xx, waits on GitHub 202); `rpc` (backs off on -429, falls back to FastNEAR)
- `nearthesis/snapshot.py`: `fetch()`, `latest_snapshot()`, and the `Snapshot` reader

## Gotchas
> [!warning]
> - `rpc_param_history` bisects archival config to one epoch; a new change appears only if it falls between samples
> - GitHub stats endpoints answer 202 while computing; the participation fetch takes about 2 minutes
> - A failed source keeps its old file and is marked failed in the manifest; [[analysis]] needs the core files to be present

See also: [[decisions]], [[architecture]]
