#!/usr/bin/env python3
"""Downloads the CC0 MakeHuman data used by lf_makehuman.py into source_assets/makehuman_src/.

* GitHub (makehumancommunity/makehuman, assets CC0 1.0): base mesh, default skeleton + weights,
  macro body targets.
* MakeHuman system asset pack (CC0 1.0): skins, hair, eyebrows, eyelashes, eyes, clothes.
Everything lands in a git-ignored cache; nothing from it is committed except our baked exports.
"""
from __future__ import annotations

import json
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "source_assets" / "makehuman_src"
RAW = "https://raw.githubusercontent.com/makehumancommunity/makehuman/master/makehuman/data/"
API = "https://api.github.com/repos/makehumancommunity/makehuman/contents/makehuman/data/"
PACK = "https://files.makehumancommunity.org/asset_packs/makehuman_system_assets/makehuman_system_assets_cc0.zip"
FILES = ["3dobjs/base.obj", "rigs/default.mhskel", "rigs/default_weights.mhw"]
TARGET_DIRS = ["targets/macrodetails", "targets/macrodetails/height", "targets/macrodetails/proportions"]


def _get(url: str, dest: Path) -> None:
    if dest.exists() and dest.stat().st_size > 0:
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    print("fetch", url, flush=True)
    req = urllib.request.Request(url, headers={"User-Agent": "lastfast-asset-fetch"})
    with urllib.request.urlopen(req, timeout=600) as r, open(dest.with_suffix(dest.suffix + ".part"), "wb") as f:
        while chunk := r.read(1 << 20):
            f.write(chunk)
    dest.with_suffix(dest.suffix + ".part").rename(dest)


def main() -> int:
    ROOT.mkdir(parents=True, exist_ok=True)
    for rel in FILES:
        _get(RAW + rel, ROOT / "data" / rel)
    for d in TARGET_DIRS:
        req = urllib.request.Request(API + d, headers={"User-Agent": "lastfast-asset-fetch"})
        with urllib.request.urlopen(req, timeout=60) as r:
            entries = json.load(r)
        for e in entries:
            if e["type"] == "file" and e["name"].endswith(".target"):
                _get(RAW + d + "/" + e["name"], ROOT / "data" / d / e["name"])
    zpath = ROOT / "system_assets_cc0.zip"
    _get(PACK, zpath)
    out = ROOT / "system"
    if not out.exists():
        with zipfile.ZipFile(zpath) as z:
            for m in z.infolist():
                target = (out / m.filename).resolve()
                if not str(target).startswith(str(out.resolve())):
                    raise RuntimeError(f"unsafe path in zip: {m.filename}")
            z.extractall(out)
    print("done", ROOT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
