"""Indian garments for the MakeHuman bodies: kurta, salwar, leggings, blouse, long skirt, pallu,
dupatta and stole. The source wardrobe is Western only, so these are grown from the base mesh's
"tights" helper surface (always skin-tight on any morph), eased outward, hemmed with clean cuts,
folded, and textured with build_fabrics.py cloth. All in MakeHuman space (dm, Y up, face +Z).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

TIGHTS = (15328, 18002)
SKIRT = (18002, 18722)
UNDER_KURTA = 0.9           # dm the trousers run up under the kurta; any higher and they show at the hips
NECK_TIP = 0.75             # rad the neckline leans forward
NECK_SIDE, NECK_BACK = 0.78, 0.70   # dm from the neck axis to the edge
NAPE_DROP = 0.42            # dm below the neck joint the collar sits behind
NECK_SKIN = 0.55            # dm of skin kept below a neckline: seated people are seen from above
SKIN_MARGIN = 0.18          # dm of skin kept under every hem so nothing shows through
FABRIC_DM = 10.0            # one fabric image spans about a metre


@dataclass
class Cloth:
    kind: str               # kurta | salwar | leggings | blouse | skirt | pallu | dupatta | stole
    fabric: str
    sleeve: float = 1.6     # 0 shoulder … 1 elbow … 2 wrist
    hem: float = 0.0        # kurta / skirt: 0 = knee, −1 = ankle, +1 = hip
    ease: float = 0.14      # dm of room over the body
    neck_drop: float = 0.55
    flare: float = 0.16
    budget: int = 1600


@dataclass
class Part:
    name: str
    pos: np.ndarray
    faces: list
    face_uvs: list
    uvs: list
    W: np.ndarray
    fabric: str
    budget: int


class Marks:
    """Landmarks of one morphed body."""

    def __init__(self, base, V: np.ndarray, bone_idx: dict) -> None:
        def j(n: str) -> np.ndarray:
            return V[base.joint_verts[f"{n}____head"]].mean(0)
        self.neck, self.waist = j("neck01"), j("spine03")
        self.sh = {"l": j("upperarm01.L"), "r": j("upperarm01.R")}
        self.el = {"l": j("lowerarm01.L"), "r": j("lowerarm01.R")}
        self.wr = {"l": j("wrist.L"), "r": j("wrist.R")}
        self.hip, self.knee, self.ankle = j("upperleg01.L"), j("lowerleg01.L"), j("foot.L")
        self.bust = float(self.neck[1] * 0.42 + self.waist[1] * 0.58)
        self.B = bone_idx

    def arm_t(self, p: np.ndarray, s: str) -> np.ndarray:
        """0 at the shoulder, 1 at the elbow, 2 at the wrist (projected on the bones)."""
        a, b, c = self.sh[s], self.el[s], self.wr[s]
        t1 = ((p - a) @ (b - a)) / ((b - a) @ (b - a))
        t2 = ((p - b) @ (c - b)) / ((c - b) @ (c - b))
        return np.where(t1 < 1.0, t1, 1.0 + np.maximum(t2, 0.0))

    def arm_plane(self, s: str, t: float) -> tuple[np.ndarray, np.ndarray]:
        a, b = (self.sh[s], self.el[s]) if t <= 1.0 else (self.el[s], self.wr[s])
        k = t if t <= 1.0 else t - 1.0
        d = b - a
        return a + d * k, d / np.linalg.norm(d)


def _arm_w(W: np.ndarray, B: dict, s: str) -> np.ndarray:
    return W[:, B[f"arm_{s}"]] + W[:, B[f"forearm_{s}"]] + W[:, B[f"hand_{s}"]]


# --- bmesh round trip with weights ---------------------------------------------------------

def _bm(pos: np.ndarray, faces: list, W: np.ndarray) -> bmesh.types.BMesh:
    bm = bmesh.new()
    dl = bm.verts.layers.deform.verify()
    used = sorted({i for f in faces for i in f})
    vs = {}
    for i in used:
        v = bm.verts.new(pos[i])
        for b in np.nonzero(W[i] > 0.004)[0]:
            v[dl][int(b)] = float(W[i, b])
        vs[i] = v
    for f in faces:
        bm.faces.new([vs[i] for i in f])
    bm.normal_update()
    return bm


def _arrays(bm: bmesh.types.BMesh, nb: int, levels: int = 0) -> tuple[np.ndarray, list, np.ndarray, np.ndarray]:
    """Optionally subdivides, then returns positions, faces, weights and vertex normals."""
    me = bpy.data.meshes.new("g_tmp")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("g_tmp", me)
    for b in range(nb):
        ob.vertex_groups.new(name=str(b))
    bpy.context.scene.collection.objects.link(ob)
    if levels > 0:
        m = ob.modifiers.new("s", "SUBSURF")
        m.levels = levels
        m.boundary_smooth = "PRESERVE_CORNERS"
    deps = bpy.context.evaluated_depsgraph_get()
    ev = bpy.data.meshes.new_from_object(ob.evaluated_get(deps), preserve_all_data_layers=True, depsgraph=deps)
    n = len(ev.vertices)
    pos = np.empty(n * 3)
    ev.vertices.foreach_get("co", pos)
    nor = np.empty(n * 3)
    ev.vertices.foreach_get("normal", nor)
    W = np.zeros((n, nb))
    for v in ev.vertices:
        for g in v.groups:
            W[v.index, g.group] = g.weight
    W /= np.maximum(W.sum(1, keepdims=True), 1e-6)
    faces = [list(p.vertices) for p in ev.polygons]
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.meshes.remove(me)
    bpy.data.meshes.remove(ev)
    return pos.reshape(-1, 3), faces, W, nor.reshape(-1, 3)


def _cut(bm: bmesh.types.BMesh, point, normal, faces=None) -> None:
    """Removes everything on the +normal side, leaving a straight hem."""
    fs = list(bm.faces) if faces is None else [f for f in faces if f.is_valid]
    geom = set(fs)
    for f in fs:
        geom.update(f.edges)
        geom.update(f.verts)
    bmesh.ops.bisect_plane(bm, geom=list(geom), dist=1e-4, plane_co=Vector(point), plane_no=Vector(normal), clear_outer=True)
    bm.normal_update()


def _cut_field(bm: bmesh.types.BMesh, field, faces: list) -> None:
    """Cuts along field = 0 and removes the side where it is negative."""
    new = []
    for e in {e for f in faces for e in f.edges}:
        a, b = (float(field(np.array(v.co))) for v in e.verts)
        if a * b < 0.0:
            t = a / (a - b)
            if 0.04 < t < 0.96:
                new.append(bmesh.utils.edge_split(e, e.verts[0], t)[1])
            else:
                near = e.verts[0] if t <= 0.04 else e.verts[1]
                far = e.verts[1] if t <= 0.04 else e.verts[0]
                near.co = near.co.lerp(far.co, t if t <= 0.04 else 1.0 - t)
                new.append(near)
    bmesh.ops.connect_verts(bm, verts=list(set(new)))
    top = min((f.calc_center_median().y for f in faces if f.is_valid), default=0.0)
    drop = [f for f in bm.faces if f.calc_center_median().y > top - 0.01 and float(field(np.array(f.calc_center_median()))) < 0.0]
    bmesh.ops.delete(bm, geom=drop, context="FACES")


def _neighbours(faces: list, n: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    e = np.array([(a, b) for f in faces for a, b in zip(f, f[1:] + f[:1])], dtype=np.int64)
    e = np.unique(np.sort(e, 1), axis=0)
    cnt = np.zeros(n)
    np.add.at(cnt, e.ravel(), 1)
    use = np.zeros(n)
    fe = np.array([(min(a, b), max(a, b)) for f in faces for a, b in zip(f, f[1:] + f[:1])], dtype=np.int64)
    u, c = np.unique(fe, axis=0, return_counts=True)
    use[np.unique(u[c == 1].ravel())] = 1.0
    return e, cnt, use > 0


def _smooth(pos: np.ndarray, e: np.ndarray, cnt: np.ndarray, hold: np.ndarray, it: int, k: float = 0.5) -> np.ndarray:
    p = pos.copy()
    for _ in range(it):
        acc = np.zeros_like(p)
        np.add.at(acc, e[:, 0], p[e[:, 1]])
        np.add.at(acc, e[:, 1], p[e[:, 0]])
        q = acc / np.maximum(cnt, 1)[:, None]
        p = np.where(hold[:, None], p, p + (q - p) * k)
    return p


def _creases(p: np.ndarray, rng: np.random.Generator, amp: float, waves: int = 7, scale: float = 8.0, squash=(1.0, 0.55, 1.0)) -> np.ndarray:
    """Soft ridged noise: long shallow folds, not bumps."""
    out = np.zeros(len(p))
    q = p * np.array(squash)
    for _ in range(waves):
        d = rng.normal(size=3)
        d /= np.linalg.norm(d)
        w = scale * rng.uniform(0.6, 1.5)
        warp = 0.6 * np.sin(q @ (rng.normal(size=3) * 1.6) + rng.uniform(0, 6.28))
        s = np.sin(q @ d * w + warp + rng.uniform(0, 6.28))
        out += (1.0 - np.abs(s)) ** 1.8 - 0.35
    return out / waves * amp * 2.2


# --- uv -------------------------------------------------------------------------------------

def _wrap_uv(pos, faces, u, v) -> tuple[list, list]:
    """Per-corner UVs; faces crossing the back seam are unwrapped past 1."""
    uvs, fuv = [], []
    for f in faces:
        us = [u[i] for i in f]
        hi = max(us)
        row = []
        for i, a in zip(f, us):
            if hi - a > 0.5 * (1.0 if hi <= 1.0 else hi):
                a += 1.0
            row.append(len(uvs))
            uvs.append((a, v[i]))
        fuv.append(row)
    return uvs, fuv


def _body_uv(pos, W, m: Marks, faces, hem_y: float, top_y: float, sleeve: float) -> tuple[list, list]:
    """Trunk and sleeves are separate charts. Every face belongs to one of them: a face stretched
    from the trunk chart to a sleeve chart would lie across the whole front in texture space."""
    c = np.array([0.0, 0.0, (m.waist[2] + m.neck[2]) * 0.5])
    ang = np.arctan2(pos[:, 0], pos[:, 2] - c[2])
    chart = np.zeros(len(pos), dtype=int)
    us = [ang / math.tau + 0.5]
    vs = [np.clip((pos[:, 1] - hem_y) / max(top_y - hem_y, 0.1), 0.0, 0.998)]
    span = [1.0]
    for k, s in enumerate(("l", "r")):
        t = m.arm_t(pos, s)
        chart[(_arm_w(W, m.B, s) > 0.55) & (t > 0.18)] = k + 1
        a, d = m.arm_plane(s, 0.0)
        side = np.cross(d, [0, 0, 1.0])
        side /= np.linalg.norm(side)
        fr = np.cross(side, d)
        rel = pos - a
        us.append(np.arctan2(rel @ side, rel @ fr) / math.tau + 0.5)
        vs.append(np.clip((sleeve - t) * np.linalg.norm(m.el[s] - m.sh[s]) / FABRIC_DM, 0.0, 0.98))
        span.append(0.34)
    uvs, fuv = [], []
    for f in faces:
        ks = chart[f]
        k = int(np.bincount(ks, minlength=3).argmax())
        a = us[k][f]
        a = np.where(a.max() - a > 0.5, a + 1.0, a) * span[k] + k * 2.0   # charts never touch
        row = []
        for u, v in zip(a, vs[k][f]):
            row.append(len(uvs))
            uvs.append((float(u), float(v)))
        fuv.append(row)
    return uvs, fuv


# --- garments -------------------------------------------------------------------------------

class Tailor:
    def __init__(self, base, V: np.ndarray, bone_idx: dict, seed: int = 1) -> None:
        self.base, self.V, self.B = base, V, bone_idx
        self.m = Marks(base, V, bone_idx)
        self.rng = np.random.default_rng(seed)
        self.nb = len(bone_idx)
        self.W = base.weights
        self.hidden: set[int] = set()
        self.parts: list[Part] = []
        self.cover: list[tuple[np.ndarray, list]] = []   # surfaces a drape lies on
        self._kd = KDTree(SKIRT[1] - SKIRT[0])
        for i in range(*SKIRT):
            self._kd.insert(V[i], i)
        self._kd.balance()

    # .. helpers
    def _tights(self) -> bmesh.types.BMesh:
        return _bm(self.V, self.base.tights_faces, self.W)

    def _limb_faces(self, bm, s: str) -> list:
        dl = bm.verts.layers.deform.active
        ids = [self.B[f"{k}_{s}"] for k in ("arm", "forearm", "hand")]
        return [f for f in bm.faces if sum(sum(v[dl].get(i, 0.0) for i in ids) for v in f.verts) / len(f.verts) > 0.5]

    def _skirt_w(self, p: np.ndarray) -> np.ndarray:
        out = np.zeros((len(p), self.nb))
        for k, q in enumerate(p):
            for _co, i, d in self._kd.find_n(Vector(q), 5):
                out[k] += self.W[i] / (d + 0.05)
        return out / out.sum(1, keepdims=True)

    def _hide(self, mask: np.ndarray) -> None:
        self.hidden.update(np.nonzero(mask[:13380])[0].tolist())

    # .. pieces
    def top(self, c: Cloth, cut_y: float, hem_y: float | None) -> None:
        """Trunk + sleeves; `hem_y` continues the trunk down as a skirt panel."""
        m = self.m
        bm = self._tights()
        for s in ("l", "r"):
            pt, d = m.arm_plane(s, c.sleeve)
            _cut(bm, pt, d, self._limb_faces(bm, s))
        neck = self._neckline(c)
        _cut_field(bm, neck, [f for f in bm.faces if f.calc_center_median().y > m.bust + 0.2 and abs(f.calc_center_median().x) < 1.9])
        arms = set(self._limb_faces(bm, "l") + self._limb_faces(bm, "r"))
        _cut(bm, (0, cut_y, 0), (0, -1, 0), [f for f in bm.faces if f not in arms])
        loose = [v for v in bm.verts if not v.link_faces]
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
        rows = 0
        if hem_y is not None:
            ring = [e for e in bm.edges if e.is_boundary and all(abs(v.co.y - cut_y) < 0.02 for v in e.verts)]
            rows = max(4, int((cut_y - hem_y) / 0.42))
            cen = sum((v.co for e in ring for v in e.verts), Vector()) / (2 * len(ring))
            prev = ring
            for r in range(1, rows + 1):
                ret = bmesh.ops.extrude_edge_only(bm, edges=prev)["geom"]
                nv = [g for g in ret if isinstance(g, bmesh.types.BMVert)]
                k = r / rows
                for v in nv:
                    base_co = v.co if r == 1 else v.co
                    d = Vector((base_co.x - cen.x, 0.0, base_co.z - cen.z))
                    grow = c.flare / rows * (1.0 + 0.5 * k)
                    v.co = Vector((base_co.x + d.x * grow, cut_y + (hem_y - cut_y) * k, base_co.z + d.z * grow))
                prev = [g for g in ret if isinstance(g, bmesh.types.BMEdge)]
        pos, faces, W, nor = _arrays(bm, self.nb, 2)
        pos = self._ease(pos, faces, nor, c.ease, hem_y is None)
        if hem_y is not None:
            low = pos[:, 1] < cut_y + 0.05
            arm = _arm_w(W, self.B, "l") + _arm_w(W, self.B, "r") > 0.5
            low &= ~arm
            sw = self._skirt_w(pos[low])
            k = np.clip((cut_y - pos[low, 1]) / (0.35 * (cut_y - hem_y)), 0, 1)[:, None]
            W[low] = W[low] * (1 - k) + sw * k
            pos = self._skirt_folds(pos, low, cut_y, hem_y, 0.10)
        uvs, fuv = _body_uv(pos, W, m, faces, hem_y if hem_y is not None else cut_y - 1.5, m.neck[1], c.sleeve)
        self.parts.append(Part(c.kind, pos, faces, fuv, uvs, W, c.fabric, c.budget))
        self.cover.append((pos, faces))
        # hide the skin this covers
        V, mk = self.V, SKIN_MARGIN
        aw = _arm_w(self.W, self.B, "l") + _arm_w(self.W, self.B, "r")
        neck_ok = np.where(V[:, 1] > m.bust, neck(V) > NECK_SKIN, True)
        trunk = (aw < 0.5) & (V[:, 1] > cut_y + mk if hem_y is None else V[:, 1] > hem_y + 0.7) & neck_ok & (V[:, 1] < m.neck[1])
        self._hide(trunk & (self.W[:, self.B["head"]] < 0.3))
        for s in ("l", "r"):
            self._hide((_arm_w(self.W, self.B, s) >= 0.5) & (m.arm_t(V, s) < c.sleeve - 0.10))

    def _neckline(self, c: Cloth):
        """Signed distance (dm, roughly) to an oval round the neck, tipped forward: > 0 is cloth."""
        o = self.m.neck + np.array([0.0, -0.05, 0.05])
        across = np.array([0.0, -np.sin(NECK_TIP), np.cos(NECK_TIP)])

        def field(p: np.ndarray) -> np.ndarray:
            q = np.asarray(p, dtype=float) - o
            f = q @ across
            depth = np.where(f > 0.0, 0.62 + c.neck_drop, NECK_BACK)
            oval = (np.hypot(q[..., 0] / NECK_SIDE, f / depth) - 1.0) * NECK_SIDE
            return np.where(q[..., 2] < 0.0, np.maximum(oval, -NAPE_DROP - q[..., 1]), oval)   # never a deep back
        return field

    def _ease(self, pos, faces, nor, ease: float, short: bool) -> np.ndarray:
        e, cnt, rim = _neighbours(faces, len(pos))
        skin = pos.copy()
        p = pos + nor * ease
        p = _smooth(p, e, cnt, rim, 14 if ease > 0.1 else 5)
        gap = ((p - skin) * nor).sum(1)
        need = ease * 0.45
        p += nor * np.maximum(0.0, need - gap)[:, None]
        p = _smooth(p, e, cnt, rim, 2)
        p += nor * (_creases(p, self.rng, 0.05 if ease > 0.1 else 0.025) * (~rim))[:, None]
        return p

    def _skirt_folds(self, pos, low, top_y: float, hem_y: float, amp: float, pleats: bool = False) -> np.ndarray:
        p = pos.copy()
        c = pos[low].mean(0)
        d = pos[low] - c
        th = np.arctan2(d[:, 0], d[:, 2])
        k = np.clip((top_y - pos[low, 1]) / (top_y - hem_y), 0, 1)
        r = np.zeros(len(th))
        for n in (7, 11, 16):
            r += np.sin(th * n + self.rng.uniform(0, 6.28) + 0.9 * np.sin(th * 3 + n)) / 3.0
        r *= amp * (0.15 + k * 0.85)
        if pleats:  # the nivi pleats fall down the front
            f = np.exp(-(th / 0.42) ** 4)
            saw = 1.0 - np.abs(((th / 0.42 * 3.6) % 1.0) * 2 - 1)
            r = r * (1 - f) + f * (saw - 0.3) * 0.16
        rad = np.hypot(d[:, 0], d[:, 2])
        g = 1.0 + r / np.maximum(rad, 0.3)
        p[low, 0] = c[0] + d[:, 0] * g
        p[low, 2] = c[2] + d[:, 2] * g
        return p

    def legs(self, c: Cloth, top_y: float) -> None:
        """Salwar or leggings, from `top_y` to the ankle bone."""
        m = self.m
        bm = self._tights()
        arms = self._limb_faces(bm, "l") + self._limb_faces(bm, "r")
        bmesh.ops.delete(bm, geom=arms, context="FACES")
        _cut(bm, (0, top_y, 0), (0, 1, 0))
        hem = m.ankle[1] + (0.35 if c.kind == "leggings" else 0.10)
        _cut(bm, (0, hem, 0), (0, -1, 0))
        pos, faces, W, nor = _arrays(bm, self.nb, 2)
        k = (pos[:, 1] - hem) / max(m.knee[1] - hem, 0.1)
        ease = np.full(len(pos), c.ease)
        if c.kind == "salwar":
            ease = c.ease * (0.45 + 1.0 * np.clip(k, 0, 1) ** 0.8)
        e, cnt, rim = _neighbours(faces, len(pos))
        p = _smooth(pos + nor * ease[:, None], e, cnt, rim, 10 if c.kind == "salwar" else 3)
        gap = ((p - pos) * nor).sum(1)
        p += nor * np.maximum(0.0, ease * 0.5 - gap)[:, None]
        p += nor * (_creases(p, self.rng, 0.07 if c.kind == "salwar" else 0.03, scale=5.0, squash=(1, 1.6, 1)) * (~rim))[:, None]
        sx = np.sign(p[:, 0])
        cx = np.where(sx > 0, m.knee[0], -m.knee[0])
        u = (np.arctan2(p[:, 0] - cx, p[:, 2] - m.knee[2]) / math.tau + 0.5) * 0.5
        v = np.clip((p[:, 1] - hem) / FABRIC_DM, 0, 0.98)
        uvs, fuv = _wrap_uv(p, faces, u, v)
        self.parts.append(Part(c.kind, p, faces, fuv, uvs, W, c.fabric, c.budget))
        aw = _arm_w(self.W, self.B, "l") + _arm_w(self.W, self.B, "r")
        self._hide((aw < 0.5) & (self.V[:, 1] < top_y - SKIN_MARGIN) & (self.V[:, 1] > hem + SKIN_MARGIN))

    def skirt(self, c: Cloth, waist_y: float, hem_y: float, pleats: bool) -> None:
        """A long wrapped skirt (the lower half of a sari)."""
        cut = self.m.hip[1] - 0.15
        bm = self._tights()
        arms = self._limb_faces(bm, "l") + self._limb_faces(bm, "r")
        bmesh.ops.delete(bm, geom=arms, context="FACES")
        _cut(bm, (0, waist_y, 0), (0, 1, 0))
        _cut(bm, (0, cut, 0), (0, -1, 0))
        ring = [e for e in bm.edges if e.is_boundary and all(abs(v.co.y - cut) < 0.02 for v in e.verts)]
        cen = sum((v.co for e in ring for v in e.verts), Vector()) / (2 * len(ring))
        rows = int((cut - hem_y) / 0.42)
        for r in range(1, rows + 1):
            ret = bmesh.ops.extrude_edge_only(bm, edges=ring)["geom"]
            k = r / rows
            for v in (g for g in ret if isinstance(g, bmesh.types.BMVert)):
                g = c.flare / rows
                v.co = Vector((v.co.x + (v.co.x - cen.x) * g, cut + (hem_y - cut) * k, v.co.z + (v.co.z - cen.z) * g))
            ring = [g for g in ret if isinstance(g, bmesh.types.BMEdge)]
        pos, faces, W, nor = _arrays(bm, self.nb, 2)
        pos = self._ease(pos, faces, nor, c.ease, False)
        low = pos[:, 1] < cut + 0.05
        sw = self._skirt_w(pos[low])
        k = np.clip((cut - pos[low, 1]) / 1.6, 0, 1)[:, None]
        W[low] = W[low] * (1 - k) + sw * k
        pos = self._skirt_folds(pos, low, cut, hem_y, 0.09, pleats)
        c0 = np.array([0.0, self.m.waist[2]])
        u = np.arctan2(pos[:, 0] - c0[0], pos[:, 2] - c0[1]) / math.tau + 0.5
        v = np.clip((pos[:, 1] - hem_y) / FABRIC_DM, 0, 0.98)
        uvs, fuv = _wrap_uv(pos, faces, u, v)
        self.parts.append(Part(c.kind, pos, faces, fuv, uvs, W, c.fabric, c.budget))
        self.cover.append((pos, faces))
        aw = _arm_w(self.W, self.B, "l") + _arm_w(self.W, self.B, "r")
        self._hide((aw < 0.5) & (self.V[:, 1] < waist_y - SKIN_MARGIN) & (self.V[:, 1] > hem_y + 0.7))

    def drape(self, c: Cloth, stations: list, pleats: int, off: float = 0.07) -> None:
        """A strip of cloth laid over the body: each station is two (inner point, outward direction)
        pairs, one per long edge; the cloth is dropped onto whatever is worn underneath."""
        nw, ns = 21, 96
        surf_p, surf_f = [], []
        body_f = [f for f in self.base.faces if self._trunk_face(f)]
        for p, f in self.cover + [(self.V, body_f)]:
            o = len(surf_p)
            surf_p.extend(p.tolist())
            surf_f.extend([[i + o for i in q] for q in f])
        bvh = BVHTree.FromPolygons(surf_p, surf_f)
        st = np.array([[np.concatenate([np.array(i, float), _unit(d)]) for i, d in pair] for pair in stations])   # (n, 2, 6)
        ts = np.linspace(0, len(st) - 1, ns)
        grid = np.zeros((ns, nw, 3))
        outd = np.zeros((ns, nw, 3))
        for a, t in enumerate(ts):
            e0, e1 = _catmull(st[:, 0], t), _catmull(st[:, 1], t)
            for b in range(nw):
                w = b / (nw - 1)
                q = e0 * (1 - w) + e1 * w
                d = _unit(q[3:])
                far = Vector(q[:3] + d * 7.0)
                hit = bvh.ray_cast(far, Vector(-d), 7.0)
                grid[a, b] = np.array(hit[0]) if hit[0] is not None else q[:3] + d * 0.9
                outd[a, b] = d
        grid += outd * off
        for _ in range(26):
            g = grid.copy()
            g[1:-1] += (grid[:-2] + grid[2:] - 2 * grid[1:-1]) * 0.25
            g[:, 1:-1] += (grid[:, :-2] + grid[:, 2:] - 2 * grid[:, 1:-1]) * 0.2
            for a in range(ns):
                for b in range(nw):
                    co, no, _i, dist = bvh.find_nearest(Vector(g[a, b]), 2.0)
                    if co is None:
                        continue
                    h = (Vector(g[a, b]) - co).dot(no)
                    if dist < 1.2 and h < off:
                        g[a, b] += np.array(no) * (off - h)
            grid = g
        w = np.linspace(0, 1, nw)[None, :]
        s = np.linspace(0, 1, ns)[:, None]
        fold = (1.0 - np.abs(np.sin(np.pi * (w * pleats + 0.15 * np.sin(s * 9.0))))) * 0.085
        grid += outd * fold[..., None]
        pos = grid.reshape(-1, 3)
        faces = [[a * nw + b, a * nw + b + 1, (a + 1) * nw + b + 1, (a + 1) * nw + b] for a in range(ns - 1) for b in range(nw - 1)]
        kd = KDTree(TIGHTS[1] - TIGHTS[0])
        aw = _arm_w(self.W, self.B, "l") + _arm_w(self.W, self.B, "r")
        for i in range(*TIGHTS):
            if aw[i] < 0.35:
                kd.insert(self.V[i], i)
        kd.balance()
        W = np.zeros((len(pos), self.nb))
        for k, q in enumerate(pos):
            for _co, i, d in kd.find_n(Vector(q), 6):
                W[k] += self.W[i] / (d + 0.12)
        for s_ in ("l", "r"):   # drapes hang from the shoulder: they never follow the arm
            W[:, self.B["chest"]] += _arm_w(W, self.B, s_)
            for b in ("arm", "forearm", "hand"):
                W[:, self.B[f"{b}_{s_}"]] = 0.0
        W /= W.sum(1, keepdims=True)
        length = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(grid[:, nw // 2], axis=0), axis=1))])
        uvs = [(length[a] / FABRIC_DM, (0.5 - abs(b / (nw - 1) - 0.5)) * 0.9) for a in range(ns) for b in range(nw)]
        self.parts.append(Part(c.kind, pos, faces, [list(f) for f in faces], uvs, W, c.fabric, c.budget))

    def _trunk_face(self, f: list) -> bool:
        i = f[0]
        return self.W[i, self.B["spine"]] + self.W[i, self.B["chest"]] + self.W[i, self.B["hips"]] > 0.6 or \
            (self.V[i, 1] < self.m.neck[1] + 0.7 and self.W[i, self.B["head"]] > 0.4)

    # .. outfits
    def make(self, clothes: list[Cloth]) -> None:
        m = self.m
        crotch = m.hip[1] - 0.15
        kurta_hem = None
        for c in clothes:
            if c.kind == "kurta":
                kurta_hem = m.knee[1] + (m.hip[1] - m.knee[1]) * max(c.hem, 0.0) + min(c.hem, 0.0) * (m.knee[1] - m.ankle[1])
                self.top(c, crotch, kurta_hem)
            elif c.kind == "blouse":
                self.top(c, m.waist[1] + (m.bust - m.waist[1]) * 0.45, None)
        for c in clothes:
            if c.kind in ("salwar", "leggings"):
                self.legs(c, (kurta_hem + UNDER_KURTA) if kurta_hem is not None else m.waist[1])
            elif c.kind == "skirt":
                self.skirt(c, m.waist[1] - 0.25, m.ankle[1] - 0.25, True)
        W, Bu, S, N = m.waist[1], m.bust, m.sh["l"][1], m.neck[1]
        z = m.waist[2]
        for c in clothes:
            if c.kind == "pallu":
                self.drape(c, [
                    [((0, W + 0.05, z), (-0.8, 0, -0.6)), ((0, W - 1.0, z), (-0.8, 0, -0.6))],
                    [((0, W + 0.25, z), (-1, 0, 0.25)), ((0, W - 0.8, z), (-1, 0, 0.25))],
                    [((0, W + 0.75, z), (-0.55, 0, 0.85)), ((0, W - 0.35, z), (-0.45, 0, 0.9))],
                    [((0, Bu + 0.45, z), (-0.05, 0, 1)), ((0, W + 0.55, z), (0.4, 0, 0.9))],
                    [((0.45, Bu + 1.25, z), (0.05, 0.3, 1)), ((1.0, Bu + 0.25, z), (0.55, 0, 0.85))],
                    [((0.72, S - 0.4, z), (0.1, 1, 0.12)), ((1.62, S - 0.8, z), (0.3, 1, 0.12))],
                    [((0.5, Bu + 0.9, z), (0, 0.2, -1)), ((1.35, Bu + 0.6, z), (0.35, 0.15, -1))],
                    [((0.3, W + 0.9, z), (0, 0, -1)), ((1.25, W + 0.8, z), (0.35, 0, -1))],
                    [((0.3, W - 0.4, z), (0, 0, -1)), ((1.25, W - 0.5, z), (0.35, 0, -1))],
                ], 6)
            elif c.kind == "dupatta":
                half = [
                    [((0.35, W + 0.1, z), (0, 0, -1)), ((1.15, W + 0.1, z), (0.3, 0, -1))],
                    [((0.45, Bu + 0.8, z), (0, 0.1, -1)), ((1.3, Bu + 0.6, z), (0.3, 0.1, -1))],
                    [((0.7, S - 0.3, z), (0.1, 1, 0.05)), ((1.45, S - 0.7, z), (0.25, 1, 0.05))],
                    [((0.5, Bu + 1.2, z), (0.15, 0.2, 1)), ((1.0, Bu + 0.5, z), (0.4, 0, 0.9))],
                ]
                mid = [[((0, Bu + 0.55, z), (0, 0.05, 1)), ((0, Bu - 0.45, z), (0, 0, 1))]]
                self.drape(c, half + mid + [[_mx(p) for p in pr] for pr in half[::-1]], 4)
            elif c.kind == "stole":
                half = [
                    [((0.35, W + 0.2, z), (0, 0, 1)), ((1.05, W + 0.2, z), (0.25, 0, 1))],
                    [((0.42, Bu + 0.4, z), (0.05, 0, 1)), ((1.1, Bu + 0.3, z), (0.3, 0, 1))],
                    [((0.55, S - 0.1, z), (0.15, 0.8, 0.5)), ((1.05, S - 0.4, z), (0.2, 1, 0.4))],
                    [((0.45, N - 0.05, z), (0.4, 0.8, -0.5)), ((0.8, N - 0.5, z), (0.3, 1, -0.5))],
                ]
                mid = [[((0, N + 0.1, z), (0, 0.4, -1)), ((0, N - 0.6, z), (0, 0.4, -1))]]
                self.drape(c, half + mid + [[_mx(p) for p in pr] for pr in half[::-1]], 3)


def _mx(pair):
    (p, d) = pair
    return ((-p[0], p[1], p[2]), (-d[0], d[1], d[2]))


def _unit(d) -> np.ndarray:
    d = np.array(d, float)
    return d / max(np.linalg.norm(d), 1e-9)


def _catmull(p: np.ndarray, t: float) -> np.ndarray:
    n = len(p)
    i = min(int(t), n - 2)
    f = t - i
    a, b, c, d = p[max(i - 1, 0)], p[i], p[i + 1], p[min(i + 2, n - 1)]
    return 0.5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f * f + (3 * b - a - 3 * c + d) * f ** 3)
