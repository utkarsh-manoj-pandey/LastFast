"""Render the building fronts of the city outside: 64 window bays, modelled for real (grilles, sun
shades, washing, coolers, shutters, chawl galleries) and photographed head-on into two atlases:
  tex_facades_alb.png   daylight colour with the shade of every ledge
  tex_facades_emi.png   what shines at night: rooms behind curtains, tubes in a gallery, a late shop
  blender -b --factory-startup -P tools/blender/build_facades.py -- [size]
"""
from __future__ import annotations

import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy

from facade_layout import BAY_M, CELLS, ROWS
from lf_common import ROOT, _enable_gpu_cycles, reset_scene
from lf_geo import bent_tube, box, cyl, tube
from lf_mats import SPECS, Kit

B = BAY_M
OUT = ROOT / "assets/textures/env"
PAINTS = {"flat": (0.52, 0.47, 0.40), "flat_old": (0.40, 0.43, 0.41), "chawl": (0.42, 0.47, 0.41), "tower": (0.55, 0.54, 0.52)}
CLOTH = ((0.30, 0.06, 0.05), (0.06, 0.11, 0.21), (0.44, 0.42, 0.37), (0.34, 0.23, 0.07), (0.07, 0.17, 0.12), (0.28, 0.14, 0.18))
GLOW = {"warm": (1.0, 0.62, 0.28), "tube": (0.80, 1.0, 0.92), "tv": (0.30, 0.50, 1.0), "bulb": (1.0, 0.50, 0.18)}


def _colour(name: str, rgb, rough: float = 0.7, emission: float = 0.0) -> str:
    """Registers a plain paint so Kit can use it by name."""
    if name not in SPECS:
        SPECS[name] = {"color": list(rgb), "rough": rough, "uv": 0.5}
        if emission > 0.0:
            SPECS[name].update(emission=list(rgb), emission_energy=emission)
    return name


def _tinted(name: str, tex: str, tint, uv: float = 0.35, nrm: float = 1.0) -> str:
    SPECS.setdefault(name, {"tex": tex, "tint": list(tint), "uv": uv, "nrm": nrm})
    return name


