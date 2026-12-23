"""Pieces of the world beside the line, for build_scenery.py. Space: X to the right of the train,
Y the way it runs, Z up; the coach floor is 0, rail tops are at RAIL. `s` is the side (-1 / +1);
x arguments count outwards from the track centre. Nothing solid may stand nearer than CLEAR, because
a platform can lie there."""
from __future__ import annotations

import math
import random

import bpy
from mathutils import Matrix, Vector

from facade_layout import BAY_M, CELLS, cell_uv
from foliage_layout import leaf_uv
from lf_geo import box, cyl, extrude_profile, quad, tube
from lf_mats import Kit
from poster_layout import poster_uv

SEG = 24.0
HALF = SEG / 2
RAIL, BED, GROUND = -1.15, -1.32, -1.70
CLEAR = 10.8
UP = Vector((0.0, 0.0, 1.0))


class Scene:
    """One segment being built: geometry, lamps to bake, and glows for the game."""

    def __init__(self, k: Kit, col: bpy.types.Collection, seed: int) -> None:
        self.k, self.col, self.rng = k, col, random.Random(seed)
        self.lamps: list[tuple] = []
        self.halos = 0
        for m in ("m_facade", "m_leaf", "m_wallads"):
            k.manual_uv.add(m)

    def lamp(self, at, colour, watts: float, halo: float = 0.0, size: float = 0.25) -> None:
        """`halo` > 0 also leaves a glow of that size (metres) for the game."""
        self.lamps.append((at, colour, watts, size))
        if halo > 0.0:
            kind = "Na" if colour[2] < 0.4 else ("Red" if colour[1] < 0.3 else "Tube")
            o = bpy.data.objects.new(f"Halo_{kind}_{self.halos}_{int(halo * 100)}", None)
            o.location = at
            self.col.objects.link(o)
            self.halos += 1


SODIUM, TUBE, BULB, RED = (1.0, 0.56, 0.20), (0.85, 1.0, 0.92), (1.0, 0.62, 0.30), (1.0, 0.06, 0.03)


# --- ground and railway ------------------------------------------------------------------------

def ground(sc: Scene, m: str, x0: float, x1: float, z: float, step: float = 2.0, bumps: float = 0.0) -> None:
    """A lit ground sheet (small enough cells to hold the light of a lamp). Edges match the next segment."""
    bm = sc.k.bm(m)
    nx, ny = max(1, round(abs(x1 - x0) / step)), round(SEG / step)
    a, b = min(x0, x1), max(x0, x1)

    def h(i: int, j: int) -> float:
        j %= ny
        return bumps * (math.sin(i * 2.1 + j * 0.9) + math.sin(i * 0.7 - j * 1.7)) * 0.5 if bumps else 0.0
    vs = [[bm.verts.new((a + (b - a) * i / nx, -HALF + SEG * j / ny, z + h(i, j))) for i in range(nx + 1)] for j in range(ny + 1)]
    for j in range(ny):
        for i in range(nx):
            bm.faces.new((vs[j][i], vs[j][i + 1], vs[j + 1][i + 1], vs[j + 1][i]))


def track(sc: Scene, x: float) -> None:
    """Concrete sleepers, flat-bottom rails and clips on a shouldered ballast bed."""
    con, rail = sc.k.bm("m_concrete"), sc.k.bm("m_rail")
    n = int(SEG / 0.6)
    for i in range(n):
        y = -HALF + (i + 0.5) * 0.6
        box(con, (x - 1.30, y - 0.12, BED - 0.05), (x + 1.30, y + 0.12, RAIL - 0.165))
    for s in (-1, 1):
        c = x + s * 0.838
        box(rail, (c - 0.034, -HALF, RAIL - 0.04), (c + 0.034, HALF, RAIL))
        box(rail, (c - 0.010, -HALF, RAIL - 0.15), (c + 0.010, HALF, RAIL - 0.04))
        box(rail, (c - 0.068, -HALF, RAIL - 0.165), (c + 0.068, HALF, RAIL - 0.15))


def tracks(sc: Scene, xs=(-5.0, 0.0, 5.0), edge: float = 7.6, both: float | None = None) -> None:
    bm = sc.k.bm("m_ballast")
    other = edge if both is None else both
    prof = [(-other - 0.9, GROUND), (-other, BED - 0.05)] + [(-other + (edge + other) * i / 9, BED - 0.05) for i in range(1, 10)] + [(edge + 0.9, GROUND)]
    for j in range(16):
        a, b = -HALF + j * 1.5, -HALF + (j + 1) * 1.5
        for (x0, z0), (x1, z1) in zip(prof, prof[1:]):
            bm.faces.new([bm.verts.new(p) for p in ((x0, a, z0), (x1, a, z1), (x1, b, z1), (x0, b, z0))])
    for x in xs:
        track(sc, x)


def wires(sc: Scene, xs=(-5.0, 0.0, 5.0)) -> None:
    """Contact wire, catenary and droppers above every track."""
    bm = sc.k.bm("m_wire")
    for x in xs:
        tube(bm, [(x, -HALF, 4.45), (x, HALF, 4.45)], 0.008, 3, caps=False)
        sag = [(x, -HALF + SEG * i / 8, 5.62 - 0.55 * math.sin(math.pi * i / 8)) for i in range(9)]
        tube(bm, sag, 0.008, 3, caps=False)
        for p in sag[1:-1]:
            tube(bm, [p, (x, p[1], 4.45)], 0.004, 3, caps=False)


