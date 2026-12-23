#!/usr/bin/env python3
"""Turns on GPU compression and mipmaps for every 3D texture (specs §15: video memory budget).

Godot writes new textures as "lossless", which is stored uncompressed on the GPU (9 MB per
passenger instead of under 3). The editor corrects that when a texture is first seen in 3D, but
the headless importer never does, so the asset pipeline runs this after each Blender build:

    python3 tools/set_texture_imports.py && godot --headless --path . --import
"""
from __future__ import annotations

import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIRS = ("assets/models", "assets/textures")
SKIP = ("/lut/", "/lightmaps/")  # colour tables and baked light must stay exact
MIN_PX = 128  # small swatches gain nothing


def png_size(path: Path) -> tuple[int, int]:
    head = path.read_bytes()[:24]
    return struct.unpack(">II", head[16:24]) if head[:4] == b"\x89PNG" else (MIN_PX, MIN_PX)


def wanted(path: Path) -> dict[str, str]:
    w, h = png_size(path)
    if min(w, h) < MIN_PX or w % 4 or h % 4:
        return {}
    normal = path.stem.endswith("_nrm")
    return {
        "compress/mode": "2",
        "compress/normal_map": "1" if normal else "0",
        "mipmaps/generate": "true",
        "detect_3d/compress_to": "0",
    }


def main() -> int:
    changed = 0
    for base in DIRS:
        for meta in sorted((ROOT / base).rglob("*.png.import")):
            if any(s in meta.as_posix() for s in SKIP) or not meta.with_suffix("").exists():
                continue
            text = old = meta.read_text()
            for key, value in wanted(meta.with_suffix("")).items():
                text = re.sub(rf"^{re.escape(key)}=.*$", f"{key}={value}", text, flags=re.M)
            if text != old:
                meta.write_text(text)
                changed += 1
    print(f"{changed} texture import settings changed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
