"""Snapshot store: data/snapshot-<UTC date>/<source>.json + manifest.json.

Every file wraps the raw payload with its provenance:
  {"meta": {"source", "provider", "url", "fetched_at", "note"}, "data": ...}
analyze/build read ONLY from a snapshot, so results reproduce offline.
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from .sources import NOT_USED, SOURCES

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def latest_snapshot(data_dir: Path = DATA_DIR) -> Path:
    snaps = sorted(p for p in data_dir.glob("snapshot-*") if (p / "manifest.json").exists())
    if not snaps:
        raise SystemExit("No snapshot found in data/. Run: python3 -m nearthesis fetch")
    return snaps[-1]


def fetch(only: list[str] | None = None, skip: list[str] | None = None,
          data_dir: Path = DATA_DIR) -> Path:
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    out = data_dir / f"snapshot-{day}"
    out.mkdir(parents=True, exist_ok=True)
    manifest_path = out / "manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {"files": {}}
    for src in SOURCES:
        if only and src.name not in only:
            continue
        if skip and src.name in skip:
            continue
        t0 = time.time()
        print(f"  fetch {src.name:<30} ", end="", flush=True)
        try:
            data = src.fetch()
            meta = {"source": src.name, "provider": src.provider, "url": src.url,
                    "fetched_at": utc_now(), "note": src.note}
            (out / f"{src.name}.json").write_text(json.dumps({"meta": meta, "data": data},
                                                             separators=(",", ":")))
            manifest["files"][src.name] = {**meta, "status": "ok"}
            print(f"ok  ({time.time() - t0:.1f}s)")
        except Exception as e:  # keep going: one dead source must not kill the run
            prev = manifest["files"].get(src.name, {})
            entry = {"source": src.name, "provider": src.provider,
                     "url": src.url, "status": "failed",
                     "error": str(e)[:300], "attempted_at": utc_now(),
                     "previous_fetch": prev.get("fetched_at")}
            fallback = None if (out / f"{src.name}.json").exists() else _previous_copy(src.name, out, data_dir)
            if fallback is not None:
                # Reuse the last good copy so analyze still runs; it is marked stale, never hidden.
                (out / f"{src.name}.json").write_text(fallback.read_text())
                entry.update(status="stale", stale_from=fallback.parent.name)
                print(f"FAILED: {e} -> using stale copy from {fallback.parent.name}", file=sys.stderr)
            else:
                print(f"FAILED: {e}", file=sys.stderr)
            manifest["files"][src.name] = entry
    manifest["snapshot"] = out.name
    manifest["updated_at"] = utc_now()
    manifest["not_used"] = NOT_USED
    manifest_path.write_text(json.dumps(manifest, indent=1))
    return out


def _previous_copy(name: str, current: Path, data_dir: Path) -> Path | None:
    """Newest earlier snapshot that has a good copy of this source, if any."""
    for snap in sorted(data_dir.glob("snapshot-*"), reverse=True):
        f = snap / f"{name}.json"
        if snap != current and f.exists():
            return f
    return None


class Snapshot:
    """Read access to one snapshot folder."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.manifest = json.loads((self.path / "manifest.json").read_text())

    def has(self, name: str) -> bool:
        return (self.path / f"{name}.json").exists()

    def load(self, name: str):
        return json.loads((self.path / f"{name}.json").read_text())

    def data(self, name: str):
        return self.load(name)["data"]

    def meta(self, name: str) -> dict:
        return self.load(name)["meta"]
