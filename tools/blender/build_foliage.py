"""Render the leaf cards of the monsoon city: real little leaves, photographed on nothing.
  blender -b --factory-startup -P tools/blender/build_foliage.py
Writes assets/textures/env/tex_foliage_alb.png (colour + alpha)."""
from __future__ import annotations

import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bmesh
import bpy
from mathutils import Matrix, Vector

from foliage_layout import CELLS, COLS, ROWS
from lf_common import ROOT, _enable_gpu_cycles, reset_scene

S = 1.0                       # one cell is one unit


def paint(name: str, rgb) -> bpy.types.Material:
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1.0)
    b.inputs["Roughness"].default_value = 0.6
    return m


class Bed:
    """Leaves of one cell, sorted by material."""

    def __init__(self, name: str, rng: random.Random) -> None:
        c, r = CELLS[name]
        self.o = Vector((c + 0.5, 0.0, ROWS - 1 - r + 0.0))
        self.rng = rng
        self.bms: dict[str, bmesh.types.BMesh] = {}

    def leaf(self, mat: str, at, ang: float, length: float, width: float, tip: float = 0.3, depth: float = 0.0, fold: float = 0.25) -> None:
        """A folded pointed blade growing from `at` (x, z) at `ang` (0 = up, clockwise)."""
        bm = self.bms.setdefault(mat, bmesh.new())
        rows = []
        n = 5
        roll = self.rng.uniform(-0.8, 0.8)
        for i in range(n + 1):
            t = i / n
            w = width * math.sin(math.pi * min(1.0, t ** 0.75 * (1.0 - tip) + tip * t)) * (1.0 if t < 0.98 else 0.05)
            droop = length * 0.12 * t * t
            rows.append([Vector((-w / 2, -fold * w, t * length - droop)), Vector((0.0, 0.0, t * length - droop)), Vector((w / 2, -fold * w, t * length - droop))])
        rot = Matrix.Rotation(ang, 3, "Y") @ Matrix.Rotation(roll, 3, "Z")
        vs = [[bm.verts.new(self.o + Vector((at[0], depth + self.rng.uniform(-0.02, 0.02), at[1])) + rot @ v) for v in row] for row in rows]
        for a, b in zip(vs, vs[1:]):
            for j in range(2):
                bm.faces.new((a[j], a[j + 1], b[j + 1], b[j]))

    def stem(self, mat: str, pts, r: float) -> None:
        from lf_geo import tube
        tube(self.bms.setdefault(mat, bmesh.new()), [tuple(self.o + Vector((x, 0.03, z))) for x, z in pts], r, 5)


def _green(rng: random.Random) -> str:
    return rng.choice(("leaf_a", "leaf_a", "leaf_b", "leaf_b", "leaf_c", "leaf_d"))


def _branching(b: Bed, tips: int, reach: float) -> list[tuple[float, float, float]]:
    out = []
    for i in range(tips):
        a = -1.25 + 2.5 * i / max(1, tips - 1) + b.rng.uniform(-0.12, 0.12)
        l = reach * b.rng.uniform(0.7, 1.0) * (1.0 - 0.25 * abs(a) / 1.25)
        p0, p1 = (0.0, 0.04), (math.sin(a) * l * 0.5, 0.10 + math.cos(a) * l * 0.55)
        p2 = (math.sin(a) * l, 0.08 + math.cos(a) * l * 0.95)
        b.stem("bark", [p0, p1, p2], 0.006)
        for p, q in ((p0, p1), (p1, p2)):
            for t in (0.35, 0.7, 1.0):
                out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t, a))
    return out


def broad(b: Bed) -> None:
    for x, z, a in _branching(b, 7, 0.46):
        for _ in range(4):
            b.leaf(_green(b.rng), (x, z), a + b.rng.uniform(-1.6, 1.6), b.rng.uniform(0.11, 0.17), b.rng.uniform(0.055, 0.085), depth=b.rng.uniform(-0.1, 0.1))


def fine(b: Bed) -> None:
    for x, z, a in _branching(b, 8, 0.46):
        for s in (-1, 1):
            ang = a + s * b.rng.uniform(0.5, 1.2)
            l = b.rng.uniform(0.10, 0.17)
            for i in range(9):
                t = (i + 1) / 9
                p = (x + math.sin(ang) * l * t, z + math.cos(ang) * l * t)
                for q in (-1, 1):
                    b.leaf(_green(b.rng), p, ang + q * 1.15, 0.036, 0.013, depth=b.rng.uniform(-0.1, 0.1))


def palm(b: Bed) -> None:
    """One frond, base at the left bottom corner, arching to the right."""
    pts = [(-0.47 + 0.92 * t, 0.10 + 0.95 * t - 0.62 * t * t) for t in (i / 24 for i in range(25))]
    b.stem("leaf_d", pts, 0.008)
    for i, (x, z) in enumerate(pts[2:]):
        t = i / 22
        l = 0.30 * math.sin(math.pi * (0.18 + 0.78 * t)) + 0.05
        for s in (-1, 1):
            b.leaf(_green(b.rng), (x, z), math.pi / 2 + s * (0.95 - 0.35 * t) - 0.15 + b.rng.uniform(-0.06, 0.06), l, 0.022, 0.1, depth=s * 0.02)


