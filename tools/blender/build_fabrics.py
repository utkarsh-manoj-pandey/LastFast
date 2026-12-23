"""Fabric textures for the kurta / sari / shawl garments (own work, CC0). Run with the system Python.

  python3 tools/blender/build_fabrics.py

Each image wraps once round the garment (U) and runs from hem (bottom) to neck (top), so borders sit
on the hem whatever the garment's length. Output is a build input only: source_assets/makehuman_src/derived/.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

OUT = Path(__file__).resolve().parents[2] / "source_assets/makehuman_src/derived/fabrics"
W, H = 1024, 1024


def _weave(rng: np.random.Generator, strength: float = 0.05) -> np.ndarray:
    y, x = np.mgrid[0:H, 0:W]
    w = np.sin(x * np.pi / 2.0) * np.sin(y * np.pi / 2.0) * strength
    n = np.asarray(Image.fromarray((rng.random((H // 8, W // 8)) * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC), np.float32) / 255.0
    thread = np.repeat(rng.normal(0, 1, (H, 1)), W, 1) * 0.35 + np.repeat(rng.normal(0, 1, (1, W)), H, 0) * 0.35
    return 1.0 + w + (n - 0.5) * strength * 2.2 + thread * strength * 0.6


def _col(c) -> np.ndarray:
    return np.array(c, np.float32)


def _mix(img: np.ndarray, mask: np.ndarray, c) -> None:
    img[:] = img * (1.0 - mask[..., None]) + _col(c) * mask[..., None]


def _grid(nx: int, ny: int, stagger: bool = True) -> tuple[np.ndarray, np.ndarray]:
    """Local coordinates −1…1 inside each repeat of a motif grid."""
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    v = y / H * ny
    row = np.floor(v)
    u = x / W * nx + (0.5 * (row % 2) if stagger else 0.0)
    return (u % 1.0) * 2 - 1, (v % 1.0) * 2 - 1


def _soft(d: np.ndarray, edge: float = 0.06) -> np.ndarray:
    return np.clip(0.5 - d / edge, 0, 1)


def paisley_dots(img, c, nx=22, ny=26):
    u, v = _grid(nx, ny)
    r, a = np.hypot(u, v), np.arctan2(v, u)
    _mix(img, _soft(r - (0.42 + 0.12 * np.cos(5 * a)), 0.12) * 0.9, c)
    _mix(img, _soft(r - 0.14, 0.1), np.minimum(_col(c) * 1.6 + 0.1, 1))


def bandhani(img, c, nx=40, ny=44):
    u, v = _grid(nx, ny)
    r = np.hypot(u, v)
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    on = (np.sin(x / W * np.pi * 12) * np.sin(y / H * np.pi * 14)) > -0.15
    _mix(img, _soft(np.abs(r - 0.34) - 0.13, 0.12) * on, c)


def stripes(img, c, n=46, width=0.22, vertical=True):
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    t = ((x / W if vertical else y / H) * n) % 1.0
    _mix(img, _soft(np.abs(t - 0.5) - width / 2, 0.08), c)


def checks(img, c, n=26, w=0.16):
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    a, b = np.abs((x / W * n) % 1.0 - 0.5), np.abs((y / H * n) % 1.0 - 0.5)
    _mix(img, np.clip(_soft(a - w, 0.08) * 0.5 + _soft(b - w, 0.08) * 0.5, 0, 1), c)


def border(img, c, c2, h=0.09, teeth=60, base=0.0):
    """A woven border at the hem: solid band, temple teeth above, thin contrast lines."""
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    v = 1.0 - y / H - base
    tri = np.abs((x / W * teeth) % 1.0 - 0.5) * 2.0
    _mix(img, ((v > 0) & (v < h * (1.0 + 0.45 * (1 - tri)))).astype(np.float32), c)
    for a, b in ((0.10, 0.16), (0.82, 0.90)):
        _mix(img, ((v > h * a) & (v < h * b)).astype(np.float32), c2)
    u = (x / W * teeth * 0.5) % 1.0 * 2 - 1
    w = (v / h - 0.48) / 0.26
    _mix(img, _soft(np.abs(u) + np.abs(w) - 0.75, 0.1) * (np.abs(w) < 1), c2)


def placket(img, c):
    """Front opening with buttons and a neck band (U = 0.5 is the front)."""
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    u, v = x / W - 0.5, 1.0 - y / H
    _mix(img, ((np.abs(u) < 0.018) & (v > 0.66)).astype(np.float32) * 0.8, c)
    for k in range(5):
        _mix(img, _soft(np.hypot(u * 1.0, (v - (0.69 + 0.055 * k)) * 1.0) - 0.006, 0.003), (0.85, 0.83, 0.76))


FABRICS = {
    "kurta_maroon": ((0.34, 0.045, 0.075), lambda i: (paisley_dots(i, (0.70, 0.46, 0.16)), border(i, (0.62, 0.40, 0.12), (0.18, 0.02, 0.05), 0.06))),
    "kurta_teal": ((0.03, 0.25, 0.27), lambda i: (stripes(i, (0.75, 0.73, 0.62), 40, 0.10), border(i, (0.80, 0.55, 0.18), (0.03, 0.18, 0.2), 0.05))),
    "kurta_mustard": ((0.66, 0.38, 0.06), lambda i: (paisley_dots(i, (0.42, 0.10, 0.04), 18, 20), border(i, (0.42, 0.10, 0.04), (0.85, 0.7, 0.4), 0.06))),
    "kurta_navy": ((0.045, 0.065, 0.16), lambda i: (paisley_dots(i, (0.72, 0.72, 0.70), 26, 30),)),
    "kurta_white": ((0.72, 0.71, 0.67), lambda i: (placket(i, (0.64, 0.63, 0.59)),)),
    "kurta_grey": ((0.27, 0.29, 0.30), lambda i: (stripes(i, (0.36, 0.38, 0.39), 60, 0.2), placket(i, (0.20, 0.22, 0.23)))),
    "sari_red": ((0.48, 0.03, 0.04), lambda i: (bandhani(i, (0.88, 0.66, 0.22)), border(i, (0.72, 0.50, 0.12), (0.30, 0.02, 0.03), 0.10))),
    "sari_green": ((0.02, 0.20, 0.10), lambda i: (checks(i, (0.06, 0.32, 0.17), 30, 0.06), border(i, (0.62, 0.12, 0.10), (0.85, 0.66, 0.22), 0.11))),
    "sari_purple": ((0.19, 0.05, 0.24), lambda i: (paisley_dots(i, (0.60, 0.44, 0.62), 28, 32), border(i, (0.70, 0.55, 0.20), (0.15, 0.03, 0.2), 0.08))),
    "sari_cotton": ((0.58, 0.55, 0.47), lambda i: (stripes(i, (0.50, 0.46, 0.38), 70, 0.25), border(i, (0.10, 0.22, 0.36), (0.75, 0.70, 0.6), 0.08))),
    "blouse_gold": ((0.55, 0.36, 0.08), lambda i: ()),
    "blouse_dark": ((0.07, 0.05, 0.06), lambda i: ()),
    "plain_white": ((0.66, 0.65, 0.61), lambda i: ()),
    "plain_black": ((0.035, 0.035, 0.042), lambda i: ()),
    "plain_cream": ((0.60, 0.53, 0.40), lambda i: ()),
    "dupatta_pink": ((0.62, 0.16, 0.26), lambda i: (bandhani(i, (0.9, 0.8, 0.66), 30, 34), border(i, (0.85, 0.65, 0.2), (0.5, 0.1, 0.2), 0.05))),
    "dupatta_white": ((0.70, 0.68, 0.62), lambda i: (stripes(i, (0.60, 0.56, 0.48), 30, 0.12, False),)),
    "gamcha": ((0.55, 0.10, 0.07), lambda i: (checks(i, (0.78, 0.74, 0.66), 18, 0.18),)),
    "khaki": ((0.36, 0.27, 0.135), lambda i: ()),
}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for k, (name, (base, deco)) in enumerate(FABRICS.items()):
        rng = np.random.default_rng(100 + k)
        img = np.ones((H, W, 3), np.float32) * np.sqrt(_col(base))  # work near display space
        store = img.copy()
        deco(img)
        painted = np.abs(img - store).sum(-1, keepdims=True) > 1e-4
        img = np.where(painted, np.sqrt(np.clip(img, 0, 1)) * 0.5 + img * 0.5, img)
        img *= _weave(rng)[..., None]
        im = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6))
        im.save(OUT / f"{name}.png")
    print(f"[build_fabrics] {len(FABRICS)} fabrics → {OUT}")


if __name__ == "__main__":
    main()
