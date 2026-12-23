"""Things people carry or wear: phones, bags, newspaper, caps, sticks, lanterns.

Every piece is a small mesh skinned to one bone and handed to lf_makehuman before the atlas bake,
so a character and everything on them stays one mesh with one material. Only glowing parts
(phone screen, lantern flame) keep their own emissive material.
Positions come from the posed joint table, so gear always meets the hand or lap it belongs to.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable

import bmesh
import bpy
from mathutils import Matrix, Vector

from lf_common import bm_add_box, bm_add_cyl, bm_add_sphere, bm_add_torus

RGB = tuple[float, float, float]
BLACK, STEEL, BRASS, LEATHER, WOOD = (0.012, 0.012, 0.014), (0.42, 0.43, 0.44), (0.45, 0.32, 0.10), (0.10, 0.045, 0.022), (0.26, 0.13, 0.05)


SOLE_M = 0.014      # chappal sole thickness


@dataclass
class Item:
    name: str
    bm: bmesh.types.BMesh
    bone: str
    color: RGB = (0.5, 0.5, 0.5)
    texture: str = ""            # file under source_assets/makehuman_src/derived/
    glow: str = ""               # own emissive material instead of the atlas
    budget: int = 500


def _hand(J: dict, s: str) -> Matrix:
    """Hand space: X = towards the index finger, Y = along the fingers, Z = out of the palm; origin = grip."""
    f = (J[f"hand_{s}"] - J[f"wrist_{s}"]).normalized()
    n = J[f"grip_{s}"] - J[f"hand_{s}"]
    n = (n - f * n.dot(f)).normalized()
    x = f.cross(n) if s == "r" else n.cross(f)
    # right-handed for the right hand; mirrored for the left, which is what a mirrored prop needs
    return Matrix.Translation(J[f"grip_{s}"]) @ Matrix((x, f, n)).transposed().to_4x4()


def _moved(bm: bmesh.types.BMesh, m: Matrix) -> bmesh.types.BMesh:
    bm.transform(m)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def _box(size, center=(0, 0, 0), rot=(0, 0, 0), bevel=0.0, seg=2) -> bmesh.types.BMesh:
    bm = bmesh.new()
    bm_add_box(bm, size, center, rot, bevel, seg)
    return bm


def phone(J: dict, s: str = "r", case: RGB = BLACK) -> list[Item]:
    H = _hand(J, s)
    # The top edge points past the index finger, tilted a little along the fingers.
    P = H @ Matrix.Translation((0.012, -0.004, 0.004)) @ Matrix.Rotation(math.radians(-90 + 18), 4, "Z")
    body = _moved(_box((0.076, 0.158, 0.009), bevel=0.006, seg=3), P)
    scr = bmesh.new()
    q = [scr.verts.new(P @ Vector((x * 0.035, y * 0.074, 0.0052))) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    f = scr.faces.new(q)
    uv = scr.loops.layers.uv.verify()
    for lp, c in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        lp[uv].uv = c
    return [Item("phone", body, f"hand_{s}", case, budget=160), Item("screen", scr, f"hand_{s}", glow="phone_screen")]


def _rounded_bag(size, bevel: float) -> bmesh.types.BMesh:
    bm = _box(size, bevel=bevel, seg=4)
    w, d, h = size
    for v in bm.verts:   # soft sides: fuller low down, slack at the top
        k = (v.co.z / h + 0.5)
        v.co.x *= 1.04 - 0.14 * k * k
        v.co.y *= 1.08 - 0.26 * k * k
    return bm


def backpack(J: dict, color: RGB = (0.02, 0.025, 0.045), trim: RGB = (0.05, 0.05, 0.055)) -> list[Item]:
    """The office backpack, hugged on the lap the way everyone does it in a crowded local."""
    y = max(J["belly"].y + 0.105, J["lap_l"].y - 0.02)
    M = Matrix.Translation((0.0, y, J["lap_l"].z + 0.205)) @ Matrix.Rotation(-0.10, 4, "X")
    main = _moved(_rounded_bag((0.31, 0.17, 0.42), 0.055), M)
    pocket = _moved(_rounded_bag((0.24, 0.07, 0.22), 0.03), M @ Matrix.Translation((0, 0.095, -0.075)))
    zipb = bmesh.new()
    bm_add_torus(zipb, 0.1, 0.0035, (0, 0, 0), (math.pi / 2, 0, 0), 20, 5)
    for v in zipb.verts:
        v.co.x *= 1.28
        v.co.z = v.co.z * 1.45 + 0.03
    zipb = _moved(zipb, M @ Matrix.Translation((0, 0.086, 0.0)))
    loop = bmesh.new()
    bm_add_torus(loop, 0.045, 0.009, (0, 0, 0.215), (math.pi / 2, 0, 0), 16, 6)
    return [Item("bag", main, "hips", color, budget=420), Item("bagpocket", pocket, "hips", tuple(c * 1.25 for c in color), budget=220),
            Item("bagzip", zipb, "hips", trim, budget=160), Item("bagloop", _moved(loop, M), "hips", trim, budget=120)]


def handbag(J: dict, color: RGB = LEATHER, cloth: bool = False) -> list[Item]:
    size = (0.33, 0.12, 0.26) if cloth else (0.30, 0.13, 0.20)
    M = Matrix.Translation((0.02, J["belly"].y + 0.10, J["lap_l"].z + size[2] * 0.5 - 0.005)) @ Matrix.Rotation(-0.12, 4, "X")
    main = _moved(_rounded_bag(size, 0.035), M)
    out = [Item("purse", main, "hips", color, texture="fabrics/gamcha.png" if cloth else "", budget=360)]
    for k in (-1, 1):
        h = bmesh.new()
        bm_add_torus(h, 0.075, 0.006, (0, k * 0.03, size[2] * 0.5), (math.pi / 2 + k * 0.35, 0, 0), 18, 5)
        out.append(Item(f"purseh{k}", _moved(h, M), "hips", tuple(c * 0.7 for c in color), budget=130))
    if not cloth:
        b = _moved(_box((0.035, 0.008, 0.022), (0, 0.068, 0.02), bevel=0.003), M)
        out.append(Item("purseclip", b, "hips", BRASS, budget=60))
    return out


def tiffin(J: dict) -> list[Item]:
    """A steel dabba in its cloth sling, standing on the lap."""
    M = Matrix.Translation((0.03, J["belly"].y + 0.12, J["lap_l"].z + 0.10))
    bm = bmesh.new()
    for i in range(3):
        bm_add_cyl(bm, 0.064, 0.058, (0, 0, -0.07 + i * 0.062), segs=24)
        bm_add_cyl(bm, 0.067, 0.006, (0, 0, -0.041 + i * 0.062), segs=24)
    clamp = bmesh.new()
    bm_add_box(clamp, (0.016, 0.142, 0.19), (0, 0, 0), bevel=0.003)
    bm_add_torus(clamp, 0.05, 0.005, (0, 0, 0.10), (math.pi / 2, 0, math.pi / 2), 16, 5)
    return [Item("dabba", _moved(bm, M), "hips", STEEL, budget=420), Item("clamp", _moved(clamp, M), "hips", (0.2, 0.2, 0.21), budget=200)]


def newspaper(J: dict) -> list[Item]:
    """Folded in half and held by both edges (hand_r carries it; the left hand follows in the clip)."""
    H = _hand(J, "r")
    bm = bmesh.new()
    n, w, h = 10, 0.30, 0.36
    grid = []
    for i in range(n + 1):
        for j in range(5):
            x, y = (i / n) * w, (j / 4 - 0.5) * h
            z = 0.012 * math.sin(i / n * math.pi) + 0.018 * abs(i / n - 0.5)
            grid.append(bm.verts.new((x, y, z)))
    uv = bm.loops.layers.uv.verify()
    for i in range(n):
        for j in range(4):
            ids = (i * 5 + j, (i + 1) * 5 + j, (i + 1) * 5 + j + 1, i * 5 + j + 1)
            f = bm.faces.new([grid[k] for k in ids])
            for lp, k in zip(f.loops, ids):
                lp[uv].uv = (1.0 - (k // 5) / n, (k % 5) / 4)
    # paper X runs away from the right hand (towards the left), paper Y runs up past the index finger
    R = Matrix(((0, 1, 0), (1, 0, 0), (0, 0, -1))).to_4x4()
    bm.transform(H @ Matrix.Translation((0.03, -0.01, 0.0)) @ R)
    return [Item("paper", bm, "hand_r", texture="newspaper.png", budget=90)]


def glasses(J: dict, color: RGB = BLACK) -> list[Item]:
    e = (J["eye_l"] + J["eye_r"]) * 0.5
    bm = bmesh.new()
    for s in ("l", "r"):
        c = J[f"eye_{s}"]
        bm_add_torus(bm, 0.0205, 0.0014, (c.x, c.y + 0.026, c.z - 0.002), (math.pi / 2, 0, 0), 20, 5)
        sx = 1.0 if c.x > 0 else -1.0
        bm_add_box(bm, (0.0025, 0.105, 0.003), (c.x + sx * 0.0225 + sx * 0.012, c.y - 0.022, c.z + 0.004), (0, 0, -sx * 0.16))
    bm_add_box(bm, (0.018, 0.0025, 0.0025), (e.x, e.y + 0.028, e.z + 0.002))
    return [Item("specs", _moved(bm, Matrix.Identity(4)), "head", color, budget=420)]


def headphones(J: dict, color: RGB = (0.03, 0.03, 0.035)) -> list[Item]:
    e = (J["eye_l"] + J["eye_r"]) * 0.5
    top = J["head_top"]
    bm = bmesh.new()
    cy = e.y - 0.095
    r = 0.082
    cz = top.z - r + 0.012
    for i in range(18):
        a = math.pi * i / 17
        bm_add_box(bm, (0.018, 0.022, 0.006), (math.cos(a) * r, cy, cz + math.sin(a) * r), (0, -a + math.pi / 2, 0), 0.002, 1)
    for sx in (-1, 1):
        bm_add_cyl(bm, 0.034, 0.03, (sx * (r + 0.002), cy, e.z - 0.012), (0, math.pi / 2, 0), 20, 0.032)
    return [Item("cans", _moved(bm, Matrix.Identity(4)), "head", color, budget=520)]


def watch(J: dict, strap: RGB = LEATHER) -> list[Item]:
    a, b = J["elbow_l"], J["wrist_l"]
    d = (b - a).normalized()
    M = Matrix.Translation(b - d * 0.022) @ d.to_track_quat("Z", "X").to_matrix().to_4x4()
    bm = bmesh.new()
    bm_add_cyl(bm, 0.031, 0.02, (0, 0, 0), segs=20, cap=False)
    for v in bm.verts:
        v.co.x *= 0.86
    face = bmesh.new()
    H = _hand(J, "l").to_3x3()
    back = -(H @ Vector((0, 0, 1)))
    bm_add_cyl(face, 0.017, 0.008, (0, 0, 0), segs=18)
    F = Matrix.Translation(b - d * 0.022 + back * 0.029) @ back.to_track_quat("Z", "X").to_matrix().to_4x4()
    return [Item("strap", _moved(bm, M), "forearm_l", strap, budget=90), Item("dial", _moved(face, F), "forearm_l", STEEL, budget=90)]


def police_cap(J: dict) -> list[Item]:
    e, t = (J["eye_l"] + J["eye_r"]) * 0.5, J["head_top"]
    c = Vector((0.0, e.y - 0.080, t.z - 0.068))
    crown, band, peak = bmesh.new(), bmesh.new(), bmesh.new()
    bm_add_cyl(crown, 0.098, 0.040, (0, 0, 0.045), segs=28, radius_top=0.116)
    bm_add_cyl(crown, 0.116, 0.016, (0, 0, 0.072), segs=28, radius_top=0.090)
    for v in crown.verts:
        v.co.y *= 1.24
        v.co.z += max(0.0, v.co.y) * 0.16
    bm_add_cyl(band, 0.0985, 0.052, (0, 0, 0.002), segs=28)
    for v in band.verts:
        v.co.y *= 1.24
        if v.co.z > 0.0:
            v.co.z += max(0.0, v.co.y) * 0.16 + 0.008    # up into the raised front of the crown
    # the peak: a crescent that starts inside the band and dips over the brow
    bm_add_cyl(peak, 0.092, 0.005, (0, 0.075, 0.0), segs=28)
    for v in list(peak.verts):
        v.co.y = max(v.co.y, 0.084)
        v.co.z -= 0.006 + (v.co.y - 0.084) * 0.42 + abs(v.co.x) * 0.10
    M = Matrix.Translation(c) @ Matrix.Rotation(-0.06, 4, "X")
    return [Item("crown", _moved(crown, M), "head", texture="fabrics/khaki.png", budget=260), Item("band", _moved(band, M), "head", BLACK, budget=130),
            Item("peak", _moved(peak, M), "head", (0.02, 0.012, 0.008), budget=120)]


def belt(J: dict, color: RGB = LEATHER) -> list[Item]:
    bm = bmesh.new()
    n = 28
    ring = J["belt"]    # list of (x, y, z) around the waist
    for i, p in enumerate(ring):
        q = ring[(i + 1) % len(ring)]
        d = (Vector((q.x, q.y, 0)) - Vector((p.x, p.y, 0)))
        if d.length < 1e-4:
            continue
        a = bm.verts.new((p.x, p.y, p.z - 0.021)); b = bm.verts.new((q.x, q.y, q.z - 0.021))
        c = bm.verts.new((q.x, q.y, q.z + 0.021)); e = bm.verts.new((p.x, p.y, p.z + 0.021))
        bm.faces.new((a, b, c, e))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    front = max(ring, key=lambda v: v.y)
    buckle = _box((0.052, 0.006, 0.046), (front.x, front.y + 0.004, front.z), bevel=0.004)
    return [Item("belt", bm, "hips", color, budget=2 * n * 2), Item("buckle", buckle, "hips", BRASS, budget=60)]


def lathi(J: dict) -> list[Item]:
    """The constable's bamboo stick, gripped near the top, hanging beside the leg."""
    g = J["grip_r"]
    bm = bmesh.new()
    L = 1.02
    bm_add_cyl(bm, 0.0135, L, (0, 0, -L * 0.5 + 0.16), segs=12, radius_top=0.0155)
    for k in range(5):
        bm_add_torus(bm, 0.0145, 0.002, (0, 0, 0.08 - k * 0.21), major_segs=12, minor_segs=5)
    M = Matrix.Translation(g) @ Matrix.Rotation(-0.05, 4, "X")
    return [Item("lathi", _moved(bm, M), "hand_r", WOOD, budget=420)]