def portal(sc: Scene, y: float = -HALF + 0.05, half: float = 11.3) -> None:
    """Steel gantry across all tracks, as on the quadrupled suburban lines."""
    st, ins = sc.k.bm("m_mast"), sc.k.bm("m_insulator")
    for s in (-1, 1):
        for dx, dy in ((-0.16, -0.16), (0.16, -0.16), (0.16, 0.16), (-0.16, 0.16)):
            box(st, (s * half + dx - 0.03, y + dy - 0.03, GROUND), (s * half + dx + 0.03, y + dy + 0.03, 6.6))
        for i in range(8):
            z = GROUND + 0.4 + i
            tube(st, [(s * half - 0.16, y - 0.17, z), (s * half + 0.16, y - 0.17, z + 0.9)], 0.018, 3, caps=False)
            tube(st, [(s * half - 0.17, y - 0.16, z + 0.9), (s * half - 0.17, y + 0.16, z)], 0.018, 3, caps=False)
        box(sc.k.bm("m_concrete"), (s * half - 0.35, y - 0.35, GROUND - 0.2), (s * half + 0.35, y + 0.35, GROUND + 0.35))
    for z in (6.15, 6.60):
        for dy in (-0.16, 0.16):
            box(st, (-half, y + dy - 0.025, z - 0.025), (half, y + dy + 0.025, z + 0.025))
    n = 16
    for i in range(n):
        a, b = -half + 2 * half * i / n, -half + 2 * half * (i + 1) / n
        tube(st, [(a, y - 0.16, 6.15 if i % 2 else 6.60), (b, y - 0.16, 6.60 if i % 2 else 6.15)], 0.016, 3, caps=False)
    for x in (-5.0, 0.0, 5.0):
        cyl(ins, 0.055, 0.42, (x, y, 5.90), segs=8)
        tube(st, [(x + 0.9, y, 6.15), (x + 0.9, y, 4.7), (x, y, 4.47)], 0.02, 4)


def signal(sc: Scene, x: float, y: float, green: bool) -> None:
    st = sc.k.bm("m_mast")
    tube(st, [(x, y, GROUND), (x, y, 2.9)], 0.06, 8)
    box(sc.k.bm("m_dark"), (x - 0.18, y - 0.10, 1.9), (x + 0.18, y + 0.02, 3.1), 0.03)
    for i, c in enumerate(("m_siggreen", "m_sigamber", "m_sigred")):
        on = (i == 0) if green else (i == 2)
        cyl(sc.k.bm(c if on else "m_dark"), 0.085, 0.03, (x, y - 0.11, 2.85 - i * 0.32), "Y", 12)
    sc.lamp((x, y - 0.3, 2.85 if green else 2.21), (0.1, 1.0, 0.5) if green else RED, 6.0)


# --- walls --------------------------------------------------------------------------------------

def boundary_wall(sc: Scene, s: int, x: float = 11.0, h: float = 2.3, ads: bool = True, slum_top: bool = False) -> None:
    """The railway's brick and plaster wall: painted advertisements, creepers, broken glass coping."""
    r = sc.rng
    z0, z1 = GROUND - 0.1, GROUND + h
    for i in range(8):
        a, b = -HALF + i * 3.0, -HALF + (i + 1) * 3.0
        m = "m_brick" if r.random() < 0.30 else "m_wallplaster"
        a0, a1 = min(s * x, s * (x + 0.25)), max(s * x, s * (x + 0.25))
        box(sc.k.bm(m), (a0, a, z0), (a1, b, z1))
        box(sc.k.bm("m_concrete"), (min(s * (x - 0.05), s * (x + 0.30)), a - 0.16, z0), (max(s * (x - 0.05), s * (x + 0.30)), a + 0.16, z1 + 0.12))
    box(sc.k.bm("m_concrete"), (min(s * (x - 0.03), s * (x + 0.28)), -HALF, z1), (max(s * (x - 0.03), s * (x + 0.28)), HALF, z1 + 0.08))
    if ads:
        y = -HALF + r.uniform(0.4, 2.0)
        names = ["tuition", "mattress", "rooms", "chai"]
        r.shuffle(names)
        for n in names:
            u = poster_uv(n)
            hh = 1.75
            w = hh * (u[2] - u[0]) / (u[3] - u[1])
            if y + w > HALF - 0.3:
                break
            wall_quad(sc.k, "m_wallads", s * (x - 0.012), -s, y, y + w, z0 + 0.35, z0 + 0.35 + hh, u)
            y += w + r.uniform(0.8, 3.2)
    for _ in range(r.randrange(2, 5)):
        y = r.uniform(-HALF + 1.2, HALF - 1.2)
        card(sc, "creeper", (s * (x - 0.10), y, z1 + 0.1 - 1.5), 2.2, 1.6, 0.0 if s < 0 else math.pi, facing_x=True)


def wall_quad(k: Kit, m: str, x: float, n: int, y0: float, y1: float, z0: float, z1: float, uv) -> None:
    """A picture on a wall in the plane x, seen from the side n (+1: from +x)."""
    a, b = (y0, y1) if n > 0 else (y1, y0)
    quad(k.bm(m), [(x, a, z0), (x, b, z0), (x, b, z1), (x, a, z1)], uv)


# --- plants --------------------------------------------------------------------------------------

