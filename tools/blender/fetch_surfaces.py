"""Download the CC0 photo-scanned surfaces used by build_surfaces.py (1k maps, cached, not committed).

Poly Haven (https://polyhaven.com, CC0 1.0) and ambientCG (https://ambientcg.com, CC0 1.0).
Usage: python3 tools/blender/fetch_surfaces.py
"""
from __future__ import annotations

import io
import sys
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
SRC = ROOT / "source_assets/textures_src"
PH_DIR = SRC / "polyhaven"
ACG_DIR = SRC / "ambientcg"
UA = {"User-Agent": "asset-fetch/1.0"}

POLYHAVEN = [
    "plywood", "laminate_floor_02", "granite_tile", "box_profile_metal_sheet", "corrugated_iron_02",
    "concrete_floor_worn_001", "painted_plaster_wall", "grey_plaster_03", "plastered_wall_04",
    "rusty_metal_04", "gravel_stones", "concrete_wall_008", "worn_asphalt", "brick_wall_09",
    "beige_wall_001", "long_white_tiles", "rubber_tiles", "red_brick_plaster_patch_02",
]
AMBIENTCG = [
    "DiamondPlate008C", "Metal009", "Metal012", "Metal032", "Rubber004", "Terrazzo005", "Granite001A",
    "Concrete034", "Smear004", "Fingerprints009", "CorrugatedSteel007A", "PaintedMetal006",
    "Tiles107", "Gravel023", "PavingStones128", "Wood089", "Plastic013A", "Scratches004",
    "PaintedPlaster017", "Wood057", "Fabric030", "Leather037",
]


def _get(url: str) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read()


def fetch_polyhaven(name: str) -> str:
    done = []
    for remote, local in (("diff", "diff"), ("nor_gl", "nor"), ("arm", "arm")):
        out = PH_DIR / f"{name}_{local}.jpg"
        if out.exists():
            continue
        try:
            out.write_bytes(_get(f"https://dl.polyhaven.org/file/ph-assets/Textures/jpg/1k/{name}/{name}_{remote}_1k.jpg"))
            done.append(local)
        except Exception as exc:  # some assets lack a map; build_surfaces falls back
            done.append(f"{local}: {exc}")
    return f"PH  {name}: {done or 'cached'}"


def fetch_ambientcg(name: str) -> str:
    if (ACG_DIR / f"{name}_Color.jpg").exists() or (ACG_DIR / f"{name}_Roughness.jpg").exists():
        return f"ACG {name}: cached"
    try:
        zf = zipfile.ZipFile(io.BytesIO(_get(f"https://ambientcg.com/get?file={name}_1K-JPG.zip")))
    except Exception as exc:
        return f"ACG {name}: {exc}"
    kept = []
    for info in zf.infolist():
        base = Path(info.filename).name
        for key in ("Color", "NormalGL", "Roughness", "Metalness", "Displacement", "AmbientOcclusion", "Opacity"):
            if base.endswith(f"_{key}.jpg"):
                (ACG_DIR / f"{name}_{key}.jpg").write_bytes(zf.read(info))
                kept.append(key)
    return f"ACG {name}: {kept}"


def main() -> int:
    PH_DIR.mkdir(parents=True, exist_ok=True)
    ACG_DIR.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(6) as ex:
        for line in list(ex.map(fetch_polyhaven, POLYHAVEN)) + list(ex.map(fetch_ambientcg, AMBIENTCG)):
            print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