def ticket_pad(J: dict) -> list[Item]:
    H = _hand(J, "l")
    M = H @ Matrix.Translation((0.0, 0.02, 0.0))
    pad = _moved(_box((0.085, 0.15, 0.014), bevel=0.002, seg=1), M)
    top = _moved(_box((0.080, 0.142, 0.003), (0, 0, 0.0085)), M)
    return [Item("pad", pad, "hand_l", (0.05, 0.012, 0.012), budget=60), Item("sheet", top, "hand_l", (0.62, 0.60, 0.50), budget=20)]


def name_plate(J: dict) -> list[Item]:
    p = J["breast_r"]
    return [Item("plate", _box((0.062, 0.005, 0.017), (p.x, p.y + 0.004, p.z), bevel=0.002, seg=1), "chest", BRASS, budget=40)]


def lantern(J: dict) -> list[Item]:
    g = J["grip_r"]
    bm = bmesh.new()
    bm_add_torus(bm, 0.055, 0.003, (0, 0, -0.035), (math.pi / 2, 0, 0), 20, 5)
    bm_add_cyl(bm, 0.052, 0.028, (0, 0, -0.275), segs=20)
    bm_add_cyl(bm, 0.030, 0.035, (0, 0, -0.095), segs=16, radius_top=0.016)
    bm_add_cyl(bm, 0.047, 0.010, (0, 0, -0.118), segs=20)
    for k in range(4):
        a = k * math.pi / 2 + 0.4
        bm_add_cyl(bm, 0.0032, 0.145, (math.cos(a) * 0.046, math.sin(a) * 0.046, -0.19), segs=6)
    fl = bmesh.new()
    bm_add_sphere(fl, 0.034, (0, 0, -0.195), (1, 1, 1.35), 14, 10)
    M = Matrix.Translation(g)
    return [Item("lantern", _moved(bm, M), "hand_r", (0.16, 0.05, 0.03), budget=620), Item("flame", _moved(fl, M), "hand_r", glow="lantern_flame")]