class Bay:
    """One 3 × 3 m cell; local x 0…3 right, z 0…3 up, y towards the camera is negative."""

    def __init__(self, k: Kit, row: int, col: int, rng: random.Random) -> None:
        self.k, self.rng, self.lit = k, rng, col >= CELLS // 2
        self.col = col
        self.ox, self.oz = col * B, (CELLS - 1 - row) * B

    def b(self, m: str, x0, x1, z0, z1, y0, y1, bevel: float = 0.0) -> None:
        o = 0.0012   # keep off the neighbour's cell
        x0, x1 = max(x0, o), min(x1, B - o)
        z0, z1 = max(z0, o), min(z1, B - o)
        box(self.k.bm(m), (self.ox + x0, y0, self.oz + z0), (self.ox + x1, y1, self.oz + z1), bevel)

    def t(self, m: str, pts, r: float, segs: int = 5) -> None:
        tube(self.k.bm(m), [(self.ox + x, y, self.oz + z) for x, y, z in pts], r, segs)

    def wall_with_hole(self, m: str, x0, x1, z0, z1, thick: float = 0.22) -> None:
        self.b(m, 0, x0, 0, B, 0, thick)
        self.b(m, x1, B, 0, B, 0, thick)
        self.b(m, x0, x1, 0, z0, 0, thick)
        self.b(m, x0, x1, z1, B, 0, thick)

    def room(self, x0, x1, z0, z1, depth: float, glow: str, power: float) -> None:
        """A shallow room behind the opening: wall, ceiling, and a lamp when someone is awake."""
        wall = _colour(f"rm{self.rng.randrange(4)}", self.rng.choice([(0.55, 0.60, 0.50), (0.60, 0.48, 0.38), (0.42, 0.52, 0.60), (0.62, 0.60, 0.52)]))
        self.b(wall, x0 - 0.1, x1 + 0.1, z0 - 0.1, z1 + 0.1, depth, depth + 0.03)
        for a, c in ((x0 - 0.12, x0 - 0.10), (x1 + 0.10, x1 + 0.12)):
            self.b(wall, a, c, z0 - 0.1, z1 + 0.1, 0.22, depth)
        self.b(wall, x0 - 0.1, x1 + 0.1, z1 + 0.10, z1 + 0.12, 0.22, depth)
        if self.lit:
            lamp = _colour(f"glow_{glow}", GLOW[glow], 0.5, 1.0)
            cx = self.rng.uniform(x0 + 0.2, x1 - 0.2)
            if glow == "tube":
                self.b(lamp, max(x0, cx - 0.5), min(x1, cx + 0.5), z1 - 0.06, z1 - 0.02, depth - 0.06, depth - 0.02)
            d = bpy.data.lights.new("room", "POINT")
            d.color, d.energy, d.shadow_soft_size = GLOW[glow], power, 0.12
            o = bpy.data.objects.new("room", d)
            o.location = (self.ox + cx, depth * 0.6, self.oz + z1 - 0.25)
            bpy.context.scene.collection.objects.link(o)
        # something that says people live here
        shelf = _colour("shelf", (0.20, 0.12, 0.07))
        sx = self.rng.uniform(x0, x1 - 0.5)
        self.b(shelf, sx, sx + self.rng.uniform(0.4, 0.8), z0 - 0.1, z0 + self.rng.uniform(0.3, 1.1), depth - 0.3, depth)

    def curtain(self, x0, x1, z0, z1, share: float) -> None:
        cloth = self.rng.choice(CLOTH)
        m = _colour(f"cur{CLOTH.index(cloth)}", cloth, 0.9)
        n = 7
        for side in (0, 1):
            w = (x1 - x0) * share * self.rng.uniform(0.6, 1.0)
            a = x0 if side == 0 else x1 - w
            for i in range(n):
                xa = a + w * i / n
                self.b(m, xa, xa + w / n * 0.86, z0, z1, 0.27 + 0.03 * (i % 2), 0.29 + 0.03 * (i % 2))

    def window(self, x0, x1, z0, z1, frame: str, sliding: int = 2) -> None:
        glass = _colour("pane", (0.06, 0.08, 0.09), 0.08)
        for i in range(sliding):
            a, c = x0 + (x1 - x0) * i / sliding, x0 + (x1 - x0) * (i + 1) / sliding
            for p, q, r, s in ((a, a + 0.045, z0, z1), (c - 0.045, c, z0, z1), (a, c, z0, z0 + 0.045), (a, c, z1 - 0.045, z1)):
                self.b(frame, p, q, r, s, 0.12 + 0.03 * (i % 2), 0.15 + 0.03 * (i % 2))
        if not self.lit:
            self.b(glass, x0, x1, z0, z1, 0.16, 0.165)

    def grille(self, x0, x1, z0, z1, out: float, m: str = "m_truss") -> None:
        """The box grille every Mumbai flat bolts outside its windows."""
        n = int((x1 - x0) / 0.115)
        for i in range(n + 1):
            x = x0 + (x1 - x0) * i / n
            self.t(m, [(x, 0.0, z1), (x, -out, z1), (x, -out, z0), (x, 0.0, z0)], 0.0075, 4)
        for z in (z0, z0 + (z1 - z0) * 0.5, z1):
            self.t(m, [(x0, 0.0, z), (x0, -out, z), (x1, -out, z), (x1, 0.0, z)], 0.010, 4)
        self.b("m_grey", x0, x1, z0 - 0.01, z0 + 0.012, -out, 0.0)

    def washing(self, x0, x1, z: float, y: float) -> None:
        self.t("m_dark", [(x0, y, z), ((x0 + x1) / 2, y, z - 0.05), (x1, y, z)], 0.004, 4)
        x = x0 + 0.05
        while x < x1 - 0.25:
            w, h = self.rng.uniform(0.18, 0.42), self.rng.uniform(0.35, 0.80)
            c = self.rng.randrange(len(CLOTH))
            self.b(_colour(f"cur{c}", CLOTH[c], 0.9), x, min(x + w, x1), z - 0.04 - h, z - 0.03, y - 0.012, y)
            x += w + self.rng.uniform(0.02, 0.10)

    def cooler(self, x: float, z: float) -> None:
        self.b("m_paper", x, x + 0.78, z, z + 0.52, -0.34, -0.02, 0.01)
        cyl(self.k.bm("m_dark"), 0.20, 0.012, (self.ox + x + 0.30, -0.346, self.oz + z + 0.26), "Y", 20)
        for i in range(7):
            self.b("m_grey", x + 0.10, x + 0.50, z + 0.08 + i * 0.055, z + 0.088 + i * 0.055, -0.358, -0.350)
        for s in (0.08, 0.66):
            self.t("m_truss", [(x + s, 0.0, z - 0.30), (x + s, -0.32, z - 0.01), (x + s, 0.0, z - 0.01)], 0.012, 4)

    def pipes(self, x: float) -> None:
        self.t("m_paper" if self.rng.random() < 0.5 else "m_grey", [(x, -0.07, 0.0), (x, -0.07, B)], 0.055, 8)
        for z in (0.7, 2.2):
            self.b("m_grey", x - 0.07, x + 0.07, z, z + 0.05, -0.13, 0.0)


