"""Restyles the CC0 MakeHuman suits into what people wear on a Mumbai local (system Python).

  python3 tools/blender/build_clothes.py

Keeps the sewn detail (seams, folds, pockets) and replaces colour and pattern: office checks and
stripes, plain tees, dark trousers, khaki. Every printed logo is painted out. Build input only:
source_assets/makehuman_src/derived/cloth/.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

SRC = Path(__file__).resolve().parents[2] / "source_assets/makehuman_src"
OUT = SRC / "derived/cloth"
PX = 1024

# Trouser area in UV space (x0, y0, x1, y1 from the top left); None = pick by jeans blue.
BOTTOM = {
    "male_casualsuit01": (0.36, 0.0, 0.725, 1.0), "male_casualsuit02": (0.0, 0.405, 0.775, 1.0),
    "male_casualsuit03": None, "male_casualsuit04": (0.0, 0.41, 0.79, 1.0), "male_casualsuit05": None,
    "male_casualsuit06": (0.0, 0.42, 0.74, 1.0), "female_casualsuit01": (0.0, 0.42, 0.735, 1.0),
    "female_sportsuit01": (0.0, 0.42, 0.735, 1.0), "female_elegantsuit01": (0.0, 0.0, 0.76, 0.55),
}
LOGO = {"female_casualsuit01": (0.79, 0.235, 0.085), "male_casualsuit02": (0.56, 0.17, 0.075), "male_casualsuit04": (0.56, 0.165, 0.075)}


def _load(suit: str) -> np.ndarray:
    p = SRC / f"system/clothes/{suit}/{suit}_diffuse.png"
    clean = SRC / f"derived/{suit}_diffuse_clean.png"
    im = Image.open(clean if clean.exists() else p).convert("RGB").resize((PX, PX), Image.LANCZOS)
    return np.asarray(im, np.float32) / 255.0


def _blur(a: np.ndarray, r: float) -> np.ndarray:
    im = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))
    return np.asarray(im.filter(ImageFilter.GaussianBlur(r)), np.float32) / 255.0


def _bottom_mask(suit: str, img: np.ndarray) -> np.ndarray:
    box = BOTTOM[suit]
    if box is None:
        m = (img[..., 2] > img[..., 0] * 1.12 + 0.02).astype(np.float32)
        return (_blur(m, 5) > 0.5)
    y, x = np.mgrid[0:PX, 0:PX] / PX
    return (x >= box[0]) & (y >= box[1]) & (x < box[2]) & (y < box[3])


def _detail(suit: str, img: np.ndarray, top: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Fold/seam shading around 1.0, and the woven stripe mask of the striped suits."""
    lum = img @ np.array([0.3, 0.6, 0.1], np.float32)
    stripe = np.zeros_like(lum)
    if suit in ("male_casualsuit03", "male_casualsuit05", "female_elegantsuit01"):
        red = np.clip((img[..., 0] - img[..., 1]) * 3.2, 0, 1)
        stripe = np.where(top, red, 0)
        striped = _blur(red, 12) > 0.12
        lum = np.where(top & striped, 0.4, lum)
    trim = (img[..., 0] > img[..., 2] + 0.05) & top & (stripe < 0.05)  # orange piping
    if suit in LOGO:
        cx, cy, r = LOGO[suit]
        y, x = np.mgrid[0:PX, 0:PX] / PX
        trim |= np.hypot(x - cx, y - cy) < r
    if suit in ("male_casualsuit02", "male_casualsuit04", "female_casualsuit01", "female_sportsuit01"):
        trim |= top & (lum < 0.24)
        trim = _blur(trim.astype(np.float32), 3) > 0.12
        # The hole takes the shading around it; one flat value would leave a disc where a logo was.
        ok = (top & ~trim).astype(np.float32)
        near = lum
        for r in (60, 30, 14):
            w = _blur(ok, r)
            near = np.where(w > 0.03, _blur(lum * ok, r) / np.maximum(w, 0.03), near)
        lum = np.where(trim, near, lum)
    # Average only over cloth, so the empty atlas around a panel leaves no halo along its edge.
    bg = img[2:40, 2:40].reshape(-1, 3).mean(0) if suit != "male_casualsuit03" else np.zeros(3, np.float32)
    cloth = (np.abs(img - bg).max(-1) > 0.035).astype(np.float32)
    cloth = (_blur(cloth, 2) > 0.6).astype(np.float32)
    local = _blur(lum * cloth, 22) / np.maximum(_blur(cloth, 22), 0.02)
    d = np.where(cloth > 0.5, np.clip(lum / np.maximum(local, 0.03), 0.55, 1.5), 1.0)
    return d, stripe


