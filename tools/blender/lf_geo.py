"""Small geometry vocabulary for the coach and station kits (bent tubes, profiles, framed panels)."""
from __future__ import annotations

import math

import bmesh
from mathutils import Matrix, Vector

from lf_common import bm_add_box, bm_add_cyl

V3 = tuple[float, float, float]


def box(bm: bmesh.types.BMesh, lo: V3, hi: V3, bevel: float = 0.0, segments: int = 1) -> None:
    """Axis-aligned box from two corners."""
    size = tuple(abs(h - l) for l, h in zip(lo, hi))
    centre = tuple((h + l) * 0.5 for l, h in zip(lo, hi))
    bm_add_box(bm, size, centre, bevel=bevel, segments=segments)


def tube(bm: bmesh.types.BMesh, pts: list[V3], r: float, segs: int = 8, closed: bool = False, caps: bool = True) -> None:
    """Sweeps a round tube along a polyline, mitring the joints (use arc_pts for bends)."""
    p = [Vector(q) for q in pts]
    n = len(p)
    rings = []
    ref = None
    for i in range(n):
        a = p[(i - 1) % n] if (closed or i > 0) else None
        b = p[(i + 1) % n] if (closed or i < n - 1) else None
        d_in = (p[i] - a).normalized() if a is not None else None
        d_out = (b - p[i]).normalized() if b is not None else None
        t = (d_in + d_out).normalized() if d_in is not None and d_out is not None else (d_out or d_in)
        k = 1.0
        if d_in is not None and d_out is not None:
            k = 1.0 / max(0.35, math.cos(d_in.angle(d_out, 0.0) * 0.5))
        if ref is None:
            ref = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
        side = t.cross(ref).normalized()
        up = side.cross(t).normalized()
        ref = up
        bend = (d_out - d_in) if d_in is not None and d_out is not None else Vector((0, 0, 0))
        bn = bend.normalized() if bend.length > 1e-5 else None
        ring = []
        for s in range(segs):
            ang = math.tau * s / segs
            off = side * math.cos(ang) * r + up * math.sin(ang) * r
            if bn is not None:
                off += bn * off.dot(bn) * (k - 1.0)
            ring.append(bm.verts.new(p[i] + off))
        rings.append(ring)
    m = n if closed else n - 1
    for i in range(m):
        r0, r1 = rings[i], rings[(i + 1) % n]
        for s in range(segs):
            bm.faces.new((r0[s], r1[s], r1[(s + 1) % segs], r0[(s + 1) % segs]))
    if caps and not closed:
        bm.faces.new(rings[0])
        bm.faces.new(list(reversed(rings[-1])))


def arc_pts(corner: V3, a: V3, b: V3, r: float, steps: int = 4) -> list[V3]:
    """Points rounding `corner` between directions towards a and b with radius r."""
    c = Vector(corner)
    da, db = (Vector(a) - c).normalized(), (Vector(b) - c).normalized()
    half = da.angle(db) * 0.5
    t = r / math.tan(half)
    p0, p1 = c + da * t, c + db * t
    centre = c + (da + db).normalized() * (r / math.sin(half))
    v0, v1 = p0 - centre, p1 - centre
    axis = v0.cross(v1).normalized()
    tot = v0.angle(v1)
    return [tuple(centre + Matrix.Rotation(tot * i / steps, 3, axis) @ v0) for i in range(steps + 1)]


def bent_tube(bm: bmesh.types.BMesh, pts: list[V3], r: float, bend_r: float, segs: int = 8, steps: int = 4) -> None:
    """A tube through pts with every inner corner rounded to bend_r."""
    out: list[V3] = [pts[0]]
    for i in range(1, len(pts) - 1):
        out += arc_pts(pts[i], pts[i - 1], pts[i + 1], bend_r, steps)
    out.append(pts[-1])
    tube(bm, out, r, segs)


def extrude_profile(bm: bmesh.types.BMesh, prof: list[tuple[float, float]], x0: float, x1: float, thick: float) -> None:
    """Extrudes a (y, z) centre-line profile of a bent sheet along X with the given thickness (closed shell)."""
    n = len(prof)
    nrm = []
    for i in range(n):
        a, b = prof[max(0, i - 1)], prof[min(n - 1, i + 1)]
        dy, dz = b[0] - a[0], b[1] - a[1]
        ln = math.hypot(dy, dz) or 1.0
        nrm.append((-dz / ln, dy / ln))
    h = thick * 0.5
    loop = [(p[0] + k[0] * h, p[1] + k[1] * h) for p, k in zip(prof, nrm)] + [(p[0] - k[0] * h, p[1] - k[1] * h) for p, k in reversed(list(zip(prof, nrm)))]
    # rounded side edges: a slightly inset outer ring
    e = min(0.006, h)
    rows = []
    for x, inset in ((x0, e), (x0 + e, 0.0), (x1 - e, 0.0), (x1, e)):
        row = []
        for i, (y, z) in enumerate(loop):
            j = i if i < n else 2 * n - 1 - i
            s = 1.0 if i < n else -1.0
            row.append(bm.verts.new((x, y - nrm[j][0] * inset * 0.7 * s, z - nrm[j][1] * inset * 0.7 * s)))
        rows.append(row)
    m = len(loop)
    for r0, r1 in zip(rows[:-1], rows[1:]):
        for i in range(m):
            bm.faces.new((r0[i], r0[(i + 1) % m], r1[(i + 1) % m], r1[i]))
    for row, flip in ((rows[0], True), (rows[-1], False)):
        for i in range(n - 1):
            q = (row[i], row[i + 1], row[2 * n - 2 - i], row[2 * n - 1 - i])
            bm.faces.new(q if not flip else tuple(reversed(q)))