# --- the eight kinds ----------------------------------------------------------------------------

def flat(b: Bay, kind: str) -> None:
    r = b.rng
    tint = PAINTS[kind]
    v = r.uniform(0.85, 1.12)
    old = kind == "flat_old"
    wall = _tinted(f"pl_{kind}", "plaster_cream" if not old else "concrete", [c * 1.9 * (1.0 if not old else 1.1) for c in tint])
    x0, x1, z0, z1 = 0.55, 0.55 + r.choice((1.5, 1.8, 1.9)), 0.95, 2.25
    b.wall_with_hole(wall, x0, x1, z0, z1)
    glow = r.choice(("warm", "tube", "tube", "tv")) if b.col != CELLS - 1 else "warm"
    b.room(x0, x1, z0, z1, 1.6, glow, {"warm": 42, "tube": 60, "tv": 26}[glow] * v)
    b.window(x0, x1, z0, z1, "m_paper" if not old else "m_stallgreen", r.choice((2, 3)))
    b.curtain(x0, x1, z0, z1, r.uniform(0.12, 0.48))
    b.b(wall, x0 - 0.18, x1 + 0.18, z1 + 0.06, z1 + 0.14, -0.48, 0.0)                         # chajja
    b.b(wall, 0, B, B - 0.14, B, -0.03, 0.0)
    if b.col % 4 != 0:
        b.grille(x0 - 0.06, x1 + 0.06, z0 - 0.10, z1 + 0.02, 0.38 if b.col % 2 else 0.07)
        if b.col % 2:
            for i in range(r.randrange(1, 4)):                                                   # tulsi and plastic pots
                px = r.uniform(x0, x1 - 0.2)
                cyl(b.k.bm("m_columnbase"), 0.07, 0.15, (b.ox + px, -0.22, b.oz + z0 - 0.01), segs=10, r_top=0.09)
                cyl(b.k.bm("m_stallgreen"), 0.12, 0.22, (b.ox + px, -0.22, b.oz + z0 + 0.17), segs=7, r_top=0.03)
    if b.col % 3 == 1:
        b.cooler(min(x1 + 0.05, B - 0.82), 0.30)
    if b.col % 4 == 2:
        b.washing(x0 - 0.05, x1 + 0.05, z0 - 0.16, -0.42)
    b.pipes(0.22)


