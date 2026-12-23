"""Outside of the EMU: body sides matching the interior openings, roof, bogies, and the driving cab.

The livery (cream, deep teal, ochre waistband) is this project's own; it carries no railway emblem.
Used by build_coach.py. Rail top is z = RAIL_Z; the coach floor is z = 0.
"""
from __future__ import annotations

import math

import coach_layout as L
from lf_common import bm_add_box
from lf_geo import bent_tube, box, cyl, quad, strip, tube
from lf_mats import Kit

RAIL_Z = -1.12
SKIRT_Z = -0.34
TOP_Z = 2.10
OX = L.HALF_W
BANDS = [(SKIRT_Z, 0.60, "m_body_teal"), (0.60, 0.72, "m_body_ochre"), (0.72, 1.74, "m_body_white"), (1.74, TOP_Z, "m_body_teal")]


def _wins() -> list[tuple[float, float]]:
    out = []
    for b in L.bays():
        c, half = (b["y0"] + b["y1"]) / 2, min(0.56, (b["y1"] - b["y0"]) / 2 - 0.13)
        out.append((c - half, c + half))
    return out


def _side(k: Kit, sx: int, y0: float, y1: float, z0: float, z1: float) -> None:
    """A piece of side skin, split along the livery bands."""
    for b0, b1, m in BANDS:
        a, b = max(z0, b0), min(z1, b1)
        if b - a > 1e-4:
            box(k.bm(m), (sx * (OX - 0.030), y0, a), (sx * OX, y1, b))


def build_exterior(k: Kit) -> None:
    e = L.DOOR_W / 2
    ys = [-L.HALF_L] + [v for d in L.DOOR_YS for v in (d - e, d + e)] + [L.HALF_L]
    wins = _wins()
    steel, rub, under = k.bm("m_steel"), k.bm("m_rubber"), k.bm("m_under")
    for sx in (-1, 1):
        for i in range(0, len(ys), 2):
            y0, y1 = ys[i], ys[i + 1]
            _side(k, sx, y0, y1, SKIRT_Z, L.SILL_Z)
            _side(k, sx, y0, y1, L.WIN_TOP, TOP_Z)
            edges = [y0] + [v for w in wins if w[0] > y0 and w[1] < y1 for v in w] + [y1]
            for j in range(0, len(edges), 2):
                _side(k, sx, edges[j], edges[j + 1], L.SILL_Z, L.WIN_TOP)
            for r in range(5):  # pressed ribs below the waist
                z = -0.18 + r * 0.15
                tube(k.bm("m_body_teal"), [(sx * OX, y0 + 0.05, z), (sx * OX, y1 - 0.05, z)], 0.012, 6)
        for w0, w1 in wins:
            f = 0.022
            for a, b in (((w0 - f, L.SILL_Z - f), (w1 + f, L.SILL_Z)), ((w0 - f, L.WIN_TOP), (w1 + f, L.WIN_TOP + f)), ((w0 - f, L.SILL_Z), (w0, L.WIN_TOP)), ((w1, L.SILL_Z), (w1 + f, L.WIN_TOP))):
                box(steel, (sx * (OX - 0.03), a[0], a[1]), (sx * (OX + 0.008), b[0], b[1]), 0.003)
        for d in L.DOOR_YS:
            _side(k, sx, d - e, d + e, L.DOOR_H, TOP_Z)
            _side(k, sx, d - e, d + e, SKIRT_Z, -0.02)
            for s in (-1, 1):
                box(rub, (sx * (OX - 0.03), d + s * e - 0.012, 0.0), (sx * (OX + 0.012), d + s * e + 0.012, L.DOOR_H), 0.003)
                tube(steel, [(sx * (OX + 0.045), d + s * (e + 0.07), 0.75), (sx * (OX + 0.045), d + s * (e + 0.07), 1.65)], 0.014, 8)
                for z in (0.77, 1.63):
                    cyl(steel, 0.009, 0.05, (sx * (OX + 0.02), d + s * (e + 0.07), z), "X", 6)
            box(steel, (sx * (OX - 0.02), d - e, -0.03), (sx * (OX + 0.055), d + e, -0.008), 0.003)
        tube(steel, [(sx * (OX + 0.02), -L.HALF_L, TOP_Z), (sx * (OX + 0.02), L.HALF_L, TOP_Z)], 0.016, 6)
    roof(k, -L.HALF_L, L.HALF_L)
    for y in (-8.1, -4.6, -1.6, 1.6, 4.6, 8.1):  # roof ventilator pods
        box(k.bm("m_body_roof"), (-0.42, y - 0.62, 2.72), (0.42, y + 0.62, 2.95), 0.05, 2)
    underframe(k)


def roof(k: Kit, y0: float, y1: float) -> None:
    prof = [(OX * math.cos(math.pi * i / 16), TOP_Z + 0.70 * math.sin(math.pi * i / 16) ** 0.8) for i in range(17)]
    strip(k.bm("m_body_roof"), prof, y0, y1, seg_len=2.0)