def bush(b: Bed) -> None:
    for _ in range(330):
        a, r = b.rng.uniform(-1.45, 1.45), 0.44 * math.sqrt(b.rng.random())
        b.leaf(_green(b.rng), (math.sin(a) * r, 0.02 + math.cos(a) * r * 1.6), a + b.rng.uniform(-1.0, 1.0), b.rng.uniform(0.06, 0.10), b.rng.uniform(0.028, 0.045), depth=b.rng.uniform(-0.15, 0.15))


def grass(b: Bed) -> None:
    for _ in range(150):
        x = b.rng.uniform(-0.36, 0.36)
        b.leaf(_green(b.rng), (x, 0.0), x * 0.9 + b.rng.uniform(-0.35, 0.35), b.rng.uniform(0.30, 0.90), b.rng.uniform(0.010, 0.020), 0.05, depth=b.rng.uniform(-0.1, 0.1), fold=0.4)


def creeper(b: Bed) -> None:
    for k in range(9):
        x = -0.42 + k * 0.105
        pts = [(x, 1.0)]
        for _ in range(int(b.rng.uniform(5, 13))):
            pts.append((pts[-1][0] + b.rng.uniform(-0.04, 0.04), pts[-1][1] - 0.075))
        b.stem("bark", pts, 0.004)
        for p in pts:
            for _ in range(4):
                b.leaf(_green(b.rng), (p[0] + b.rng.uniform(-0.03, 0.03), p[1] - 0.02), math.pi + b.rng.uniform(-1.3, 1.3), b.rng.uniform(0.05, 0.09), b.rng.uniform(0.04, 0.06), depth=b.rng.uniform(-0.1, 0.05))


def banana(b: Bed) -> None:
    for a, l in ((-0.75, 0.80), (-0.35, 0.92), (0.05, 0.95), (0.42, 0.90), (0.82, 0.76), (-1.1, 0.55), (1.15, 0.55)):
        b.leaf(_green(b.rng), (0.0, 0.0), a, l * 0.98, 0.20, 0.0, depth=b.rng.uniform(-0.1, 0.1), fold=0.2)


def twigs(b: Bed) -> None:
    for x, z, a in _branching(b, 9, 0.48):
        for _ in range(2):
            g = a + b.rng.uniform(-0.9, 0.9)
            l = b.rng.uniform(0.06, 0.16)
            b.stem("bark", [(x, z), (x + math.sin(g) * l, z + math.cos(g) * l)], 0.003)


def main() -> None:
    sc = reset_scene("LastFast_Foliage")
    for n, c in (("leaf_a", (0.055, 0.115, 0.030)), ("leaf_b", (0.085, 0.150, 0.040)), ("leaf_c", (0.130, 0.170, 0.055)), ("leaf_d", (0.040, 0.080, 0.028)), ("bark", (0.090, 0.065, 0.045))):
        paint(n, c)
    rng = random.Random(77)
    for name, fn in (("broad", broad), ("fine", fine), ("palm", palm), ("bush", bush), ("grass", grass), ("creeper", creeper), ("banana", banana), ("twigs", twigs)):
        bed = Bed(name, rng)
        fn(bed)
        for m, bm in bed.bms.items():
            me = bpy.data.meshes.new(f"{name}_{m}")
            bm.to_mesh(me)
            me.materials.append(bpy.data.materials[m])
            o = bpy.data.objects.new(me.name, me)
            sc.collection.objects.link(o)
    if sc.world is None:
        sc.world = bpy.data.worlds.new("w")
    sc.world.use_nodes = True
    bg = sc.world.node_tree.nodes["Background"]
    bg.inputs[0].default_value, bg.inputs[1].default_value = (1.0, 1.0, 1.0, 1.0), 1.6
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.type, cam.data.ortho_scale = "ORTHO", COLS
    cam.location, cam.rotation_euler = (COLS / 2, -5.0, ROWS / 2), (math.pi / 2, 0.0, 0.0)
    sc.collection.objects.link(cam)
    sc.camera = cam
    _enable_gpu_cycles(sc)
    sc.cycles.samples, sc.cycles.use_denoising = 48, False
    sc.view_settings.view_transform = "Standard"
    r = sc.render
    r.film_transparent = True
    r.resolution_x, r.resolution_y, r.resolution_percentage = 2048, 1024, 100
    r.image_settings.file_format, r.image_settings.color_mode, r.image_settings.color_depth = "PNG", "RGBA", "8"
    r.filepath = str(ROOT / "assets/textures/env/tex_foliage_alb.png")
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
