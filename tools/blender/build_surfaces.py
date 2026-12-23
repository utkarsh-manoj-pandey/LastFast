"""Composite clean, real-world coach & station surfaces from CC0 photo scans (fetch_surfaces.py).

Writes assets/textures/surf/surf_<name>_{alb,nrm,orm}.png (tileable) plus Godot .import files that
request VRAM compression. Every surface is a scan re-coloured to a measured paint colour with
restrained, physically placed wear (scuffs, dust, finger grease) instead of all-over grunge.

Usage: python3 tools/blender/build_surfaces.py [name ...]
"""
from __future__ import annotations

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent.parent
PH = ROOT / "source_assets/textures_src/polyhaven"
ACG = ROOT / "source_assets/textures_src/ambientcg"
OUT = ROOT / "assets/textures/surf"
N = 1024


def _img(path: Path, size: int = N, grey: bool = False) -> np.ndarray:
    im = Image.open(path).convert("L" if grey else "RGB")
    if im.size != (size, size):
        side = min(im.size)
        im = im.crop((0, 0, side, side)).resize((size, size), Image.LANCZOS)
    return np.asarray(im, dtype=np.float32) / 255.0


def ph(name: str, kind: str, size: int = N, grey: bool = False) -> np.ndarray:
    return _img(PH / f"{name}_{kind}.jpg", size, grey)


def acg(name: str, kind: str, size: int = N, grey: bool = False) -> np.ndarray:
    return _img(ACG / f"{name}_{kind}.jpg", size, grey)


def noise(seed: int, beta: float, size: int = N, stretch: tuple[float, float] = (1.0, 1.0)) -> np.ndarray:
    """Tileable 1/f^beta noise in 0..1 (FFT is periodic, so the seam is exact). stretch >1 elongates x / y."""
    rng = np.random.default_rng(seed)
    fy = np.fft.fftfreq(size)[:, None] * size * stretch[1]
    fx = np.fft.rfftfreq(size)[None, :] * size * stretch[0]
    f = np.sqrt(fx * fx + fy * fy)
    f[0, 0] = 1.0
    spec = np.fft.rfft2(rng.standard_normal((size, size))) / f ** (beta * 0.5 + 0.5)
    spec[0, 0] = 0.0
    n = np.fft.irfft2(spec, s=(size, size))
    lo, hi = np.percentile(n, (1, 99))
    return np.clip((n - lo) / (hi - lo), 0.0, 1.0).astype(np.float32)


def blur(a: np.ndarray, sigma: float) -> np.ndarray:
    """Periodic gaussian blur through the FFT."""
    h, w = a.shape[:2]
    fy, fx = np.fft.fftfreq(h)[:, None], np.fft.rfftfreq(w)[None, :]
    k = np.exp(-2.0 * (np.pi * sigma) ** 2 * (fx * fx + fy * fy))
    if a.ndim == 2:
        return np.fft.irfft2(np.fft.rfft2(a) * k, s=(h, w)).astype(np.float32)
    return np.stack([blur(a[..., i], sigma) for i in range(a.shape[2])], axis=-1)


def detail(rgb: np.ndarray, sigma: float = 40.0, gain: float = 1.0) -> np.ndarray:
    """High-pass luminance of a scan, centred on 1 (photographic grain without the scan's own colour)."""
    lum = rgb.mean(axis=2) if rgb.ndim == 3 else rgb
    d = lum / np.maximum(blur(lum, sigma), 1e-3)
    return np.clip(1.0 + (d - 1.0) * gain, 0.2, 2.0)


