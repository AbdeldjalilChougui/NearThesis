"""build: site/ template + out/analysis.json -> docs/ (plain static files).

docs/ is what GitHub Pages ("Deploy from branch: /docs") or Netlify serves.
The analysis is embedded as data.js so index.html also works from file://.
"""
from __future__ import annotations

import json
import shutil

from .snapshot import ROOT

SITE = ROOT / "site"
DOCS = ROOT / "docs"


def build(out_dir=DOCS):
    analysis = ROOT / "out" / "analysis.json"
    if not analysis.exists():
        raise SystemExit("out/analysis.json missing. Run: python3 -m nearthesis analyze")
    if out_dir.exists():
        shutil.rmtree(out_dir)
    shutil.copytree(SITE, out_dir)
    data = json.loads(analysis.read_text())
    (out_dir / "data").mkdir(exist_ok=True)
    (out_dir / "data" / "analysis.json").write_text(json.dumps(data, indent=1))
    (out_dir / "data.js").write_text("window.NT_DATA = " + json.dumps(data, separators=(",", ":")) + ";\n")
    shutil.copy(ROOT / "THESIS.md", out_dir / "THESIS.md")
    (out_dir / ".nojekyll").write_text("")
    return out_dir