def chappals(J: dict, color: RGB = (0.055, 0.028, 0.015)) -> list[Item]:
    """Flat leather sandals cut to the wearer's own feet: sole, and a band over the instep."""
    skin = J["_skin"]
    out = []
    for s in ("l", "r"):
        g = skin.vertex_groups[f"shin_{s}"].index
        pts = [v.co.copy() for v in skin.data.vertices if v.co.z < SOLE_M + 0.10 and any(x.group == g and x.weight > 0.5 for x in v.groups)]
        low = [p for p in pts if p.z < SOLE_M + 0.035]
        if not low:
            continue
        c = sum(low, Vector()) / len(low)
        hull = _hull([(p.x, p.y) for p in low])
        bm = bmesh.new()
        ring = [(c.x + (x - c.x) * 1.07, c.y + (y - c.y) * 1.035) for x, y in hull]
        lo = [bm.verts.new((x, y, 0.0)) for x, y in ring]
        hi = [bm.verts.new((x, y, SOLE_M)) for x, y in ring]
        bm.faces.new(lo[::-1]); bm.faces.new(hi)
        for i in range(len(ring)):
            j = (i + 1) % len(ring)
            bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
        out.append(Item(f"sole_{s}", _moved(bm, Matrix.Identity(4)), f"shin_{s}", tuple(k * 0.6 for k in color), budget=140))
        y0, y1 = min(p.y for p in low), max(p.y for p in low)
        band = bmesh.new()
        rows = []
        for f in (0.60, 0.665, 0.73, 0.795):
            yy = y0 + (y1 - y0) * f
            sl = [p for p in pts if abs(p.y - yy) < 0.016]
            if len(sl) < 4:
                continue
            x0, x1, top = min(p.x for p in sl), max(p.x for p in sl), max(p.z for p in sl)
            cx, rx, h = (x0 + x1) / 2, (x1 - x0) / 2 + 0.005, top - SOLE_M + 0.006
            rows.append([band.verts.new((cx - math.cos(a) * rx * (1.0 if 0.1 < k / 12 < 0.9 else 1.03), yy, SOLE_M * 0.6 + max(0.0, math.sin(a)) ** 0.62 * h))
                         for k in range(13) for a in (math.pi * k / 12,)])
        for a, b in zip(rows, rows[1:]):
            for k in range(12):
                band.faces.new((a[k], a[k + 1], b[k + 1], b[k]))
        bmesh.ops.recalc_face_normals(band, faces=band.faces)
        out.append(Item(f"band_{s}", band, f"shin_{s}", color, budget=110))
    return out


