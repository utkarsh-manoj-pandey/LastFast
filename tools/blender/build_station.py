"""Build the Mumbai suburban platform the train stops at: 72 m of granite deck under a trussed roof,
baked light and reflections. Furniture is in station_furniture.py; materials in data/materials.json.

Space: X towards the train (platform edge at EDGE), Y along the track (the train runs to +Y), Z up,
z = 0 is the coach floor. The game puts the origin 4.25 m from the track centre and turns the whole
kit half round for right-hand platforms.
  blender -b -P tools/blender/build_station.py -- [--fast] [--no-bake] [--previews DIR]
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy

import station_furniture as F
from lf_common import BLEND_DIR, _enable_gpu_cycles, add_area_light, add_camera, get_or_create_collection, render_preview, reset_scene, set_world_night
from lf_geo import bent_tube, box, cyl, quad, strip, tube
from lf_mats import Kit, add_lightmap_uv, bake_lightmap, export_slim, render_env_pano

EDGE = 2.28                   # platform edge; the coach side is at 2.42
HALF = 36.0                   # half the modelled length
ROOF_END = 30.0               # the roof stops short of the platform ends
BAY = 6.0
COL_X = -2.2
GROUND = -1.75                # the track bed
WALL_TOP = 3.55
EAVE_X, EAVE_Z, RIDGE_Z, BACK_Z = 1.95, 3.35, 4.55, 3.62
STAIR_Y, BRIDGE_Z = 13.0, 5.1
BRIDGE = (23.4, 27.0)
TUBE_ROWS = ((-0.35, 3.18), (-4.35, 3.18))
DEAD_TUBES = {(0, 3), (0, 14), (1, 6), (1, 7), (1, 17)}
TUBE_W, SODIUM_W, BULB_W = 78.0, 260.0, 26.0


def columns() -> list[float]:
    return [-27.0 + i * BAY for i in range(10)]


def tubes() -> list[tuple[int, int, float, float, float]]:
    """(row, index, x, y, z) of every tube light under the roof, three metres apart."""
    out = []
    for r, (x, z) in enumerate(TUBE_ROWS):
        for i in range(20):
            y = -28.5 + i * 3.0
            if r == 1 and STAIR_Y + 1.0 < y < BRIDGE[1] + 0.5 or BRIDGE[0] - 0.5 < y < BRIDGE[1] + 0.5:
                continue
            out.append((r, i, x, y, z))
    return out


# --- ground ------------------------------------------------------------------------------------

def build_deck(k: Kit) -> None:
    gran, tact, cop, yel, con = k.bm("m_granite"), k.bm("m_tactile"), k.bm("m_coping"), k.bm("m_yellow"), k.bm("m_concrete")
    n = 8
    for i in range(n):
        a, b = -HALF + 2 * HALF * i / n, -HALF + 2 * HALF * (i + 1) / n
        strip(gran, [(F.WALL_X, 0.0), (1.30, 0.0)], a, b, seg_len=4.5)
        strip(tact, [(1.30, 0.004), (1.62, 0.004)], a, b)
        strip(yel, [(1.62, 0.002), (1.80, 0.002)], a, b)
        box(cop, (1.80, a, -0.17), (EDGE, b, 0.0), 0.012)
        box(con, (1.92, a, GROUND), (EDGE - 0.07, b, -0.17), 0.0)
        for j in range(3):                                                 # weep holes and buttresses
            box(con, (EDGE - 0.08, a + 1.5 + 3 * j, GROUND), (EDGE - 0.02, a + 1.75 + 3 * j, -0.17), 0.0)
    for s in (-1, 1):                                                       # ramps down to the line
        y0, y1 = s * HALF, s * (HALF + 8.0)
        for x0, x1, tgt in ((F.WALL_X, 1.80, con), (1.80, EDGE, cop)):
            v = [tgt.verts.new(p) for p in ((x0, y0, 0.0), (x1, y0, 0.0), (x1, y1, GROUND + 0.05), (x0, y1, GROUND + 0.05), (x0, y0, GROUND), (x1, y0, GROUND), (x1, y1, GROUND), (x0, y1, GROUND))]
            for q in ((0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)):
                tgt.faces.new([v[c] for c in q])


def build_wall(k: Kit) -> None:
    """Back wall in bays: maroon dado, cream plaster, pilasters; an open fence beyond the roof."""
    plas, mar, pil, iron, dark = k.bm("m_plaster"), k.bm("m_maroon"), k.bm("m_column"), k.bm("m_truss"), k.bm("m_dark")
    x = F.WALL_X
    door = (-7.7, -6.6)                                                     # station master
    wins = ((-9.6, -8.3), (-5.9, -4.6))
    ys = [-ROOF_END + BAY * i for i in range(11)]
    for a, b in zip(ys, ys[1:]):
        cuts = sorted([(max(a, u), min(b, v), z0, z1) for (u, v, z0, z1) in [(*door, 0.0, 2.15)] + [(*w, 1.15, 2.15) for w in wins] if u < b and v > a])
        y = a
        for u, v, z0, z1 in [*cuts, (b, b, 0.0, 0.0)]:
            if u > y:
                box(mar, (x - 0.2, y, 0.0), (x, u, 1.15), 0.0)
                box(plas, (x - 0.2, y, 1.15), (x, u, WALL_TOP), 0.0)
            if v > u:
                if z0 > 0.0:
                    box(mar, (x - 0.2, u, 0.0), (x, v, 1.15), 0.0)
                box(plas, (x - 0.2, u, z1), (x, v, WALL_TOP), 0.0)
            y = max(y, v)
        box(pil, (x - 0.02, a - 0.17, 0.0), (x + 0.07, a + 0.17, WALL_TOP), 0.008)
    box(pil, (x - 0.02, -ROOF_END, 1.13), (x + 0.018, ROOF_END, 1.19), 0.005)
    box(k.bm("m_tiles"), (x, -ROOF_END, 0.0), (x + 0.012, ROOF_END, 0.12), 0.0)
    # master's door (shut) and barred windows with a light on behind the frosted glass
    box(k.bm("m_stallgreen"), (x - 0.12, door[0] + 0.05, 0.0), (x - 0.07, door[1] - 0.05, 2.10), 0.006)
    for z in (0.35, 1.25):
        box(k.bm("m_benchgreen"), (x - 0.072, door[0] + 0.2, z), (x - 0.062, door[1] - 0.2, z + 0.68), 0.01)
    cyl(k.bm("m_steel"), 0.022, 0.05, (x - 0.05, door[1] - 0.16, 1.02), "X", 10)
    for u, v in (door, *wins):
        z0 = 0.0 if (u, v) == door else 1.15
        for yy in (u, v):
            box(pil, (x - 0.14, yy - 0.05, z0), (x + 0.02, yy + 0.05, 2.20), 0.006)
        box(pil, (x - 0.14, u - 0.05, 2.12), (x + 0.02, v + 0.05, 2.20), 0.006)
    for w, (u, v) in enumerate(wins):
        box(k.bm("m_warmpane") if w else dark, (x - 0.13, u, 1.15), (x - 0.12, v, 2.15))
        for i in range(9):
            yy = u + (v - u) * (i + 0.5) / 9
            tube(iron, [(x - 0.03, yy, 1.15), (x - 0.03, yy, 2.13)], 0.008, 6)
        box(k.bm("m_concrete"), (x - 0.14, u - 0.08, 1.09), (x + 0.07, v + 0.08, 1.15), 0.006)
    F.sign(k, "master", (x + 0.04, (door[0] + door[1]) / 2, 2.42), 1.3, 0.325, "+x")
    for s in (-1, 1):                                                       # palisade at the open ends
        for i in range(37):
            yy = s * (ROOF_END + 0.1 + i * 0.16)
            box(iron, (x - 0.03, yy - 0.035, 0.05), (x - 0.02, yy + 0.035, 1.9))
        for z in (0.35, 1.55):
            box(iron, (x - 0.07, min(s * ROOF_END, s * HALF), z), (x - 0.03, max(s * ROOF_END, s * HALF), z + 0.05))


# --- roof --------------------------------------------------------------------------------------

def build_roof(k: Kit) -> None:
    roof, iron, col, base, yel, dark = k.bm("m_roof"), k.bm("m_truss"), k.bm("m_column"), k.bm("m_columnbase"), k.bm("m_yellow"), k.bm("m_dark")
    con = k.bm("m_concrete")
    bx = F.WALL_X - 0.25

    def slope_z(x: float) -> float:
        return EAVE_Z + (RIDGE_Z - EAVE_Z) * (EAVE_X - x) / (EAVE_X - COL_X) if x > COL_X else BACK_Z + (RIDGE_Z - BACK_Z) * (x - bx) / (COL_X - bx)
    for i in range(20):
        a, b = -ROOF_END + 3.0 * i, -ROOF_END + 3.0 * (i + 1)
        if BRIDGE[0] - 0.5 < (a + b) / 2 < BRIDGE[1] + 0.5:
            continue
        for up, lift in ((False, 0.0), (True, 0.03)):                        # seen from below, and from the bridge
            for p in ([(EAVE_X, EAVE_Z + lift), (COL_X, RIDGE_Z + lift)], [(COL_X, RIDGE_Z + lift), (bx, BACK_Z + lift)]):
                if p[1][0] == bx and STAIR_Y + 3.0 < (a + b) / 2 < BRIDGE[1]:
                    continue
                q = [(p[0][0], a, p[0][1]), (p[1][0], a, p[1][1]), (p[1][0], b, p[1][1]), (p[0][0], b, p[0][1])]
                roof.faces.new([roof.verts.new(c) for c in (reversed(q) if up == (p[0][0] > p[1][0]) else q)])
        box(yel, (EAVE_X - 0.02, a, EAVE_Z - 0.20), (EAVE_X + 0.02, b, EAVE_Z + 0.05), 0.0)    # fascia
        tube(iron, [(EAVE_X + 0.09, a, EAVE_Z - 0.02), (EAVE_X + 0.09, b, EAVE_Z - 0.02)], 0.05, 8, caps=False)
    for y in columns():
        if BRIDGE[0] - 0.4 < y < BRIDGE[1] + 0.4:
            continue
        back = not (STAIR_Y + 3.0 < y < BRIDGE[1])
        box(con, (COL_X - 0.27, y - 0.27, 0.0), (COL_X + 0.27, y + 0.27, 0.22), 0.03, 2)
        box(base, (COL_X - 0.155, y - 0.155, 0.20), (COL_X + 0.155, y + 0.155, 1.25), 0.0)
        for j in range(4):
            box(yel if j % 2 == 0 else dark, (COL_X - 0.157, y - 0.157, 1.25 + j * 0.10), (COL_X + 0.157, y + 0.157, 1.35 + j * 0.10), 0.0)
        box(col, (COL_X - 0.155, y - 0.155, 1.65), (COL_X + 0.155, y + 0.155, RIDGE_Z - 0.12), 0.0)
        # truss: bottom tie, rafters, webs
        for x0, x1 in ((COL_X, EAVE_X), (COL_X, bx)):
            if x1 == bx and not back:
                continue
            m = 4
            tie = [(x0 + (x1 - x0) * t / m, 3.42 if t < m else slope_z(x1) - 0.06) for t in range(m + 1)]
            top = [(x0 + (x1 - x0) * t / m, slope_z(x0 + (x1 - x0) * t / m) - 0.10) for t in range(m + 1)]
            for d in (-0.035, 0.035):
                for line in (tie, top):
                    for (xa, za), (xb, zb) in zip(line, line[1:]):
                        tube(iron, [(xa, y + d, za), (xb, y + d, zb)], 0.024, 4)
            for t in range(m):
                tube(iron, [(tie[t][0], y, tie[t][1]), (top[t + 1][0], y, top[t + 1][1])], 0.018, 4)
                tube(iron, [(tie[t + 1][0], y, tie[t + 1][1]), (top[t + 1][0], y, top[t + 1][1])], 0.018, 4)
    for x in (EAVE_X - 0.1, 0.9, -0.2, -1.2, COL_X, -3.2, -4.3, -5.4):         # purlins
        spans = [(-ROOF_END, BRIDGE[0] - 0.4), (BRIDGE[1] + 0.4, ROOF_END)] if x >= COL_X else [(-ROOF_END, STAIR_Y + 3.0), (BRIDGE[1] + 0.4, ROOF_END)]
        for a, b in spans:
            z = slope_z(x) - 0.045
            m = max(1, round((b - a) / 12.0))
            for i in range(m):
                box(iron, (x - 0.03, a + (b - a) * i / m, z - 0.04), (x + 0.03, a + (b - a) * (i + 1) / m, z + 0.04))


def build_services(k: Kit, col: bpy.types.Collection) -> None:
    """Tubes on their conduit, fans, speakers, cameras, hanging boards."""
    tube_m, white, iron, dark, steel = k.bm("m_tube"), k.bm("m_column"), k.bm("m_truss"), k.bm("m_dark"), k.bm("m_steel")
    for r, i, x, y, z in tubes():
        box(white, (x - 0.055, y - 0.64, z), (x + 0.055, y + 0.64, z + 0.055), 0.010)
        cyl(tube_m if (r, i) not in DEAD_TUBES else k.bm("m_cup"), 0.015, 1.18, (x, y, z - 0.022), "Y", 8)
        for s in (-0.60, 0.60):
            box(dark, (x - 0.02, y + s - 0.012, z - 0.045), (x + 0.02, y + s + 0.012, z))
            tube(iron, [(x, y + s * 0.8, z + 0.05), (x, y + s * 0.8, z + 0.36)], 0.006, 5)
        tube(iron, [(x, y - 1.5, z + 0.37), (x, y + 1.5, z + 0.37)], 0.024, 6)
    for i, y in enumerate(columns()):
        if BRIDGE[0] - 0.4 < y < BRIDGE[1] + 0.4:
            continue
        # horn speaker, conduit and switch box on the column
        if i % 2 == 0:
            cyl(k.bm("m_paper"), 0.055, 0.24, (COL_X + 0.32, y, 2.92), "X", 14, r_top=0.15)
            box(dark, (COL_X + 0.15, y - 0.05, 2.87), (COL_X + 0.21, y + 0.05, 2.97))
        tube(steel, [(COL_X - 0.175, y + 0.09, 1.0), (COL_X - 0.175, y + 0.09, 3.5)], 0.012, 6)
        box(k.bm("m_grey"), (COL_X - 0.24, y - 0.10, 1.68), (COL_X - 0.155, y + 0.12, 1.96), 0.008)
        F.sign(k, ("second", "first", "ladies")[i % 3], (COL_X + 0.17, y, 2.12), 0.24, 0.48, "+x", depth=0.012)
        F.sign(k, "platform", (COL_X, y + 0.17, 2.45), 0.30, 0.30, "+y", depth=0.012)
        # fan under every other truss bay
        if i % 2 == 1 and y < STAIR_Y:
            fx, fy = -3.3, y + 3.0
            tube(iron, [(fx, fy, 4.1), (fx, fy, 3.35)], 0.012, 6)
            cyl(k.bm("m_grey"), 0.10, 0.12, (fx, fy, 3.30), segs=14)
            for b in range(3):
                a = math.tau * b / 3 + i
                c, s = math.cos(a), math.sin(a)
                pts = [(0.10, -0.05), (0.62, -0.075), (0.62, 0.065), (0.10, 0.05)]
                lo = [k.bm("m_grey").verts.new((fx + u * c - v * s, fy + u * s + v * c, 3.29 + v * 0.25)) for u, v in pts]
                hi = [k.bm("m_grey").verts.new((v.co.x, v.co.y, v.co.z + 0.006)) for v in lo]
                g = k.bm("m_grey")
                g.faces.new(hi)
                g.faces.new(list(reversed(lo)))
                for e in range(4):
                    g.faces.new((lo[e], lo[(e + 1) % 4], hi[(e + 1) % 4], hi[e]))
    for n, y in enumerate((-13.4, 7.6)):                                    # cameras
        tube(iron, [(-0.9, y, 3.9), (-0.9, y, 3.12)], 0.015, 6)
        cyl(k.bm("m_paper"), 0.075, 0.09, (-0.9, y, 3.08), segs=14)
        cyl(dark, 0.062, 0.05, (-0.9, y, 3.01), segs=14, r_top=0.070)
    # train indicators, square to the platform, readable from both ends
    for n, y in enumerate((-10.5, 4.5)):
        x, z = 0.15, 2.86
        for s in (-0.55, 0.55):
            tube(iron, [(x + s, y, z + 0.2), (x + s, y, 3.95)], 0.014, 6)
        box(k.bm("m_led"), (x - 0.80, y - 0.10, z - 0.23), (x + 0.80, y + 0.10, z + 0.23), 0.012)
        box(dark, (x - 0.74, y - 0.104, z - 0.17), (x + 0.74, y + 0.104, z + 0.17))
        F.marker(col, f"Led_{n}a", (x, y + 0.108, z), 180.0)
        F.marker(col, f"Led_{n}b", (x, y - 0.108, z), 0.0)
    y = -1.8                                                               # clock
    tube(iron, [(-0.7, y, 4.0), (-0.7, y, 3.05)], 0.014, 6)
    box(k.bm("m_led"), (-1.02, y - 0.05, 2.78), (-0.38, y + 0.05, 3.05), 0.01)
    F.marker(col, "Clock_0a", (-0.7, y + 0.054, 2.915), 180.0)
    F.marker(col, "Clock_0b", (-0.7, y - 0.054, 2.915), 0.0)


def build_boards(k: Kit, col: bpy.types.Collection) -> None:
    """Yellow station name boards: a big one on posts facing the train, others on the wall and ends."""
    yel, iron, con = k.bm("m_signyellow"), k.bm("m_truss"), k.bm("m_concrete")
    for n, (x, y, w, h, z) in enumerate(((-3.55, 0.0, 2.5, 1.12, 2.02), (F.WALL_X + 0.09, -21.0, 2.0, 0.90, 2.15), (F.WALL_X + 0.09, 9.0, 2.0, 0.90, 2.55), (-3.55, 33.0, 2.5, 1.12, 2.02), (-3.55, -33.0, 2.5, 1.12, 2.02))):
        box(yel, (x - 0.02, y - w / 2, z - h / 2), (x + 0.02, y + w / 2, z + h / 2), 0.004)
        for e in (-1, 1):
            box(k.bm("m_dark"), (x + 0.0195, y - w / 2 + 0.03, z + e * (h / 2 - 0.035) - 0.008), (x + 0.0215, y + w / 2 - 0.03, z + e * (h / 2 - 0.035) + 0.008))
        if x > F.WALL_X + 1.0:
            for s in (-1, 1):
                tube(iron, [(x - 0.05, y + s * (w / 2 - 0.12), 0.0), (x - 0.05, y + s * (w / 2 - 0.12), z + h / 2 + 0.05)], 0.036, 10)
                box(con, (x - 0.17, y + s * (w / 2 - 0.12) - 0.12, 0.0), (x + 0.07, y + s * (w / 2 - 0.12) + 0.12, 0.10), 0.02)
        F.marker(col, f"Name_{n}", (x + 0.024, y, z), 90.0)
    for i, y in enumerate((-17.0, 1.2, 19.0)):
        F.sign(k, "gap", (EDGE - 0.02 - 0.0, y, -0.42), 0.9, 0.45, "+x", depth=0.01)
    F.sign(k, "nocross", (F.WALL_X + 0.04, 1.9, 1.95), 1.5, 0.75, "+x")
    for name, y, z, h in (("chai", -24.4, 1.85, 0.72), ("missing", -18.6, 1.75, 0.95), ("mattress", 3.6, 1.9, 0.62), ("rooms", 12.0, 2.15, 0.60), ("tuition", -27.4, 1.85, 0.66), ("missing", -3.6, 1.72, 0.86), ("clinic", 0.6, 1.75, 0.95)):
        F.poster(k, name, y, z, h)


def build_ends(k: Kit) -> None:
    """Sodium lamps on the open ends of the platform."""
    iron, lamp = k.bm("m_truss"), k.bm("m_sodium")
    for y in (-33.0, 33.0):
        bent_tube(iron, [(-0.6, y, 0.0), (-0.6, y, 4.9), (0.75, y, 5.15)], 0.05, 0.5, 8, 4)
        box(iron, (0.55, y - 0.13, 5.09), (1.10, y + 0.13, 5.20), 0.03)
        box(lamp, (0.62, y - 0.09, 5.07), (1.04, y + 0.09, 5.092))


def build_collider(col: bpy.types.Collection) -> None:
    """One invisible trimesh: deck, walls, columns and furniture boxes."""
    import bmesh
    bm = bmesh.new()
    x = F.WALL_X
    boxes = [((x - 0.4, -HALF - 1, -0.5), (EDGE, HALF + 1, 0.0)), ((x - 0.4, -HALF - 1, 0.0), (x, HALF + 1, 3.0)),
             ((x, -4.0 + 8.4, 0.0), (x + 1.85, 7.4, 2.6)), ((x, -15.0, 0.0), (x + 1.4, -12.4, 2.6)), ((x, -17.9, 0.0), (x + 0.45, -16.3, 1.8)),
             ((x, 9.9, 0.0), (x + 0.6, 11.95, 1.8)), ((x + 0.3, STAIR_Y, 0.0), (x + 2.7, BRIDGE[1], 2.6)),
             ((-3.75, -1.3, 0.0), (-3.4, 1.3, 2.6))]
    boxes += [((COL_X - 0.27, y - 0.27, 0.0), (COL_X + 0.27, y + 0.27, 3.0)) for y in columns()]
    boxes += [((bx - 0.55, y - 0.95, 0.0), (bx + 0.07, y + 0.95, 0.95)) for bx, y in BENCHES]
    boxes += [((BIN_X - 0.2, y - 0.25, 0.0), (BIN_X + 0.2, y + 0.75, 0.75)) for y in BIN_YS]
    boxes += [((COL_X + 0.2, 8.2, 0.0), (COL_X + 0.75, 8.8, 1.9))]
    for lo, hi in boxes:
        box(bm, lo, hi)
    me = bpy.data.meshes.new("StationSolid")
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new("StationSolid-colonly", me)
    o.hide_render = True
    col.objects.link(o)


BENCHES = ((-2.75, -12.0), (-2.75, -5.6), (-2.75, 6.0), (-2.75, 12.0), (-2.75, -18.0), (-2.75, -24.0))
BIN_X, BIN_YS = COL_X, (-14.2, 3.9)


def build_furniture(k: Kit, col: bpy.types.Collection) -> None:
    for i, (x, y) in enumerate(BENCHES):
        F.bench(k, col, x, y, i)
    F.tea_stall(k, col, 4.4)
    F.shut_stall(k, -15.0)
    F.ticket_machines(k, -17.5)
    F.water_taps(k, 10.9)
    F.weighing_machine(k, COL_X + 0.48, 8.5)
    F.fire_buckets(k, -11.0)
    for y in BIN_YS:
        F.bins(k, BIN_X, y)
    F.bridge_stair(k, STAIR_Y, 1.0, BRIDGE_Z)
    F.marker(col, "Dog_0", (0.75, 5.0, 0.0), 25.0)


def light_rig() -> None:
    rig = get_or_create_collection("_bake_lights")
    for r, i, x, y, z in tubes():
        if (r, i) not in DEAD_TUBES:
            add_area_light(f"T{r}_{i}", rig, (x, y, z - 0.045), (0.0, 0.0, 0.0), TUBE_W, (0.90, 1.0, 0.93), 0.05, 1.18)
    for y in (-33.0, 33.0):
        add_area_light(f"Na{y:.0f}", rig, (0.83, y, 5.05), (0.0, 0.0, 0.0), SODIUM_W, (1.0, 0.58, 0.22), 0.18, 0.42)
    add_area_light("Bulb", rig, (F.WALL_X + 1.2, 6.0, 2.24), (0.0, 0.0, 0.0), BULB_W, (1.0, 0.66, 0.34), 0.10, 0.10)
    for i in range(6):
        add_area_light(f"Br{i}", rig, (F.WALL_X + 0.4 + i * 3.4, sum(BRIDGE) / 2, BRIDGE_Z + 2.3), (0.0, 0.0, 0.0), 60.0, (0.90, 1.0, 0.93), 1.18, 0.05)


def main(render_dir: Path | None = None, fast: bool = False, bake: bool = True) -> dict:
    scene = reset_scene("LastFast_Station")
    set_world_night(scene, (0.020, 0.024, 0.034), 1.0)
    col = get_or_create_collection("env_station")
    k = Kit("St", col, eye_z=1.6)
    build_deck(k)
    build_wall(k)
    build_roof(k)
    build_services(k, col)
    build_boards(k, col)
    build_ends(k)
    build_furniture(k, col)
    parts = k.build(grain={"m_seat": "Y", "m_roof": "Y"})
    build_collider(col)
    glow = ("m_tube", "m_sodium", "m_bulb", "m_warmpane", "m_screen")
    lm = [o for m, o in parts.items() if m not in glow]
    light_rig()
    if bake:
        add_lightmap_uv(lm, 0.0006, shrink={"m_truss": 0.22, "m_steel": 0.3, "m_grey": 0.35, "m_dark": 0.4, "m_cup": 1.6, "m_snack": 5.0, "m_bread": 5.0, "m_jar": 2.2, "m_benchgreen": 0.3, "m_roof": 0.5, "m_shutter": 0.6})
        parts["m_tube"].hide_render = True
        bake_lightmap(lm, "station", 1024 if fast else 2048, 24 if fast else 128)
        parts["m_tube"].hide_render = False
        render_env_pano("station", (0.4, 0.0, 1.55), 512 if fast else 1024, 32 if fast else 96)
    out = {"exports": [export_slim(col, "env/env_station.glb")], "previews": []}
    BLEND_DIR.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_DIR / "station.blend"), compress=True)
    if render_dir is not None:
        _enable_gpu_cycles(scene)
        scene.cycles.samples, scene.cycles.use_denoising = 40, True
        scene.view_settings.exposure = 0.0
        cams = get_or_create_collection("_cams")
        for name, a, b, lens in (("st_door", (2.6, -3.0, 1.62), (-4.0, 3.0, 1.4), 20.0), ("st_along", (0.4, -16.0, 1.62), (-0.9, 10.0, 1.6), 24.0), ("st_stall", (-0.6, 2.6, 1.62), (-5.6, 6.4, 1.4), 26.0), ("st_back", (0.6, 9.0, 1.62), (-2.5, -14.0, 1.5), 24.0)):
            out["previews"].append(render_preview(scene, add_camera(name, cams, a, b, lens), render_dir / f"{name}.png", 960, 540, 32))
    return out


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    pdir = Path(argv[argv.index("--previews") + 1]) if "--previews" in argv else None
    print("[build_station]", main(pdir, "--fast" in argv, "--no-bake" not in argv))