def chawl(b: Bay, _kind: str) -> None:
    """Gallery access: teak posts and railing, doors on the corridor, one tube for everybody."""
    r = b.rng
    wall = _tinted("pl_chawl", "plaster_cream", [c * 1.7 for c in PAINTS["chawl"]])
    back = 1.35
    b.b(wall, 0, B, 0, B, back, back + 0.05)
    b.b("m_concrete", 0, B, 0.0, 0.20, 0.0, back)
    b.b("m_concrete", 0, B, B - 0.10, B, 0.0, back)
    wood = _tinted("teak", "seat_ply", (0.40, 0.28, 0.20), 0.6)
    b.b("m_stallgreen" if b.col % 2 else wood, 0.35, 1.20, 0.20, 2.25, back - 0.04, back)          # door
    warm = _colour("glow_warm", GLOW["warm"], 0.5, 1.0)
    dark = "m_dark"
    b.b(warm if b.lit and b.col % 2 else dark, 1.60, 2.50, 1.05, 2.10, back - 0.02, back - 0.01)
    for i in range(7):
        x = 1.63 + i * 0.14
        b.t("m_truss", [(x, back - 0.04, 1.05), (x, back - 0.04, 2.10)], 0.008, 4)
    for x in (0.0, B):
        b.b(wood, x - 0.07, x + 0.07, 0.2, B, -0.02, 0.12)
    b.b(wood, 0, B, 1.12, 1.19, -0.02, 0.07)
    b.b(wood, 0, B, 0.27, 0.33, 0.0, 0.05)
    for i in range(15):
        x = 0.1 + i * 0.2
        b.b(wood, x, x + 0.035, 0.33, 1.12, 0.01, 0.045)
    b.b(wood, 0, B, B - 0.36, B - 0.10, -0.01, 0.05)
    if b.col % 2 == 0 or b.col == 5:
        b.washing(0.15, 2.85, 2.42, -0.06)
    if b.lit:
        lamp = _colour("glow_tube", GLOW["tube"], 0.5, 1.0)
        b.b(lamp, 1.0, 2.1, 2.62, 2.65, back - 0.06, back - 0.02)
        d = bpy.data.lights.new("gal", "POINT")
        d.color, d.energy, d.shadow_soft_size = GLOW["tube"], 26.0, 0.25
        o = bpy.data.objects.new("gal", d)
        o.location = (b.ox + 1.5, back - 0.45, b.oz + 2.5)
        bpy.context.scene.collection.objects.link(o)


def tower(b: Bay, _kind: str) -> None:
    r = b.rng
    wall = _tinted("pl_tower", "plaster_cream", [c * 1.6 for c in PAINTS["tower"]], 0.35, 0.4)
    band = _colour("band", (0.20, 0.23, 0.27) if b.col % 2 else (0.34, 0.20, 0.13))
    x0, x1, z0, z1 = 0.35, 2.65, 0.15, 2.45
    b.wall_with_hole(wall, x0, x1, z0, z1)
    b.b(band, 0, 0.2, 0, B, -0.05, 0.0)
    glow = r.choice(("warm", "warm", "tube", "tv"))
    b.room(x0, x1, z0, z1, 2.4, glow, {"warm": 80, "tube": 90, "tv": 40}[glow])
    b.window(x0, x1, z0, z1, "m_grey", 3)
    b.curtain(x0, x1, z0, z1, r.uniform(0.05, 0.5))
    b.b(wall, 0.1, B - 0.1, 0.0, 0.12, -1.0, 0.0)
    b.b(_colour("rail_glass", (0.10, 0.14, 0.15), 0.1), 0.15, B - 0.15, 0.12, 0.95, -1.0, -0.99)
    b.t("m_steel", [(0.12, -1.0, 1.0), (B - 0.12, -1.0, 1.0)], 0.025, 6)
    if b.col % 3 == 0:
        b.cooler(2.0, 0.14)


