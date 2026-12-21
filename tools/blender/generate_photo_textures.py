#!/usr/bin/env python3
"""LAST FAST texture pass v2: photo-scanned CC0 PBR detail for every game texture set.

Pipeline:
1. `fetch_sources()` downloads the CC0 scans listed in SOURCES from Poly Haven (polyhaven.com,
   CC0 1.0) into source_assets/textures_src/polyhaven/ (git-ignored cache, Godot-ignored via
   source_assets/.gdignore). Re-running is a no-op once cached.
2. Each `tex_*` function composites those scans with the game's layout masks (livery bands,
   slab grids, window grids, swatch atlases) and writes the same file names the Blender
   builders and Godot already use: <name>_alb.png (sRGB), _nrm.png (OpenGL +Y), _orm.png
   (R=AO, G=roughness, B=metallic, glTF packing), optional _emi.png.

Rules honoured (specs.md §10.4): power-of-two sizes, 512 default / 1024 for shared atlases and
hero textures, no 2048, no real brands, logos or railway insignia.

Run: python3 tools/blender/generate_photo_textures.py   (needs numpy + Pillow; network on first run)
"""
from __future__ import annotations

import json
import sys
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import generate_pbr_textures as layout  # noqa: E402  (layout-only atlases: posters, swatches)

ROOT = Path(__file__).resolve().parent.parent.parent
CACHE = ROOT / "source_assets/textures_src/polyhaven"
TEX_TRAIN = ROOT / "assets/textures/train"
TEX_ENV = ROOT / "assets/textures/env"
TEX_CHR = ROOT / "assets/textures/chr"
TEX_PROPS = ROOT / "assets/textures/props"

# Poly Haven slugs used (all CC0 1.0). Keep CREDITS.md in sync with this list.
SOURCES: tuple[str, ...] = (
    "blue_metal_plate", "metal_plate", "metal_plate_02", "dark_wood", "white_plaster_02",
    "rusty_painted_metal", "decrepit_wallpaper", "worn_mossy_plasterwall", "large_grey_tiles",
    "dirty_concrete", "worn_corrugated_iron", "rusty_metal_sheet", "rusty_metal_02", "rocky_gravel",
    "large_sandstone_blocks", "mossy_rock", "bark_brown_02", "concrete", "red_plaster_weathered",
    "blue_plaster_weathered", "worn_plaster_wall", "painted_metal_shutter", "denim_fabric",
    "brown_leather", "fabric_leather_02", "green_metal_rust", "cotton_jersey", "stretch_poplin", "caban",
    "rough_linen", "denim_fabric_04",
)
MAPS: tuple[tuple[str, str], ...] = (("Diffuse", "diff"), ("nor_gl", "nor"), ("arm", "arm"), ("Displacement", "disp"))
USER_AGENT = {"User-Agent": "lastfast-asset-fetch/1.0"}
RES = "1k"


# ---------------------------------------------------------------------------
# Source fetching & loading
# ---------------------------------------------------------------------------

def _http(url: str) -> bytes:
    req = urllib.request.Request(url, headers=USER_AGENT)
    with urllib.request.urlopen(req, timeout=90) as r:
        return r.read()


def fetch_sources() -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    for slug in SOURCES:
        if (CACHE / f"{slug}_diff.jpg").exists() or (CACHE / f"{slug}_nor.jpg").exists():
            continue
        files = json.loads(_http(f"https://api.polyhaven.com/files/{slug}"))
        for key, short in MAPS:
            entry = files.get(key, {}).get(RES)
            if not entry:
                continue
            fmt = "jpg" if "jpg" in entry else "png"
            dst = CACHE / f"{slug}_{short}.{fmt}"
            if not dst.exists():
                dst.write_bytes(_http(entry[fmt]["url"]))
        print(f"[fetch] {slug}")


def _find(slug: str, short: str) -> Path | None:
    for ext in ("jpg", "png"):
        p = CACHE / f"{slug}_{short}.{ext}"
        if p.exists():
            return p
    return None


def _img(path: Path, size: int, mode: str = "RGB") -> np.ndarray:
    im = Image.open(path).convert(mode)
    if im.size != (size, size):
        im = im.resize((size, size), Image.LANCZOS)
    return np.asarray(im, dtype=np.float32) / 255.0


def srgb_to_lin(c: np.ndarray) -> np.ndarray:
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def lin_to_srgb(c: np.ndarray) -> np.ndarray:
    c = np.clip(c, 0.0, 1.0)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1.0 / 2.4) - 0.055)


class Scan:
    """A photo-scanned PBR set resampled to `size`, optionally tiled `tiles`x and rotated 90°*rot.
    Albedo is kept in *linear* space for physically sane blending; normals are unit vectors."""

    def __init__(self, slug: str, size: int, tiles: int = 1, rot: int = 0) -> None:
        cell = size // tiles
        diff_p = _find(slug, "diff")
        self.alb = srgb_to_lin(_img(diff_p, cell)) if diff_p else np.full((cell, cell, 3), 0.18, np.float32)
        nor_p = _find(slug, "nor")
        n = _img(nor_p, cell) * 2.0 - 1.0 if nor_p else np.dstack([np.zeros((cell, cell)), np.zeros((cell, cell)), np.ones((cell, cell))])
        arm_p = _find(slug, "arm")
        arm = _img(arm_p, cell) if arm_p else np.dstack([np.ones((cell, cell)), np.full((cell, cell), 0.7), np.zeros((cell, cell))])
        disp_p = _find(slug, "disp")
        self.disp = _img(disp_p, cell, "L") if disp_p else _lum(self.alb)
        self.nrm = n.astype(np.float32)
        self.ao, self.rough, self.metal = arm[..., 0], arm[..., 1], arm[..., 2]
        if tiles > 1:
            for attr in ("alb", "nrm", "ao", "rough", "metal", "disp"):
                a = getattr(self, attr)
                reps = (tiles, tiles, 1) if a.ndim == 3 else (tiles, tiles)
                setattr(self, attr, np.tile(a, reps))
        for _ in range(rot % 4):
            self.alb = np.rot90(self.alb)
            self.ao, self.rough, self.metal, self.disp = (np.rot90(a) for a in (self.ao, self.rough, self.metal, self.disp))
            n = np.rot90(self.nrm)
            # Image rotated 90° CCW: a vector pointing right (+x) now points up (+y).
            self.nrm = np.dstack([-n[..., 1], n[..., 0], n[..., 2]])
        self.nrm = _normalize(self.nrm)

    @property
    def lum(self) -> np.ndarray:
        return _lum(self.alb)