def smooth(a: np.ndarray, lo: float, hi: float) -> np.ndarray:
    t = np.clip((a - lo) / (hi - lo), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def col(rgb: tuple[int, int, int]) -> np.ndarray:
    return np.array(rgb, dtype=np.float32) / 255.0


def paint(c: tuple[int, int, int], d: np.ndarray) -> np.ndarray:
    return col(c)[None, None, :] * d[..., None]


def mix(a: np.ndarray, b, m: np.ndarray) -> np.ndarray:
    m3 = m[..., None] if a.ndim == 3 else m
    return a * (1.0 - m3) + np.asarray(b, dtype=np.float32) * m3


def nrm_scale(n: np.ndarray, k: float) -> np.ndarray:
    v = n * 2.0 - 1.0
    v[..., :2] *= k
    v /= np.linalg.norm(v, axis=2, keepdims=True)
    return v * 0.5 + 0.5


def nrm_from_height(h: np.ndarray, k: float) -> np.ndarray:
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * k
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * k
    v = np.stack([-dx, dy, np.ones_like(h)], axis=-1)
    v /= np.linalg.norm(v, axis=2, keepdims=True)
    return v * 0.5 + 0.5


def nrm_add(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    va, vb = a * 2.0 - 1.0, b * 2.0 - 1.0
    v = np.stack([va[..., 0] + vb[..., 0], va[..., 1] + vb[..., 1], va[..., 2] * vb[..., 2]], axis=-1)
    v /= np.linalg.norm(v, axis=2, keepdims=True)
    return v * 0.5 + 0.5


FLAT = np.full((N, N, 3), (0.5, 0.5, 1.0), dtype=np.float32)
ONE = np.ones((N, N), dtype=np.float32)


# --- coach -----------------------------------------------------------------------------------

def frp(c: tuple[int, int, int], seed: int):
    """Gel-coated fibreglass wall panel: near-flat colour, orange-peel, faint wipe marks and dust."""
    n = nrm_scale(acg("PaintedPlaster017", "NormalGL"), 0.22)
    wipes = noise(seed, 2.2, stretch=(0.35, 1.0))
    dust = smooth(noise(seed + 1, 2.6), 0.55, 1.0)
    d = detail(acg("PaintedPlaster017", "Color"), 30, 0.5) * (0.975 + 0.05 * wipes)
    alb = mix(paint(c, d), col((150, 138, 116)), dust * 0.10)
    scr = acg("Scratches004", "Opacity", grey=True)
    alb = mix(alb, col((120, 112, 98)), np.clip(scr, 0, 1) * 0.10)
    rough = 0.34 + 0.16 * wipes + 0.14 * dust
    return alb, n, ONE, rough, ONE * 0.0


def ceiling():
    d = detail(ph("beige_wall_001", "diff"), 40, 0.5)
    soot = smooth(noise(21, 2.8), 0.5, 1.0)
    alb = mix(paint((224, 223, 216), d), col((140, 132, 118)), soot * 0.16)
    return alb, nrm_scale(ph("beige_wall_001", "nor"), 0.35), ONE, 0.48 + 0.12 * soot, ONE * 0.0


def floor_pvc():
    """Speckled grey marine PVC with a trodden, slightly shiny look and black heel scuffs."""
    t = acg("Terrazzo005", "Color").mean(axis=2)
    fleck = np.roll(np.tile(_down(t, 2), (2, 2)), 37, axis=0)
    base = paint((92, 95, 94), 0.86 + 0.26 * fleck)
    grit = noise(31, 1.6)
    scuff = smooth(noise(32, 1.9, stretch=(1.0, 0.18)), 0.80, 1.0)
    alb = mix(base, col((50, 46, 41)), smooth(grit, 0.45, 1.0) * 0.32)
    alb = mix(alb, col((28, 27, 26)), scuff * 0.45)
    rough = 0.40 + 0.22 * grit + 0.10 * scuff
    return alb, nrm_scale(acg("Rubber004", "NormalGL"), 0.35), ONE, rough, ONE * 0.0


def _down(a: np.ndarray, k: int) -> np.ndarray:
    h, w = a.shape
    return a.reshape(h // k, k, w // k, k).mean(axis=(1, 3))


def chequer():
    c, ao = acg("DiamondPlate008C", "Color"), acg("DiamondPlate008C", "AmbientOcclusion", grey=True)
    h = acg("DiamondPlate008C", "Displacement", grey=True)
    worn = smooth(h, 0.45, 0.8)
    dirt = smooth(noise(41, 2.0), 0.35, 1.0) * (1.0 - worn)
    alb = mix(c * 1.25, col((62, 54, 45)), dirt * 0.6)
    rough = np.clip(acg("DiamondPlate008C", "Roughness", grey=True) + 0.18 * dirt - 0.12 * worn, 0.2, 0.95)
    return alb, acg("DiamondPlate008C", "NormalGL"), ao, rough, 0.85 - 0.6 * dirt


def seat_ply():
    """Lacquered moulded plywood, honey brown; lacquer polished by a million commuters."""
    p = ph("plywood", "diff")
    p = p / p.mean(axis=(0, 1), keepdims=True)
    polish = noise(51, 2.6)
    alb = col((152, 101, 58))[None, None, :] * np.clip(p, 0.4, 1.7) ** 1.15
    scr = np.clip(acg("Scratches004", "Opacity", grey=True), 0, 1)
    alb = mix(alb, col((196, 152, 104)), scr * 0.22)
    alb = mix(alb, col((58, 38, 24)), smooth(polish, 0.72, 1.0) * 0.22)
    rough = 0.27 + 0.20 * polish + 0.18 * scr
    return alb, nrm_scale(ph("plywood", "nor"), 0.45), ONE, rough, ONE * 0.0


def steel():
    c = acg("Metal009", "Color")
    smudge = smooth(noise(61, 2.2), 0.45, 1.0)
    alb = c / c.mean() * 0.66 * np.array([1.0, 1.0, 0.985], dtype=np.float32)
    rough = np.clip(acg("Metal009", "Roughness", grey=True) * 0.55 + 0.12 + 0.16 * smudge, 0.16, 0.7)
    return alb, nrm_scale(acg("Metal009", "NormalGL"), 0.5), ONE, rough, ONE


def painted_steel(c: tuple[int, int, int], seed: int, chips: float = 0.12, rust: float = 0.5):
    """Brush-painted steel: soft gloss paint, chips down to rusty primer at worn spots."""
    d = detail(ph("beige_wall_001", "diff"), 60, 0.6)
    m = noise(seed, 1.7)
    fine = noise(seed + 1, 1.0)
    chip = smooth(m * 0.75 + fine * 0.25, 1.0 - chips, 1.0 - chips * 0.7)
    grime = noise(seed + 2, 2.4)
    alb = paint(c, d * (0.92 + 0.12 * grime))
    r = ph("rusty_metal_02", "diff")
    alb = alb * (1 - chip[..., None]) + (r * rust + col((74, 66, 58)) * (1 - rust)) * chip[..., None]
    n = nrm_add(nrm_scale(ph("beige_wall_001", "nor"), 0.3), nrm_from_height(1.0 - blur(chip, 1.2), 1.6))
    return alb, n, 1.0 - 0.25 * chip, 0.42 + 0.16 * grime + 0.30 * chip, ONE * 0.0


def rubber():
    c = acg("Rubber004", "Color")
    dust = noise(71, 2.2)
    return mix(c * 0.75, col((92, 88, 80)), dust * 0.16), nrm_scale(acg("Rubber004", "NormalGL"), 0.6), ONE, 0.72 + 0.16 * dust, ONE * 0.0


def body_paint():
    """Neutral-grey coach body paint, tinted per livery band; vertical rain streaks and brake dust."""
    d = detail(ph("blue_metal_plate", "diff"), 50, 0.25)
    streak = noise(81, 2.0, stretch=(0.05, 1.0))
    dust = noise(82, 2.6)
    alb = paint((226, 226, 226), d * (0.90 + 0.12 * streak))
    alb = mix(alb, col((116, 96, 76)), smooth(dust, 0.45, 1.0) * 0.22 + smooth(streak, 0.75, 1.0) * 0.10)
    return alb, nrm_scale(acg("Metal012", "NormalGL"), 0.4), ONE, 0.30 + 0.24 * dust, ONE * 0.0


# --- station ---------------------------------------------------------------------------------

def pf_granite():
    """Flame-finished grey granite pavers, damp in places. The puddles come from the shader (`wet` in
    data/materials.json), so they never repeat with the tile."""
    g = ph("granite_tile", "diff")
    fleck = detail(acg("Granite001A", "Color"), 20, 0.55)
    grime = noise(91, 2.2)
    wet = smooth(noise(92, 2.8), 0.50, 0.85) * 0.30
    alb = g / g.mean() * 0.40 * fleck[..., None] * (0.80 + 0.32 * grime)[..., None] * np.array([1.02, 1.0, 0.95], dtype=np.float32)
    pan = smooth(noise(93, 1.2, stretch=(1, 1)), 0.985, 1.0)
    alb = mix(alb, col((104, 26, 18)), pan * 0.55)
    alb *= (1.0 - 0.34 * wet)[..., None]
    rough = np.clip(ph("granite_tile", "arm")[..., 1] * 0.55 + 0.34 - 0.52 * wet, 0.06, 0.95)
    n = nrm_scale(ph("granite_tile", "nor"), 0.9)
    n = n * (1 - 0.75 * wet[..., None]) + FLAT * 0.75 * wet[..., None]
    return alb, n, ph("granite_tile", "arm")[..., 0], rough, ONE * 0.0


def pf_tactile():
    """Yellow tactile paving: 300 mm tiles with raised blister domes (8×8 per 1024 px = 2 tiles)."""
    y, x = np.mgrid[0:N, 0:N].astype(np.float32)
    cell = N / 12.0
    dx, dy = (x % cell) - cell / 2, (y % cell) - cell / 2
    r = np.sqrt(dx * dx + dy * dy) / cell
    dome = 1.0 - smooth(r, 0.20, 0.33)
    grout = np.minimum(np.minimum(x % (N / 2), N / 2 - x % (N / 2)), np.minimum(y % (N / 2), N / 2 - y % (N / 2)))
    grout = 1.0 - smooth(grout, 1.5, 5.0)
    d = detail(acg("Concrete034", "Color"), 40, 0.9)
    wear, grime = noise(101, 1.6), noise(102, 2.2)
    alb = paint((205, 158, 38), d * (0.86 + 0.18 * wear))
    alb = mix(alb, col((96, 84, 62)), np.clip(smooth(grime, 0.35, 1.0) * 0.50 * (1 - 0.6 * dome) + grout * 0.7, 0, 1))
    alb = mix(alb, col((150, 138, 112)), dome * smooth(wear, 0.55, 1.0) * 0.55)
    h = dome * 6.0 - grout * 4.0
    n = nrm_add(nrm_from_height(blur(h, 1.0), 0.55), nrm_scale(acg("Concrete034", "NormalGL"), 0.5))
    return alb, n, 1.0 - 0.4 * grout, 0.55 + 0.25 * grime, ONE * 0.0


def concrete(c: tuple[int, int, int], seed: int, stain: float):
    d = detail(acg("Concrete034", "Color"), 90, 1.0)
    st = noise(seed, 2.0, stretch=(0.12, 1.0))
    alb = mix(paint(c, d), col((58, 52, 42)), smooth(st, 0.55, 1.0) * stain)
    return alb, nrm_scale(acg("Concrete034", "NormalGL"), 1.0), ONE, 0.70 + 0.18 * st, ONE * 0.0


def plaster(c: tuple[int, int, int], seed: int):
    """Painted station plaster: distemper colour, monsoon streaks, a few bald patches."""
    s = ph("painted_plaster_wall", "diff")
    st = noise(seed, 2.0, stretch=(0.10, 1.0))
    bald = smooth(noise(seed + 1, 2.1), 0.86, 0.90)
    alb = paint(c, detail(s, 90, 0.9))
    alb = mix(alb, col((74, 68, 54)), smooth(st, 0.5, 1.0) * 0.38)
    alb = mix(alb, ph("grey_plaster_03", "diff") * 0.9, bald)
    n = nrm_add(ph("painted_plaster_wall", "nor"), nrm_from_height(blur(1.0 - bald, 1.0), 2.0))
    return alb, n, ONE, 0.74 + 0.14 * st, ONE * 0.0


def tiles_white():
    a = ph("long_white_tiles", "diff")
    g = noise(121, 2.2, stretch=(0.3, 1.0))
    alb = mix(np.clip(a * 1.02, 0, 1), col((112, 96, 70)), smooth(g, 0.55, 1.0) * 0.32)
    arm = ph("long_white_tiles", "arm")
    return alb, ph("long_white_tiles", "nor"), arm[..., 0], np.clip(arm[..., 1] * 0.8 + 0.2 * smooth(g, 0.5, 1), 0.08, 1), ONE * 0.0


def roof_sheet():
    a, arm = ph("corrugated_iron_02", "diff"), ph("corrugated_iron_02", "arm")
    r = smooth(noise(131, 2.0, stretch=(0.25, 1.0)), 0.62, 0.95)
    alb = mix(a / a.mean() * 0.34 * np.array([0.93, 1.0, 1.0], dtype=np.float32), ph("rusty_metal_02", "diff"), r * 0.7)
    return alb, ph("corrugated_iron_02", "nor"), arm[..., 0], np.clip(0.5 + 0.35 * r, 0, 1), (1 - r) * 0.25


def ballast():
    """Grey basalt with brake-dust rust: the scan is red laterite, so only a third of its hue is kept."""
    a = ph("rocky_gravel", "diff")
    grey = a.mean(axis=2, keepdims=True)
    alb = (grey / grey.mean() * 0.68 + a / a.mean() * 0.32) * 0.21 * np.array([1.04, 0.99, 0.92], dtype=np.float32)
    return alb, ph("rocky_gravel", "nor"), ph("rocky_gravel", "arm")[..., 0], ph("rocky_gravel", "arm")[..., 1], ONE * 0.0


def brick():
    a, arm = ph("brick_wall_09", "diff"), ph("brick_wall_09", "arm")
    st = noise(141, 2.0, stretch=(0.12, 1.0))
    return mix(a * 0.72, col((40, 36, 30)), smooth(st, 0.45, 1.0) * 0.5), ph("brick_wall_09", "nor"), arm[..., 0], arm[..., 1], ONE * 0.0


SURFACES = {
    "wall_cream": (lambda: frp((221, 214, 192), 11), 1024),
    "dado_green": (lambda: frp((124, 148, 138), 13), 1024),
    "ceiling": (ceiling, 512),
    "floor_pvc": (floor_pvc, 1024),
    "chequer": (chequer, 1024),
    "seat_ply": (seat_ply, 1024),
    "steel": (steel, 512),
    "paint_grey": (lambda: painted_steel((112, 118, 118), 151), 512),
    "paint_yellow": (lambda: painted_steel((206, 156, 34), 161, 0.34, 0.25), 512),
    "paint_red": (lambda: painted_steel((158, 26, 20), 171, 0.08), 512),
    "paint_green": (lambda: painted_steel((58, 92, 82), 181, 0.16, 0.8), 1024),
    "rubber": (rubber, 512),
    "body_paint": (body_paint, 1024),
    "pf_granite": (pf_granite, 1024),
    "pf_tactile": (pf_tactile, 1024),
    "concrete": (lambda: concrete((150, 146, 136), 191, 0.45), 1024),
    "coping": (lambda: concrete((196, 192, 180), 201, 0.35), 512),
    "plaster_cream": (lambda: plaster((204, 186, 146), 211), 1024),
    "plaster_maroon": (lambda: plaster((112, 48, 38), 221), 512),
    "tiles_white": (tiles_white, 1024),
    "roof_sheet": (roof_sheet, 1024),
    "ballast": (ballast, 1024),
    "brick": (brick, 1024),
}

IMPORT = """[remap]

importer="texture"
type="CompressedTexture2D"

[params]

compress/mode=2
compress/high_quality=false
compress/normal_map={nm}
mipmaps/generate=true
detect_3d/compress_to=0
"""


def save(name: str, suffix: str, a: np.ndarray, size: int) -> None:
    im = Image.fromarray((np.clip(a, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8))
    if size != N:
        im = im.resize((size, size), Image.LANCZOS)
    p = OUT / f"surf_{name}_{suffix}.png"
    im.save(p, optimize=True)
    imp = p.with_name(p.name + ".import")
    if not imp.exists():
        imp.write_text(IMPORT.format(nm=1 if suffix == "nrm" else 0))


def build(name: str) -> str:
    fn, size = SURFACES[name]
    alb, nrm, ao, rough, metal = fn()
    save(name, "alb", alb, size)
    save(name, "nrm", nrm, size)
    save(name, "orm", np.stack([np.broadcast_to(ao, (N, N)), np.broadcast_to(rough, (N, N)), np.broadcast_to(metal, (N, N))], axis=-1), size)
    return name


def wet_map() -> None:
    """Where rain water gathers: two octaves of tiling noise, read twice at unrelated scales."""
    a = noise(977, 2.6)
    lo, hi = np.percentile(a, 1), np.percentile(a, 99)
    im = Image.fromarray((np.clip((a - lo) / (hi - lo), 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8)).resize((512, 512), Image.LANCZOS)
    im.save(OUT / "surf_wet_mask.png", optimize=True)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    wet_map()
    names = sys.argv[1:] or list(SURFACES)
    with ProcessPoolExecutor(6) as ex:
        print(" ".join(ex.map(build, names)))