def shanty(b: Bay, _kind: str) -> None:
    """Two low storeys of brick, tin and tarpaulin."""
    r = b.rng
    paint = r.choice([(0.10, 0.42, 0.62), (0.55, 0.22, 0.32), (0.18, 0.46, 0.36), (0.72, 0.52, 0.16)])
    c = CLOTH[r.randrange(len(CLOTH))]
    low = _tinted(f"sh{b.col}", "plaster_cream", [v * 1.7 for v in paint]) if b.col % 3 else "m_brick"
    up = "m_roof" if b.col % 2 else _tinted("tin", "roof_sheet", (0.75, 0.85, 1.1), 0.6)
    dx = r.uniform(0.15, 0.4)
    b.b(low, 0, dx, 0, 1.5, 0, 0.12)
    b.b(low, dx + 0.8, B, 0, 1.5, 0, 0.12)
    b.b(low, dx, dx + 0.8, 1.42, 1.5, 0, 0.12)
    b.b("m_concrete", 0, B, 1.48, 1.58, -0.25, 0.2)
    wx0, wx1 = 0.9, 1.9
    for p, q, s, t in ((0, wx0, 1.58, 2.85), (wx1, B, 1.58, 2.85), (wx0, wx1, 1.58, 1.95), (wx0, wx1, 2.6, 2.85)):
        b.b(up, p, q, s, t, 0.02, 0.05)
    b.room(dx, dx + 0.8, 0.0, 1.42, 1.2, "bulb", 16.0)
    b.room(wx0, wx1, 1.95, 2.6, 1.2, r.choice(("bulb", "tv", "tube")), 14.0)
    if b.col % 2:
        b.b(_colour(f"cur{CLOTH.index(c)}", c, 0.9), dx, dx + 0.62, 0.35, 1.40, 0.05, 0.07)
    b.t("m_truss", [(2.2, -0.12, 0.0), (2.5, -0.12, 1.55)], 0.02, 5)                             # ladder
    b.t("m_truss", [(2.45, -0.12, 0.0), (2.75, -0.12, 1.55)], 0.02, 5)
    for i in range(5):
        z = 0.2 + i * 0.28
        b.t("m_truss", [(2.2 + z * 0.19, -0.12, z), (2.45 + z * 0.19, -0.12, z)], 0.014, 5)
    tarp = _colour("tarp", (0.03, 0.12, 0.34), 0.45)
    b.b(tarp if b.col % 4 < 2 else "m_roof", 0, B, 2.82, 2.90, -0.45, 0.3)
    b.b("m_dark", 0, B, 2.88, B, 0.0, 0.3)
    for i in range(4):
        b.t(tarp if b.col % 4 < 2 else "m_dark", [(0.3 + i * 0.75, -0.44, 2.84), (0.34 + i * 0.75, -0.46, 2.84 - r.uniform(0.1, 0.35))], 0.012, 4)
    cyl(b.k.bm(_colour("drum", (0.02, 0.10, 0.36), 0.4)), 0.26, 0.80, (b.ox + 1.65, -0.32, b.oz + 0.40), segs=16)
    if b.col % 2 == 0:
        b.washing(1.0, 2.9, 1.42, -0.28)


def mill(b: Bay, _kind: str) -> None:
    """Old cotton-mill wall: stone or brick, tall steel-frame window with missing panes."""
    r = b.rng
    wall = "m_brick" if b.col % 4 < 2 else _tinted("stone", "concrete", (0.85, 0.72, 0.52), 0.6)
    x0, x1, z0, z1 = 0.6, 2.4, 0.7, 2.45
    b.wall_with_hole(wall, x0, x1, z0, z1, 0.3)
    b.b("m_concrete", x0 - 0.15, x1 + 0.15, z1, z1 + 0.18, -0.06, 0.0)
    b.b("m_concrete", x0 - 0.12, x1 + 0.12, z0 - 0.10, z0, -0.10, 0.0)
    b.b(wall, 0, 0.28, 0, B, -0.12, 0.0)
    b.room(x0, x1, z0, z1, 1.8, "tube", 45.0)
    n, m = 5, 5
    for i in range(n):
        for j in range(m):
            a, c = x0 + (x1 - x0) * i / n, z0 + (z1 - z0) * j / m
            if r.random() < 0.72:
                k = r.random()
                b.b(_colour("grime", (0.13, 0.14, 0.12), 0.35) if k < 0.7 else _colour("board", (0.24, 0.17, 0.10)), a + 0.015, a + (x1 - x0) / n - 0.015, c + 0.015, c + (z1 - z0) / m - 0.015, 0.12, 0.125)
    for i in range(n + 1):
        x = x0 + (x1 - x0) * i / n
        b.b("m_truss", x - 0.014, x + 0.014, z0, z1, 0.09, 0.13)
    for j in range(m + 1):
        z = z0 + (z1 - z0) * j / m
        b.b("m_truss", x0, x1, z - 0.014, z + 0.014, 0.09, 0.13)


