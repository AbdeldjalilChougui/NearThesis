"""CLI: python3 -m nearthesis {fetch,analyze,build,scenario,all}"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .snapshot import ROOT

SCEN = str(ROOT / "config" / "scenarios.json")
CLAIMS = str(ROOT / "config" / "claims.json")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="nearthesis", description="NEAR on the Evidence: "
                                "fetch public data -> analyze -> build dashboard + THESIS.md")
    sub = p.add_subparsers(dest="cmd", required=True)

    f = sub.add_parser("fetch", help="download a fresh snapshot into data/snapshot-<UTC date>/")
    f.add_argument("--only", nargs="*", help="source names to fetch (default: all)")
    f.add_argument("--skip", nargs="*", help="source names to skip")

    a = sub.add_parser("analyze", help="compute metrics, claims and scenarios -> out/analysis.json + THESIS.md")
    a.add_argument("--snapshot", help="snapshot folder (default: latest in data/)")
    a.add_argument("--scenarios", default=SCEN)
    a.add_argument("--claims", default=CLAIMS)

    sub.add_parser("build", help="build the static dashboard into docs/ from out/analysis.json")

    s = sub.add_parser("scenario", help="re-run the issuance vs value-accrual model with your own assumptions")
    s.add_argument("--scenarios", default=SCEN)
    s.add_argument("--name", help="run only this scenario (default: all)")
    s.add_argument("--set", action="append", default=[], metavar="KEY=VALUE",
                   help="override an assumption, e.g. --set intents_volume_growth=1.0 --set price_usd=8")
    s.add_argument("--snapshot", help="snapshot used for the starting values (default: latest)")
    s.add_argument("--json", action="store_true", help="print raw JSON")

    al = sub.add_parser("all", help="fetch + analyze + build")
    al.add_argument("--skip", nargs="*")

    args = p.parse_args(argv)
    from . import snapshot

    if args.cmd in ("fetch", "all"):
        out = snapshot.fetch(only=getattr(args, "only", None), skip=args.skip)
        print(f"snapshot written: {out}")
    if args.cmd in ("analyze", "all"):
        from .analyze import run as analyze_run
        snap = Path(args.snapshot) if getattr(args, "snapshot", None) else snapshot.latest_snapshot()
        res = analyze_run(snap, Path(getattr(args, "scenarios", SCEN)),
                          Path(getattr(args, "claims", CLAIMS)))
        print(f"analysis written: out/analysis.json  ({len(res['claims'])} claims, snapshot {snap.name})")
        for c in res["claims"]:
            print(f"  [{c['verdict']:<13}] {c['id']}: {c['title']}")
        print("report written: THESIS.md")
    if args.cmd in ("build", "all"):
        from .build import build
        out = build()
        print(f"dashboard built: {out}/index.html  (open it directly in a browser, no server needed)")
    if args.cmd == "scenario":
        from .scenario import cli_run
        res = cli_run(args)
        if args.json:
            print(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