def _hull(pts: list[tuple[float, float]]) -> list[tuple[float, float]]:
    pts = sorted(set(pts))
    def half(seq):
        h: list[tuple[float, float]] = []
        for p in seq:
            while len(h) >= 2 and (h[-1][0] - h[-2][0]) * (p[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (p[0] - h[-2][0]) <= 0:
                h.pop()
            h.append(p)
        return h[:-1]
    return half(pts) + half(pts[::-1])


def helmet(J: dict, color: RGB = (0.62, 0.36, 0.03)) -> list[Item]:
    e, t = (J["eye_l"] + J["eye_r"]) * 0.5, J["head_top"]
    bm = bmesh.new()
    bm_add_sphere(bm, 0.118, (0, 0, 0), (1.0, 1.16, 0.88), 28, 16)
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, -0.012), plane_no=(0, 0, -1), clear_outer=True)
    bm_add_torus(bm, 0.119, 0.006, (0, 0, -0.012), major_segs=28, minor_segs=6)
    for v in bm.verts:
        if v.co.z < 0.0 and v.co.y > 0.02:
            v.co.y *= 1.16
    M = Matrix.Translation((0, e.y - 0.088, t.z - 0.072))
    return [Item("helmet", _moved(bm, M), "head", color, budget=520)]


def kettle(J: dict) -> list[Item]:
    g = J["grip_r"]
    bm = bmesh.new()
    bm_add_torus(bm, 0.062, 0.006, (0, 0, -0.055), (0, math.pi / 2, 0), 20, 6)
    bm_add_cyl(bm, 0.088, 0.13, (0, 0, -0.19), segs=26, radius_top=0.066)
    bm_add_cyl(bm, 0.066, 0.022, (0, 0, -0.114), segs=26, radius_top=0.024)
    bm_add_sphere(bm, 0.011, (0, 0, -0.097), segs=10, rings=6)
    bm_add_cyl(bm, 0.017, 0.14, (0, 0.118, -0.165), (-0.85, 0, 0), 12, 0.009)
    return [Item("kettle", _moved(bm, Matrix.Translation(g)), "hand_r", (0.50, 0.50, 0.50), budget=760)]


GEAR: dict[str, Callable[..., list[Item]]] = {
    f.__name__: f for f in (phone, backpack, handbag, tiffin, newspaper, glasses, headphones, watch, police_cap, belt, lathi, ticket_pad,
                            name_plate, lantern, helmet, kettle, chappals)
}


def make(specs: list, J: dict) -> list[Item]:
    """`specs`: gear names, or (name, kwargs) pairs."""
    out: list[Item] = []
    for s in specs:
        name, kw = (s, {}) if isinstance(s, str) else s
        out.extend(GEAR[name](J, **kw))
    return out


def glow_material(kind: str) -> bpy.types.Material:
    """Emissive materials; Godot's MaterialLibrary owns the final look of these names."""
    name = f"mat_{kind}_emi"
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    col = (0.55, 0.72, 1.0) if kind == "phone_screen" else (1.0, 0.55, 0.18)
    b.inputs["Base Color"].default_value = (0.02, 0.02, 0.02, 1.0)
    b.inputs["Emission Color"].default_value = (*col, 1.0)
    b.inputs["Emission Strength"].default_value = 1.6 if kind == "phone_screen" else 9.0
    b.inputs["Roughness"].default_value = 0.2
    return m