def shop(b: Bay, _kind: str) -> None:
    """Ground floors: rolled shutters under painted boards; the last cells are the ones still open."""
    r = b.rng
    wall = _tinted("pl_shop", "plaster_cream", (0.85, 0.80, 0.70))
    b.b(wall, 0, 0.12, 0, B, 0, 0.2)
    b.b(wall, B - 0.12, B, 0, B, 0, 0.2)
    b.b(wall, 0, B, 2.9, B, 0, 0.2)
    board = ((0.55, 0.05, 0.05), (0.04, 0.16, 0.42), (0.05, 0.30, 0.16), (0.78, 0.50, 0.04))[b.col % 4]
    lit = b.col >= CELLS - 3
    b.b(_colour(f"board{b.col % 4}{int(lit)}", board, 0.5, 0.35 if lit else 0.0), 0.12, B - 0.12, 2.32, 2.90, -0.10, 0.0)
    for i in range(r.randrange(6, 10)):                                                              # painted letters, not readable
        x = 0.35 + i * 0.26
        b.b(_colour("letter", (0.85, 0.82, 0.72), 0.5, 0.3 if lit else 0.0), x, x + r.uniform(0.10, 0.18), 2.50, 2.50 + r.uniform(0.16, 0.26), -0.108, -0.10)
    b.b(_colour("letter", (0.85, 0.82, 0.72)), 0.32, 0.36 + 0.26 * 8, 2.76, 2.79, -0.108, -0.10)
    if lit:
        b.lit = True
        b.room(0.12, B - 0.12, 0.0, 2.3, 1.7, "tube" if b.col % 2 else "warm", 95.0)
        b.b("m_stallblue", 0.4, 2.2, 0.0, 0.95, 0.25, 0.6)
        for i in range(9):
            c = CLOTH[i % len(CLOTH)]
            b.b(_colour(f"cur{i % len(CLOTH)}", c, 0.9), 0.3 + i * 0.27, 0.5 + i * 0.27, 1.6, 2.2, 1.35, 1.5)
    else:
        n = 22
        m = ("m_shutter", "m_stallblue", "m_stallgreen", "m_grey")[(b.col * 3) % 4]
        for i in range(n):
            z = 0.05 + 2.27 * i / n
            b.b(m, 0.12, B - 0.12, z, z + 2.27 / n * 0.82, 0.06, 0.09, 0.008)
        b.b("m_steel", 0.12, B - 0.12, 0.0, 0.06, 0.04, 0.10)
    tarp = _colour("tarp", (0.03, 0.12, 0.34), 0.45)
    if b.col % 3 == 1:
        b.b(tarp, 0, B, 2.24, 2.30, -0.9, 0.0)


