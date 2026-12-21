#!/usr/bin/env python3
"""Generate realistic, tileable PBR texture sets (_alb, _nrm, _orm, _emi) for LAST FAST.

Strictly follows specs.md §10.4:
- Power-of-two sizes: 512x512 default, 1024x1024 for shared atlases / hero textures only.
- glTF ORM channel packing: R = Ambient Occlusion, G = Roughness, B = Metallic.
- Zero real railway logos, zero real brands, zero 2048 px textures.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent.parent
TEX_TRAIN = ROOT / "assets/textures/train"
TEX_ENV = ROOT / "assets/textures/env"
TEX_CHR = ROOT / "assets/textures/chr"
TEX_PROPS = ROOT / "assets/textures/props"

FONT_BOLD = "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf"
FONT_COND = "/usr/share/fonts/TTF/DejaVuSansCondensed-Bold.ttf"
FONT_MONO = "/usr/share/fonts/TTF/DejaVuSansMono-Bold.ttf"
FONT_DEVA = "/usr/share/fonts/TTF/Gargi-1.2b.ttf"


def _ensure_dirs() -> None:
    for d in (TEX_TRAIN, TEX_ENV, TEX_CHR, TEX_PROPS):
        d.mkdir(parents=True, exist_ok=True)


def tile_fbm(h: int, w: int, octaves: int = 5, base_freq: int = 4, seed: int = 1) -> np.ndarray:
    """Periodic seamless fractal Brownian motion in [0, 1]."""
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    amp = 0.5
    norm = 0.0
    for o in range(octaves):
        fh = max(1, base_freq * (2 ** o))
        fw = max(1, base_freq * (2 ** o))
        grid = rng.random((fh, fw), dtype=np.float32)
        yy = np.linspace(0, fh, h, endpoint=False, dtype=np.float32)
        xx = np.linspace(0, fw, w, endpoint=False, dtype=np.float32)
        y0 = np.floor(yy).astype(np.int32) % fh
        x0 = np.floor(xx).astype(np.int32) % fw
        y1 = (y0 + 1) % fh
        x1 = (x0 + 1) % fw
        fy = yy - np.floor(yy)
        fx = xx - np.floor(xx)
        # Smoothstep
        fy = fy * fy * (3.0 - 2.0 * fy)
        fx = fx * fx * (3.0 - 2.0 * fx)
        v00 = grid[y0[:, None], x0[None, :]]
        v10 = grid[y0[:, None], x1[None, :]]
        v01 = grid[y1[:, None], x0[None, :]]
        v11 = grid[y1[:, None], x1[None, :]]
        top = v00 * (1.0 - fx[None, :]) + v10 * fx[None, :]
        bot = v01 * (1.0 - fx[None, :]) + v11 * fx[None, :]
        acc += (top * (1.0 - fy[:, None]) + bot * fy[:, None]) * amp
        norm += amp
        amp *= 0.5
    return np.clip(acc / max(norm, 1e-6), 0.0, 1.0)


def height_to_normal(height: np.ndarray, strength: float = 3.0) -> np.ndarray:
    """Tileable Sobel-like height -> tangent-space RGB normal map (OpenGL +Y)."""
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * strength
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * strength
    nx = -dx
    ny = dy  # OpenGL +Y normal convention for Blender/Godot glTF
    nz = np.ones_like(height)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    rgb = np.stack([(nx * inv_len) * 0.5 + 0.5, (ny * inv_len) * 0.5 + 0.5, (nz * inv_len) * 0.5 + 0.5], axis=-1)
    return np.clip(rgb * 255.0, 0, 255).astype(np.uint8)


def save_rgb(path: Path, arr: np.ndarray) -> None:
    arr_u8 = np.clip(arr, 0, 255).astype(np.uint8) if arr.dtype != np.uint8 else arr
    Image.fromarray(arr_u8, mode="RGB").save(path, optimize=True)


def save_pbr(folder: Path, name: str, alb: np.ndarray, height: np.ndarray, ao: np.ndarray, rough: np.ndarray, metal: np.ndarray, nrm_strength: float = 3.2) -> None:
    save_rgb(folder / f"{name}_alb.png", np.clip(alb * 255.0, 0, 255))
    save_rgb(folder / f"{name}_nrm.png", height_to_normal(height, strength=nrm_strength))
    sh = height.shape
    orm = np.stack([
        np.clip(np.broadcast_to(ao, sh), 0, 1),
        np.clip(np.broadcast_to(rough, sh), 0, 1),
        np.clip(np.broadcast_to(metal, sh), 0, 1),
    ], axis=-1)
    save_rgb(folder / f"{name}_orm.png", orm * 255.0)


def _font(path: str, size: int) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(path, size)
    except OSError:
        return ImageFont.load_default()


# ---------------------------------------------------------------------------
# TRAIN TEXTURES
# ---------------------------------------------------------------------------

def gen_coach_enamel() -> None:
    s = 1024
    y = np.linspace(0.0, 1.0, s, dtype=np.float32)[:, None]
    x = np.linspace(0.0, 1.0, s, dtype=np.float32)[None, :]
    fine = tile_fbm(s, s, 5, 16, 101)
    broad = tile_fbm(s, s, 4, 4, 102)
    streak = tile_fbm(s, s, 4, 3, 103)
    # Elongate vertical rain drips
    drip = np.mean(np.stack([np.roll(streak, k, axis=0) for k in range(0, 64, 4)], axis=0), axis=0)

    # Classic Mumbai local interior mood: muted cream-sage upper, slate-blue-green lower dado, dark rubber skirt
    upper = np.array([0.68, 0.72, 0.69], dtype=np.float32)
    dado = np.array([0.21, 0.30, 0.33], dtype=np.float32)
    trim = np.array([0.46, 0.49, 0.48], dtype=np.float32)
    skirt = np.array([0.07, 0.08, 0.09], dtype=np.float32)

    alb = np.where(y[:, :, None] < 0.50, upper, np.where(y[:, :, None] < 0.535, trim, np.where(y[:, :, None] < 0.90, dado, skirt)))
    alb = np.broadcast_to(alb, (s, s, 3)).astype(np.float32).copy()

    # Panel vertical seams every 128 px + rivets along seam edges
    px = np.arange(s)[None, :] % 128
    py = np.arange(s)[:, None] % 48
    seam = (px < 3).astype(np.float32)
    rivet = (((px == 10) | (px == 118)) & ((py >= 20) & (py <= 25))).astype(np.float32) * (y < 0.90)
    rivet_dist = np.sqrt(((px % 108) - 10) ** 2 + (py - 22.5) ** 2)
    rivet = np.clip(1.0 - np.minimum(np.abs(px - 10), np.abs(px - 118)) / 4.0, 0.0, 1.0) * np.clip(1.0 - np.abs(py - 22.5) / 4.0, 0.0, 1.0) * (y < 0.90)

    # Weathering: brushed enamel variation, rain-drip streaks under waist line & near bottom grime
    scuff = np.clip((fine - 0.62) * 2.2, 0.0, 1.0) * np.clip((y - 0.48) * 2.5, 0.0, 1.0)
    rust_mask = np.clip((broad - 0.68) * 3.5, 0.0, 1.0) * np.clip(drip * 1.4, 0.0, 1.0) * np.clip(y * 1.15, 0.0, 1.0)
    bottom_grime = np.clip((y - 0.72) / 0.28, 0.0, 1.0) ** 1.5 * (0.45 + 0.55 * broad)
    top_soot = np.clip((0.12 - y) / 0.12, 0.0, 1.0) ** 1.4 * 0.35

    alb *= (0.90 + 0.18 * fine)[:, :, None]
    alb *= (1.0 - 0.22 * seam - 0.48 * bottom_grime - 0.28 * top_soot - 0.16 * drip * (y > 0.45))[:, :, None]
    alb = alb * (1.0 - rust_mask[:, :, None] * 0.65) + np.array([0.31, 0.15, 0.08]) * (rust_mask[:, :, None] * 0.65)
    # Subtle bare-metal chip edges on lower dado
    alb = alb * (1.0 - scuff[:, :, None] * 0.25) + np.array([0.48, 0.50, 0.52]) * (scuff[:, :, None] * 0.25)
    # Trim bevel shading
    mould = ((y >= 0.50) & (y < 0.535)).astype(np.float32)

    height = 0.5 + fine * 0.08 - seam * 0.48 + rivet * 0.42 + mould * 0.32 - rust_mask * 0.18
    ao = 1.0 - seam * 0.55 - bottom_grime * 0.38 - top_soot * 0.25 - np.clip(1.0 - np.abs(y - 0.50) / 0.025, 0.0, 1.0) * 0.25
    rough = 0.44 + fine * 0.18 + rust_mask * 0.38 + bottom_grime * 0.28 - scuff * 0.22 - mould * 0.12
    metal = np.clip(0.14 + scuff * 0.58 + rivet * 0.55 + mould * 0.45 - rust_mask * 0.14, 0.0, 1.0)
    save_pbr(TEX_TRAIN, "tex_coach_enamel", alb, height, ao, rough, metal, nrm_strength=4.0)


def gen_coach_treadplate() -> None:
    s = 512
    fine = tile_fbm(s, s, 5, 16, 111)
    puddle_n = tile_fbm(s, s, 4, 4, 112)
    yy, xx = np.mgrid[0:s, 0:s].astype(np.float32)
    cell = 32.0
    cx = (xx % cell) / cell - 0.5
    cy = (yy % cell) / cell - 0.5
    # Alternating orthogonal steel diamond lozenges
    parity = (((xx // cell).astype(np.int32) + (yy // cell).astype(np.int32)) % 2).astype(np.float32)
    lx = np.where(parity < 0.5, cx, cy)
    ly = np.where(parity < 0.5, cy, cx)
    diamond = np.clip(1.0 - (np.abs(lx) / 0.38 + np.abs(ly) / 0.14), 0.0, 1.0) ** 0.45
    # Panel seam across centre
    seam = ((xx % 256 < 3) | (yy % 256 < 3)).astype(np.float32)
    puddle = np.clip((puddle_n - 0.54) * 3.8, 0.0, 1.0)
    mud = np.clip((1.0 - puddle_n) * fine * 1.4 - 0.25, 0.0, 1.0) * (1.0 - diamond)

    base = np.array([0.15, 0.17, 0.19], dtype=np.float32)
    worn = np.array([0.42, 0.45, 0.48], dtype=np.float32)
    mud_c = np.array([0.16, 0.13, 0.10], dtype=np.float32)
    alb = base[None, None, :] * (0.85 + 0.3 * fine[:, :, None])
    alb = alb * (1.0 - diamond[:, :, None] * 0.7) + worn[None, None, :] * (diamond[:, :, None] * 0.7)
    alb = alb * (1.0 - mud[:, :, None] * 0.55) + mud_c[None, None, :] * (mud[:, :, None] * 0.55)
    alb *= (1.0 - seam[:, :, None] * 0.5)
    # Darken slightly under wet puddle
    alb *= (1.0 - puddle[:, :, None] * 0.22)

    height = 0.25 + diamond * 0.72 + fine * 0.05 - seam * 0.35
    ao = 0.68 + diamond * 0.30 - mud * 0.25 - seam * 0.42
    rough = 0.52 + mud * 0.36 - diamond * 0.26 - puddle * 0.46
    metal = np.clip(0.55 + diamond * 0.38 - mud * 0.45 - puddle * 0.25, 0.0, 1.0)
    save_pbr(TEX_TRAIN, "tex_coach_treadplate", alb, height, ao, rough, metal, nrm_strength=4.5)


def gen_coach_teak() -> None:
    s = 512
    yy, xx = np.mgrid[0:s, 0:s].astype(np.float32)
    warp = tile_fbm(s, s, 4, 4, 121) * 14.0
    fine = tile_fbm(s, s, 5, 16, 122)
    wear = tile_fbm(s, s, 3, 2, 123)
    slat_h = 64.0
    sy = yy % slat_h
    slat_id = (yy // slat_h).astype(np.int32)
    gap = ((sy < 5.0) | (sy > slat_h - 3.0)).astype(np.float32)
    bevel = np.clip(np.minimum(sy - 5.0, (slat_h - 3.0) - sy) / 6.0, 0.0, 1.0)

    grain = 0.5 + 0.5 * np.sin((sy + warp + slat_id * 17.0) * 0.55 + fine * 2.2)
    # Carriage bolt heads at x=32 and x=480 on each slat
    bx = np.minimum(np.abs((xx % 256) - 24.0), np.abs((xx % 256) - 232.0))
    by = np.abs(sy - slat_h * 0.5)
    bolt = np.clip(1.0 - np.sqrt(bx * bx + by * by) / 5.5, 0.0, 1.0) * (1.0 - gap)

    dark_wood = np.array([0.21, 0.12, 0.07], dtype=np.float32)
    light_wood = np.array([0.46, 0.29, 0.16], dtype=np.float32)
    tone = ((slat_id % 3) * 0.08 + 0.85).astype(np.float32)
    alb = (dark_wood * (1.0 - grain[:, :, None]) + light_wood * grain[:, :, None]) * tone[:, :, None]
    alb *= (0.86 + 0.22 * wear[:, :, None])
    alb *= (1.0 - gap[:, :, None] * 0.90)
    alb = alb * (1.0 - bolt[:, :, None] * 0.8) + np.array([0.26, 0.22, 0.20]) * (bolt[:, :, None] * 0.8)

    height = 0.55 * bevel + grain * 0.08 + fine * 0.05 + bolt * 0.35 - gap * 0.6
    ao = (0.35 + 0.65 * bevel) * (1.0 - gap * 0.65)
    rough = 0.34 + (1.0 - wear) * 0.28 + gap * 0.45 + fine * 0.08
    metal = np.clip(bolt * 0.82, 0.0, 1.0)
    save_pbr(TEX_TRAIN, "tex_coach_teak", alb, height, ao, rough, metal, nrm_strength=4.2)


def gen_coach_ceiling() -> None:
    s = 512
    yy, xx = np.mgrid[0:s, 0:s].astype(np.float32)
    fine = tile_fbm(s, s, 4, 8, 131)
    stain = tile_fbm(s, s, 4, 3, 132)
    seam = ((xx % 128 < 3) | (yy % 256 < 3)).astype(np.float32)
    # Perforation dot pattern
    px = (xx % 8) - 4.0
    py = (yy % 8) - 4.0
    perf = (np.sqrt(px * px + py * py) < 1.3).astype(np.float32) * (1.0 - seam)
    leak = np.clip((stain - 0.58) * 3.0, 0.0, 1.0)

    alb = np.array([0.62, 0.67, 0.66], dtype=np.float32)[None, None, :] * (0.90 + 0.14 * fine[:, :, None])
    alb = alb * (1.0 - leak[:, :, None] * 0.42) + np.array([0.36, 0.31, 0.23]) * (leak[:, :, None] * 0.42)
    alb *= (1.0 - perf[:, :, None] * 0.32 - seam[:, :, None] * 0.45)

    height = 0.5 - perf * 0.28 - seam * 0.42 + fine * 0.05
    ao = 1.0 - perf * 0.25 - seam * 0.45 - leak * 0.18
    rough = 0.72 + fine * 0.15 + leak * 0.12
    metal = np.full((s, s), 0.12, dtype=np.float32)
    save_pbr(TEX_TRAIN, "tex_coach_ceiling", alb, height, ao, rough, metal, nrm_strength=2.8)


def gen_coach_exterior() -> None:
    """Fictional LAST FAST weathered EMU livery (charcoal-slate + muted ochre-amber, NO official insignia)."""
    s = 1024
    y = np.linspace(0.0, 1.0, s, dtype=np.float32)[:, None]
    x = np.arange(s, dtype=np.float32)[None, :]
    fine = tile_fbm(s, s, 5, 16, 141)
    rust_n = tile_fbm(s, s, 4, 4, 142)
    drip = np.mean(np.stack([np.roll(rust_n, k, axis=0) for k in range(0, 72, 6)], axis=0), axis=0)

    # Corrugated steel lower skirt (y > 0.72)
    corr = (0.5 + 0.5 * np.sin(y * 165.0)) * (y > 0.72)
    upper = np.array([0.24, 0.26, 0.29], dtype=np.float32)   # monsoon slate-charcoal
    stripe = np.array([0.62, 0.40, 0.15], dtype=np.float32)  # faded ochre-amber fictional band
    lower = np.array([0.14, 0.17, 0.20], dtype=np.float32)   # dark steel skirt
    roof_line = np.array([0.11, 0.12, 0.13], dtype=np.float32)

    alb = np.where(y[:, :, None] < 0.12, roof_line, np.where(y[:, :, None] < 0.48, upper, np.where(y[:, :, None] < 0.56, stripe, np.where(y[:, :, None] < 0.60, upper, lower))))
    alb = np.broadcast_to(alb, (s, s, 3)).astype(np.float32).copy()

    seam = ((x % 128 < 2) | (np.abs(y - 0.72) < 0.004)).astype(np.float32)
    rust = np.clip((rust_n - 0.62) * 3.2, 0.0, 1.0) * np.clip(drip * 1.4, 0.0, 1.0)
    soot = np.clip((0.18 - y) / 0.18, 0.0, 1.0) * 0.5 + np.clip((y - 0.85) / 0.15, 0.0, 1.0) * 0.5

    alb *= (0.86 + 0.22 * fine)[:, :, None]
    alb = alb * (1.0 - rust[:, :, None] * 0.70) + np.array([0.32, 0.14, 0.06]) * (rust[:, :, None] * 0.70)
    alb *= (1.0 - soot[:, :, None] * 0.5 - seam[:, :, None] * 0.45)

    height = 0.5 + corr * 0.42 + fine * 0.06 - seam * 0.4 - rust * 0.15
    ao = 1.0 - seam * 0.45 - soot * 0.35 - (0.18 * (1.0 - corr) * (y > 0.72))
    rough = 0.46 + rust * 0.42 + fine * 0.14 - corr * 0.14
    metal = np.clip(0.32 + (y > 0.72) * 0.50 - rust * 0.38, 0.0, 1.0)
    save_pbr(TEX_TRAIN, "tex_coach_ext_body", alb, height, ao, rough, metal, nrm_strength=4.2)


def gen_coach_ads_atlas() -> None:
    """1024x1024 (4x2 tiles of 256x512) fictional posters, rules sheet, route strip, no-smoking, emergency."""
    w, h = 1024, 1024
    img = Image.new("RGB", (w, h), (22, 24, 26))
    emi = Image.new("RGB", (w, h), (0, 0, 0))
    d = ImageDraw.Draw(img)
    de = ImageDraw.Draw(emi)

    fb = _font(FONT_BOLD, 24)
    fs = _font(FONT_COND, 18)
    fx = _font(FONT_MONO, 16)
    fd = _font(FONT_DEVA, 22)
    ft = _font(FONT_BOLD, 44)

    # Tile (0,0): Kadak Chai ad (fictional)
    d.rectangle([0, 0, 255, 511], fill=(168, 92, 26), outline=(58, 30, 10), width=6)
    d.rectangle([16, 16, 239, 495], outline=(235, 198, 96), width=3)
    d.text((38, 48), "KADAK", fill=(252, 224, 138), font=ft)
    d.text((58, 102), "CHAI", fill=(252, 224, 138), font=ft)
    d.ellipse([68, 182, 188, 302], fill=(66, 30, 12), outline=(240, 198, 102), width=4)
    d.polygon([(92, 214), (164, 214), (150, 286), (106, 286)], fill=(214, 138, 62))
    d.text((40, 340), "PLATFORM NO. 0", fill=(242, 228, 192), font=fs)
    d.text((34, 380), "CUTTING  ₹10", fill=(255, 214, 96), font=fb)
    d.text((56, 434), "OPEN 24 HOURS", fill=(240, 218, 178), font=fs)

    # Tile (1,0): No Smoking plate (enamel)
    d.rectangle([256, 0, 511, 511], fill=(218, 216, 206), outline=(38, 42, 46), width=6)
    d.ellipse([306, 62, 462, 218], outline=(168, 28, 24), width=16)
    d.rectangle([332, 132, 434, 152], fill=(42, 42, 42))
    d.rectangle([422, 132, 438, 152], fill=(196, 56, 24))
    d.line([(326, 82), (442, 198)], fill=(168, 28, 24), width=14)
    d.text((294, 252), "NO SMOKING", fill=(154, 24, 22), font=fb)
    d.text((298, 310), "धूम्रपान निषेध", fill=(28, 30, 32), font=fd)
    d.text((314, 372), "FINE  ₹200", fill=(42, 42, 42), font=fb)
    d.text((290, 438), "LAST FAST COACH", fill=(86, 86, 82), font=fs)

    # Tile (2,0): Emergency Alarm Chain plate
    d.rectangle([512, 0, 767, 511], fill=(156, 26, 24), outline=(42, 12, 10), width=6)
    d.rectangle([528, 16, 751, 495], outline=(232, 224, 212), width=3)
    d.text((536, 46), "EMERGENCY", fill=(246, 240, 232), font=fb)
    d.text((560, 90), "ALARM CHAIN", fill=(246, 240, 232), font=fs)
    d.text((566, 148), "PULL ONLY IN", fill=(252, 214, 118), font=fs)
    d.text((552, 180), "REAL DANGER", fill=(252, 214, 118), font=fs)
    d.text((550, 242), "आपत्कालीन साखळी", fill=(246, 240, 232), font=fd)
    d.line([(640, 310), (640, 405)], fill=(238, 238, 238), width=6)
    d.polygon([(604, 405), (676, 405), (664, 446), (616, 446)], fill=(240, 220, 120))
    d.text((536, 462), "TRACKWALKER HEARS", fill=(228, 198, 192), font=fx)

    # Tile (3,0): Missing Person poster (rain stained eerie lore!)
    d.rectangle([768, 0, 1023, 511], fill=(208, 200, 182), outline=(48, 44, 38), width=5)
    d.rectangle([780, 16, 1011, 78], fill=(142, 22, 22))
    d.text((818, 28), "MISSING", fill=(246, 242, 234), font=fb)
    d.rectangle([820, 100, 972, 276], fill=(38, 42, 46), outline=(22, 22, 24), width=3)
    d.ellipse([864, 128, 928, 200], fill=(16, 18, 20))
    d.polygon([(836, 276), (866, 210), (926, 210), (956, 276)], fill=(18, 20, 24))
    d.text((796, 300), "LAST SEEN: 00:34", fill=(28, 26, 24), font=fs)
    d.text((800, 336), "HARBOUR SLOW", fill=(28, 26, 24), font=fs)
    d.text((796, 378), "DO NOT FALL", fill=(138, 22, 22), font=fb)
    d.text((826, 418), "ASLEEP.", fill=(138, 22, 22), font=fb)
    d.text((792, 466), "IF SEEN: DO NOT WAKE", fill=(48, 46, 42), font=fx)

    # Tile (0,1): Scratched Rules of the Last Fast
    d.rectangle([0, 512, 255, 1023], fill=(42, 48, 46), outline=(22, 26, 26), width=5)
    d.text((28, 538), "RULES OF THE", fill=(208, 214, 202), font=fb)
    d.text((46, 574), "LAST FAST", fill=(226, 118, 96), font=fb)
    d.line([(20, 616), (235, 616)], fill=(154, 158, 148), width=2)
    rules_txt = [
        "1. STAY AWAKE.",
        "2. CHECK THE BOARD.",
        "3. DO NOT COUNT",
        "   PASSENGERS TWICE.",
        "4. IF TC HAS NO FACE",
        "   SHOW HIM NOTHING.",
        "5. TRUST THE DOG.",
        "6. NEVER BOARD",
        "   COACH 13.",
    ]
    ry = 636
    for line in rules_txt:
        d.text((18, ry), line, fill=(198, 202, 188), font=fx)
        ry += 36

    # Tile (1,1): Fictional Route Strip
    d.rectangle([256, 512, 511, 1023], fill=(224, 214, 178), outline=(38, 46, 36), width=5)
    d.rectangle([272, 528, 495, 588], fill=(32, 86, 56))
    d.text((294, 542), "HARBOUR LINE", fill=(242, 240, 224), font=fs)
    stops = ["CSMT", "MASJID", "SANDHURST", "DOCKYARD", "REAY RD", "COTTON GRN", "SEWRI", "VADALA", "GTB NAGAR", "KURLA"]
    sy = 612
    d.line([(306, 622), (306, 972)], fill=(32, 86, 56), width=6)
    for st in stops:
        d.ellipse([297, sy + 2, 315, sy + 20], fill=(242, 212, 74), outline=(22, 48, 32), width=3)
        d.text((330, sy), st, fill=(24, 26, 22), font=fx)
        sy += 38

    # Tile (2,1): Coach 07 / 13 stencil + LED glow band
    d.rectangle([512, 512, 767, 767], fill=(34, 42, 44), outline=(18, 22, 22), width=4)
    d.text((544, 548), "COACH", fill=(208, 198, 146), font=fb)
    d.text((582, 598), "07", fill=(240, 192, 56), font=ft)
    d.text((538, 692), "SECOND CLASS", fill=(186, 192, 186), font=fs)

    d.rectangle([512, 768, 767, 1023], fill=(24, 10, 10), outline=(64, 12, 12), width=4)
    d.text((544, 804), "COACH", fill=(214, 72, 66), font=fb)
    d.text((582, 856), "13", fill=(255, 42, 32), font=ft)
    d.text((536, 954), "NO NUMBER OUT", fill=(192, 82, 72), font=fx)
    de.text((582, 856), "13", fill=(255, 38, 28), font=ft)

    # Tile (3,1): Fictional Clinic / Notice Poster
    d.rectangle([768, 512, 1023, 1023], fill=(204, 212, 206), outline=(36, 52, 64), width=5)
    d.rectangle([784, 528, 1007, 610], fill=(32, 72, 102))
    d.text((800, 550), "NIGHT CLINIC", fill=(238, 244, 248), font=fb)
    d.text((820, 642), "INSOMNIA?", fill=(32, 64, 88), font=fb)
    d.text((796, 694), "STAYING AWAKE", fill=(42, 48, 52), font=fs)
    d.text((796, 726), "SAVES LIVES.", fill=(42, 48, 52), font=fs)
    d.text((804, 806), "DR. K. JOSHI", fill=(32, 72, 102), font=fs)
    d.text((796, 846), "NEAR DADAR WEST", fill=(68, 72, 76), font=fx)
    d.text((798, 926), "00:00 — 04:00", fill=(148, 32, 28), font=fb)

    # Add subtle monsoon grime across the entire poster atlas
    rng = np.random.default_rng(155)
    arr = np.asarray(img, dtype=np.float32) / 255.0
    grime = tile_fbm(h, w, 4, 6, 156)
    arr *= (0.78 + 0.28 * grime[:, :, None])
    save_rgb(TEX_TRAIN / "tex_coach_ads_atlas_alb.png", arr * 255.0)
    emi.save(TEX_TRAIN / "tex_coach_ads_atlas_emi.png", optimize=True)


# ---------------------------------------------------------------------------
# ENVIRONMENT TEXTURES
# ---------------------------------------------------------------------------

def gen_station_platform() -> None:
    s = 1024
    y = np.linspace(0.0, 1.0, s, dtype=np.float32)[:, None]
    yy, xx = np.mgrid[0:s, 0:s].astype(np.float32)
    fine = tile_fbm(s, s, 5, 16, 201)
    puddle_n = tile_fbm(s, s, 4, 4, 202)
    moss_n = tile_fbm(s, s, 4, 8, 203)

    # Kota stone / concrete paving slabs (8x8 slabs)
    joint = ((xx % 128 < 4) | (yy % 128 < 4)).astype(np.float32)
    slab_id = ((xx // 128).astype(np.int32) * 37 + (yy // 128).astype(np.int32) * 91) % 7
    slab_tone = 0.88 + (slab_id / 7.0) * 0.22

    # Trackside yellow tactile blister strip at bottom band (y > 0.86)
    tactile_band = (y > 0.86).astype(np.float32)
    bx = (xx % 24) - 12.0
    by = (yy % 24) - 12.0
    blister = np.clip(1.0 - np.sqrt(bx * bx + by * by) / 7.0, 0.0, 1.0) * tactile_band

    puddle = np.clip((puddle_n - 0.56) * 4.2, 0.0, 1.0) * (1.0 - tactile_band * 0.7)
    moss = np.clip((moss_n - 0.66) * 3.0, 0.0, 1.0) * (joint * 0.85 + 0.15) * (1.0 - tactile_band)

    stone = np.array([0.27, 0.26, 0.25], dtype=np.float32)[None, None, :] * slab_tone[:, :, None]
    stone *= (0.82 + 0.30 * fine[:, :, None])
    yellow = np.array([0.74, 0.56, 0.11], dtype=np.float32)[None, None, :] * (0.78 + 0.28 * fine[:, :, None])
    alb = stone * (1.0 - tactile_band[:, :, None]) + yellow * tactile_band[:, :, None]
    alb = alb * (1.0 - moss[:, :, None] * 0.5) + np.array([0.11, 0.15, 0.08]) * (moss[:, :, None] * 0.5)
    alb *= (1.0 - joint[:, :, None] * 0.55)
    alb *= (1.0 - puddle[:, :, None] * 0.28)

    height = 0.45 + fine * 0.14 - joint * 0.45 + blister * 0.52
    ao = 1.0 - joint * 0.50 - moss * 0.22 + blister * 0.08
    rough = 0.66 + fine * 0.16 - puddle * 0.56 - blister * 0.12 + moss * 0.18
    metal = np.full((s, s), 0.04, dtype=np.float32)
    save_pbr(TEX_ENV, "tex_station_platform", alb, height, ao, rough, metal, nrm_strength=4.0)


def gen_station_wall() -> None:
    s = 512
    y = np.linspace(0.0, 1.0, s, dtype=np.float32)[:, None]
    fine = tile_fbm(s, s, 5, 16, 211)
    peel = tile_fbm(s, s, 4, 4, 212)
    drip = np.mean(np.stack([np.roll(peel, k, axis=0) for k in range(0, 48, 4)], axis=0), axis=0)
    damp = np.clip((y - 0.52) / 0.48, 0.0, 1.0) ** 1.2 * (0.4 + 0.6 * drip)
    peel_mask = np.clip((peel - 0.66) * 4.0, 0.0, 1.0)
    brick_y = (np.arange(s)[:, None] % 24 < 2).astype(np.float32)
    brick_x = ((np.arange(s)[None, :] + ((np.arange(s)[:, None] // 24) % 2) * 24) % 48 < 2).astype(np.float32)
    mortar = np.maximum(brick_x, brick_y)

    plaster = np.array([0.44, 0.42, 0.37], dtype=np.float32)[None, None, :] * (0.85 + 0.25 * fine[:, :, None])
    brick = np.array([0.31, 0.19, 0.14], dtype=np.float32)[None, None, :] * (1.0 - mortar[:, :, None] * 0.35)
    alb = plaster * (1.0 - peel_mask[:, :, None]) + brick * peel_mask[:, :, None]
    alb = alb * (1.0 - damp[:, :, None] * 0.58) + np.array([0.09, 0.11, 0.08]) * (damp[:, :, None] * 0.58)

    height = 0.6 - peel_mask * 0.32 - mortar * peel_mask * 0.2 + fine * 0.12
    ao = 1.0 - peel_mask * 0.25 - damp * 0.32
    rough = 0.82 - damp * 0.28 + fine * 0.10
    metal = np.zeros((s, s), dtype=np.float32)
    save_pbr(TEX_ENV, "tex_station_wall", alb, height, ao, rough, metal, nrm_strength=3.8)


def gen_corrugated_iron() -> None:
    s = 512
    yy, xx = np.mgrid[0:s, 0:s].astype(np.float32)
    fine = tile_fbm(s, s, 5, 16, 221)
    rust_n = tile_fbm(s, s, 4, 4, 222)
    wave = 0.5 + 0.5 * np.sin(xx * (2.0 * math.pi * 16.0 / s))
    seam = (yy % 256 < 6).astype(np.float32)
    bolt = ((yy % 256 < 12) & (yy % 256 > 5) & (xx % 64 < 6)).astype(np.float32)
    rust = np.clip((rust_n - 0.52) * 3.0 + seam * 0.65, 0.0, 1.0)

    zinc = np.array([0.36, 0.39, 0.42], dtype=np.float32)[None, None, :] * (0.85 + 0.22 * fine[:, :, None])
    rust_c = np.array([0.34, 0.15, 0.07], dtype=np.float32)[None, None, :] * (0.8 + 0.3 * fine[:, :, None])
    alb = zinc * (1.0 - rust[:, :, None] * 0.82) + rust_c * (rust[:, :, None] * 0.82)
    alb *= (0.78 + 0.28 * wave[:, :, None])
    alb *= (1.0 - seam[:, :, None] * 0.38)

    height = wave * 0.72 + fine * 0.06 - seam * 0.25 + bolt * 0.28
    ao = 0.66 + 0.34 * wave - seam * 0.40
    rough = 0.38 + rust * 0.46 + fine * 0.08
    metal = np.clip(0.84 - rust * 0.74, 0.0, 1.0)
    save_pbr(TEX_ENV, "tex_corrugated_iron", alb, height, ao, rough, metal, nrm_strength=4.8)


def gen_rusted_steel() -> None:
    s = 512
    fine = tile_fbm(s, s, 5, 16, 231)
    rust_n = tile_fbm(s, s, 4, 4, 232)
    yy, xx = np.mgrid[0:s, 0:s].astype(np.float32)
    rivet = ((((xx % 64) - 8) ** 2 + ((yy % 64) - 8) ** 2) < 16).astype(np.float32)
    rust = np.clip((rust_n - 0.56) * 3.4, 0.0, 1.0)
    alb = np.array([0.16, 0.18, 0.20])[None, None, :] * (0.8 + 0.3 * fine[:, :, None])
    alb = alb * (1.0 - rust[:, :, None] * 0.8) + np.array([0.32, 0.14, 0.06]) * (rust[:, :, None] * 0.8)
    height = 0.5 + fine * 0.18 + rivet * 0.42 - rust * 0.15
    ao = 1.0 - rust * 0.22 + rivet * 0.08
    rough = 0.42 + rust * 0.44 + fine * 0.12
    metal = np.clip(0.86 - rust * 0.72, 0.0, 1.0)
    save_pbr(TEX_ENV, "tex_rusted_steel", alb, height, ao, rough, metal, nrm_strength=3.6)


def gen_ballast_track() -> None:
    s = 512
    x = np.linspace(0.0, 1.0, s, dtype=np.float32)[None, :]
    n1 = tile_fbm(s, s, 5, 32, 241)
    n2 = tile_fbm(s, s, 4, 16, 242)
    stones = np.clip((n1 * 0.65 + n2 * 0.35 - 0.18) * 1.4, 0.0, 1.0)
    oil = np.exp(-((x - 0.5) / 0.18) ** 2) * 0.45
    alb = np.stack([stones * 0.24, stones * 0.22, stones * 0.21], axis=-1)
    alb *= (1.0 - oil[:, :, None] * 0.65)
    height = stones
    ao = 0.45 + stones * 0.55
    rough = 0.82 - oil * 0.48
    metal = np.full((s, s), 0.05, dtype=np.float32)
    save_pbr(TEX_ENV, "tex_ballast_track", alb, height, ao, rough, metal, nrm_strength=5.5)


def gen_gothic_stone() -> None:
    s = 512
    yy, xx = np.mgrid[0:s, 0:s].astype(np.float32)
    fine = tile_fbm(s, s, 5, 16, 251)
    weath = tile_fbm(s, s, 4, 4, 252)
    row = (yy // 64).astype(np.int32)
    off = (row % 2) * 64
    mortar = ((yy % 64 < 5) | (((xx + off) % 128) < 5)).astype(np.float32)
    block_id = (row * 13 + ((xx + off) // 128).astype(np.int32) * 29) % 5
    warm = (block_id == 0).astype(np.float32)
    basalt = np.array([0.26, 0.25, 0.24], dtype=np.float32)
    sandstone = np.array([0.46, 0.38, 0.28], dtype=np.float32)
    alb = basalt * (1.0 - warm[:, :, None] * 0.65) + sandstone * (warm[:, :, None] * 0.65)
    alb *= (0.78 + 0.32 * fine[:, :, None]) * (0.76 + 0.30 * weath[:, :, None])
    alb *= (1.0 - mortar[:, :, None] * 0.62)
    height = 0.6 + fine * 0.2 - mortar * 0.55
    ao = 1.0 - mortar * 0.55 - (1.0 - weath) * 0.18
    rough = 0.78 + fine * 0.14
    metal = np.zeros((s, s), dtype=np.float32)
    save_pbr(TEX_ENV, "tex_gothic_stone", alb, height, ao, rough, metal, nrm_strength=4.6)


def gen_mumbai_apartments() -> None:
    s = 1024
    yy, xx = np.mgrid[0:s, 0:s].astype(np.float32)
    fine = tile_fbm(s, s, 5, 16, 261)
    weath = tile_fbm(s, s, 4, 4, 262)
    drip = np.mean(np.stack([np.roll(weath, k, axis=0) for k in range(0, 64, 4)], axis=0), axis=0)

    # 16x16 realistic Mumbai building apartment grid (each cell = 64x64)
    row = (yy // 64).astype(np.int32)
    col = (xx // 64).astype(np.int32)
    ry = yy % 64
    rx = xx % 64
    # Horizontal concrete floor slab ledge
    ledge = (ry < 7).astype(np.float32)
    # Recessed balcony/window opening
    win = ((rx >= 12) & (rx <= 51) & (ry >= 18) & (ry <= 49)).astype(np.float32)
    # Security iron grille bars
    grille = (((rx % 10 < 2) | (ry % 12 < 2)) & (win > 0.5)).astype(np.float32)

    h_hash = ((row * 73856093) ^ (col * 19349663)) & 0xFF
    lit_warm = ((h_hash > 222) & (win > 0.5) & (grille < 0.5)).astype(np.float32)
    lit_cool = ((h_hash > 205) & (h_hash <= 222) & (win > 0.5) & (grille < 0.5)).astype(np.float32)
    lit_tv = ((h_hash > 199) & (h_hash <= 205) & (win > 0.5) & (grille < 0.5)).astype(np.float32)

    # Exterior facade tones (damp concrete / faded pastel Mumbai apartments)
    band_col = np.where((col % 8 < 4)[:, :, None], np.array([0.22, 0.23, 0.25]), np.array([0.25, 0.22, 0.20])).astype(np.float32)
    alb = band_col * (0.72 + 0.34 * fine[:, :, None]) * (0.75 + 0.35 * (1.0 - drip[:, :, None]))
    alb *= (1.0 - win[:, :, None] * 0.78)
    alb *= (1.0 - ledge[:, :, None] * 0.22)
    alb = alb * (1.0 - grille[:, :, None] * 0.6) + np.array([0.04, 0.04, 0.05]) * (grille[:, :, None] * 0.6)

    emi = (
        lit_warm[:, :, None] * np.array([1.0, 0.72, 0.34])
        + lit_cool[:, :, None] * np.array([0.62, 0.88, 0.96])
        + lit_tv[:, :, None] * np.array([0.36, 0.56, 0.92])
    )
    alb = np.clip(alb + emi * 0.85, 0.0, 1.0)

    height = 0.5 + ledge * 0.38 - win * 0.44 + grille * 0.14 + fine * 0.08
    ao = 1.0 - win * 0.45 - drip * 0.20
    rough = 0.82 - win * 0.62 + fine * 0.12
    metal = np.clip(grille * 0.6 + win * 0.18, 0.0, 1.0)
    save_pbr(TEX_ENV, "tex_mumbai_apartments", alb, height, ao, rough, metal, nrm_strength=4.2)
    save_rgb(TEX_ENV / "tex_mumbai_apartments_emi.png", emi * 255.0)


def gen_harbour_industrial() -> None:
    s = 512
    yy, xx = np.mgrid[0:s, 0:s].astype(np.float32)
    fine = tile_fbm(s, s, 5, 16, 271)
    rust_n = tile_fbm(s, s, 4, 4, 272)
    rib = 0.5 + 0.5 * np.sin(xx * (2.0 * math.pi * 24.0 / s))
    rust = np.clip((rust_n - 0.58) * 3.5, 0.0, 1.0)
    # 2x2 shipping container / warehouse panels
    q_y = (yy >= 256).astype(np.int32)
    q_x = (xx >= 256).astype(np.int32)
    pal = np.array([
        [[0.36, 0.13, 0.11], [0.13, 0.22, 0.30]],
        [[0.18, 0.26, 0.20], [0.38, 0.30, 0.14]],
    ], dtype=np.float32)
    base = pal[q_y, q_x]
    hazard = ((yy % 256 > 224) & (((xx + yy) % 32) < 16)).astype(np.float32)
    alb = base * (0.76 + 0.26 * rib[:, :, None]) * (0.85 + 0.22 * fine[:, :, None])
    alb = alb * (1.0 - hazard[:, :, None] * 0.85) + np.array([0.72, 0.52, 0.08]) * (hazard[:, :, None] * 0.85)
    alb = alb * (1.0 - rust[:, :, None] * 0.65) + np.array([0.30, 0.13, 0.06]) * (rust[:, :, None] * 0.65)
    height = rib * 0.68 + fine * 0.08 - rust * 0.12
    ao = 0.72 + 0.28 * rib
    rough = 0.48 + rust * 0.42
    metal = np.clip(0.68 - rust * 0.55 - hazard * 0.3, 0.0, 1.0)
    save_pbr(TEX_ENV, "tex_harbour_industrial", alb, height, ao, rough, metal, nrm_strength=4.5)


def gen_ghats_rock_bark() -> None:
    s = 512
    n1 = tile_fbm(s, s, 6, 8, 281)
    n2 = tile_fbm(s, s, 4, 24, 282)
    moss = np.clip((n1 - 0.58) * 3.2, 0.0, 1.0)
    rock = np.array([0.14, 0.14, 0.15])[None, None, :] * (0.65 + 0.7 * n2[:, :, None])
    moss_c = np.array([0.09, 0.16, 0.08])[None, None, :] * (0.7 + 0.6 * n1[:, :, None])
    alb = rock * (1.0 - moss[:, :, None]) + moss_c * moss[:, :, None]
    height = n1 * 0.65 + n2 * 0.35
    ao = 0.55 + height * 0.45
    rough = 0.52 + moss * 0.38 - (1.0 - n1) * 0.22  # wet monsoon Deccan basalt sheen
    metal = np.zeros((s, s), dtype=np.float32)
    save_pbr(TEX_ENV, "tex_ghats_rock_bark", alb, height, ao, rough, metal, nrm_strength=5.2)


def gen_wood_tarp_concrete() -> None:
    """Uran half-built line: shuttering concrete (left half) + blue monsoon tarp (right half)."""
    s = 512
    yy, xx = np.mgrid[0:s, 0:s].astype(np.float32)
    fine = tile_fbm(s, s, 5, 16, 291)
    fold = tile_fbm(s, s, 4, 6, 292)
    is_tarp = (xx >= 256).astype(np.float32)
    tie_hole = ((((xx % 64) - 32) ** 2 + ((yy % 64) - 32) ** 2) < 9).astype(np.float32)
    conc = np.array([0.36, 0.36, 0.34])[None, None, :] * (0.76 + 0.38 * fine[:, :, None]) * (1.0 - tie_hole[:, :, None] * 0.65)
    weave = 0.5 + 0.5 * (np.sin(xx * 1.4) * np.sin(yy * 1.4))
    tarp = np.array([0.11, 0.26, 0.48])[None, None, :] * (0.72 + 0.38 * fold[:, :, None]) * (0.90 + 0.14 * weave[:, :, None])
    alb = conc * (1.0 - is_tarp[:, :, None]) + tarp * is_tarp[:, :, None]
    height = (fine * 0.35 - tie_hole * 0.4) * (1.0 - is_tarp) + (fold * 0.6 + weave * 0.08) * is_tarp
    ao = 0.8 + 0.2 * fold - tie_hole * 0.35 * (1.0 - is_tarp)
    rough = 0.85 * (1.0 - is_tarp) + (0.34 + 0.22 * weave) * is_tarp
    metal = np.zeros((s, s), dtype=np.float32)
    save_pbr(TEX_ENV, "tex_wood_tarp_concrete", alb, height, ao, rough, metal, nrm_strength=4.0)


# ---------------------------------------------------------------------------
# CHARACTER & PROPS ATLASES
# ---------------------------------------------------------------------------

def gen_chr_atlas() -> None:
    """512x512 4x4 swatch atlas for passengers, TC, Darwaza Wala, Hawker, Trackwalker, Chaiwala, Dog."""
    s = 512
    swatches = [
        (0.08, 0.09, 0.11),  # 0: TC black coat wool
        (0.16, 0.21, 0.28),  # 1: dark denim / navy shirt
        (0.32, 0.27, 0.21),  # 2: khaki uniform / trousers
        (0.36, 0.15, 0.16),  # 3: muted maroon sari / sweater
        (0.16, 0.28, 0.27),  # 4: teal cotton kurta
        (0.46, 0.40, 0.30),  # 5: beige office shirt
        (0.36, 0.26, 0.20),  # 6: warm skin tone A (shadowed)
        (0.28, 0.19, 0.14),  # 7: warm skin tone B
        (0.05, 0.04, 0.04),  # 8: hair / dark rubber shoes
        (0.26, 0.17, 0.10),  # 9: brown leather satchel
        (0.62, 0.44, 0.16),  # 10: brass buttons / buckle
        (0.50, 0.36, 0.22),  # 11: indie stray dog golden-tan coat
        (0.22, 0.16, 0.12),  # 12: dog dark snout / ears / patches
        (0.12, 0.14, 0.13),  # 13: dark olive rain poncho (Trackwalker)
        (0.58, 0.50, 0.14),  # 14: faded yellow helmet (Trackwalker)
        (0.72, 0.72, 0.70),  # 15: white faded cotton lungi / shirt
    ]
    alb = np.zeros((s, s, 3), dtype=np.float32)
    rough = np.full((s, s), 0.84, dtype=np.float32)
    metal = np.zeros((s, s), dtype=np.float32)
    weave = tile_fbm(s, s, 4, 32, 301)
    cell = s // 4
    for i, col in enumerate(swatches):
        r0 = (i // 4) * cell
        c0 = (i % 4) * cell
        alb[r0 : r0 + cell, c0 : c0 + cell] = np.array(col, dtype=np.float32)[None, None, :] * (0.84 + 0.30 * weave[r0 : r0 + cell, c0 : c0 + cell, None])
        if i == 10:  # brass
            rough[r0 : r0 + cell, c0 : c0 + cell] = 0.28
            metal[r0 : r0 + cell, c0 : c0 + cell] = 0.90
        elif i in (6, 7):  # skin
            rough[r0 : r0 + cell, c0 : c0 + cell] = 0.62
        elif i == 9:  # leather
            rough[r0 : r0 + cell, c0 : c0 + cell] = 0.46
        elif i == 13:  # wet rain poncho
            rough[r0 : r0 + cell, c0 : c0 + cell] = 0.36
        elif i == 14:  # safety helmet
            rough[r0 : r0 + cell, c0 : c0 + cell] = 0.32
    height = weave * 0.35
    ao = 0.88 + 0.12 * weave
    save_pbr(TEX_CHR, "tex_chr_atlas", alb, height, ao, rough, metal, nrm_strength=2.2)


def gen_props_atlas() -> None:
    """512x512 4x4 swatch atlas for small props."""
    s = 512
    swatches = [
        (0.70, 0.73, 0.75),  # 0: brushed stainless steel (tiffin, kettle)
        (0.56, 0.34, 0.16),  # 1: cutting chai liquid
        (0.68, 0.78, 0.82),  # 2: clear/frosted glass / water bottle
        (0.68, 0.46, 0.24),  # 3: vada pav bun
        (0.52, 0.30, 0.08),  # 4: fried vada patty
        (0.18, 0.38, 0.14),  # 5: green chilli
        (0.78, 0.72, 0.56),  # 6: paper ticket / newspaper
        (0.12, 0.13, 0.15),  # 7: matte black plastic / umbrella / phone body
        (0.68, 0.50, 0.18),  # 8: brass key / lantern frame
        (0.24, 0.32, 0.38),  # 9: worn denim / canvas backpack
        (0.46, 0.14, 0.14),  # 10: maroon leather handbag / season pass
        (0.18, 0.24, 0.26),  # 11: power bank slate casing
        (0.42, 0.28, 0.14),  # 12: cardboard / wooden hawker tray
        (0.82, 0.46, 0.12),  # 13: orange cap / plastic accent
        (0.88, 0.76, 0.48),  # 14: wax paper
        (0.95, 0.62, 0.22),  # 15: lantern flame glow core
    ]
    alb = np.zeros((s, s, 3), dtype=np.float32)
    rough = np.full((s, s), 0.58, dtype=np.float32)
    metal = np.zeros((s, s), dtype=np.float32)
    grain = tile_fbm(s, s, 4, 24, 311)
    cell = s // 4
    for i, col in enumerate(swatches):
        r0 = (i // 4) * cell
        c0 = (i % 4) * cell
        alb[r0 : r0 + cell, c0 : c0 + cell] = np.array(col, dtype=np.float32)[None, None, :] * (0.86 + 0.24 * grain[r0 : r0 + cell, c0 : c0 + cell, None])
        if i == 0:  # steel
            rough[r0 : r0 + cell, c0 : c0 + cell] = 0.24
            metal[r0 : r0 + cell, c0 : c0 + cell] = 0.92
        elif i == 8:  # brass
            rough[r0 : r0 + cell, c0 : c0 + cell] = 0.26
            metal[r0 : r0 + cell, c0 : c0 + cell] = 0.90
        elif i in (1, 2):  # glass / tea
            rough[r0 : r0 + cell, c0 : c0 + cell] = 0.12
        elif i == 7:  # umbrella / phone
            rough[r0 : r0 + cell, c0 : c0 + cell] = 0.34
        elif i in (6, 14):  # paper
            rough[r0 : r0 + cell, c0 : c0 + cell] = 0.88
    height = grain * 0.25
    ao = 0.90 + 0.10 * grain
    save_pbr(TEX_PROPS, "tex_props_atlas", alb, height, ao, rough, metal, nrm_strength=2.0)


def main() -> None:
    _ensure_dirs()
    gen_coach_enamel()
    gen_coach_treadplate()
    gen_coach_teak()
    gen_coach_ceiling()
    gen_coach_exterior()
    gen_coach_ads_atlas()
    gen_station_platform()
    gen_station_wall()
    gen_corrugated_iron()
    gen_rusted_steel()
    gen_ballast_track()
    gen_gothic_stone()
    gen_mumbai_apartments()
    gen_harbour_industrial()
    gen_ghats_rock_bark()
    gen_wood_tarp_concrete()
    gen_chr_atlas()
    gen_props_atlas()
    print("Generated 18 PBR texture families in assets/textures/{train,env,chr,props}/.")


if __name__ == "__main__":
    main()
