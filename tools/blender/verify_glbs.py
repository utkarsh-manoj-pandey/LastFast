#!/usr/bin/env python3
"""Pure-stdlib GLB budget auditor checking specs.md §10.3 & §10.4 across all exported assets."""
from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
MODELS_DIR = ROOT / "assets/models"


# Triangle budgets from specs.md §10.3. The first matching prefix wins.
BUDGETS: list[tuple[str, int]] = [
    ("trn_coach_interior", 100_000),
    ("trn_coach_exterior", 15_000),
    ("trn_coach_13_overlay", 5_000),
    ("trn_cab_front", 5_000),
    ("trn_", 1_500),
    ("env_station", 55_000),
    ("env_hero_", 80_000),
    ("env_", 3_000),
    ("scn_", 15_000),
    ("chr_dog", 7_500),
    ("chr_", 12_000),
    ("prop_", 300),
]

# Replaced by the photo-real set; no scene, script or data file loads these any more.
RETIRED: tuple[str, ...] = ("chr_hawker", "chr_passenger_", "env_")
STILL_USED: tuple[str, ...] = ("env_station",)


def budget_for(stem: str) -> int:
    return next(limit for prefix, limit in BUDGETS if stem.startswith(prefix))


def is_retired(stem: str) -> bool:
    return stem.startswith(RETIRED) and stem not in STILL_USED


def inspect_glb(path: Path) -> dict:
    data = path.read_bytes()
    magic, version, length = struct.unpack_from("<III", data, 0)
    if magic != 0x46546C67:
        raise ValueError(f"Not a GLB file: {path}")
    json_len, json_type = struct.unpack_from("<II", data, 12)
    doc = json.loads(data[20 : 20 + json_len].decode("utf-8"))

    accessors = doc.get("accessors", [])
    tris = 0
    meshes = doc.get("meshes", [])
    for m in meshes:
        for prim in m.get("primitives", []):
            mode = prim.get("mode", 4)
            if mode != 4:
                continue
            if "indices" in prim:
                tris += accessors[prim["indices"]]["count"] // 3
            elif "POSITION" in prim.get("attributes", {}):
                tris += accessors[prim["attributes"]["POSITION"]]["count"] // 3

    mat_count = len(doc.get("materials", []))
    img_count = len(doc.get("images", []))
    node_names = [n.get("name", "") for n in doc.get("nodes", [])]
    has_col = any("-col" in n for n in node_names)

    budget = budget_for(path.stem)

    return {
        "file": str(path.relative_to(ROOT)),
        "tris": tris,
        "budget": budget,
        "pass": tris <= budget,
        "materials": mat_count,
        "embedded_images": img_count,
        "has_col": has_col,
        "size_kb": round(len(data) / 1024.0, 1),
    }


def main() -> None:
    glbs = sorted(MODELS_DIR.rglob("*.glb"))
    live = [inspect_glb(p) for p in glbs if not is_retired(p.stem)]
    old = [inspect_glb(p) for p in glbs if is_retired(p.stem)]
    failed = [r for r in live if not r["pass"]]
    lines = [
        "# LAST FAST: 3D asset manifest",
        "",
        "Written by `tools/blender/verify_glbs.py`. Do not edit by hand.",
        "",
        f"- **Models the game loads:** {len(live)} ({sum(r['size_kb'] for r in live) / 1024.0:.1f} MB)",
        f"- **Over their triangle budget:** {len(failed)}",
        f"- **Retired, still in the repository:** {len(old)} ({sum(r['size_kb'] for r in old) / 1024.0:.1f} MB)",
        "",
        "Every model is built by a script in `tools/blender/` and saved next to its editable `.blend` in",
        "`source_assets/blender/`. `python3 tools/blender/build_all.py --list` shows which script makes what.",
        "",
        "## Models in the game",
        "| Asset | Triangles | Budget | Status | Materials | Collision | Size (KB) |",
        "|---|---:|---:|:---:|---:|:---:|---:|",
    ]
    for r in live:
        lines.append(
            f"| `{r['file']}` | {r['tris']} | {r['budget']} | {'OK' if r['pass'] else 'OVER'} | {r['materials']} | {'Yes' if r['has_col'] else '-'} | {r['size_kb']} |"
        )
    if old:
        lines += ["", "## Retired models", "Replaced by the set above and loaded by nothing.", ""]
        lines += [f"- `{r['file']}`" for r in old]
    out_md = ROOT / "docs/assets_manifest.md"
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Audited {len(live)} models in use, {len(failed)} over budget; {len(old)} retired")
    for f in failed:
        print("OVER BUDGET:", f["file"], f["tris"], ">", f["budget"])
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