def wall(b: Bay, _kind: str) -> None:
    """Blank sides: stained render, stair vents, a bricked-up opening, exposed frame."""
    kinds = ("pl_flat", "pl_flat_old", "pl_chawl", "m_brick", "m_concrete", "pl_tower", "pl_flat", "m_concrete")
    base = {"pl_flat": ("plaster_cream", PAINTS["flat"], 1.9), "pl_flat_old": ("concrete", PAINTS["flat_old"], 2.1), "pl_chawl": ("plaster_cream", PAINTS["chawl"], 1.7), "pl_tower": ("plaster_cream", PAINTS["tower"], 1.6)}
    m = kinds[b.col]
    if m in base:
        t, c, g = base[m]
        _tinted(m, t, [v * g for v in c])
    if b.col == 6:                                                                                        # stair vent blocks
        b.b(m, 0, 0.9, 0, B, 0, 0.2)
        b.b(m, 2.1, B, 0, B, 0, 0.2)
        for i in range(5):
            for j in range(11):
                if (i + j) % 2:
                    b.b(m, 0.9 + i * 0.24, 1.14 + i * 0.24, j * 0.273, (j + 1) * 0.273, 0.04, 0.16)
        b.lit = True
        b.room(0.9, 2.1, 0.0, B, 1.0, "warm", 22.0)
        return
    b.b(m, 0, B, 0, B, 0, 0.2)
    b.b("m_concrete", 0, B, B - 0.22, B, -0.015, 0.0)
    if b.col in (1, 5):
        b.pipes(0.6)
        b.pipes(0.85)
    if b.col == 7:                                                                                        # half-built frame, bare slab
        for x in (0.0, 2.7):
            b.b("m_concrete", x, x + 0.3, 0, B, -0.10, 0.0)
        for i in range(5):
            b.t("m_columnbase", [(0.06 + i * 0.05, -0.08, B - 0.5), (0.06 + i * 0.05, -0.12, B)], 0.008, 4)


BUILD = {"flat": flat, "flat_old": flat, "chawl": chawl, "tower": tower, "shanty": shanty, "mill": mill, "shop": shop, "wall": wall}


def shoot(name: str, size: int, sky: float, samples: int, exposure: float) -> None:
    sc = bpy.context.scene
    sc.world.node_tree.nodes["Background"].inputs[0].default_value = (1.0, 1.0, 1.0, 1.0)
    sc.world.node_tree.nodes["Background"].inputs[1].default_value = sky
    for o in sc.objects:
        if o.type == "LIGHT":
            o.hide_render = sky > 0.0
    for m in bpy.data.materials:
        n = m.node_tree.nodes.get("Principled BSDF") if m.node_tree else None
        if n is not None and "emission" in SPECS.get(m.name, {}):
            n.inputs["Emission Strength"].default_value = 0.0 if sky > 0.0 else SPECS[m.name]["emission_energy"]
    sc.view_settings.view_transform, sc.view_settings.exposure = "Standard", exposure
    sc.cycles.samples, sc.cycles.use_denoising = samples, True
    r = sc.render
    r.resolution_x = r.resolution_y = size
    r.resolution_percentage = 100
    r.image_settings.file_format, r.image_settings.color_mode, r.image_settings.color_depth = "PNG", "RGB", "8"
    r.filepath = str(OUT / name)
    bpy.ops.render.render(write_still=True)


def main(size: int = 2048) -> None:
    sc = reset_scene("LastFast_Facades")
    if sc.world is None:
        sc.world = bpy.data.worlds.new("w")
    sc.world.use_nodes = True
    col = bpy.data.collections.new("facades")
    sc.collection.children.link(col)
    k = Kit("Fac", col)
    rng = random.Random(1947)
    for kind, row in ROWS.items():
        for c in range(CELLS):
            BUILD[kind](Bay(k, row, c, rng), kind)
    k.build()
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.type, cam.data.ortho_scale = "ORTHO", CELLS * B
    cam.location, cam.rotation_euler = (CELLS * B / 2, -10.0, CELLS * B / 2), (math.pi / 2, 0.0, 0.0)
    sc.collection.objects.link(cam)
    sc.camera = cam
    _enable_gpu_cycles(sc)
    fast = size < 2048
    shoot("tex_facades_alb.png", size, 0.8, 24 if fast else 64, 0.0)
    shoot("tex_facades_emi.png", size, 0.0, 32 if fast else 128, -0.6)


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    main(int(argv[0]) if argv else 2048)