def strip(bm: bmesh.types.BMesh, prof: list[tuple[float, float]], y0: float, y1: float, axis: str = "XZ", seg_len: float = 0.0) -> None:
    """A one-sided sheet: an (x, z) profile extruded along Y (ceilings, coves). Kit.build turns it to face the room."""
    sheet = bm.faces.layers.int.get("sheet") or bm.faces.layers.int.new("sheet")
    n = 1 if seg_len <= 0 else max(1, round(abs(y1 - y0) / seg_len))
    rows = [[bm.verts.new((x, y0 + (y1 - y0) * i / n, z)) for x, z in prof] for i in range(n + 1)]
    for r0, r1 in zip(rows[:-1], rows[1:]):
        for i in range(len(prof) - 1):
            bm.faces.new((r0[i], r1[i], r1[i + 1], r0[i + 1]))[sheet] = 1


def quad(bm: bmesh.types.BMesh, p: list[V3], uv: tuple[float, float, float, float]) -> None:
    """A quad (bl, br, tr, tl) with an explicit UV rectangle."""
    layer = bm.loops.layers.uv.verify()
    f = bm.faces.new([bm.verts.new(q) for q in p])
    for lp, c in zip(f.loops, ((uv[0], uv[1]), (uv[2], uv[1]), (uv[2], uv[3]), (uv[0], uv[3]))):
        lp[layer].uv = c


def disc_fan(bm: bmesh.types.BMesh, c: V3, r: float, z_rings: int = 4, spokes: int = 12, wire: float = 0.0032) -> None:
    """A domed wire fan guard hanging below c (rings plus radial spokes)."""
    for k in range(1, z_rings + 1):
        t = k / z_rings
        rr = r * t
        z = c[2] - 0.075 * math.sqrt(max(0.0, 1.0 - t * t * 0.96)) - 0.02
        tube(bm, [(c[0] + rr * math.cos(a), c[1] + rr * math.sin(a), z) for a in (math.tau * i / 20 for i in range(20))], wire * (1.5 if k == z_rings else 1.0), 4, closed=True)
    for i in range(spokes):
        a = math.tau * i / spokes
        pts = []
        for k in range(0, z_rings + 1):
            t = max(0.12, k / z_rings)
            pts.append((c[0] + r * t * math.cos(a), c[1] + r * t * math.sin(a), c[2] - 0.075 * math.sqrt(max(0.0, 1.0 - t * t * 0.96)) - 0.02))
        pts.append((c[0] + r * math.cos(a), c[1] + r * math.sin(a), c[2] + 0.055))
        tube(bm, pts, wire, 4, caps=False)


def cyl(bm: bmesh.types.BMesh, r: float, depth: float, c: V3, axis: str = "Z", segs: int = 12, r_top: float | None = None) -> None:
    rot = {"Z": (0, 0, 0), "X": (0, math.pi / 2, 0), "Y": (math.pi / 2, 0, 0)}[axis]
    bm_add_cyl(bm, r, depth, c, rot, segs=segs, radius_top=r_top)


def ball(bm: bmesh.types.BMesh, c: V3, r: V3, segs: int = 10, rings: int = 6, rough: float = 0.0, seed: int = 0) -> None:
    """A squashed, slightly uneven ball: fried snacks, bread rolls, knobs."""
    wave = [math.sin(seed * 1.7 + k * 2.4) for k in range(4)]
    rows: list[list] = []
    for i in range(1, rings):
        la = math.pi * i / rings
        row = []
        for j in range(segs):
            a = math.tau * j / segs
            k = 1.0 + rough * (wave[0] * math.sin(3 * a + wave[1] * 3) + wave[2] * math.cos(5 * a + la * 3) * 0.6)
            row.append(bm.verts.new((c[0] + r[0] * k * math.sin(la) * math.cos(a), c[1] + r[1] * k * math.sin(la) * math.sin(a), c[2] + r[2] * math.cos(la))))
        rows.append(row)
    top, low = bm.verts.new((c[0], c[1], c[2] + r[2])), bm.verts.new((c[0], c[1], c[2] - r[2]))
    for j in range(segs):
        n = (j + 1) % segs
        bm.faces.new((top, rows[0][j], rows[0][n]))
        bm.faces.new((low, rows[-1][n], rows[-1][j]))
        for a, b in zip(rows[:-1], rows[1:]):
            bm.faces.new((a[j], b[j], b[n], a[n]))