def restyle(name: str, suit: str, top: dict, bottom: dict | None) -> None:
    img = _load(suit)
    bot = _bottom_mask(suit, img)
    d, stripe = _detail(suit, img, ~bot)
    rng = np.random.default_rng(abs(hash(name)) % 2 ** 31 if False else sum(map(ord, name)))
    weave = 1.0 + rng.normal(0, 0.022, (PX, PX, 1)).astype(np.float32)
    y, x = np.mgrid[0:PX, 0:PX].astype(np.float32)

    def paint(spec: dict) -> np.ndarray:
        c = np.ones((PX, PX, 3), np.float32) * np.array(spec["c"], np.float32)
        kind = spec.get("k", "plain")
        c2 = np.array(spec.get("c2", spec["c"]), np.float32)
        if kind == "stripe":
            c = c * (1 - stripe[..., None]) + c2 * stripe[..., None]
        elif kind == "check":
            n = spec.get("n", 44)
            a = (np.abs((x / PX * n) % 1 - 0.5) < 0.13).astype(np.float32)
            b = (np.abs((y / PX * n) % 1 - 0.5) < 0.13).astype(np.float32)
            m = np.clip(a * 0.55 + b * 0.55, 0, 1)[..., None]
            c = c * (1 - m) + c2 * m
        elif kind == "block":  # broad gingham
            n = spec.get("n", 20)
            a = ((x / PX * n) % 1 < 0.5).astype(np.float32)
            b = ((y / PX * n) % 1 < 0.5).astype(np.float32)
            m = ((a + b) * 0.5)[..., None]
            c = c * (1 - m) + c2 * m
        g = spec.get("fold", 0.8)
        return c * (d[..., None] ** g) * weave

    out = paint(top)
    if bottom is None:
        out = np.where(bot[..., None], img, out)
    else:
        out = np.where(bot[..., None], paint(bottom), out)
    Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8)).save(OUT / f"{name}.png")


# sRGB colours. `k`: plain, stripe (follows the sewn stripes), check, block.
BLACK_T, GREY_T, NAVY_T, BEIGE_T, BROWN_T = {"c": (0.13, 0.13, 0.15)}, {"c": (0.30, 0.31, 0.33)}, {"c": (0.12, 0.15, 0.23)}, {"c": (0.55, 0.48, 0.38)}, {"c": (0.29, 0.22, 0.17)}
STYLES = {
    "office_white_check": ("male_casualsuit03", {"c": (0.80, 0.81, 0.82), "c2": (0.40, 0.50, 0.68), "k": "check"}, BLACK_T),
    "office_blue": ("male_casualsuit03", {"c": (0.52, 0.64, 0.78)}, NAVY_T),
    "office_stripe": ("male_casualsuit03", {"c": (0.82, 0.80, 0.76), "c2": (0.46, 0.33, 0.35), "k": "stripe"}, GREY_T),
    "office_maroon": ("male_casualsuit03", {"c": (0.42, 0.14, 0.17), "c2": (0.60, 0.42, 0.38), "k": "check", "n": 30}, BLACK_T),
    "office_yellow": ("male_casualsuit03", {"c": (0.80, 0.74, 0.52)}, BROWN_T),
    "shirt_green_check": ("male_casualsuit03", {"c": (0.24, 0.36, 0.28), "c2": (0.60, 0.62, 0.52), "k": "block", "n": 26}, None),
    "khaki_uniform": ("male_casualsuit01", {"c": (0.62, 0.52, 0.36), "fold": 1.0}, {"c": (0.57, 0.47, 0.32)}),
    "denim_grey": ("male_casualsuit01", {"c": (0.46, 0.49, 0.52), "fold": 1.0}, BLACK_T),
    "denim_rust": ("male_casualsuit01", {"c": (0.50, 0.30, 0.20), "fold": 1.0}, NAVY_T),
    "tee_black": ("male_casualsuit04", {"c": (0.15, 0.15, 0.17)}, None),
    "tee_olive": ("male_casualsuit04", {"c": (0.36, 0.38, 0.25)}, BLACK_T),
    "tee_orange": ("male_casualsuit02", {"c": (0.72, 0.38, 0.18)}, BLACK_T),
    "tee_white": ("male_casualsuit06", {"c": (0.80, 0.79, 0.76), "fold": 0.6}, None),
    "vest_worker": ("male_casualsuit06", {"c": (0.60, 0.64, 0.66), "fold": 0.6}, BROWN_T),
    "jacket_brown": ("male_casualsuit05", {"c": (0.30, 0.23, 0.18)}, None),
    "tee_f_rose": ("female_casualsuit01", {"c": (0.70, 0.42, 0.45)}, None),
    "tee_f_black": ("female_casualsuit01", {"c": (0.14, 0.14, 0.17)}, None),
    "track_f_grey": ("female_sportsuit01", {"c": (0.50, 0.52, 0.56)}, BLACK_T),
    "formal_f_blue": ("female_elegantsuit01", {"c": (0.62, 0.70, 0.82), "c2": (0.40, 0.48, 0.66), "k": "stripe"}, {"c": (0.12, 0.13, 0.17)}),
}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, (suit, top, bottom) in STYLES.items():
        restyle(name, suit, top, bottom)
    print(f"[build_clothes] {len(STYLES)} outfits → {OUT}")


if __name__ == "__main__":
    main()
