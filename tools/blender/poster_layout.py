"""Rectangles of the print atlas (pixels) and their Blender UVs; no imports, so Blender can load it."""
from __future__ import annotations

S = 2048

RECTS: dict[str, tuple[int, int, int, int]] = {
    "chai": (0, 0, 1024, 512), "mattress": (1024, 0, 2048, 512),
    "tuition": (0, 512, 1024, 1024), "rooms": (1024, 512, 2048, 1024),
    "missing": (0, 1024, 512, 2048), "chain": (512, 1024, 1024, 2048), "clinic": (1024, 1024, 1536, 2048),
    "nosmoking": (1536, 1024, 2048, 1280), "second": (1536, 1280, 2048, 1536),
    "gap": (1536, 1536, 2048, 1792), "footboard": (1536, 1792, 2048, 2048),
}


def poster_uv(name: str) -> tuple[float, float, float, float]:
    x0, y0, x1, y1 = RECTS[name]
    e = 2.0
    return ((x0 + e) / S, 1.0 - (y1 - e) / S, (x1 - e) / S, 1.0 - (y0 + e) / S)