def card(sc: Scene, leaf: str, at, w: float, h: float, yaw: float, tilt: float = 0.0, roll: float = 0.0, facing_x: bool = False) -> None:
    """A leaf picture standing on `at`; yaw turns it about Z, tilt leans it back."""
    uv = leaf_uv(leaf)
    rot = Matrix.Rotation(yaw + (math.pi / 2 if facing_x else 0.0), 3, "Z") @ Matrix.Rotation(tilt, 3, "X") @ Matrix.Rotation(roll, 3, "Y")
    p = [Vector(at) + rot @ Vector(v) for v in ((-w / 2, 0, 0), (w / 2, 0, 0), (w / 2, 0, h), (-w / 2, 0, h))]
    quad(sc.k.bm("m_leaf"), [tuple(v) for v in p], uv)


def tree(sc: Scene, x: float, y: float, h: float, kind: str = "broad", z: float = GROUND) -> None:
    """Rain tree, peepal or gulmohar: forked trunk and a crown of leaf cards."""
    r = sc.rng
    bark = sc.k.bm("m_bark")
    fork = h * r.uniform(0.32, 0.45)
    lean = r.uniform(-0.3, 0.3)
    tube(bark, [(x, y, z - 0.2), (x + lean * 0.4, y, z + fork * 0.5), (x + lean, y, z + fork)], h * 0.022, 6)
    ends = []
    for i in range(6):
        a = math.tau * i / 6 + r.uniform(-0.3, 0.3)
        out = h * r.uniform(0.24, 0.42)
        e = (x + lean + math.cos(a) * out, y + math.sin(a) * out, z + h * r.uniform(0.62, 0.88))
        tube(bark, [(x + lean, y, z + fork), ((x + lean + e[0]) / 2, (y + e[1]) / 2, z + fork + (e[2] - z - fork) * 0.65), e], h * 0.010, 4)
        ends.append(e)
    ends.append((x + lean, y, z + h * 0.92))
    for e in ends:
        for _ in range(5):
            w = h * r.uniform(0.30, 0.44)
            c = (e[0] + r.uniform(-0.10, 0.10) * h, e[1] + r.uniform(-0.10, 0.10) * h, e[2] - w * r.uniform(0.2, 0.7))
            card(sc, kind, c, w, w, r.uniform(0, math.pi), r.uniform(-0.7, 0.7), r.uniform(-0.5, 0.5))


def palm(sc: Scene, x: float, y: float, h: float, z: float = GROUND) -> None:
    r = sc.rng
    lean = r.uniform(-0.8, 0.8)
    pts = [(x + lean * (i / 5) ** 2, y + 0.4 * lean * (i / 5) ** 2, z - 0.2 + h * i / 5) for i in range(6)]
    tube(sc.k.bm("m_bark"), pts, 0.13, 6)
    top = Vector(pts[-1])
    uv = leaf_uv("palm")
    for i in range(13):
        a = math.tau * i / 13 + r.uniform(-0.15, 0.15)
        drop = r.uniform(-0.25, 0.55)
        l = 2.7 * r.uniform(0.85, 1.1)
        out = Vector((math.cos(a), math.sin(a), 0.0))
        up = (UP * math.cos(drop) + out * math.sin(drop)).normalized()
        base = top - out * 0.05 * l - up * 0.10 * l
        p = [base, base + (out * math.cos(drop) - UP * math.sin(drop)) * l, None, base + up * l]
        p[2] = p[1] + up * l
        quad(sc.k.bm("m_leaf"), [tuple(v) for v in p], uv)


def weeds(sc: Scene, x0: float, x1: float, n: int, z: float = GROUND, tall: float = 0.8, kinds=("grass", "grass", "bush")) -> None:
    r = sc.rng
    for _ in range(n):
        x, y, kd = r.uniform(x0, x1), r.uniform(-HALF, HALF), r.choice(kinds)
        h = tall * r.uniform(0.6, 1.4)
        a = r.uniform(0, math.pi)
        for t in (0.0, math.pi / 2):
            card(sc, kd, (x, y, z - 0.05), h * 1.3, h, a + t)


# --- buildings ----------------------------------------------------------------------------------

def facade(sc: Scene, corner, n: tuple[float, float], length: float, z0: float, floors: int, kind: str, lit: float, shops: bool = False, storey: float = BAY_M) -> None:
    """Storeys of window bays starting at the left corner as seen from outside; n is the outward normal."""
    r = sc.rng
    right = UP.cross(Vector((n[0], n[1], 0.0)))
    bays = max(1, round(length / BAY_M))
    w = length / bays
    bm = sc.k.bm("m_facade")
    look = [r.randrange(4) for _ in range(bays)]
    for f in range(floors):
        for b in range(bays):
            kd = "shop" if shops and f == 0 else kind
            if kd == "shop":
                c = r.choice((5, 6, 7)) if r.random() < lit * 0.6 else r.randrange(5)
            elif kd == "wall":
                c = look[b] if kind == "wall" else 4
            else:
                c = look[b] + (4 if r.random() < lit else 0)
            p0 = Vector((corner[0], corner[1], z0 + f * storey)) + right * (b * w)
            p1 = p0 + right * w
            quad(bm, [tuple(p0), tuple(p1), tuple(p1 + UP * storey), tuple(p0 + UP * storey)], cell_uv(kd, c))


WALL_OF = {"flat": 0, "flat_old": 1, "chawl": 2, "tower": 5, "mill": 3, "shanty": 4}