def _lum(lin_rgb: np.ndarray) -> np.ndarray:
    return lin_rgb[..., 0] * 0.2126 + lin_rgb[..., 1] * 0.7152 + lin_rgb[..., 2] * 0.0722


def _normalize(n: np.ndarray) -> np.ndarray:
    return n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-6)


# ---------------------------------------------------------------------------
# Compositing helpers
# ---------------------------------------------------------------------------

def blur(a: np.ndarray, radius: float) -> np.ndarray:
    """Wrap-around (tileable) Gaussian blur via FFT circular convolution."""
    if a.ndim == 3:
        return np.dstack([blur(a[..., c], radius) for c in range(a.shape[-1])])
    h, w = a.shape
    fy = np.fft.fftfreq(h)[:, None]
    fx = np.fft.rfftfreq(w)[None, :]
    kernel = np.exp(-2.0 * (np.pi * radius) ** 2 * (fx * fx + fy * fy))
    return np.fft.irfft2(np.fft.rfft2(a) * kernel, s=(h, w)).astype(np.float32)


def detail_ratio(lum: np.ndarray, radius: float = 24.0, strength: float = 1.0) -> np.ndarray:
    """High-pass luminance ratio (≈1.0 mean) transferring photo micro-detail onto any colour."""
    r = lum / np.maximum(blur(lum, radius), 1e-4)
    return np.clip(1.0 + (r - 1.0) * strength, 0.25, 2.2)


def recolor(scan_alb: np.ndarray, target_srgb: tuple[float, float, float], keep: float = 0.25, radius: float = 32.0, strength: float = 1.0) -> np.ndarray:
    """Re-tints a scan to a target colour, keeping its detail and `keep` of its original hue."""
    target = srgb_to_lin(np.array(target_srgb, np.float32))
    base = target[None, None, :] * detail_ratio(_lum(scan_alb), radius, strength)[..., None]
    scan_scaled = scan_alb * (_lum(target[None, None, :]) / max(float(_lum(scan_alb).mean()), 1e-4))
    return base * (1.0 - keep) + scan_scaled * keep


def mix(a: np.ndarray, b: np.ndarray, m: np.ndarray) -> np.ndarray:
    m = np.clip(m, 0.0, 1.0)
    if a.ndim == 3 and m.ndim == 2:
        m = m[..., None]
    return a * (1.0 - m) + b * m


def height_normal(h: np.ndarray, strength: float) -> np.ndarray:
    dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * strength
    dy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * strength
    return _normalize(np.dstack([-dx, dy, np.ones_like(h)]))


def scale_normal(n: np.ndarray, s: float) -> np.ndarray:
    return _normalize(np.dstack([n[..., 0] * s, n[..., 1] * s, n[..., 2]]))


def blend_normals(*ns: np.ndarray) -> np.ndarray:
    """Whiteout blend of any number of tangent-space normal maps."""
    out = ns[0]
    for n in ns[1:]:
        out = _normalize(np.dstack([out[..., 0] + n[..., 0], out[..., 1] + n[..., 1], out[..., 2] * n[..., 2]]))
    return out


def fbm(s: int, octaves: int, freq: int, seed: int) -> np.ndarray:
    return layout.tile_fbm(s, s, octaves, freq, seed)


def streaks(s: int, seed: int, length: int = 96, freq: int = 24) -> np.ndarray:
    """Vertical rain/algae drip mask (tileable), 0..1."""
    n = fbm(s, 3, freq, seed)
    n = np.clip((n - 0.55) * 3.0, 0.0, 1.0)
    acc = np.zeros_like(n)
    for k in range(0, length, 3):
        acc += np.roll(n, k, axis=0) * (1.0 - k / length)
    acc /= max(acc.max(), 1e-6)
    x_jit = fbm(s, 2, 64, seed + 7)
    return np.clip(acc * (0.6 + 0.8 * x_jit), 0.0, 1.0)


