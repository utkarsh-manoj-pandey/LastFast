"""Build the Mumbai suburban EMU coach: interior (lightmapped), exterior, cab, gangway, fan, grip.

Layout numbers live in coach_layout.py (shared with the game through data/coach_layout.json);
materials in data/materials.json. Run through build_all.py, or directly:
  blender -b -P tools/blender/build_coach.py -- [--fast] [--no-bake] [--previews DIR]
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy

import coach_layout as L
from poster_layout import poster_uv
from coach_exterior import build_cab, build_exterior
from lf_common import BLEND_DIR, add_area_light, add_camera, get_or_create_collection, render_preview, reset_scene, set_world_night
from lf_geo import bent_tube, box, cyl, disc_fan, extrude_profile, quad, strip, tube
from lf_mats import Kit, add_lightmap_uv, bake_lightmap, export_slim, render_env_pano

IN = L.INNER
AX = L.AISLE


# --- shell -----------------------------------------------------------------------------------

def window_bays() -> list[tuple[float, float]]:
    """One wide window per facing bay, clear of the posts (y0, y1)."""
    out = []
    for b in L.bays():
        c, half = (b["y0"] + b["y1"]) / 2, min(0.56, (b["y1"] - b["y0"]) / 2 - 0.13)
        out.append((c - half, c + half))
    return out


def wall_spans(z0: float, z1: float) -> list[tuple[float, float]]:
    """Wall runs between doorways (used for full-height bands)."""
    e = L.DOOR_W / 2
    ys = [-L.HALF_L + 0.02] + [v for d in L.DOOR_YS for v in (d - e, d + e)] + [L.HALF_L - 0.02]
    return [(ys[i], ys[i + 1]) for i in range(0, len(ys), 2)]


def build_shell(k: Kit) -> None:
    wall, dado, steel, rub = k.bm("m_wall"), k.bm("m_dado"), k.bm("m_steel"), k.bm("m_rubber")
    floor, cheq, yel, ceil, grey = k.bm("m_floor"), k.bm("m_chequer"), k.bm("m_yellow"), k.bm("m_ceiling"), k.bm("m_grey")
    out_x = IN + 0.035  # inner lining thickness
    # Floor: PVC in the seating bays, chequer plate in the vestibules
    ys = [-L.END_IN - 0.16] + [v for d in L.DOOR_YS for v in (d - L.DOOR_W / 2, d + L.DOOR_W / 2)] + [L.END_IN + 0.16]
    for i in range(len(ys) - 1):
        tgt = floor if i % 2 == 0 else cheq
        n = max(1, round((ys[i + 1] - ys[i]) / 0.8))
        strip(tgt, [(-L.HALF_W, 0.0), (-AX, 0.0), (AX, 0.0), (L.HALF_W, 0.0)], ys[i], ys[i + 1], seg_len=(ys[i + 1] - ys[i]) / n)
    for sx in (-1, 1):
        for d in L.DOOR_YS:
            box(yel, (sx * (IN - 0.13), d - L.DOOR_W / 2, 0.0), (sx * (IN - 0.03), d + L.DOOR_W / 2, 0.006), 0.002)
            box(steel, (sx * (IN - 0.03), d - L.DOOR_W / 2, -0.02), (sx * L.HALF_W, d + L.DOOR_W / 2, 0.012), 0.003)
            for r in range(3):
                box(rub, (sx * (IN - 0.008 + r * 0.026), d - L.DOOR_W / 2, 0.012), (sx * (IN + 0.004 + r * 0.026), d + L.DOOR_W / 2, 0.016))
    wins = window_bays()
    for sx in (-1, 1):
        def lin(bm, y0, y1, z0, z1, bev=0.0):
            box(bm, (sx * IN, y0, z0), (sx * out_x, y1, z1), bev)
        for y0, y1 in wall_spans(0, 0):
            lin(dado, y0, y1, 0.0, L.SILL_Z - 0.055)
            box(steel, (sx * (IN - 0.012), y0, L.SILL_Z - 0.055), (sx * out_x, y1, L.SILL_Z - 0.035), 0.004)
            lin(wall, y0, y1, L.SILL_Z - 0.035, L.SILL_Z)
            lin(wall, y0, y1, L.WIN_TOP, L.COVE_Z)
            box(rub, (sx * (IN - 0.012), y0, 0.0), (sx * IN, y1, 0.09), 0.003)
            edges = [y0] + [v for w in wins if w[0] > y0 and w[1] < y1 for v in w] + [y1]
            for i in range(0, len(edges), 2):
                lin(wall, edges[i], edges[i + 1], L.SILL_Z, L.WIN_TOP)
        for y0, y1 in wins:
            build_window(k, sx, y0, y1)
        # Cove and door header
        cove = [(sx * (IN), L.COVE_Z)] + [(sx * (IN - 0.42 * (1 - math.cos(a))), L.COVE_Z + (L.CEIL_Z - L.COVE_Z) * math.sin(a)) for a in (math.pi / 2 * i / 6 for i in range(1, 7))]
        for y0, y1 in zip(ys[:-1], ys[1:]):
            strip(wall, cove if sx > 0 else list(reversed(cove)), y0, y1, seg_len=0.8)
        for d in L.DOOR_YS:
            build_doorway(k, sx, d)
    # Ceiling: flat pan, raised centre duct with louvres
    pan = IN - 0.42
    strip(ceil, [(pan, L.CEIL_Z), (0.24, L.CEIL_Z)], ys[0], ys[-1], seg_len=0.8)
    strip(ceil, [(-0.24, L.CEIL_Z), (-pan, L.CEIL_Z)], ys[0], ys[-1], seg_len=0.8)
    strip(ceil, [(0.24, L.CEIL_Z), (0.20, L.CEIL_Z - 0.055), (-0.20, L.CEIL_Z - 0.055), (-0.24, L.CEIL_Z)], ys[0], ys[-1], seg_len=0.8)
    for i in range(20):
        y = -9.5 + i
        box(grey, (-0.13, y - 0.30, L.CEIL_Z - 0.062), (0.13, y + 0.30, L.CEIL_Z - 0.054), 0.002)
        for j in range(9):
            box(steel, (-0.11, y - 0.26 + j * 0.065, L.CEIL_Z - 0.068), (0.11, y - 0.235 + j * 0.065, L.CEIL_Z - 0.060))
    for y in [v for b in L.bays() for v in (b["y0"],)] + list(L.DOOR_YS):  # ceiling panel joints
        for sx in (-1, 1):
            box(steel, (sx * 0.24, y - 0.012, L.CEIL_Z - 0.006), (sx * pan, y + 0.012, L.CEIL_Z + 0.002))
    build_ends(k)


def build_window(k: Kit, sx: int, y0: float, y1: float) -> None:
    """Aluminium frame, top glass, half-raised lower glass, and the outside security bars."""
    steel, rub, glass = k.bm("m_steel"), k.bm("m_rubber"), k.bm("m_glass")
    z0, z1 = L.SILL_Z, L.WIN_TOP
    xi, xo = sx * (IN - 0.010), sx * (IN + 0.048)
    f = 0.034
    for a, b in (((y0, z0), (y1, z0 + f)), ((y0, z1 - f), (y1, z1)), ((y0, z0 + f), (y0 + f, z1 - f)), ((y1 - f, z0 + f), (y1, z1 - f))):
        box(steel, (xi, a[0], a[1]), (xo, b[0], b[1]), 0.005)
    mid = z0 + (z1 - z0) * 0.60
    box(steel, (sx * (IN + 0.004), y0 + f, mid - 0.014), (sx * (IN + 0.04), y1 - f, mid + 0.014), 0.004)
    box(rub, (sx * (IN + 0.012), y0 + f, z0 + f), (sx * (IN + 0.03), y1 - f, z0 + f + 0.010))
    quad(glass, [(sx * (IN + 0.022), y0 + f, mid), (sx * (IN + 0.022), y1 - f, mid), (sx * (IN + 0.022), y1 - f, z1 - f), (sx * (IN + 0.022), y0 + f, z1 - f)], (0, 0, 1, 1))
    # lower shutter: glass pushed half-way up, as they always are in the monsoon
    drop = z0 + f + (mid - z0) * 0.42
    quad(glass, [(sx * (IN + 0.034), y0 + f, drop), (sx * (IN + 0.034), y1 - f, drop), (sx * (IN + 0.034), y1 - f, mid), (sx * (IN + 0.034), y0 + f, mid)], (0, 0, 1, 1))
    box(steel, (sx * (IN + 0.026), y0 + f, drop - 0.024), (sx * (IN + 0.044), y1 - f, drop), 0.003)
    for i in range(6):
        z = z0 + 0.075 + i * (z1 - z0 - 0.11) / 5.6
        tube(steel, [(sx * (IN + 0.072), y0 - 0.01, z), (sx * (IN + 0.072), y1 + 0.01, z)], 0.0065, 6, caps=False)


def build_doorway(k: Kit, sx: int, d: float) -> None:
    steel, rub, wall, grey = k.bm("m_steel"), k.bm("m_rubber"), k.bm("m_wall"), k.bm("m_grey")
    h = L.DOOR_W / 2
    box(wall, (sx * IN, d - h, L.DOOR_H), (sx * L.HALF_W, d + h, L.COVE_Z + 0.03))
    box(grey, (sx * (IN - 0.10), d - h - 0.05, L.DOOR_H - 0.015), (sx * IN, d + h + 0.05, L.DOOR_H + 0.135), 0.014, 2)  # door-gear cover
    for s in (-1, 1):
        y = d + s * h
        box(steel, (sx * (IN - 0.004), y - 0.03 if s > 0 else y - 0.012, 0.0), (sx * L.HALF_W, y + 0.012 if s > 0 else y + 0.03, L.DOOR_H), 0.004)
        # parked door leaf peeking out of its pocket
        box(steel, (sx * (IN + 0.045), y - s * 0.10, 0.02), (sx * (IN + 0.078), y + s * 0.02, L.DOOR_H - 0.02), 0.004)
        box(rub, (sx * (IN + 0.040), y - s * 0.125, 0.02), (sx * (IN + 0.083), y - s * 0.10, L.DOOR_H - 0.02), 0.006)
        # long vertical grab rail on the jamb
        gy, gx = y + s * 0.085, sx * (IN - 0.075)
        bent_tube(steel, [(sx * IN, gy, 0.72), (gx, gy, 0.72), (gx, gy, 1.72), (sx * IN, gy, 1.72)], 0.0155, 0.05, 8, 3)
        for z in (0.72, 1.72):
            cyl(steel, 0.034, 0.008, (sx * (IN - 0.004), gy, z), "X", 12)
    # the doorway pole everyone fights for
    px = sx * (IN - 0.30)
    cyl(steel, 0.0205, L.CEIL_Z, (px, d, L.CEIL_Z / 2), "Z", 12)
    for z in (0.014, L.CEIL_Z - 0.012):
        cyl(steel, 0.052, 0.026, (px, d, z), "Z", 14)


def build_ends(k: Kit) -> None:
    """End bulkheads around the connecting-door opening, electrical cupboard and sill."""
    wall, dado, steel, rub, grey = k.bm("m_wall"), k.bm("m_dado"), k.bm("m_steel"), k.bm("m_rubber"), k.bm("m_grey")
    hw, dh = L.END_DOOR_W / 2, L.END_DOOR_H
    for s in (-1, 1):
        y0, y1 = s * L.END_IN, s * (L.HALF_L - 0.02)
        for sx in (-1, 1):
            box(dado, (sx * hw, y0, 0.0), (sx * IN, y1, L.SILL_Z - 0.055))
            box(wall, (sx * hw, y0, L.SILL_Z - 0.055), (sx * IN, y1, L.CEIL_Z))
            box(steel, (sx * hw, y0 - s * 0.012, 0.0), (sx * (hw + 0.045), y1, dh + 0.045), 0.005)
            box(rub, (sx * (hw - 0.012), y0 + s * 0.03, 0.0), (sx * hw, y1 - s * 0.03, dh), 0.003)
            tube(steel, [(sx * (hw + 0.10), y0 - s * 0.05, 0.85), (sx * (hw + 0.10), y0 - s * 0.05, 1.35)], 0.014, 8)
            for z in (0.86, 1.34):
                cyl(steel, 0.009, 0.05, (sx * (hw + 0.10), y0 - s * 0.025, z), "Y", 8)
        box(wall, (-hw, y0, dh), (hw, y1, L.CEIL_Z))
        box(steel, (-hw - 0.045, y0 - s * 0.012, dh), (hw + 0.045, y1, dh + 0.045), 0.005)
        box(steel, (-hw, y0 - s * 0.06, 0.0), (hw, y1, 0.008), 0.002)
        # LED display housing over the door; the game writes the next station on it
        box(grey, (-0.62, y0 - s * 0.075, dh + 0.095), (0.62, y0, dh + 0.275), 0.012, 2)
        box(k.bm("m_led"), (-0.585, y0 - s * 0.078, dh + 0.12), (0.585, y0 - s * 0.070, dh + 0.25))
        # breaker cupboard with hinges and louvres, high on the right-hand side
        cx = -s * 1.18
        box(grey, (cx - 0.24, y0 - s * 0.10, 1.30), (cx + 0.24, y0, 1.92), 0.010, 2)
        for i in range(6):
            box(rub, (cx - 0.15, y0 - s * 0.104, 1.40 + i * 0.035), (cx + 0.15, y0 - s * 0.098, 1.412 + i * 0.035))
        cyl(steel, 0.014, 0.02, (cx + 0.19, y0 - s * 0.108, 1.62), "Y", 10)


# --- furniture -------------------------------------------------------------------------------

def seat_profile(face: int, back_y: float) -> list[tuple[float, float]]:
    """(y, z) centre line of one moulded ply shell: rolled front lip, dished pan, curved lumbar back."""
    p = [(0.415, 0.392), (0.425, 0.418), (0.408, 0.438), (0.36, 0.446), (0.26, 0.437), (0.16, 0.431), (0.095, 0.438),
         (0.062, 0.462), (0.050, 0.51), (0.053, 0.60), (0.046, 0.70), (0.030, 0.80), (0.012, 0.90), (0.006, 0.955)]
    return [(back_y + face * (y + 0.018), z) for y, z in p]


def build_bench(k: Kit, sx: int, y_back: float, face: int, shared: bool) -> None:
    ply, steel, grey = k.bm("m_seat"), k.bm("m_steel"), k.bm("m_grey")
    x_wall = IN - 0.02
    prof = seat_profile(face, y_back)
    if face < 0:
        prof = list(reversed(prof))
    for s in range(L.SEAT_N):
        x0 = sx * (x_wall - L.SEAT_W * s - 0.004)
        x1 = sx * (x_wall - L.SEAT_W * (s + 1) + 0.004)
        extrude_profile(ply, prof, min(x0, x1), max(x0, x1), 0.014)
    # underframe: two long tubes, a wall bracket and one aisle-side leg
    for dy in (0.12, 0.34):
        box(grey, (sx * (AX + 0.03), y_back + face * (dy - 0.018), 0.385), (sx * IN, y_back + face * (dy + 0.018), 0.420), 0.004)
    for x in (AX + 0.12, IN - 0.32):
        box(grey, (sx * x, y_back + face * 0.10, 0.355), (sx * (x + 0.035), y_back + face * 0.37, 0.388), 0.003)
        box(grey, (sx * x, y_back + face * 0.205, 0.0), (sx * (x + 0.035), y_back + face * 0.25, 0.36), 0.004)
        box(grey, (sx * (x - 0.03), y_back + face * 0.17, 0.0), (sx * (x + 0.065), y_back + face * 0.285, 0.010), 0.003)


def build_seat_end(k: Kit, sx: int, y: float, pole: bool) -> None:
    """Steel hoop at the aisle end of a (double) seat back, with the corner hand-hold; optional pole to the ceiling."""
    steel = k.bm("m_steel")
    x = sx * (AX + 0.018)
    bent_tube(steel, [(x, y, 0.0), (x, y, 1.045), (sx * (AX + 0.26), y, 1.045), (sx * (AX + 0.26), y, 0.90)], 0.0155, 0.07, 8, 4)
    cyl(steel, 0.036, 0.008, (x, y, 0.004), "Z", 12)
    tube(steel, [(sx * (AX + 0.26), y, 0.972), (sx * (IN), y, 0.972)], 0.0125, 8, caps=False)
    if pole:
        cyl(steel, 0.0165, L.CEIL_Z - 1.0, (x, y, 1.0 + (L.CEIL_Z - 1.0) / 2), "Z", 10)
        cyl(steel, 0.042, 0.018, (x, y, L.CEIL_Z - 0.009), "Z", 12)


def build_partition(k: Kit, sx: int, y: float) -> None:
    """Draught screen beside a doorway: laminate below, scratched glass above, tube frame."""
    dado, steel, glass, rub = k.bm("m_dado"), k.bm("m_steel"), k.bm("m_glass"), k.bm("m_rubber")
    x0, x1 = AX + 0.02, IN
    box(dado, (sx * (x0 + 0.02), y - 0.011, 0.11), (sx * x1, y + 0.011, 1.06), 0.003)
    box(steel, (sx * (x0 + 0.02), y - 0.014, 0.085), (sx * x1, y + 0.014, 0.115), 0.003)
    box(steel, (sx * (x0 + 0.02), y - 0.014, 1.055), (sx * x1, y + 0.014, 1.085), 0.003)
    quad(glass, [(sx * (x0 + 0.02), y, 1.085), (sx * x1, y, 1.085), (sx * x1, y, 1.66), (sx * (x0 + 0.02), y, 1.66)], (0, 0, 1, 1))
    tube(steel, [(sx * x0, y, 1.67), (sx * x1, y, 1.67)], 0.0145, 8)
    cyl(steel, 0.0185, L.CEIL_Z, (sx * x0, y, L.CEIL_Z / 2), "Z", 12)
    for z in (0.012, L.CEIL_Z - 0.010):
        cyl(steel, 0.046, 0.022, (sx * x0, y, z), "Z", 14)
    box(rub, (sx * (x0 + 0.02), y - 0.007, 1.083), (sx * x1, y + 0.007, 1.092))


def build_furniture(k: Kit) -> None:
    bs = L.bays()
    for sx in (-1, 1):
        for i, b in enumerate(bs):
            build_bench(k, sx, b["y0"] + 0.004, 1, False)
            build_bench(k, sx, b["y1"] - 0.004, -1, False)
            if i + 1 < len(bs) and bs[i + 1]["section"] == b["section"]:
                build_seat_end(k, sx, b["y1"], True)
        for s in L.sections():
            if s["end"] != -1:
                build_partition(k, sx, s["y0"] + L.PART_T / 2)
            if s["end"] != 1:
                build_partition(k, sx, s["y1"] - L.PART_T / 2)
            build_rack(k, sx, s["y0"] + 0.05, s["y1"] - 0.05)


def build_rack(k: Kit, sx: int, y0: float, y1: float) -> None:
    """Luggage rack over the windows: bent brackets, front lip, five longitudinal bars."""
    steel, grey = k.bm("m_steel"), k.bm("m_grey")
    n = max(2, round((y1 - y0) / 1.1))
    for i in range(n + 1):
        y = y0 + 0.03 + (y1 - y0 - 0.06) * i / n
        bent_tube(grey, [(sx * (IN + 0.0), y, 1.735), (sx * (IN - 0.42), y, 1.800), (sx * (IN - 0.44), y, 1.862)], 0.0105, 0.03, 6, 2)
        tube(grey, [(sx * IN, y, 1.60), (sx * (IN - 0.25), y, 1.768)], 0.008, 6, caps=False)
    for j in range(5):
        x = IN - 0.07 - j * 0.078
        tube(steel, [(sx * x, y0, 1.752 + (IN - x) * 0.15), (sx * x, y1, 1.752 + (IN - x) * 0.15)], 0.0075, 6)
    tube(steel, [(sx * (IN - 0.44), y0, 1.868), (sx * (IN - 0.44), y1, 1.868)], 0.0115, 8)


def build_overhead(k: Kit) -> None:
    """Aisle hand rails with hangers, vestibule cross rails, light fittings and fan guards."""
    steel, grey, tube_m = k.bm("m_steel"), k.bm("m_grey"), k.bm("m_tube")
    for sx in (-1, 1):
        x = sx * L.RAIL_X
        tube(steel, [(x, -L.END_IN + 0.02, L.RAIL_Z), (x, L.END_IN - 0.02, L.RAIL_Z)], 0.0155, 10)
        for y in [-9.3, -7.9, -5.2, -3.2, -1.2, 1.2, 3.2, 5.2, 7.9, 9.3]:
            tube(steel, [(x, y, L.RAIL_Z), (x, y, L.CEIL_Z)], 0.011, 8)
            cyl(steel, 0.030, 0.012, (x, y, L.CEIL_Z - 0.006), "Z", 12)
            cyl(steel, 0.0215, 0.045, (x, y, L.RAIL_Z), "Y", 10)
        for d in L.DOOR_YS:
            xv = sx * 1.02
            tube(steel, [(xv, d - 0.86, L.RAIL_Z), (xv, d + 0.86, L.RAIL_Z)], 0.0155, 10)
            for y in (d - 0.80, d + 0.80):
                tube(steel, [(xv, y, L.RAIL_Z), (xv, y, L.CEIL_Z)], 0.011, 8)
                cyl(steel, 0.030, 0.012, (xv, y, L.CEIL_Z - 0.006), "Z", 12)
        for y in L.lights():
            lx = sx * L.LIGHT_X
            box(grey, (lx - 0.085, y - 0.64, L.CEIL_Z - 0.030), (lx + 0.085, y + 0.64, L.CEIL_Z + 0.004), 0.006)
            box(tube_m, (lx - 0.066, y - 0.61, L.CEIL_Z - 0.052), (lx + 0.066, y + 0.61, L.CEIL_Z - 0.028), 0.010, 2)
    for x, y in L.fans():
        cyl(grey, 0.055, 0.06, (x, y, L.CEIL_Z - 0.03), "Z", 14)
        cyl(grey, 0.014, 0.10, (x, y, L.CEIL_Z - 0.09), "Z", 8)
        disc_fan(grey, (x, y, L.CEIL_Z - 0.165), 0.215)


def build_details(k: Kit) -> None:
    """Alarm chain boxes, extinguisher, posters, notices."""
    red, steel, post = k.bm("m_red"), k.bm("m_steel"), k.bm("m_posters")
    k.manual_uv.add("m_posters")
    # extinguisher in the front vestibule corner
    ex, ey = IN - 0.12, 6.4 + 0.72
    cyl(red, 0.062, 0.40, (ex, ey, 0.40), "Z", 16)
    cyl(red, 0.062, 0.05, (ex, ey, 0.625), "Z", 16, 0.022)
    cyl(k.bm("m_rubber"), 0.020, 0.05, (ex, ey, 0.67), "Z", 10)
    box(steel, (ex - 0.068, ey - 0.012, 0.44), (IN, ey + 0.012, 0.47), 0.003)
    # cove ads: one framed card above every other bay
    ads = ["chai", "rooms", "mattress", "tuition"]
    for sx in (-1, 1):
        for i, b in enumerate(L.bays()):
            if (i + (0 if sx < 0 else 1)) % 2:
                continue
            cove_card(k, sx, (b["y0"] + b["y1"]) / 2, 0.80, 0.31, ads[(i // 2 + (2 if sx > 0 else 0)) % 4])
    # notices on partitions facing the doors, plates on door-gear covers, end-wall sheets
    for sx in (-1, 1):
        for d, name in zip(L.DOOR_YS, ("gap", "footboard", "gap") if sx < 0 else ("footboard", "gap", "footboard")):
            x = sx * (IN - 0.1015)
            wall_card(post, (x, d, L.DOOR_H + 0.060), 0.24, 0.12, "x", -sx, name)
    h = L.DOOR_W / 2 + 0.03
    for i, (sx, d, s, name) in enumerate(((-1, 6.4, -1, "missing"), (1, 0.0, 1, "chain"), (-1, 0.0, -1, "nosmoking"), (1, -6.4, 1, "clinic"), (1, 6.4, -1, "second"), (-1, -6.4, 1, "second"))):
        y = d + s * h - s * 0.0125
        tall = name in ("missing", "chain", "clinic")
        wall_card(post, (sx * 1.18, y + s * (L.PART_T / 2 - 0.0005), 0.62 if tall else 0.78), 0.30 if tall else 0.36, 0.60 if tall else 0.18, "y", -s, name)
    wall_card(post, (-1.16, L.END_IN - 0.002, 1.62), 0.30, 0.60, "y", -1, "chain")
    wall_card(post, (1.16, -L.END_IN + 0.002, 1.62), 0.30, 0.60, "y", 1, "missing")


def cove_card(k: Kit, sx: int, y: float, w: float, h: float, name: str) -> None:
    """An ad card sprung into the cove above the rack, in a steel holder."""
    a = math.radians(33)
    cx, cz = sx * (IN - 0.075), 2.185
    ux, uz = -sx * math.sin(a), math.cos(a)
    uv = poster_uv(name)
    p = []
    for v, u in ((-1, -1), (-1, 1), (1, 1), (1, -1)):
        p.append((cx + ux * h / 2 * v, y + (w / 2 * u) * (1 if sx < 0 else -1), cz + uz * h / 2 * v))
    quad(k.bm("m_posters"), p, uv)
    st = k.bm("m_steel")
    for v in (-1, 1):
        tube(st, [(cx + ux * h / 2 * v, y - w / 2 - 0.01, cz + uz * h / 2 * v), (cx + ux * h / 2 * v, y + w / 2 + 0.01, cz + uz * h / 2 * v)], 0.007, 6)


def wall_card(bm, c, w: float, h: float, axis: str, facing: int, name: str) -> None:
    uv = poster_uv(name)
    x, y, z = c
    if axis == "x":
        r = -facing if False else facing
        p = [(x, y - w / 2 * -r, z - h / 2), (x, y + w / 2 * -r, z - h / 2), (x, y + w / 2 * -r, z + h / 2), (x, y - w / 2 * -r, z + h / 2)]
        p = [(q[0], 2 * y - q[1], q[2]) for q in p]
    else:
        p = [(x + w / 2 * facing, y, z - h / 2), (x - w / 2 * facing, y, z - h / 2), (x - w / 2 * facing, y, z + h / 2), (x + w / 2 * facing, y, z + h / 2)]
    quad(bm, p, uv)


# --- separate moving pieces --------------------------------------------------------------------

def build_fan(k: Kit) -> None:
    st = k.bm("m_grey")
    cyl(st, 0.045, 0.055, (0, 0, 0.0), "Z", 16)
    from lf_common import bm_add_box
    for i in range(3):
        a = math.tau * i / 3
        bm_add_box(st, (0.135, 0.075, 0.004), (math.cos(a) * 0.108, math.sin(a) * 0.108, -0.006), (0.30, 0.0, a), bevel=0.001)


def build_grip(k: Kit) -> None:
    """Hanging hand-hold, origin at the rail centre: webbing loop, moulded stirrup handle."""
    web, grip = k.bm("m_web"), k.bm("m_grip")
    box(web, (-0.0215, -0.014, -0.10), (-0.0175, 0.014, 0.012), 0.001)
    box(web, (0.0175, -0.014, -0.10), (0.0215, 0.014, 0.012), 0.001)
    box(web, (-0.0215, -0.014, 0.012), (0.0215, 0.014, 0.021), 0.003)
    box(grip, (-0.024, -0.020, -0.135), (0.024, 0.020, -0.095), 0.006, 2)
    z = -L.GRIP_DROP
    bent_tube(grip, [(0, 0, -0.125), (0, -0.060, z), (0, 0.060, z), (0, 0.0, -0.1249)], 0.0095, 0.020, 8, 4)


def build_gangway(k: Kit) -> None:
    """The short bellows corridor between two coaches, centred on its own origin (length L.GANGWAY)."""
    rub, cheq, grey, tube_m = k.bm("m_rubber"), k.bm("m_chequer"), k.bm("m_grey"), k.bm("m_tube")
    half, w, h = L.GANGWAY / 2 + 0.02, L.END_DOOR_W / 2 + 0.10, L.END_DOOR_H + 0.10
    strip(cheq, [(-w, 0.0), (w, 0.0)], -half, half, seg_len=0.3)
    n = 13
    for i in range(n):  # pleated walls and roof
        y0, y1 = -half + 2 * half * i / n, -half + 2 * half * (i + 1) / n
        ym = (y0 + y1) / 2
        for a, b, d0, d1 in ((y0, ym, 0.0, 0.07), (ym, y1, 0.07, 0.0)):
            for sx in (-1, 1):
                p = [(sx * (w + d0), a, 0.0), (sx * (w + d1), b, 0.0), (sx * (w + d1), b, h + d1), (sx * (w + d0), a, h + d0)]
                vs = [rub.verts.new(q) for q in (p if sx < 0 else reversed(p))]
                rub.faces.new(vs)
            vs = [rub.verts.new(q) for q in ((-w - d0, a, h + d0), (-w - d1, b, h + d1), (w + d1, b, h + d1), (w + d0, a, h + d0))]
            rub.faces.new(vs)
    box(grey, (-0.09, -0.16, h - 0.05), (0.09, 0.16, h - 0.01), 0.006)
    box(tube_m, (-0.065, -0.13, h - 0.065), (0.065, 0.13, h - 0.048), 0.006)


def build_door_leaf(k: Kit) -> None:
    """Sliding connecting door: origin at the sill centre; the game slides it along +X to open."""
    grey, steel, glass, rub, yel = k.bm("m_grey"), k.bm("m_steel"), k.bm("m_glass"), k.bm("m_rubber"), k.bm("m_yellow")
    w, t, h = L.END_DOOR_W / 2 + 0.015, 0.019, L.END_DOOR_H
    wx, z0, z1 = 0.27, 0.98, 1.72
    for a, b in (((-w, 0.012), (w, z0)), ((-w, z1), (w, h)), ((-w, z0), (-wx, z1)), ((wx, z0), (w, z1))):
        box(grey, (a[0], -t, a[1]), (b[0], t, b[1]))
    for y in (-t - 0.002, t - 0.002):
        for a, b in (((-wx - 0.02, z0 - 0.02), (wx + 0.02, z0 + 0.005)), ((-wx - 0.02, z1 - 0.005), (wx + 0.02, z1 + 0.02)), ((-wx - 0.02, z0), (-wx + 0.005, z1)), ((wx - 0.005, z0), (wx + 0.02, z1))):
            box(rub, (a[0], y, a[1]), (b[0], y + 0.004, b[1]), 0.001)
        box(steel, (-w + 0.03, y, 0.03), (w - 0.03, y + 0.004, 0.24), 0.001)
        box(yel, (-w + 0.03, y, 0.86), (w - 0.03, y + 0.0042, 0.90))
    quad(glass, [(-wx, 0, z0), (wx, 0, z0), (wx, 0, z1), (-wx, 0, z1)], (0, 0, 1, 1))
    for s in (-1, 1):
        bent_tube(steel, [(-w + 0.10, s * t, 0.72), (-w + 0.10, s * (t + 0.05), 0.72), (-w + 0.10, s * (t + 0.05), 1.16), (-w + 0.10, s * t, 1.16)], 0.0115, 0.025, 8, 3)


def build_alarm_handle(k: Kit) -> None:
    """Red pull handle on a short chain, origin at its hook (hangs and sways)."""
    red, chain = k.bm("m_red"), k.bm("m_chain")
    for i in range(6):
        z = -0.012 - i * 0.022
        pts = [(0.007 * math.cos(a) if i % 2 else 0.0, 0.0 if i % 2 else 0.007 * math.cos(a), z + 0.014 * math.sin(a)) for a in (math.tau * j / 8 for j in range(8))]
        tube(chain, pts, 0.0026, 5, closed=True)
    box(red, (-0.011, -0.062, -0.205), (0.011, 0.062, -0.145), 0.008, 2)


def build_coach13(k: Kit) -> None:
    """Dressing that appears when this is Coach 13: chained rear doors, red battens, a hanging panel."""
    chain, red, ceil = k.bm("m_chain"), k.bm("m_redstrip"), k.bm("m_ceiling")
    y = -L.END_IN + 0.10
    for za, zb in ((1.66, 0.62), (0.62, 1.66)):
        for i in range(26):
            t = i / 25
            x, z = -0.62 + t * 1.24, za + (zb - za) * t - 0.10 * math.sin(math.pi * t)
            pts = []
            for j in range(8):
                a = math.tau * j / 8
                u, v = 0.034 * math.cos(a), 0.019 * math.sin(a)
                pts.append((x + u * 0.77, y + (v if i % 2 else 0.0), z + u * (-0.64 if za > zb else 0.64) + (0.0 if i % 2 else v)))
            tube(chain, pts, 0.0062, 5, closed=True)
    for ly in L.lights():
        for sx in (-1, 1):
            box(red, (sx * L.LIGHT_X - 0.068, ly - 0.61, L.CEIL_Z - 0.056), (sx * L.LIGHT_X + 0.068, ly + 0.61, L.CEIL_Z - 0.053))
    from lf_common import bm_add_box
    bm_add_box(ceil, (0.62, 1.1, 0.008), (0.98, -3.2, 2.22), (0.30, 0.42, 0.1))


# --- driver ------------------------------------------------------------------------------------

def main(render_dir: Path | None = None, fast: bool = False, bake: bool = True) -> dict:
    scene = reset_scene("LastFast_Coach")
    set_world_night(scene, (0.020, 0.024, 0.034), 1.0)
    cols = {n: get_or_create_collection(n) for n in ("trn_coach_interior", "trn_coach_exterior", "trn_cab_front", "trn_coach_13_overlay", "trn_ceiling_fan", "trn_grab_strap", "trn_gangway", "trn_door_end", "trn_alarm_handle")}
    k = Kit("Int", cols["trn_coach_interior"])
    for fn in (build_shell, build_furniture, build_overhead, build_details):
        fn(k)
    interior = k.build({"m_wall": "CoachWalls", "m_seat": "CoachBenches", "m_tube": "TubelightTubes"}, {"m_seat": "X", "m_steel": "Y"})
    singles = (("trn_ceiling_fan", "Fan", build_fan), ("trn_grab_strap", "Grip", build_grip), ("trn_gangway", "Gangway", build_gangway),
               ("trn_door_end", "EndDoor", build_door_leaf), ("trn_alarm_handle", "Alarm", build_alarm_handle), ("trn_coach_13_overlay", "C13", build_coach13),
               ("trn_coach_exterior", "Ext", build_exterior), ("trn_cab_front", "Cab", build_cab))
    for cname, prefix, fn in singles:
        kk = Kit(prefix, cols[cname], "out" if cname in ("trn_coach_exterior", "trn_cab_front") else "in")
        fn(kk)
        kk.build()
        cols[cname].hide_render = True
    lm_objs = [o for m, o in interior.items() if m not in ("m_glass", "m_tube")]
    add_lightmap_uv(lm_objs, shrink={"m_steel": 0.35, "m_grey": 0.5, "m_rubber": 0.4, "m_led": 0.5, "m_red": 0.5, "m_seat": 0.8})
    if bake:
        # fittings are emissive; add area lights at the diffusers for clean, fast direct light
        rig = get_or_create_collection("_bake_lights")
        for y in L.lights():
            for sx in (-1, 1):
                add_area_light(f"Fit_{sx}_{y:.0f}", rig, (sx * L.LIGHT_X, y, L.CEIL_Z - 0.06), (0.0, 0.0, 0.0), 95.0, (0.94, 1.0, 0.93), 0.13, 1.22)
        glass, tubes = interior["m_glass"], interior["m_tube"]
        glass.hide_render, tubes.hide_render = True, True
        bake_lightmap(lm_objs, "coach", 1024 if fast else 2048, 40 if fast else 160)
        tubes.hide_render = False
        render_env_pano("coach", (0.0, 0.0, 1.45), 512 if fast else 1024, 48 if fast else 128)
        glass.hide_render = False
    BLEND_DIR.mkdir(parents=True, exist_ok=True)
    exports = [export_slim(c, f"train/{n}.glb") for n, c in cols.items()]
    previews = []
    if render_dir is not None:
        scene.render.engine = "CYCLES"
        cam = add_camera("CamInterior", get_or_create_collection("_cams"), (0.05, -8.4, 1.58), (-0.05, 2.0, 1.32), 20.0)
        previews.append(render_preview(scene, cam, render_dir / "coach_interior.png", 1280, 720, 64))
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_DIR / "coach_interior.blend"), compress=True)
    (L.ROOT / "data/coach_layout.json").write_text(json.dumps(L.as_json(), separators=(",", ":"), ensure_ascii=False) + "\n")
    return {"exports": exports, "previews": previews}


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    pdir = Path(argv[argv.index("--previews") + 1]) if "--previews" in argv else None
    for line in main(pdir, "--fast" in argv, "--no-bake" not in argv)["exports"]:
        print("[build_coach]", line)