def building(sc: Scene, s: int, x: float, depth: float, y0: float, y1: float, floors: int, kind: str = "flat", lit: float = 0.35, z0: float = GROUND, shops: bool = False, ledges: bool = True, storey: float = BAY_M, clutter: bool = True) -> None:
    """A block with its front on x (metres out from the track) facing the line."""
    r = sc.rng
    h = floors * storey
    xf, xb = s * x, s * (x + depth)
    facade(sc, (xf, y1 if s > 0 else y0), (-s, 0), y1 - y0, z0, floors, kind, lit, shops, storey)
    bm = sc.k.bm("m_facade")
    side_kind = kind if r.random() < 0.45 else "wall"
    for ny, yy in ((-1, y0), (1, y1)):
        corner_x = min(xf, xb) if ny < 0 else max(xf, xb)
        if side_kind == "wall":
            c = WALL_OF.get(kind, 0)
            bays = max(1, round(depth / BAY_M))
            for f in range(floors):
                for b in range(bays):
                    d = depth / bays
                    xa = corner_x + (-ny) * b * d
                    xc = xa + (-ny) * d
                    quad(bm, [(xa, yy, z0 + f * storey), (xc, yy, z0 + f * storey), (xc, yy, z0 + (f + 1) * storey), (xa, yy, z0 + (f + 1) * storey)], cell_uv("wall", 6 if (b == bays // 2 and floors > 3 and kind != "mill") else c))
        else:
            facade(sc, (corner_x, yy), (0, ny), depth, z0, floors, kind, lit * 0.8, False, storey)
    top = z0 + h
    a, b = min(xf, xb), max(xf, xb)
    box(sc.k.bm("m_concrete"), (a - 0.15, y0 - 0.15, top), (b + 0.15, y1 + 0.15, top + 0.18))
    if ledges:
        for f in range(1, floors + 1):
            zz = z0 + f * storey
            box(sc.k.bm("m_concrete"), (min(xf, xf - s * 0.55), y0, zz - 0.10), (max(xf, xf - s * 0.55), y1, zz))
    if not clutter:
        return
    for yy in (y0, y1 - 0.12):
        box(sc.k.bm("m_wallplaster"), (a, yy, top + 0.18), (b, yy + 0.12, top + 1.1))
    box(sc.k.bm("m_wallplaster"), (xf if s > 0 else xf - 0.12, y0, top + 0.18), (xf + 0.12 if s > 0 else xf, y1, top + 1.1))
    rooftop(sc, (a + b) / 2, (y0 + y1) / 2, b - a, y1 - y0, top + 0.18)


def rooftop(sc: Scene, x: float, y: float, w: float, l: float, z: float) -> None:
    """Stair head, black water tanks, dishes and a mobile mast or a bright board."""
    r = sc.rng
    box(sc.k.bm("m_wallplaster"), (x - 1.5, y - 1.3, z), (x + 1.5, y + 1.3, z + 2.6))
    box(sc.k.bm("m_concrete"), (x - 1.8, y - 1.6, z + 2.6), (x + 1.8, y + 1.6, z + 2.75))
    for _ in range(r.randrange(2, 5)):
        px, py = x + r.uniform(-0.40, 0.40) * w, y + r.uniform(-0.40, 0.40) * l
        if abs(px - x) < 2.3 and abs(py - y) < 2.2:
            py += 3.2 if py > y else -3.2
        py = max(y - l * 0.42, min(y + l * 0.42, py))
        for dx, dy in ((-0.6, -0.6), (0.6, -0.6), (0.6, 0.6), (-0.6, 0.6)):
            box(sc.k.bm("m_concrete"), (px + dx - 0.06, py + dy - 0.06, z), (px + dx + 0.06, py + dy + 0.06, z + 0.9))
        cyl(sc.k.bm("m_tank"), 0.75, 1.45, (px, py, z + 1.62), segs=12)
        cyl(sc.k.bm("m_tank"), 0.75, 0.30, (px, py, z + 2.50), segs=12, r_top=0.28)
    for _ in range(r.randrange(1, 4)):
        px, py = x + r.uniform(-0.45, 0.45) * w, y + r.uniform(-0.45, 0.45) * l
        tube(sc.k.bm("m_mast"), [(px, py, z), (px, py, z + 1.7)], 0.025, 4)
        cyl(sc.k.bm("m_dish"), 0.42, 0.06, (px, py - 0.1, z + 1.7), "Y", 10, r_top=0.32)
    if r.random() < 0.30:
        for i in range(4):
            tube(sc.k.bm("m_mast"), [(x + (0.7 if i % 2 else -0.7), y + (0.7 if i > 1 else -0.7), z + 2.7), (x, y, z + 11.0)], 0.05, 4)
        for i in range(3):
            box(sc.k.bm("m_dish"), (x - 0.15 + 0.5 * math.cos(i * 2.1), y - 0.1 + 0.5 * math.sin(i * 2.1), z + 8.4), (x + 0.15 + 0.5 * math.cos(i * 2.1), y + 0.1 + 0.5 * math.sin(i * 2.1), z + 10.3))
        box(sc.k.bm("m_beacon"), (x - 0.12, y - 0.12, z + 11.0), (x + 0.12, y + 0.12, z + 11.25))
        sc.lamp((x, y, z + 11.4), RED, 3.0, 1.6)


def shanties(sc: Scene, s: int, x: float, z: float = GROUND, lit: float = 0.5) -> None:
    """A crooked row of two-storey rooms right behind the wall, tin on top, tarpaulin on the tin."""
    r = sc.rng
    y = -HALF
    while y < HALF - 0.1:
        w = min(r.choice((3.0, 3.0, 3.6)), HALF - y)
        d, dz, x0 = r.uniform(3.4, 5.0), r.uniform(-0.25, 0.7), x + r.uniform(-0.2, 0.6)
        facade(sc, (s * x0, y + w if s > 0 else y), (-s, 0), w, z + dz - 0.2, 1, "shanty", lit, storey=3.0)
        zt = z + dz + 2.75
        for ny, yy in ((-1, y + 0.01), (1, y + w - 0.01)):
            a, b = sorted((s * x0, s * (x0 + d)))
            p = [(a, yy, z - 0.2), (b, yy, z - 0.2), (b, yy, zt + 0.35), (a, yy, zt)] if s > 0 else [(a, yy, z - 0.2), (b, yy, z - 0.2), (b, yy, zt), (a, yy, zt + 0.35)]
            quad(sc.k.bm("m_facade"), p if ny < 0 else [p[1], p[0], p[3], p[2]], cell_uv("wall", r.choice((3, 4, 1))))
        m = r.choice(("m_roof", "m_roof", "m_tarp"))
        f, bk = s * (x0 - 0.5), s * (x0 + d)
        bm = sc.k.bm(m)
        for lift, rev in ((0.0, s > 0), (0.05, s < 0)):
            v = [bm.verts.new(p) for p in ((f, y - 0.1, zt - 0.05 + lift), (bk, y - 0.1, zt + 0.45 + lift), (bk, y + w + 0.1, zt + 0.45 + lift), (f, y + w + 0.1, zt - 0.05 + lift))]
            bm.faces.new(list(reversed(v)) if rev else v)
        for _ in range(r.randrange(1, 4)):                                       # what holds the roof down
            px, py = s * (x0 + r.uniform(0.2, d - 0.6)), y + r.uniform(0.3, w - 0.3)
            zz = zt + 0.2
            if r.random() < 0.5:
                cyl(sc.k.bm("m_dark"), 0.30, 0.14, (px, py, zz), segs=10)
            else:
                box(sc.k.bm("m_brick"), (px - 0.12, py - 0.2, zz - 0.05), (px + 0.12, py + 0.2, zz + 0.1))
        if r.random() < 0.45:
            tube(sc.k.bm("m_mast"), [(s * (x0 + 0.5), y + w / 2, zt), (s * (x0 + 0.5), y + w / 2, zt + 1.4)], 0.02, 4)
            cyl(sc.k.bm("m_dish"), 0.34, 0.05, (s * (x0 + 0.45), y + w / 2, zt + 1.4), "X", 10, r_top=0.26)
        y += w


def skyline(sc: Scene, s: int, x: float, floors: tuple[int, int], lit: float = 0.34, gap: float = 3.0, kind: str = "tower", z0: float = GROUND) -> None:
    """Towers far off: coarse, one bay per flat, a red light on the tallest."""
    r = sc.rng
    y = -HALF + r.uniform(0.0, 3.0)
    while y < HALF - 7.0:
        w = min(r.uniform(9.0, 13.0), HALF - y)
        n = r.randint(*floors)
        xx = x + r.uniform(0.0, 12.0)
        building(sc, s, xx, r.uniform(9.0, 13.0), y, y + w, n, kind if r.random() < 0.7 else "flat", lit, z0, ledges=False, storey=3.3, clutter=False)
        t = z0 + n * 3.3
        box(sc.k.bm("m_concrete"), (s * (xx + 4) - 2, y + w / 2 - 2, t), (s * (xx + 4) + 2, y + w / 2 + 2, t + 3.5))
        if n > 14:
            box(sc.k.bm("m_beacon"), (s * (xx + 4) - 0.2, y + w / 2 - 0.2, t + 3.5), (s * (xx + 4) + 0.2, y + w / 2 + 0.2, t + 3.9))
            sc.lamp((s * (xx + 4), y + w / 2, t + 4.0), RED, 3.0, 2.6)
        y += w + r.uniform(1.0, gap + 1.0)


# --- street -------------------------------------------------------------------------------------

def street_lamp(sc: Scene, s: int, x: float, y: float, h: float = 7.2, colour=SODIUM, watts: float = 620.0, z: float = GROUND) -> None:
    st = sc.k.bm("m_mast")
    tube(st, [(s * x, y, z), (s * x, y, z + h), (s * (x - 1.5), y, z + h + 0.35)], 0.055, 6)
    c = (s * (x - 1.6), y, z + h + 0.28)
    box(st, (c[0] - 0.34, y - 0.12, c[2]), (c[0] + 0.34, y + 0.12, c[2] + 0.11), 0.03)
    box(sc.k.bm("m_sodium" if colour == SODIUM else "m_tube"), (c[0] - 0.24, y - 0.08, c[2] - 0.025), (c[0] + 0.24, y + 0.08, c[2]))
    sc.lamp((c[0], y, c[2] - 0.12), colour, watts, 3.4)


def rickshaw(sc: Scene, x: float, y: float, yaw: float, z: float = GROUND) -> None:
    """The three-wheeler: black tub, yellow hood."""
    parts: list[tuple[str, tuple, tuple]] = [
        ("m_autoblack", (-0.62, -1.05, 0.28), (0.62, 0.75, 0.85)), ("m_autoblack", (-0.50, 0.75, 0.35), (0.50, 1.18, 0.95)),
        ("m_autoyellow", (-0.63, -1.10, 1.52), (0.63, 0.80, 1.68)), ("m_autoyellow", (-0.63, -1.12, 0.85), (0.63, -1.02, 1.55)),
        ("m_autoblack", (-0.60, 0.78, 0.95), (-0.55, 0.84, 1.60)), ("m_autoblack", (0.55, 0.78, 0.95), (0.60, 0.84, 1.60)),
        ("m_autoblack", (-0.55, -0.85, 0.60), (0.55, -0.30, 1.15)), ("m_paneglass", (-0.55, 0.81, 0.97), (0.55, 0.83, 1.52)),
        ("m_autoyellow", (-0.63, -1.05, 0.60), (-0.60, -0.30, 0.86)), ("m_autoyellow", (0.60, -1.05, 0.60), (0.63, -0.30, 0.86)),
        ("m_dark", (-0.60, -0.85, 0.0), (-0.48, -0.45, 0.42)), ("m_dark", (0.48, -0.85, 0.0), (0.60, -0.45, 0.42)), ("m_dark", (-0.06, 0.80, 0.0), (0.06, 1.20, 0.42))]
    rot = Matrix.Rotation(yaw, 3, "Z")
    for m, lo, hi in parts:
        bm = sc.k.bm(m)
        n = len(bm.verts)
        box(bm, lo, hi, 0.03)
        bm.verts.ensure_lookup_table()
        for v in list(bm.verts)[n:]:
            v.co = rot @ v.co + Vector((x, y, z))


def street(sc: Scene, s: int, x0: float, x1: float, lamps=((0.0),), traffic: bool = True) -> None:
    """Wet road behind the wall with a footpath, lamps and parked three-wheelers."""
    r = sc.rng
    ground(sc, "m_asphalt", s * x0, s * x1, GROUND, 1.5)
    box(sc.k.bm("m_concrete"), (min(s * x1, s * (x1 + 1.6)), -HALF, GROUND - 0.1), (max(s * x1, s * (x1 + 1.6)), HALF, GROUND + 0.16))
    for y in lamps:
        street_lamp(sc, s, x1 + 0.4, y)
    if traffic:
        y = r.uniform(-9.0, -6.0)
        while y < 9.0:
            if r.random() < 0.55:
                rickshaw(sc, s * (x1 - 1.0), y, r.choice((0.0, math.pi)) + r.uniform(-0.06, 0.06))
            y += 3.2


# --- industry, docks, building sites -----------------------------------------------------------

def shed(sc: Scene, s: int, x: float, depth: float, h: float, teeth: int = 3, kind: str = "mill", lit: float = 0.25, z: float = GROUND) -> None:
    """Long godown or weaving shed; teeth > 0 gives the saw-tooth north lights of a mill."""
    fl = max(1, round(h / 3.0))
    facade(sc, (s * x, HALF if s > 0 else -HALF), (-s, 0), SEG, z, fl, kind, lit, storey=h / fl)
    bm = sc.k.bm("m_roof")
    top = z + h
    if teeth <= 0:
        r0, r1 = s * (x - 0.6), s * (x + depth)
        mid = (r0 + r1) / 2
        for a, b, za, zb in ((r0, mid, top - 0.1, top + depth * 0.16), (mid, r1, top + depth * 0.16, top)):
            for j in range(6):
                p = [(a, -HALF + j * 4, za), (b, -HALF + j * 4, zb), (b, -HALF + j * 4 + 4, zb), (a, -HALF + j * 4 + 4, za)]
                bm.faces.new([bm.verts.new(q) for q in (p if b > a else reversed(p))])
        return
    w = SEG / (teeth * 2)
    for i in range(teeth * 2):
        y0, y1 = -HALF + i * w, -HALF + (i + 1) * w
        a, b = sorted((s * x, s * (x + depth)))
        bm.faces.new([bm.verts.new(q) for q in ((a, y0, top), (b, y0, top), (b, y1, top + 2.2), (a, y1, top + 2.2))])
        g = sc.k.bm("m_paneglass")
        g.faces.new([g.verts.new(q) for q in ((a, y1, top), (a, y1, top + 2.2), (b, y1, top + 2.2), (b, y1, top))])
        f = sc.k.bm("m_brick")
        tri = [(s * x, y0, top), (s * x, y1, top), (s * x, y1, top + 2.2)]
        f.faces.new([f.verts.new(q) for q in (reversed(tri) if s > 0 else tri)])


def chimney(sc: Scene, x: float, y: float, h: float, z: float = GROUND) -> None:
    cyl(sc.k.bm("m_brick"), 1.55, h, (x, y, z + h / 2), segs=14, r_top=0.95)
    cyl(sc.k.bm("m_concrete"), 1.15, 0.5, (x, y, z + h), segs=14)
    box(sc.k.bm("m_beacon"), (x - 0.15, y - 0.15, z + h + 0.3), (x + 0.15, y + 0.15, z + h + 0.65))
    sc.lamp((x, y, z + h + 0.9), RED, 4.0, 2.4)


def containers(sc: Scene, s: int, x: float, rows: int, high: int, z: float = GROUND) -> None:
    r = sc.rng
    for c in range(rows):
        for i in range(2):
            y = -HALF + 0.2 + i * 12.0 + r.uniform(0.0, 0.3)
            for j in range(r.randint(max(1, high - 2), high)):
                m = r.choice(("m_contred", "m_contblue", "m_contgreen", "m_contgrey", "m_contred"))
                a = x + c * 2.7
                box(sc.k.bm(m), (min(s * a, s * (a + 2.44)), y, z + j * 2.62), (max(s * a, s * (a + 2.44)), y + 11.4, z + j * 2.62 + 2.59), 0.03)


def gantry_crane(sc: Scene, x: float, y: float, h: float, z: float = GROUND) -> None:
    st = sc.k.bm("m_crane")
    for dx in (-7.0, 7.0):
        for dy in (-4.5, 4.5):
            box(st, (x + dx - 0.4, y + dy - 0.4, z), (x + dx + 0.4, y + dy + 0.4, z + h))
        box(st, (x + dx - 0.35, y - 4.5, z + h * 0.35), (x + dx + 0.35, y + 4.5, z + h * 0.35 + 0.8))
        tube(st, [(x + dx, y - 4.5, z), (x + dx, y + 4.5, z + h * 0.35)], 0.18, 5)
    for dy in (-1.8, 1.8):
        box(st, (x - 24.0, y + dy - 0.35, z + h), (x + 12.0, y + dy + 0.35, z + h + 1.3))
        tube(st, [(x + 4.0, y + dy, z + h + 9.0), (x - 23.0, y + dy, z + h + 1.3)], 0.10, 4)
        tube(st, [(x + 4.0, y + dy, z + h + 9.0), (x + 11.5, y + dy, z + h + 1.3)], 0.10, 4)
        box(st, (x + 3.6, y + dy - 0.3, z + h), (x + 4.4, y + dy + 0.3, z + h + 9.2))
    box(sc.k.bm("m_beacon"), (x + 3.8, y - 0.2, z + h + 9.2), (x + 4.2, y + 0.2, z + h + 9.6))
    sc.lamp((x + 4.0, y, z + h + 9.9), RED, 4.0, 2.8)
    sc.lamp((x - 4.0, y, z + h - 0.6), TUBE, 1500.0, 2.6)


def wagons(sc: Scene, x: float, kind: str = "open") -> None:
    """A goods train standing on the next road: ribbed open wagons or tank wagons."""
    m = "m_wagon"
    bm = sc.k.bm(m)
    for i in range(2):
        y0 = -HALF + 0.6 + i * 12.0
        y1 = y0 + 10.8
        box(sc.k.bm("m_under"), (x - 1.35, y0, RAIL + 0.75), (x + 1.35, y1, RAIL + 1.05))
        for yy in (y0 + 1.6, y1 - 1.6):
            for dy in (-0.9, 0.9):
                for s in (-0.84, 0.84):
                    cyl(sc.k.bm("m_under"), 0.46, 0.13, (x + s, yy + dy, RAIL + 0.46), "X", 14)
            box(sc.k.bm("m_under"), (x - 1.0, yy - 1.5, RAIL + 0.35), (x + 1.0, yy + 1.5, RAIL + 0.68))
        if kind == "tank":
            cyl(bm, 1.45, 10.4, (x, (y0 + y1) / 2, RAIL + 2.55), "Y", 18)
            cyl(bm, 0.45, 0.4, (x, (y0 + y1) / 2, RAIL + 4.05), segs=12)
        else:
            box(bm, (x - 1.5, y0, RAIL + 1.05), (x + 1.5, y1, RAIL + 3.0))
            for j in range(9):
                yy = y0 + 0.2 + (y1 - y0 - 0.4) * j / 8
                for s in (-1, 1):
                    box(bm, (min(x + s * 1.5, x + s * 1.62), yy - 0.07, RAIL + 1.0), (max(x + s * 1.5, x + s * 1.62), yy + 0.07, RAIL + 3.05))
        box(sc.k.bm("m_under"), (x - 0.15, y1, RAIL + 0.80), (x + 0.15, y1 + 1.2, RAIL + 1.0))


def skeleton(sc: Scene, s: int, x: float, depth: float, y0: float, y1: float, floors: int, z: float = GROUND) -> None:
    """An unfinished tower: slabs, columns, starter bars, bamboo and green net, one watchman's bulb."""
    con, bam = sc.k.bm("m_concrete"), sc.k.bm("m_bamboo")
    r = sc.rng
    a, b = sorted((s * x, s * (x + depth)))
    for f in range(floors + 1):
        zz = z + f * 3.1
        box(con, (a, y0, zz - 0.2), (b, y1, zz))
        if f == floors:
            break
        for cx in (a + 0.3, (a + b) / 2, b - 0.3):
            for cy in (y0 + 0.3, (y0 + y1) / 2, y1 - 0.3):
                box(con, (cx - 0.22, cy - 0.22, zz), (cx + 0.22, cy + 0.22, zz + 2.9))
        if f < floors * 0.45:
            facade(sc, (s * (x + 0.35), y1 if s > 0 else y0), (-s, 0), y1 - y0, zz, 1, "wall", 0.0, storey=2.9)
    top = z + floors * 3.1
    for cx in (a + 0.3, (a + b) / 2, b - 0.3):
        for cy in (y0 + 0.3, y1 - 0.3):
            for i in range(4):
                box(sc.k.bm("m_rail"), (cx - 0.15 + (i % 2) * 0.3, cy - 0.15 + (i // 2) * 0.3, top), (cx - 0.12 + (i % 2) * 0.3, cy - 0.12 + (i // 2) * 0.3, top + 1.2))
    fx = s * (x - 1.1)
    n = max(3, round((y1 - y0) / 2.0))
    for i in range(n + 1):
        yy = y0 + (y1 - y0) * i / n
        tube(bam, [(fx + r.uniform(-0.05, 0.05), yy, z), (fx + r.uniform(-0.08, 0.08), yy, top + 1.0)], 0.045, 5)
    for f in range(floors * 2):
        zz = z + f * 1.55 + 1.2
        tube(bam, [(fx, y0 - 0.4, zz + r.uniform(-0.1, 0.1)), (fx, y1 + 0.4, zz + r.uniform(-0.1, 0.1))], 0.040, 5)
    # Safety net: tied bay by bay, sagging between the poles, torn or missing here and there.
    bays = max(3, round((y1 - y0) / 2.6))
    for f in range(floors):
        zz, torn = z + f * 3.1, r.random() < 0.25
        for bay in range(bays):
            if torn or r.random() < 0.22:
                continue
            net = sc.k.bm("m_net" if r.random() < 0.7 else "m_net_old")
            ya, yb = y0 + (y1 - y0) * bay / bays, y0 + (y1 - y0) * (bay + 1) / bays
            low = r.uniform(0.0, 0.9) if r.random() < 0.3 else 0.0
            grid = []
            for i in range(4):
                for j in range(4):
                    u, w = i / 3, j / 3
                    sag = math.sin(math.pi * u) * (0.10 + 0.16 * (1 - w)) + r.uniform(-0.03, 0.03)
                    grid.append(net.verts.new((fx - s * (0.05 + sag), ya + (yb - ya) * u, zz + low * (1 - w) * (0.4 + u) + 3.1 * w)))
            for i in range(3):
                for j in range(3):
                    net.faces.new((grid[i * 4 + j], grid[i * 4 + 4 + j], grid[i * 4 + 5 + j], grid[i * 4 + 1 + j]))
    sc.lamp((s * (x - 4.5), y0 + 1.0, z + 7.5), TUBE, 420.0, 2.0)       # the site's own floodlight, up at the net
    f = r.randrange(1, 3)
    sc.lamp((s * (x + 1.4), (y0 + y1) / 2, z + f * 3.1 + 2.4), BULB, 90.0, 1.2)
    box(sc.k.bm("m_bulb"), (s * (x + 1.4) - 0.05, (y0 + y1) / 2 - 0.05, z + f * 3.1 + 2.45), (s * (x + 1.4) + 0.05, (y0 + y1) / 2 + 0.05, z + f * 3.1 + 2.58))


def pylon(sc: Scene, x: float, y: float, h: float, z: float = GROUND) -> None:
    st = sc.k.bm("m_mast")
    n = 7

    def w(t: float) -> float:
        return 2.6 * (1.0 - t) ** 1.4 + 0.35
    for i in range(n):
        a, b = i / n, (i + 1) / n
        for q in range(4):
            sx, sy = ((-1, -1), (1, -1), (1, 1), (-1, 1))[q]
            tx, ty = ((-1, -1), (1, -1), (1, 1), (-1, 1))[(q + 1) % 4]
            tube(st, [(x + sx * w(a), y + sy * w(a), z + h * a), (x + sx * w(b), y + sy * w(b), z + h * b)], 0.07, 4, caps=False)
            tube(st, [(x + sx * w(a), y + sy * w(a), z + h * a), (x + tx * w(b), y + ty * w(b), z + h * b)], 0.035, 3, caps=False)
    for t, arm in ((0.72, 5.0), (0.84, 4.2), (0.96, 3.4)):
        tube(st, [(x - arm, y, z + h * t), (x + arm, y, z + h * t)], 0.09, 4)
        for d in (-arm, arm):
            cyl(sc.k.bm("m_insulator"), 0.08, 1.0, (x + d, y, z + h * t - 0.5), segs=6)


# --- hills --------------------------------------------------------------------------------------

def cutting(sc: Scene, s: int, x: float, h: float, back: float, seed: int, m: str = "m_rock") -> None:
    """A blasted rock face; both ends meet the next segment."""
    bm = sc.k.bm(m)
    r = random.Random(seed)
    nz, ny = 7, 16
    wob = [[r.uniform(-1.0, 1.0) for _ in range(ny)] for _ in range(nz + 5)]
    rows = []
    for i in range(nz + 5):
        row = []
        for j in range(ny + 1):
            q = wob[i][j % ny]
            if i <= nz:
                t = i / nz
                p = (s * (x + t * h * 0.28 + q * 0.45 * (1 if i else 0.3)), -HALF + SEG * j / ny, GROUND - 0.1 + t * h + q * 0.35 * (1 if i else 0))
            else:
                t = (i - nz) / 4
                p = (s * (x + h * 0.28 + t * back), -HALF + SEG * j / ny, GROUND + h + t * back * 0.35 + q * 0.6)
            row.append(bm.verts.new(p))
        rows.append(row)
    for a, b in zip(rows, rows[1:]):
        for j in range(ny):
            f = (a[j], a[j + 1], b[j + 1], b[j])
            bm.faces.new(f if s < 0 else tuple(reversed(f)))
