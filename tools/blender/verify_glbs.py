#!/usr/bin/env python3
"""Pure-stdlib GLB budget auditor checking specs.md §10.3 & §10.4 across all exported assets."""
from __future__ import annotations

import json
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
MODELS_DIR = ROOT / "assets/models"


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

    stem = path.stem
    if stem == "trn_coach_interior":
        budget = 25000
    elif stem == "trn_coach_13_overlay":
        budget = 3000
    elif stem == "trn_coach_exterior":
        budget = 15000
    elif stem.startswith("trn_"):
        budget = 1500
    elif stem.startswith("prop_"):
        budget = 300
    elif stem.startswith("chr_passenger"):
        budget = 2500
    elif stem.startswith("chr_"):
        budget = 5000
    elif stem.startswith("env_hero_"):
        budget = 80000
    elif stem.startswith("env_seg_"):
        budget = 3000
    else:
        budget = 1500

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
    rows = [inspect_glb(p) for p in glbs]
    failed = [r for r in rows if not r["pass"]]
    out_md = ROOT / "docs/assets_manifest.md"
    out_md.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# LAST FAST — 3D Asset Manifest",
        "",
        f"Audited **{len(rows)}** glTF Binary (`.glb`) assets exported from Blender (`source_assets/blender/*.blend`) against `specs.md §10.3` budgets.",
        f"- **Total GLB size on disk:** {sum(r['size_kb'] for r in rows) / 1024.0:.2f} MB",
        f"- **Budget failures:** {len(failed)}",
        "",
        "## Source `.blend` Master Files (`source_assets/blender/`)",
        "- `last_fast_master.blend` — unified Harbour night station showcase (coach + platform + characters + props)",
        "- `coach_interior.blend` — Mumbai local interior, Coach 13 overlay, exterior EMU shell, fan rotor, grab strap",
        "- `station_kit.blend` — all 24 modular station kit pieces (10 m / 0.5 m grid, bottom-centre pivots)",
        "- `biomes_exterior.blend` — 12 exterior biome scroll segments (18 m) + hero Victorian-Gothic terminus bay",
        "- `characters_props.blend` — 10 characters/entities + 15 small props",
        "",
        "## Exported `.glb` Assets",
        "| Asset | Tris | Budget | Status | Materials | Images | `-col` | Size (KB) |",
        "|---|---:|---:|:---:|---:|---:|:---:|---:|",
    ]
    for r in rows:
        lines.append(
            f"| `{r['file']}` | {r['tris']} | {r['budget']} | {'OK' if r['pass'] else 'OVER'} | {r['materials']} | {r['embedded_images']} | {'Yes' if r['has_col'] else '—'} | {r['size_kb']} |"
        )
    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Audited {len(rows)} GLBs ({len(failed)} over budget). Total size: {sum(r['size_kb'] for r in rows)/1024.0:.2f} MB")
    for f in failed:
        print("OVER BUDGET:", f)


if __name__ == "__main__":
    main()