def save_set(folder: Path, name: str, alb_lin: np.ndarray, nrm: np.ndarray, ao: np.ndarray, rough: np.ndarray, metal: np.ndarray, emi_srgb: np.ndarray | None = None) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    s = alb_lin.shape[0]
    assert s & (s - 1) == 0 and s <= 1024, f"{name}: texture size must be power of two ≤1024 (specs §10.4)"

    def u8(a: np.ndarray) -> np.ndarray:
        return (np.clip(a, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8)

    Image.fromarray(u8(lin_to_srgb(alb_lin)), "RGB").save(folder / f"{name}_alb.png", optimize=True)
    Image.fromarray(u8(_normalize(nrm) * 0.5 + 0.5), "RGB").save(folder / f"{name}_nrm.png", optimize=True)
    orm = np.dstack([np.broadcast_to(ao, (s, s)), np.broadcast_to(rough, (s, s)), np.broadcast_to(metal, (s, s))])
    Image.fromarray(u8(orm), "RGB").save(folder / f"{name}_orm.png", optimize=True)
    if emi_srgb is not None:
        Image.fromarray(u8(emi_srgb), "RGB").save(folder / f"{name}_emi.png", optimize=True)
    print(f"[tex] {folder.name}/{name} {s}px")


def _rows(s: int) -> np.ndarray:
    return np.linspace(0.0, 1.0, s, dtype=np.float32)[:, None]


# ---------------------------------------------------------------------------
# TRAIN
# ---------------------------------------------------------------------------

def tex_coach_enamel() -> None:
    """Interior side wall: cream-sage upper / steel trim / slate-teal dado / black skirt (same bands as v1)."""
    s = 1024
    y = _rows(s)
    plate = Scan("blue_metal_plate", s, tiles=2)
    grime_src = Scan("dirty_concrete", s, tiles=2)
    rust_src = Scan("rusty_painted_metal", s, tiles=2)

    upper = recolor(plate.alb, (0.70, 0.73, 0.66), keep=0.0, radius=20, strength=0.7)
    trim = recolor(plate.alb, (0.55, 0.57, 0.56), keep=0.0, radius=8, strength=0.5)
    dado = recolor(plate.alb, (0.20, 0.33, 0.35), keep=0.15, radius=20, strength=0.9)
    skirt = recolor(plate.alb, (0.07, 0.075, 0.08), keep=0.0, radius=12, strength=0.6)
    band_u = (y < 0.50).astype(np.float32)
    band_t = ((y >= 0.50) & (y < 0.535)).astype(np.float32)
    band_d = ((y >= 0.535) & (y < 0.90)).astype(np.float32)
    band_s = (y >= 0.90).astype(np.float32)
    alb = upper * band_u[..., None] + trim * band_t[..., None] + dado * band_d[..., None] + skirt * band_s[..., None]

    # Panel seams every 128 px with countersunk screws, a horizontal joint at the dado line
    xx = np.arange(s)[None, :]
    seam = np.broadcast_to(((xx % 128) < 3).astype(np.float32), (s, s)).copy()
    seam = np.maximum(seam, (np.abs(y - 0.535) < 0.0025).astype(np.float32) * np.ones((1, s)))
    sx = np.minimum(np.abs((xx % 128) - 9), np.abs((xx % 128) - 119)).astype(np.float32)
    sy = np.abs((np.arange(s)[:, None] % 64) - 32).astype(np.float32)
    screw = np.clip(1.0 - np.sqrt(sx ** 2 + sy ** 2) / 3.2, 0.0, 1.0) * (y < 0.90)

    # Hand-height grime, shoe scuffs on the dado, soot gathering under the cant rail
    grime_lum = grime_src.lum
    dirt = np.clip((blur(grime_lum, 2.0).mean() - grime_lum) * 6.0, 0.0, 1.0)
    hand = np.exp(-((y - 0.55) / 0.09) ** 2) * 0.55
    scuff = np.clip((y - 0.70) / 0.22, 0.0, 1.0) * np.clip(dirt * 1.4, 0.0, 1.0)
    soot = np.clip((0.10 - y) / 0.10, 0.0, 1.0) * 0.45
    drip = streaks(s, 11, 140, 20) * np.clip((y - 0.05) * 2.0, 0.0, 1.0)
    rust_m = np.clip((rust_src.alb[..., 0] - rust_src.alb[..., 2] * 1.6 - 0.10) * 4.0, 0.0, 1.0)
    rust_m *= np.clip((y - 0.80) / 0.15, 0.0, 1.0) * np.clip((fbm(s, 3, 6, 12) - 0.58) * 5.0, 0.0, 1.0) * 0.6
    grime_c = srgb_to_lin(np.array([0.16, 0.14, 0.11], np.float32))

    alb = mix(alb, alb * 0.55 + grime_c * 0.25, hand * dirt + scuff * 0.6 + soot + drip * 0.18)
    alb = mix(alb, rust_src.alb * 0.9, rust_m * 0.8)
    alb *= (1.0 - seam * 0.55 - screw * 0.25)[..., None]

    h = -seam * 0.6 + screw * 0.5 + band_t * 0.4 - rust_m * 0.15
    nrm = blend_normals(scale_normal(plate.nrm, 0.7), height_normal(blur(h, 0.8), 5.0), scale_normal(grime_src.nrm, 0.25 * band_d + 0.1))
    ao = np.clip(plate.ao * (1.0 - seam * 0.5) * (1.0 - soot * 0.4) * (1.0 - band_s * 0.15), 0.0, 1.0)
    rough = np.clip(0.36 + (plate.rough - plate.rough.mean()) * 0.6 + dirt * hand * 0.3 + scuff * 0.25 + rust_m * 0.4 - band_t * 0.12 + soot * 0.2, 0.08, 1.0)
    metal = np.clip(band_t * 0.85 + screw * 0.7, 0.0, 1.0)
    save_set(TEX_TRAIN, "tex_coach_enamel", alb, nrm, ao, rough, metal)


def tex_coach_treadplate() -> None:
    """Aluminium chequer floor: diamond plate scan, scrubbed bright on the lozenges, mud in the valleys."""
    s = 512
    p = Scan("metal_plate", s, tiles=2)
    grime = Scan("dirty_concrete", s)
    lum = p.lum
    hp = p.disp - blur(p.disp, 6.0)  # high-pass: no photo-scale blotches repeating per tile
    hi = np.clip(hp / max(float(np.abs(hp).max()), 1e-4) * 1.6 + 0.5, 0.0, 1.0)  # lozenges high, valleys low
    alu = srgb_to_lin(np.array([0.40, 0.41, 0.42], np.float32))
    alb = alu[None, None, :] * detail_ratio(lum, 6, 0.8)[..., None] * (0.85 + 0.3 * fbm(s, 4, 2, 23))[..., None]
    mud = np.clip((1.0 - hi) * 1.2 - 0.25, 0.0, 1.0) * (0.55 + 0.45 * fbm(s, 4, 4, 21))
    mud_c = srgb_to_lin(np.array([0.17, 0.15, 0.12], np.float32)) * detail_ratio(grime.lum, 8, 1.0)[..., None]
    alb = mix(alb, mud_c, mud * 0.85)
    wet = np.clip((fbm(s, 4, 3, 22) - 0.60) * 4.0, 0.0, 1.0)
    alb *= (1.0 - wet * 0.25)[..., None]
    xx, yy = np.meshgrid(np.arange(s), np.arange(s))
    seam = (((xx % 256) < 2) | ((yy % 256) < 2)).astype(np.float32)
    alb *= (1.0 - seam * 0.6)[..., None]
    nrm = blend_normals(p.nrm, height_normal(-seam, 3.0))
    ao = np.clip(0.55 + 0.45 * hi, 0.0, 1.0) * (1.0 - seam * 0.4)
    rough = np.clip(0.62 - hi * 0.30 + mud * 0.30 - wet * 0.45, 0.06, 1.0)
    metal = np.clip(0.85 - mud * 0.8 - wet * 0.1, 0.0, 1.0)
    save_set(TEX_TRAIN, "tex_coach_treadplate", alb, nrm, ao, rough, metal)


def tex_coach_teak() -> None:
    """Varnished teak with grain along U (builders map U along each slat's length); seat polish & wear."""
    s = 512
    w = Scan("dark_wood", s)
    teak = recolor(w.alb, (0.36, 0.22, 0.13), keep=0.30, radius=40, strength=1.1)
    polish = fbm(s, 3, 3, 31)
    worn = np.clip((polish - 0.55) * 3.0, 0.0, 1.0)
    alb = mix(teak, teak * 1.45 + srgb_to_lin(np.array([0.40, 0.30, 0.20], np.float32)) * 0.12, worn * 0.6)
    grime = np.clip((0.45 - fbm(s, 4, 8, 32)) * 3.0, 0.0, 1.0)
    alb *= (1.0 - grime * 0.35)[..., None]
    nrm = scale_normal(w.nrm, 1.2)
    rough = np.clip(0.34 + (w.rough - w.rough.mean()) * 0.5 + worn * 0.18 + grime * 0.25, 0.12, 1.0)
    save_set(TEX_TRAIN, "tex_coach_teak", alb, nrm, np.clip(w.ao, 0.6, 1.0), rough, np.zeros((s, s), np.float32))


def tex_coach_ceiling() -> None:
    """Painted ceiling panels: off-white plaster scan, panel joints, nicotine yellowing and a leak stain."""
    s = 512
    pl = Scan("white_plaster_02", s)
    wp = Scan("decrepit_wallpaper", s)
    # Decades-old cream paint (not fresh white): yellowed, dusty, sooted around fans and fittings.
    base = recolor(pl.alb, (0.60, 0.585, 0.52), keep=0.2, radius=16, strength=0.8)
    xx, yy = np.meshgrid(np.arange(s), np.arange(s))
    seam = (((xx % 128) < 3) | ((yy % 256) < 3)).astype(np.float32)
    leak = np.clip((fbm(s, 4, 3, 41) - 0.60) * 3.5, 0.0, 1.0)
    leak_edge = np.clip(leak * (1.0 - leak) * 4.0, 0.0, 1.0)
    nicotine = srgb_to_lin(np.array([0.62, 0.55, 0.40], np.float32))
    alb = mix(base, base * nicotine * 1.4, leak * 0.6 + 0.22)
    alb *= (1.0 - leak_edge * 0.25)[..., None] * detail_ratio(wp.lum, 18, 0.35)[..., None]
    alb *= (1.0 - seam * 0.5)[..., None]
    dust = fbm(s, 5, 6, 77)
    soot = streaks(s, 91, 128, 12) * 0.28 + np.clip((fbm(s, 3, 2, 53) - 0.55) * 1.6, 0.0, 0.3)
    alb *= ((0.80 + 0.20 * dust) * (1.0 - soot))[..., None]
    nrm = blend_normals(scale_normal(pl.nrm, 0.6), height_normal(-seam, 2.5))
    ao = np.clip(pl.ao * (1.0 - seam * 0.5), 0.0, 1.0)
    rough = np.clip(0.78 + leak * 0.1, 0.0, 1.0)
    save_set(TEX_TRAIN, "tex_coach_ceiling", alb, nrm, ao, rough, np.full((s, s), 0.05, np.float32))


def tex_coach_ext_body() -> None:
    """Fictional livery (slate body, ochre band, steel skirt) with real rain streaks, rust and soot."""
    s = 1024
    y = _rows(s)
    rp = Scan("rusty_painted_metal", s, tiles=2)
    bp = Scan("blue_metal_plate", s, tiles=2)
    roof = recolor(bp.alb, (0.12, 0.125, 0.13), keep=0.0, radius=16, strength=0.6)
    upper = recolor(bp.alb, (0.26, 0.28, 0.31), keep=0.0, radius=24, strength=0.8)
    stripe = recolor(bp.alb, (0.66, 0.43, 0.15), keep=0.0, radius=24, strength=0.8)
    lower = recolor(bp.alb, (0.15, 0.18, 0.21), keep=0.0, radius=16, strength=0.3)
    bands = [(y < 0.12, roof), ((y >= 0.12) & (y < 0.48), upper), ((y >= 0.48) & (y < 0.56), stripe), ((y >= 0.56) & (y < 0.60), upper), (y >= 0.60, lower)]
    alb = np.zeros((s, s, 3), np.float32)
    for m, c in bands:
        alb += c * np.broadcast_to(m, (s, s))[..., None].astype(np.float32)

    # Streak mask from the photographed drips on rusty_painted_metal (dark vertical runs)
    rl = rp.lum
    drips = np.clip((blur(rl, 30) - rl) * 9.0, 0.0, 1.0)
    rust = np.clip((rp.alb[..., 0] * 0.9 - rp.alb[..., 2] * 2.2 - 0.06) * 5.0, 0.0, 1.0) * np.clip(fbm(s, 3, 5, 51) * 1.8 - 0.6, 0.0, 1.0)
    soot = np.clip((0.20 - y) / 0.20, 0.0, 1.0) * 0.6 + np.clip((y - 0.82) / 0.18, 0.0, 1.0) * 0.55
    dust = srgb_to_lin(np.array([0.24, 0.20, 0.16], np.float32))
    skirt = (y > 0.72).astype(np.float32)
    drips = drips * (1.0 - skirt * 0.8)  # streaks + corrugation read as plaid on the skirt
    alb = mix(alb, alb * 0.45 + dust * 0.2, drips * 0.55 + soot)
    alb = mix(alb, rp.alb * 0.75, rust * 0.7)

    corr = (0.5 + 0.5 * np.sin(y * 165.0)) * (y > 0.72)
    xx = np.arange(s)[None, :]
    seam = np.broadcast_to(((xx % 128) < 2).astype(np.float32), (s, s)) * (y <= 0.72) + (np.abs(y - 0.72) < 0.003)
    alb *= (1.0 - np.clip(seam, 0, 1) * 0.45)[..., None]
    h = corr * 0.5 - np.clip(seam, 0, 1) * 0.4
    nrm = blend_normals(scale_normal(bp.nrm, 0.7), scale_normal(rp.nrm, 0.5), height_normal(blur(np.broadcast_to(h, (s, s)).astype(np.float32), 1.0), 6.0))
    ao = np.clip(1.0 - np.clip(seam, 0, 1) * 0.45 - soot * 0.3 - 0.15 * (1.0 - corr) * (y > 0.72), 0.0, 1.0)
    rough = np.clip(0.42 + drips * 0.2 + rust * 0.45 + soot * 0.2 - corr * 0.1, 0.1, 1.0)
    metal = np.clip(0.25 + (y > 0.72) * 0.45 - rust * 0.6, 0.0, 1.0)
    save_set(TEX_TRAIN, "tex_coach_ext_body", alb, nrm, ao, rough, np.broadcast_to(metal, (s, s)))


def _age_atlas(folder: Path, name: str, paper_slug: str, strength: float, rough_base: float, has_emi: bool) -> None:
    """Loads a layout atlas written by generate_pbr_textures and ages it with real paper/fabric detail."""
    alb_srgb = np.asarray(Image.open(folder / f"{name}_alb.png").convert("RGB"), np.float32) / 255.0
    s = alb_srgb.shape[0]
    paper = Scan(paper_slug, s, tiles=2)
    alb = srgb_to_lin(alb_srgb)
    alb *= detail_ratio(paper.lum, 14, strength)[..., None]
    yellow = srgb_to_lin(np.array([0.85, 0.78, 0.60], np.float32))
    alb = mix(alb, alb * yellow * 1.15, 0.35 * strength)
    grime = streaks(s, 61, 80, 16) * 0.35 * strength
    alb *= (1.0 - grime)[..., None]
    nrm = scale_normal(paper.nrm, 0.6 * strength)
    rough = np.clip(rough_base + (paper.rough - paper.rough.mean()) * 0.3, 0.1, 1.0)
    emi = None
    if has_emi and (folder / f"{name}_emi.png").exists():
        emi = np.asarray(Image.open(folder / f"{name}_emi.png").convert("RGB"), np.float32) / 255.0
    save_set(folder, name, alb, nrm, np.clip(paper.ao, 0.7, 1.0), rough, np.zeros((s, s), np.float32), emi)


def tex_coach_ads_atlas() -> None:
    layout.gen_coach_ads_atlas()
    _age_atlas(TEX_TRAIN, "tex_coach_ads_atlas", "decrepit_wallpaper", 0.8, 0.62, True)


# ---------------------------------------------------------------------------
# ENVIRONMENT
# ---------------------------------------------------------------------------

def _slab_field(s: int, slabs: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Kota-stone slab grid: joint mask, per-slab tone, per-slab tilt height."""
    cell = s // slabs
    xx, yy = np.meshgrid(np.arange(s), np.arange(s))
    joint = (((xx % cell) < 3) | ((yy % cell) < 3)).astype(np.float32)
    sid = ((xx // cell) * 37 + (yy // cell) * 91) % 11
    tone = 0.86 + (sid / 10.0) * 0.24
    tilt = ((xx % cell) / cell - 0.5) * ((sid % 3) - 1) * 0.08
    return joint, tone.astype(np.float32), tilt.astype(np.float32)


def _platform_surface(s: int, seed: int) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    tiles = Scan("large_grey_tiles", s, tiles=2)
    conc = Scan("dirty_concrete", s, tiles=2)
    joint, tone, tilt = _slab_field(s, 8)
    stone = recolor(tiles.alb, (0.36, 0.35, 0.33), keep=0.35, radius=20, strength=1.0) * tone[..., None]
    stains = np.clip((blur(conc.lum, 3.0) - conc.lum) * 5.0, 0.0, 1.0)  # paan spit, oil and tyre marks
    stone *= (1.0 - stains * 0.45)[..., None]
    puddle = np.clip((fbm(s, 4, 4, seed) - 0.56) * 4.0, 0.0, 1.0)
    moss = np.clip((fbm(s, 4, 8, seed + 1) - 0.62) * 3.0, 0.0, 1.0) * joint
    stone = mix(stone, srgb_to_lin(np.array([0.10, 0.14, 0.07], np.float32)), moss * 0.6)
    stone *= (1.0 - joint * 0.6)[..., None] * (1.0 - puddle * 0.30)[..., None]
    h = tilt - joint * 0.5
    nrm = blend_normals(scale_normal(tiles.nrm, 0.5), scale_normal(conc.nrm, 0.5), height_normal(blur(h, 0.7), 4.0))
    ao = np.clip(tiles.ao * (1.0 - joint * 0.5), 0.0, 1.0)
    rough = np.clip(0.70 + (conc.rough - conc.rough.mean()) * 0.4 - puddle * 0.62 + moss * 0.15, 0.04, 1.0)
    return stone, nrm, ao, rough, puddle


def tex_station_platform() -> None:
    """Platform deck: Kota-stone slabs + yellow tactile edge band in rows y > 0.86 (deck UVs rely on it)."""
    s = 1024
    y = _rows(s)
    stone, nrm, ao, rough, puddle = _platform_surface(s, 201)
    band = np.broadcast_to((y > 0.86).astype(np.float32), (s, s))
    xx, yy = np.meshgrid(np.arange(s), np.arange(s))
    bx, by = (xx % 24) - 12.0, (yy % 24) - 12.0
    blister = np.clip(1.0 - np.sqrt(bx ** 2 + by ** 2) / 7.0, 0.0, 1.0) ** 0.6 * band
    conc = Scan("dirty_concrete", s, tiles=4)
    yellow = recolor(conc.alb, (0.78, 0.58, 0.10), keep=0.0, radius=10, strength=0.9)
    wear = np.clip((fbm(s, 4, 16, 205) - 0.45) * 2.5, 0.0, 1.0) * blister  # tops of blisters worn grey
    yellow = mix(yellow, srgb_to_lin(np.array([0.42, 0.40, 0.36], np.float32)), wear * 0.7)
    edge = (np.abs(y - 0.86) < 0.004).astype(np.float32)
    alb = mix(stone, yellow, band)
    alb *= (1.0 - np.broadcast_to(edge, (s, s)) * 0.7)[..., None]
    nrm = blend_normals(nrm, height_normal(blur(blister * 0.9, 0.8), 4.0))
    ao = np.clip(ao * (1.0 - band * (1.0 - blister) * 0.25), 0.0, 1.0)
    rough = np.clip(rough * (1.0 - band) + (0.55 - blister * 0.15) * band, 0.04, 1.0)
    save_set(TEX_ENV, "tex_station_platform", alb, nrm, ao, rough, np.full((s, s), 0.02, np.float32))


def tex_platform_slab() -> None:
    """Band-free slab paving for box-mapped decks (FOB, ramps, ends, promenade, quay)."""
    s = 512
    stone, nrm, ao, rough, _ = _platform_surface(s, 211)
    save_set(TEX_ENV, "tex_platform_slab", stone, nrm, ao, rough, np.full((s, s), 0.02, np.float32))


def tex_station_wall() -> None:
    """Monsoon plaster: real mossy plaster scan, darker damp rising from the bottom, algae drips."""
    s = 512
    y = _rows(s)
    w = Scan("worn_mossy_plasterwall", s)
    alb = w.alb * srgb_to_lin(np.array([0.92, 0.90, 0.84], np.float32))
    damp = np.clip((y - 0.55) / 0.45, 0.0, 1.0) ** 1.3 * (0.5 + 0.5 * fbm(s, 3, 6, 212))
    algae = streaks(s, 213, 160, 18) * np.clip(1.2 - y, 0.0, 1.0)
    black = srgb_to_lin(np.array([0.06, 0.07, 0.05], np.float32))
    alb = mix(alb, alb * 0.35 + black * 0.4, damp * 0.75 + algae * 0.45)
    rough = np.clip(w.rough - damp * 0.30, 0.25, 1.0)
    save_set(TEX_ENV, "tex_station_wall", alb, w.nrm, w.ao, rough, np.zeros((s, s), np.float32))


def tex_corrugated_iron() -> None:
    s = 512
    c = Scan("worn_corrugated_iron", s)
    rust_drip = streaks(s, 221, 120, 20) * 0.5
    alb = mix(c.alb, c.alb * srgb_to_lin(np.array([0.55, 0.32, 0.18], np.float32)) * 1.6, rust_drip)
    save_set(TEX_ENV, "tex_corrugated_iron", alb, scale_normal(c.nrm, 1.2), c.ao, np.clip(c.rough + rust_drip * 0.2, 0, 1), np.clip(c.metal * (1.0 - rust_drip), 0, 1))


def tex_rusted_steel() -> None:
    """Painted structural steel (pillars, lamps, masts): dark paint failing to rust."""
    s = 512
    r = Scan("rusty_metal_sheet", s)
    g = Scan("green_metal_rust", s)
    paint = recolor(g.alb, (0.20, 0.22, 0.22), keep=0.0, radius=16, strength=0.8)
    rust_m = np.clip((r.alb[..., 0] - r.alb[..., 2] * 1.4 - 0.03) * 7.0, 0.0, 1.0)
    alb = mix(paint, r.alb * 0.8, rust_m)
    nrm = blend_normals(scale_normal(g.nrm, 0.6), scale_normal(r.nrm, 0.8))
    rough = np.clip(0.45 + rust_m * 0.40 + (g.rough - g.rough.mean()) * 0.3, 0.1, 1.0)
    metal = np.clip(0.15 * (1.0 - rust_m), 0.0, 1.0)
    save_set(TEX_ENV, "tex_rusted_steel", alb, nrm, np.minimum(r.ao, g.ao), rough, metal)


def tex_ballast_track() -> None:
    """Granite ballast: rocky gravel scan greyed, brake-dust rust, oily centre strip (x≈0.5)."""
    s = 512
    gv = Scan("rocky_gravel", s)
    x = np.linspace(0.0, 1.0, s, dtype=np.float32)[None, :]
    l = gv.lum[..., None]
    grey = l * srgb_to_lin(np.array([0.95, 0.93, 0.90], np.float32)) * 1.25
    rusty = gv.alb * 0.9
    alb = mix(grey, rusty, np.clip(fbm(s, 3, 4, 241) * 0.8, 0.2, 0.6))
    oil = np.broadcast_to(np.exp(-((x - 0.5) / 0.16) ** 2), (s, s))
    alb *= (1.0 - oil * 0.6)[..., None]
    rough = np.clip(gv.rough - oil * 0.35, 0.2, 1.0)
    save_set(TEX_ENV, "tex_ballast_track", alb, scale_normal(gv.nrm, 1.3), gv.ao, rough, np.full((s, s), 0.02, np.float32))


def tex_gothic_stone() -> None:
    s = 512
    st = Scan("large_sandstone_blocks", s)
    alb = st.alb * srgb_to_lin(np.array([1.05, 0.98, 0.88], np.float32))
    soot = streaks(s, 251, 140, 14) * 0.45
    alb *= (1.0 - soot)[..., None]
    save_set(TEX_ENV, "tex_gothic_stone", alb, st.nrm, st.ao, np.clip(st.rough - soot * 0.1, 0, 1), np.zeros((s, s), np.float32))


def tex_mumbai_apartments() -> None:
    """16x16 floor/bay grid (64 px per bay) — same cell layout as v1 so building UVs keep working.
    Real plaster scans in faded pastels, chajja sunshades, black monsoon algae runs, aluminium frames,
    window grilles, AC units, curtains glowing in a few lit windows."""
    s = 1024
    cell = 64
    plasters = [
        recolor(Scan("worn_mossy_plasterwall", s).alb, (0.50, 0.49, 0.45), keep=0.4, radius=24, strength=1.0),
        recolor(Scan("red_plaster_weathered", s).alb, (0.52, 0.40, 0.36), keep=0.5, radius=24, strength=1.0),
        recolor(Scan("blue_plaster_weathered", s).alb, (0.42, 0.50, 0.50), keep=0.4, radius=24, strength=1.0),
        recolor(Scan("worn_plaster_wall", s).alb, (0.56, 0.52, 0.42), keep=0.4, radius=24, strength=1.0),
    ]
    nrm_src = Scan("worn_mossy_plasterwall", s).nrm
    yy, xx = np.meshgrid(np.arange(s), np.arange(s), indexing="ij")
    row, col = yy // cell, xx // cell
    ry, rx = yy % cell, xx % cell
    bld = (col // 4) % 4  # 4-bay wide buildings, each a different plaster
    alb = np.zeros((s, s, 3), np.float32)
    for i, p in enumerate(plasters):
        alb += p * (bld == i)[..., None]
    h_hash = ((row * 73856093) ^ (col * 19349663)) & 0xFF

    ledge = (ry < 6).astype(np.float32)
    chajja = ((ry >= 12) & (ry < 16) & (rx >= 8) & (rx <= 55)).astype(np.float32)
    shadow = ((ry >= 16) & (ry < 22) & (rx >= 8) & (rx <= 55)).astype(np.float32) * (1.0 - (ry - 16) / 6.0)
    frame = ((rx >= 12) & (rx <= 51) & (ry >= 18) & (ry <= 50)).astype(np.float32)
    win = ((rx >= 14) & (rx <= 49) & (ry >= 20) & (ry <= 48)).astype(np.float32)
    mullion = (win * ((np.abs(rx - 31.5) < 1.0) | (np.abs(ry - 34) < 0.8))).astype(np.float32)
    grille = (win * (((rx - 14) % 6 < 1) | ((ry - 20) % 9 < 1))).astype(np.float32) * (h_hash % 3 != 0)
    ac = ((h_hash % 5 == 1) & (rx >= 50) & (rx <= 62) & (ry >= 38) & (ry <= 50)).astype(np.float32)

    algae = streaks(s, 263, 120, 32) * 0.8
    under = np.clip(1.0 - (ry - 6) / 40.0, 0.0, 1.0) * (ry >= 6)  # runs start under every slab ledge
    black = srgb_to_lin(np.array([0.05, 0.06, 0.05], np.float32))
    alb = mix(alb, alb * 0.3 + black * 0.5, np.clip(algae * (0.4 + 0.6 * under), 0.0, 0.9))
    alb = mix(alb, alb * 1.08, ledge)
    alb *= (1.0 - shadow * 0.55)[..., None]
    alb = mix(alb, alb * 0.8, chajja)

    lit = h_hash > 200
    warm = lit & (h_hash > 222)
    cool = lit & (h_hash <= 222) & (h_hash > 206)
    tv = lit & (h_hash <= 206)
    curtain = 0.55 + 0.45 * np.sin(rx * 0.9 + (h_hash % 7)) * (h_hash % 2 == 0)
    falloff = np.clip(1.0 - np.abs(rx - 31.5) / 24.0, 0.35, 1.0) * np.clip(1.0 - np.abs(ry - 34) / 20.0, 0.4, 1.0)
    glass_dark = srgb_to_lin(np.array([0.03, 0.035, 0.045], np.float32))
    frame_c = srgb_to_lin(np.array([0.55, 0.56, 0.55], np.float32))
    ac_c = srgb_to_lin(np.array([0.62, 0.62, 0.58], np.float32))
    grille_c = srgb_to_lin(np.array([0.05, 0.05, 0.055], np.float32))

    emi_lin = np.zeros((s, s, 3), np.float32)
    for mask, c in ((warm, (1.0, 0.62, 0.26)), (cool, (0.70, 0.86, 0.95)), (tv, (0.35, 0.52, 0.95))):
        emi_lin += (mask * win * (1.0 - mullion) * (1.0 - grille))[..., None] * np.array(c, np.float32) * (curtain * falloff)[..., None]
    alb = mix(alb, frame_c, frame * (1.0 - win))
    alb = mix(alb, glass_dark + emi_lin * 0.5, win)
    alb = mix(alb, frame_c * 0.8, mullion)
    alb = mix(alb, grille_c, grille)
    alb = mix(alb, ac_c * (0.8 + 0.2 * np.sin(ry * 1.6))[..., None], ac)

    h = ledge * 0.6 + chajja * 0.8 - win * 0.6 + grille * 0.3 + ac * 0.7
    nrm = blend_normals(scale_normal(nrm_src, 0.8), height_normal(blur(h.astype(np.float32), 0.6), 3.0))
    ao = np.clip(1.0 - win * 0.4 - shadow * 0.45 - algae * 0.15, 0.0, 1.0)
    # matte painted grilles and dusty glass: metallic grilles glint like fairy lights under sodium lamps
    rough = np.clip(0.85 - win * (1.0 - grille) * 0.55 - algae * 0.1, 0.05, 1.0)
    metal = np.clip(frame * (1.0 - win) * 0.35, 0.0, 1.0)
    save_set(TEX_ENV, "tex_mumbai_apartments", alb, nrm, ao, rough, metal, lin_to_srgb(np.clip(emi_lin * 1.2, 0.0, 1.0)))


def tex_harbour_industrial() -> None:
    """2x2 container/shed panels (UV quadrants kept from v1) with vertical ribs, rust and hazard band."""
    s = 512
    sh = Scan("painted_metal_shutter", s, rot=1)  # ribs vertical
    rs = Scan("rusty_metal_sheet", s)
    r2 = Scan("rusty_metal_02", s)
    yy, xx = np.meshgrid(np.arange(s), np.arange(s), indexing="ij")
    qy, qx = (yy >= 256).astype(int), (xx >= 256).astype(int)
    pal = np.array([[[0.40, 0.14, 0.11], [0.13, 0.24, 0.33]], [[0.20, 0.29, 0.22], [0.42, 0.33, 0.14]]], np.float32)
    base = srgb_to_lin(pal[qy, qx]) * detail_ratio(sh.lum, 10, 1.0)[..., None] * detail_ratio(rs.lum, 20, 0.6)[..., None]
    hazard = ((yy % 256 > 224) & (((xx + yy) % 32) < 16)).astype(np.float32)
    base = mix(base, srgb_to_lin(np.array([0.74, 0.55, 0.08], np.float32)) * detail_ratio(rs.lum, 10, 0.8)[..., None], hazard * 0.9)
    rust_m = np.clip((r2.alb[..., 0] - r2.alb[..., 2] * 1.3 - 0.06) * 5.0, 0.0, 1.0) * np.clip((fbm(s, 3, 4, 271) - 0.55) * 3.0, 0.0, 1.0) * 0.75
    alb = mix(base, r2.alb * 0.7, rust_m)
    alb *= (1.0 - streaks(s, 272, 100, 24) * 0.35)[..., None]
    nrm = blend_normals(sh.nrm, scale_normal(rs.nrm, 0.5))
    rough = np.clip(0.5 + rust_m * 0.4 + (rs.rough - rs.rough.mean()) * 0.4, 0.1, 1.0)
    metal = np.clip(0.4 * (1.0 - rust_m) * (1.0 - hazard), 0.0, 1.0)
    save_set(TEX_ENV, "tex_harbour_industrial", alb, nrm, sh.ao, rough, metal)


def tex_ghats_rock_bark() -> None:
    """Wet Deccan basalt with monsoon moss (also used on trunks)."""
    s = 512
    r = Scan("mossy_rock", s)
    grey = _lum(r.alb)[..., None] * srgb_to_lin(np.array([0.55, 0.56, 0.55], np.float32))
    alb = mix(grey, r.alb * srgb_to_lin(np.array([0.55, 0.62, 0.45], np.float32)), 0.45)  # basalt, moss only in pockets
    rough = np.clip(r.rough * 0.75, 0.15, 1.0)  # rain-wet
    save_set(TEX_ENV, "tex_ghats_rock_bark", alb, scale_normal(r.nrm, 1.2), r.ao, rough, np.zeros((s, s), np.float32))


def tex_wood_tarp_concrete() -> None:
    """Uran half-built line: shuttered concrete (left half) + blue monsoon tarp (right half)."""
    s = 512
    c = Scan("concrete", s, tiles=2)
    d = Scan("denim_fabric", s, tiles=4)
    xx, yy = np.meshgrid(np.arange(s), np.arange(s))
    tarp_m = (xx >= 256).astype(np.float32)
    tie = ((((xx % 64) - 32) ** 2 + ((yy % 64) - 32) ** 2) < 9).astype(np.float32) * (1.0 - tarp_m)
    conc = c.alb * srgb_to_lin(np.array([0.95, 0.94, 0.90], np.float32)) * (1.0 - tie * 0.7)[..., None]
    fold = fbm(s, 4, 6, 292)
    tarp = srgb_to_lin(np.array([0.10, 0.26, 0.46], np.float32)) * (0.35 + 1.0 * fold ** 1.5)[..., None] * detail_ratio(d.lum, 6, 0.6)[..., None]
    tarp = mix(tarp, tarp * srgb_to_lin(np.array([0.7, 0.66, 0.6], np.float32)), np.clip((fbm(s, 3, 3, 294) - 0.5) * 3.0, 0.0, 1.0))  # sun-faded, muddy
    tarp *= (1.0 - streaks(s, 293, 60, 20) * 0.35)[..., None]
    alb = mix(conc, tarp, tarp_m)
    nrm = mix(blend_normals(c.nrm, height_normal(-tie, 3.0)), blend_normals(scale_normal(d.nrm, 0.6), height_normal(blur(fold, 2.0), 10.0)), tarp_m)
    rough = np.clip(c.rough * (1.0 - tarp_m) + (0.38 + fold * 0.15) * tarp_m, 0.1, 1.0)
    save_set(TEX_ENV, "tex_wood_tarp_concrete", alb, nrm, np.clip(c.ao * (1.0 - tarp_m) + tarp_m, 0, 1), rough, np.zeros((s, s), np.float32))


# ---------------------------------------------------------------------------
# CHARACTERS & PROPS (swatch atlases: 4x4 cells, same indices as v1)
# ---------------------------------------------------------------------------

def _swatch_atlas(folder: Path, name: str, swatch_src: dict[int, tuple[str, float, float, float]], default: tuple[str, float, float, float], base_fn) -> None:
    """base_fn() writes the v1 flat-colour atlas; each cell then gets real material detail.
    swatch_src[i] = (slug, detail_strength, roughness, metallic)."""
    base_fn()
    s = 512
    cellpx = s // 4
    base = srgb_to_lin(np.asarray(Image.open(folder / f"{name}_alb.png").convert("RGB"), np.float32) / 255.0)
    alb = np.zeros((s, s, 3), np.float32)
    nrm = np.zeros((s, s, 3), np.float32)
    rough = np.zeros((s, s), np.float32)
    metal = np.zeros((s, s), np.float32)
    ao = np.ones((s, s), np.float32)
    cache: dict[str, Scan] = {}
    for i in range(16):
        slug, strength, r, m = swatch_src.get(i, default)
        if slug not in cache:
            cache[slug] = Scan(slug, cellpx * 2)
        sc = cache[slug]
        r0, c0 = (i // 4) * cellpx, (i % 4) * cellpx
        sl = (slice(r0, r0 + cellpx), slice(c0, c0 + cellpx))
        mean_col = base[sl].reshape(-1, 3).mean(axis=0)
        det = detail_ratio(sc.lum, 10, strength)[:cellpx, :cellpx]
        alb[sl] = mean_col[None, None, :] * det[..., None]
        nrm[sl] = scale_normal(sc.nrm, strength)[:cellpx, :cellpx]
        rough[sl] = np.clip(r + (sc.rough[:cellpx, :cellpx] - sc.rough.mean()) * 0.3 * strength, 0.05, 1.0)
        metal[sl] = m
        ao[sl] = np.clip(sc.ao[:cellpx, :cellpx], 0.75, 1.0)
    save_set(folder, name, alb, nrm, ao, rough, metal)


def tex_chr_atlas() -> None:
    cloth = ("stretch_poplin", 0.9, 0.86, 0.0)
    _swatch_atlas(TEX_CHR, "tex_chr_atlas", {
        0: ("caban", 1.0, 0.92, 0.0),            # TC wool coat
        1: ("denim_fabric_04", 1.0, 0.88, 0.0),  # jeans / navy
        2: ("stretch_poplin", 0.9, 0.86, 0.0),   # khaki
        3: ("cotton_jersey", 1.0, 0.9, 0.0),     # maroon sweater
        4: ("rough_linen", 1.0, 0.88, 0.0),      # kurta
        5: ("stretch_poplin", 0.9, 0.84, 0.0),   # office shirt
        15: ("rough_linen", 0.9, 0.9, 0.0),      # lungi / white cotton
        6: ("white_plaster_02", 0.15, 0.55, 0.0), 7: ("white_plaster_02", 0.15, 0.55, 0.0),  # skin: almost smooth
        8: ("fabric_leather_02", 0.5, 0.6, 0.0),
        9: ("brown_leather", 1.0, 0.48, 0.0),
        10: ("metal_plate_02", 0.6, 0.30, 0.9),
        11: ("bark_brown_02", 0.35, 0.9, 0.0), 12: ("bark_brown_02", 0.35, 0.9, 0.0),  # short dog fur
        13: ("fabric_leather_02", 0.9, 0.35, 0.0),  # wet poncho
        14: ("white_plaster_02", 0.5, 0.34, 0.0),  # scuffed helmet
    }, cloth, layout.gen_chr_atlas)


def tex_props_atlas() -> None:
    _swatch_atlas(TEX_PROPS, "tex_props_atlas", {
        0: ("metal_plate_02", 0.5, 0.26, 0.92), 8: ("metal_plate_02", 0.6, 0.30, 0.9),
        1: ("white_plaster_02", 0.1, 0.12, 0.0), 2: ("white_plaster_02", 0.1, 0.10, 0.0),
        3: ("white_plaster_02", 0.6, 0.75, 0.0), 4: ("rocky_gravel", 0.5, 0.7, 0.0), 5: ("white_plaster_02", 0.3, 0.45, 0.0),
        6: ("decrepit_wallpaper", 0.8, 0.88, 0.0), 14: ("decrepit_wallpaper", 0.6, 0.80, 0.0),
        7: ("fabric_leather_02", 0.4, 0.38, 0.0), 11: ("fabric_leather_02", 0.4, 0.40, 0.0),
        9: ("denim_fabric", 1.0, 0.85, 0.0), 10: ("brown_leather", 1.0, 0.5, 0.0),
        12: ("decrepit_wallpaper", 0.9, 0.85, 0.0), 13: ("white_plaster_02", 0.3, 0.4, 0.0), 15: ("white_plaster_02", 0.05, 0.3, 0.0),
    }, ("white_plaster_02", 0.3, 0.6, 0.0), layout.gen_props_atlas)


ALL = (
    tex_coach_enamel, tex_coach_treadplate, tex_coach_teak, tex_coach_ceiling, tex_coach_ext_body, tex_coach_ads_atlas,
    tex_station_platform, tex_platform_slab, tex_station_wall, tex_corrugated_iron, tex_rusted_steel, tex_ballast_track,
    tex_gothic_stone, tex_mumbai_apartments, tex_harbour_industrial, tex_ghats_rock_bark, tex_wood_tarp_concrete,
    tex_chr_atlas, tex_props_atlas,
)


def main(only: list[str] | None = None) -> None:
    fetch_sources()
    for fn in ALL:
        if only and fn.__name__ not in only:
            continue
        fn()


if __name__ == "__main__":
    main(sys.argv[1:] or None)