def underframe(k: Kit) -> None:
    u, steel = k.bm("m_under"), k.bm("m_steel")
    box(u, (-1.62, -L.HALF_L + 0.05, -0.30), (1.62, L.HALF_L - 0.05, -0.08))
    for sx in (-1, 1):
        box(u, (sx * 1.05, -2.6, -0.86), (sx * 1.62, -0.4, -0.32), 0.02)
        box(u, (sx * 1.02, 0.3, -0.80), (sx * 1.58, 2.4, -0.32), 0.02)
        for i in range(8):
            box(u, (sx * 1.60, 0.45 + i * 0.24, -0.72), (sx * 1.625, 0.58 + i * 0.24, -0.40), 0.004)
    for y in (-3.4, 3.2):
        cyl(u, 0.17, 1.1, (0.55, y, -0.55), "Y", 16)
    for by in (-7.0, 7.0):
        box(u, (-1.0, by - 0.32, -0.62), (1.0, by + 0.32, -0.30), 0.03)
        for sx in (-1, 1):
            box(u, (sx * 1.02, by - 1.75, -0.70), (sx * 1.16, by + 1.75, -0.52), 0.03)
            box(u, (sx * 1.00, by - 0.42, -0.84), (sx * 1.18, by + 0.42, -0.52), 0.03)
            for wy in (by - 1.40, by + 1.40):
                box(u, (sx * 0.98, wy - 0.17, -0.86), (sx * 1.20, wy + 0.17, -0.52), 0.03)
                cyl(u, 0.09, 0.06, (sx * 1.22, wy, -0.66), "X", 12)
                for s in (-1, 1):
                    cyl(u, 0.055, 0.24, (sx * 1.09, wy + s * 0.27, -0.58), "Z", 10)
        for wy in (by - 1.40, by + 1.40):
            cyl(u, 0.07, 1.9, (0, wy, RAIL_Z + 0.46), "X", 10)
            for sx in (-1, 1):  # broad gauge, 1676 mm
                cyl(steel, 0.46, 0.115, (sx * 0.875, wy, RAIL_Z + 0.46), "X", 28)
                cyl(steel, 0.49, 0.030, (sx * 0.815, wy, RAIL_Z + 0.46), "X", 28)
                cyl(u, 0.36, 0.118, (sx * 0.876, wy, RAIL_Z + 0.46), "X", 24)


# --- cab ----------------------------------------------------------------------------------------

def _outline(w: float, crown: float) -> list[tuple[float, float]]:
    """Half-section (x ≥ 0) from skirt to roof centre, with points on every livery band edge."""
    zs = [SKIRT_Z, 0.60, 0.72, 1.06, 1.74, TOP_Z]
    side = [(w, z) for z in zs]
    arc = [(w * math.cos(math.pi / 2 * i / 7), TOP_Z + crown * math.sin(math.pi / 2 * i / 7) ** 0.8) for i in range(1, 8)]
    return side + arc


def build_cab(k: Kit) -> None:
    """Driving end, origin at the coach end plane; +Y is forward. 2.1 m long with a raked, masked front."""
    names = ["m_body_teal", "m_body_ochre", "m_body_white", "m_body_white", "m_body_teal"] + ["m_body_roof"] * 7
    stations = [(0.0, 1.0, 0.0), (1.30, 1.0, 0.0), (1.62, 0.985, 0.0), (1.82, 0.945, 0.25), (1.95, 0.875, 0.7), (2.02, 0.78, 1.0)]
    half = [_outline(OX, 0.70)]

    def pt(st, i, sx):
        y, s, r = st
        x, z = half[0][i]
        lean = max(0.0, z - 0.95) * 0.16 * r
        return (sx * x * s, y - lean, z if z <= TOP_Z else TOP_Z + (z - TOP_Z) * (0.45 + 0.55 * s))
    n = len(half[0])
    for a, b in zip(stations[:-1], stations[1:]):
        for i in range(n - 1):
            for sx in (-1, 1):
                bm = k.bm(names[i])
                q = [pt(a, i, sx), pt(b, i, sx), pt(b, i + 1, sx), pt(a, i + 1, sx)]
                bm.faces.new([bm.verts.new(p) for p in (q if sx > 0 else reversed(q))])
    # flat front between the rounded corners, one strip per band
    last = stations[-1]
    for i in range(n - 1):
        bm = k.bm(names[i] if i < 5 else "m_body_teal")
        q = [pt(last, i, 1), pt(last, i, -1), pt(last, i + 1, -1), pt(last, i + 1, 1)]
        bm.faces.new([bm.verts.new(p) for p in reversed(q)])

    def fy(z: float) -> float:
        return 2.02 - max(0.0, z - 0.95) * 0.16
    glass, blk, steel, rub, grey = k.bm("m_cabglass"), k.bm("m_signblack"), k.bm("m_steel"), k.bm("m_rubber"), k.bm("m_grey")

    def face(bm, x0, x1, z0, z1, off, uv=(0, 0, 1, 1)):
        quad(bm, [(x1, fy(z0) + off, z0), (x0, fy(z0) + off, z0), (x0, fy(z1) + off, z1), (x1, fy(z1) + off, z1)], uv)
    face(blk, -1.40, 1.40, 1.02, 2.02, 0.006)               # black mask
    face(glass, -1.33, -0.05, 1.08, 1.80, 0.012)
    face(glass, 0.05, 1.33, 1.08, 1.80, 0.012)
    for x0, x1 in ((-1.33, -0.05), (0.05, 1.33)):
        pts = [(x0, fy(1.08) + 0.012, 1.08), (x1, fy(1.08) + 0.012, 1.08), (x1, fy(1.80) + 0.012, 1.80), (x0, fy(1.80) + 0.012, 1.80)]
        tube(rub, pts, 0.014, 6, closed=True)
    face(k.bm("m_led"), -0.80, 0.80, 1.85, 1.99, 0.014)     # destination display (the game writes on it)
    for cx in (-0.62, 0.76):                                  # wipers
        tube(blk, [(cx, fy(1.06) + 0.03, 1.06), (cx - 0.42, fy(1.42) + 0.035, 1.42)], 0.008, 6)
        tube(blk, [(cx - 0.62, fy(1.32) + 0.03, 1.32), (cx - 0.20, fy(1.54) + 0.03, 1.54)], 0.007, 6)
    for sx in (-1, 1):
        box(blk, (sx * 0.70, 1.94, 0.26), (sx * 1.34, 2.035, 0.54), 0.03, 2)
        for i, m in enumerate(("m_headlight", "m_headlight", "m_taillight")):
            cx = sx * (1.22 - i * 0.20)
            cyl(steel, 0.088, 0.03, (cx, 2.035, 0.40), "Y", 24)
            cyl(k.bm(m), 0.070, 0.036, (cx, 2.037, 0.40), "Y", 24)
        for z in (0.0, 0.9):
            tube(steel, [(sx * 1.40, fy(z) - 0.16, z + 0.12), (sx * 1.40, fy(z) + 0.02, z + 0.12)], 0.010, 6)
        tube(steel, [(sx * 1.42, 1.93, 0.15), (sx * 1.42, 1.93, 0.95)], 0.013, 8)
        # cab side door and window
        quad(glass, [(sx * (OX + 0.004), 0.55 if sx < 0 else 1.15, 1.02), (sx * (OX + 0.004), 1.15 if sx < 0 else 0.55, 1.02), (sx * (OX + 0.004), 1.15 if sx < 0 else 0.55, 1.62), (sx * (OX + 0.004), 0.55 if sx < 0 else 1.15, 1.62)], (0, 0, 1, 1))
        for y in (0.48, 1.22):
            tube(rub, [(sx * (OX + 0.004), y, 0.0), (sx * (OX + 0.004), y, 1.80)], 0.008, 6)
        for i in range(3):
            box(grey, (sx * (OX - 0.10), 0.60, -0.42 - i * 0.24), (sx * (OX + 0.03), 1.10, -0.40 - i * 0.24), 0.004)
    # centre buffer coupler, air hoses, cattle guard, horns
    box(k.bm("m_under"), (-0.17, 1.9, -0.62), (0.17, 2.42, -0.36), 0.03, 2)
    box(k.bm("m_under"), (-0.24, 2.34, -0.70), (0.24, 2.52, -0.28), 0.04, 2)
    for x in (-0.55, -0.42, 0.42, 0.55):
        bent_tube(rub, [(x, 1.98, -0.30), (x, 2.16, -0.30), (x * 0.92, 2.16, -0.72)], 0.022, 0.07, 8, 3)
    for i in range(9):
        x = -1.28 + i * 0.32
        bm_add_box(k.bm("m_yellow"), (0.10, 0.03, 0.52), (x, 1.90, -0.72), (-0.35, 0.0, 0.0), bevel=0.004)
    bm_add_box(k.bm("m_yellow"), (2.80, 0.05, 0.09), (0.0, 1.80, -0.98), (-0.35, 0.0, 0.0), bevel=0.004)
    bm_add_box(k.bm("m_yellow"), (2.80, 0.05, 0.09), (0.0, 1.98, -0.48), (-0.35, 0.0, 0.0), bevel=0.004)
    for sx in (-1, 1):
        cyl(steel, 0.030, 0.34, (sx * 0.30, 1.42, 2.90), "Y", 12, 0.075)
    box(k.bm("m_under"), (-1.5, 0.05, -0.30), (1.5, 1.9, -0.10))
