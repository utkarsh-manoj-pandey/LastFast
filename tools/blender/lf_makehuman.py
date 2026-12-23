"""Realistic characters from CC0 MakeHuman data (no add-ons, no MakeHuman program code).

Data (CC0 1.0, fetched by fetch_makehuman.py into source_assets/makehuman_src/):
  base mesh hm08, macro body targets, default skeleton + weights, skins, clothes, hair,
  eyebrows, eyelashes, eyes.

Pipeline per character (all in this module, run inside headless Blender):
  1. morph the base mesh with macro targets (gender / age / muscle / weight / height / ethnicity mix)
  2. fit clothes, shoes, hair, brows, lashes and eyes with their .mhclo barycentric references,
     hide body skin under clothes (delete_verts), decimate each part to the §10.3 budget
  2b. curl the fingers and set the eyelids at build time (lf_garments.py adds Indian clothes)
  3. collapse the 163 MakeHuman bones into the 15-bone LAST FAST rig (lf_human.BONES) and pose
     the body into the rig's rest pose (standing, arms down / seated on a bench) with
     volume-preserving skinning, so every lf_anim clip keeps working unchanged
  4. bake skin, cloth (diffuse × AO), hair/brow/lash alpha and a self-AO pass into one
     1024² atlas (+ tangent-space normal atlas), single alpha-clipped material
Coordinates: MakeHuman is Y-up, decimetres, face +Z → Blender Z-up, metres, face +Y.
"""
from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass, field
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree
from mathutils import Matrix, Vector

import lf_garments as G
import lf_gear
import lf_human as H
from lf_common import ROOT, _enable_gpu_cycles, link_to_collection

MH = ROOT / "source_assets" / "makehuman_src"
SYS = MH / "system"
ATLAS_PX = 1024
FACE_UV_BOOST = 2.1        # head/hair islands get this much more texel density than cloth
SELF_AO_STRENGTH = 0.0     # off: decimated skin left under clothes reads as blotchy occlusion;
                           # MakeHuman cloth textures already carry hand-made AO
SELF_AO_DISTANCE_M = 0.10  # contact shadows only (collar, chin, armpits), not whole-limb shading
EYE_TINT = (0.62, 0.52, 0.46)  # MakeHuman "brown" darkened toward the dark-brown irises of the cast
BAKE_CAGE_M = 0.018        # high → low bake: ray start above the low surface
BAKE_RAY_M = 0.08          # ... and how far it may travel to find the full-resolution surface

# MakeHuman bone → LAST FAST bone (weights are summed per target bone).
_SPINE = {"root": "hips", "spine05": "hips", "spine04": "hips", "pelvis.L": "hips", "pelvis.R": "hips",
          "spine03": "spine", "spine02": "spine", "spine01": "chest", "breast.L": "chest", "breast.R": "chest",
          "clavicle.L": "chest", "clavicle.R": "chest", "shoulder01.L": "chest", "shoulder01.R": "chest"}


def _our_bone(mh_bone: str) -> str:
    if mh_bone in _SPINE:
        return _SPINE[mh_bone]
    side = "_l" if mh_bone.endswith(".L") else ("_r" if mh_bone.endswith(".R") else "")
    stem = mh_bone[:-2] if side else mh_bone
    if stem.startswith("upperarm"):
        return "arm" + side
    if stem.startswith("lowerarm"):
        return "forearm" + side
    if stem.startswith(("wrist", "metacarpal", "finger")):
        return "hand" + side
    if stem.startswith("upperleg"):
        return "leg" + side
    if stem.startswith(("lowerleg", "foot", "toe")):
        return "shin" + side
    return "head"  # neck, head, jaw, eyes, lids, tongue and all face bones


BONE_NAMES = [b for b, _p in H.BONES]
BONE_IDX = {b: i for i, b in enumerate(BONE_NAMES)}


# --- data loading (cached per Blender process) -------------------------------------------

class _Base:
    def __init__(self) -> None:
        v, vt, faces, fuv = [], [], [], []
        self.tights_faces: list[list[int]] = []
        group = None
        with open(MH / "data/3dobjs/base.obj") as fh:
            for line in fh:
                if line.startswith("v "):
                    v.append([float(x) for x in line.split()[1:4]])
                elif line.startswith("vt "):
                    vt.append([float(x) for x in line.split()[1:3]])
                elif line.startswith("g "):
                    group = line.split()[1]
                elif line.startswith("f ") and group == "body":
                    idx = [p.split("/") for p in line.split()[1:]]
                    faces.append([int(p[0]) - 1 for p in idx])
                    fuv.append([int(p[1]) - 1 for p in idx])
                elif line.startswith("f ") and group == "helper-tights":
                    self.tights_faces.append([int(p.split("/")[0]) - 1 for p in line.split()[1:]])
        self.verts = np.array(v, dtype=np.float64)
        self.uvs = np.array(vt, dtype=np.float64)
        self.faces, self.face_uvs = faces, fuv
        sk = json.load(open(MH / "data/rigs/default.mhskel"))
        self.joint_verts = {k: np.array(vs) for k, vs in sk["joints"].items()}
        self.bones = sk["bones"]
        w = json.load(open(MH / "data/rigs/default_weights.mhw"))["weights"]
        self.weights = np.zeros((len(v), len(BONE_NAMES)), dtype=np.float64)
        for mh_bone, pairs in w.items():
            col = BONE_IDX[_our_bone(mh_bone)]
            for vi, wt in pairs:
                self.weights[vi, col] += wt
        # finger and eyelid weights, kept apart from the collapsed rig (used once, at build time)
        self.fine = {b: (np.array([p[0] for p in pr], dtype=np.int64), np.array([p[1] for p in pr]))
                     for b, pr in w.items() if b.startswith(("finger", "orbicularis"))}
        s = self.weights.sum(1, keepdims=True)
        # a few toe verts of the helper tights carry no weight: borrow the nearest body vertex's
        for i in np.nonzero((s[:, 0] == 0) & (np.arange(len(v)) >= G.TIGHTS[0]) & (np.arange(len(v)) < G.TIGHTS[1]))[0]:
            near = int(((self.verts[:13380] - self.verts[i]) ** 2).sum(1).argmin())
            self.weights[i] = self.weights[near]
        s = self.weights.sum(1, keepdims=True)
        s[s == 0] = 1.0
        self.weights /= s


_BASE: _Base | None = None
_TARGETS: dict[str, tuple[np.ndarray, np.ndarray]] = {}


def base() -> _Base:
    global _BASE
    if _BASE is None:
        _BASE = _Base()
    return _BASE


def available() -> bool:
    return (MH / "data/3dobjs/base.obj").exists() and SYS.exists()


def _target(rel: str) -> tuple[np.ndarray, np.ndarray] | None:
    if rel in _TARGETS:
        return _TARGETS[rel]
    p = MH / "data/targets/macrodetails" / rel
    if not p.exists():
        return None
    idx, d = [], []
    with open(p) as fh:
        for line in fh:
            if line[:1].isdigit():
                t = line.split()
                idx.append(int(t[0]))
                d.append([float(t[1]), float(t[2]), float(t[3])])
    _TARGETS[rel] = (np.array(idx, dtype=np.int64), np.array(d, dtype=np.float64).reshape(-1, 3))
    return _TARGETS[rel]


def _tri(v: float, names: tuple[str, str, str]) -> list[tuple[str, float]]:
    """0..1 slider with 0.5 = average → weights for (min, average, max) targets."""
    lo, mid, hi = max(0.0, 1.0 - 2.0 * v), 1.0 - abs(v - 0.5) * 2.0, max(0.0, 2.0 * v - 1.0)
    return [(n, w) for n, w in zip(names, (lo, mid, hi)) if w > 1e-6]


@dataclass
class Body:
    """Macro sliders (MakeHuman semantics). age_years: 25 = young adult, 90 = 'old' target."""
    male: float = 1.0
    age_years: float = 32.0
    muscle: float = 0.5
    weight: float = 0.5
    height: float = 0.5
    african: float = 0.34
    asian: float = 0.33
    caucasian: float = 0.33


def morph(b: Body) -> np.ndarray:
    V = base().verts.copy()
    a = 0.5 + max(0.0, b.age_years - 25.0) / 65.0 * 0.5
    ages = [("young", 1.0 - (a - 0.5) * 2.0), ("old", (a - 0.5) * 2.0)]
    genders = [("female", 1.0 - b.male), ("male", b.male)]
    muscles = _tri(b.muscle, ("minmuscle", "averagemuscle", "maxmuscle"))
    weights = _tri(b.weight, ("minweight", "averageweight", "maxweight"))
    heights = [(n, w) for n, w in (("minheight", max(0.0, 1.0 - 2.0 * b.height)), ("maxheight", max(0.0, 2.0 * b.height - 1.0))) if w > 1e-6]
    races = [("african", b.african), ("asian", b.asian), ("caucasian", b.caucasian)]
    jobs: list[tuple[str, float]] = []
    for g, gw in genders:
        for ag, aw in ages:
            if gw * aw < 1e-6:
                continue
            for r, rw in races:
                jobs.append((f"{r}-{g}-{ag}.target", rw * gw * aw))
            for m, mw in muscles:
                for wn, ww in weights:
                    jobs.append((f"universal-{g}-{ag}-{m}-{wn}.target", gw * aw * mw * ww))
                    for h, hw in heights:
                        jobs.append((f"height/{g}-{ag}-{m}-{wn}-{h}.target", gw * aw * mw * ww * hw))
    for rel, w in jobs:
        if w < 1e-6:
            continue
        t = _target(rel)
        if t is not None and len(t[0]) > 0:
            V[t[0]] += t[1] * w
    return V


# Finger curl per joint (radians) for each hand pose; the last number is the extra curl per finger
# from index to little finger. The thumb folds across by the second tuple.
HAND_POSES: dict[str, tuple[tuple[float, float, float], float, tuple[float, float, float]]] = {
    "flat": ((0.08, 0.10, 0.06), 0.03, (0.0, 0.05, 0.05)),
    "relaxed": ((0.30, 0.42, 0.26), 0.07, (0.05, 0.22, 0.20)),
    "grip": ((0.95, 1.25, 0.80), 0.03, (0.30, 0.55, 0.60)),
    "phone": ((0.50, 0.62, 0.42), 0.05, (0.02, 0.30, 0.35)),
}


def _axis_rot(a: np.ndarray, t: float) -> np.ndarray:
    x, y, z = a / np.linalg.norm(a)
    c, s_, C = math.cos(t), math.sin(t), 1.0 - math.cos(t)
    return np.array([[c + x * x * C, x * y * C - z * s_, x * z * C + y * s_],
                     [y * x * C + z * s_, c + y * y * C, y * z * C - x * s_],
                     [z * x * C - y * s_, z * y * C + x * s_, c + z * z * C]])


def articulate(V: np.ndarray, hands: tuple[str, str], lids: float) -> np.ndarray:
    """Curls the fingers (left, right pose names) and lowers the eyelids (0 open … 1 shut)."""
    B = base()
    out = V.copy()

    def j(bone: str, end: str = "head") -> np.ndarray:
        return V[B.joint_verts[B.bones[bone][end]]].mean(0)

    def spin(bones: list[tuple[str, np.ndarray, float]]) -> None:
        """One chain: each bone turns about its own head, carrying the later ones."""
        M, T = np.eye(3), np.zeros(3)
        for name, axis, ang in bones:
            h = j(name)
            R = _axis_rot(axis, ang)
            M2 = M @ R
            T = M @ (h - R @ h) + T
            M = M2
            idx, w = B.fine[name]
            out[idx] += w[:, None] * ((V[idx] @ M.T + T) - V[idx])

    for S, pose in ((".L", hands[0]), (".R", hands[1])):
        curl, spread, thumb = HAND_POSES[pose]
        a = _unit3(j("finger5-1" + S) - j("finger2-1" + S))
        f = _unit3(j("finger3-1" + S, "tail") - j("finger3-1" + S))
        n = np.cross(a, f)
        n *= np.sign(n @ (j("finger1-3" + S, "tail") - j("finger2-1" + S)))
        sgn = float(np.sign(np.cross(a, f) @ n))
        for k in range(2, 6):
            spin([(f"finger{k}-{i + 1}{S}", a, sgn * (curl[i] + spread * (k - 2) * 0.5)) for i in range(3)])
        th = _unit3(j("finger1-3" + S, "tail") - j("finger1-1" + S))
        goal = j("finger3-1" + S) + n * 0.45 - j("finger1-1" + S)
        ax = np.cross(th, _unit3(goal))
        if np.linalg.norm(ax) > 1e-3:
            spin([(f"finger1-{i + 1}{S}", ax, thumb[i]) for i in range(3)])
        if lids > 0.0:
            x = np.array([1.0, 0.0, 0.0])
            spin([("orbicularis03" + S, x, 0.50 * lids)])
            spin([("orbicularis04" + S, x, -0.13 * lids)])
    return out


def _unit3(v: np.ndarray) -> np.ndarray:
    return v / max(float(np.linalg.norm(v)), 1e-9)


def to_bl(p: np.ndarray) -> np.ndarray:
    """MakeHuman (x, y, z) decimetres, Y-up, face +Z → Blender metres, Z-up, face +Y."""
    out = np.empty_like(p)
    out[..., 0] = -p[..., 0] * 0.1
    out[..., 1] = p[..., 2] * 0.1
    out[..., 2] = p[..., 1] * 0.1
    return out


# --- proxies (.mhclo) ----------------------------------------------------------------------

@dataclass
class Proxy:
    path: Path
    idx: np.ndarray            # (n, 3) base vertex refs
    w: np.ndarray              # (n, 3) barycentric weights
    off: np.ndarray            # (n, 3) offsets in MH units (scaled per axis)
    scale_refs: dict           # axis -> (i, j, den)
    delete: set
    verts_uv: list             # obj vt list
    faces: list                # [(v idx...), ...]
    face_uvs: list
    material: dict


def _mhmat(path: Path) -> dict:
    out = {"dir": path.parent}
    if not path.exists():
        return out
    for line in open(path, errors="ignore"):
        t = line.split()
        if len(t) >= 2 and t[0] in ("diffuseTexture", "normalmapTexture", "aomapTexture", "transparent", "backfaceCull"):
            out[t[0]] = t[1]
    return out


def load_proxy(rel_dir: str) -> Proxy:
    d = SYS / rel_dir
    mhclo = next(d.glob("*.mhclo"))
    idx, w, off, scale, delete = [], [], [], {}, set()
    obj_file, material = None, None
    mode = None
    for raw in open(mhclo, errors="ignore"):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        t = line.split()
        if t[0] == "verts":
            mode = "verts"
            continue
        if t[0] == "delete_verts":
            mode = "delete"
            continue
        if mode == "verts" and t[0].lstrip("-").isdigit():
            if len(t) == 1:
                i = int(t[0])
                idx.append((i, i, i)); w.append((1.0, 0.0, 0.0)); off.append((0.0, 0.0, 0.0))
                continue
            if len(t) >= 9:
                idx.append(tuple(int(x) for x in t[0:3]))
                w.append(tuple(float(x) for x in t[3:6]))
                off.append(tuple(float(x) for x in t[6:9]))
                continue
        if mode == "delete" and (t[0].isdigit() or t[0] == "-"):
            k = 0
            while k < len(t):
                if k + 2 < len(t) and t[k + 1] == "-":
                    delete.update(range(int(t[k]), int(t[k + 2]) + 1))
                    k += 3
                else:
                    if t[k].isdigit():
                        delete.add(int(t[k]))
                    k += 1
            continue
        if t[0] == "obj_file":
            obj_file = t[1]
        elif t[0] == "material":
            material = t[1]
        elif t[0] in ("x_scale", "y_scale", "z_scale") and len(t) >= 4:
            scale[t[0][0]] = (int(t[1]), int(t[2]), float(t[3]))
    vt, faces, fuv = [], [], []
    for line in open(d / obj_file, errors="ignore"):
        if line.startswith("vt "):
            vt.append([float(x) for x in line.split()[1:3]])
        elif line.startswith("f "):
            parts = [p.split("/") for p in line.split()[1:]]
            faces.append([int(p[0]) - 1 for p in parts])
            fuv.append([int(p[1]) - 1 if len(p) > 1 and p[1] else 0 for p in parts])
    return Proxy(mhclo, np.array(idx), np.array(w), np.array(off), scale, delete, vt, faces, fuv,
                 _mhmat((d / material).resolve()) if material else {"dir": d})


def fit_proxy(p: Proxy, V: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    sc = np.ones(3)
    for ax, k in (("x", 0), ("y", 1), ("z", 2)):
        if ax in p.scale_refs:
            i, j, den = p.scale_refs[ax]
            sc[k] = abs(V[i, k] - V[j, k]) / den
    pos = (V[p.idx] * p.w[..., None]).sum(1) + p.off * sc
    W = (base().weights[p.idx] * p.w[..., None]).sum(1)
    s = W.sum(1, keepdims=True)
    s[s == 0] = 1.0
    return pos, W / s


# --- texture clean-up: no logos on anything we ship (CLAUDE.md: no real brands) ----------------

# texture stem -> fraction of image height (from the bottom, Blender pixel order) holding the
# plain T-shirt panel whose printed MakeHuman logo must be painted out
LOGO_CLEAN: dict[str, float] = {"male_casualsuit06_diffuse": 0.52}


def _box_blur(a: np.ndarray, r: int) -> np.ndarray:
    """Separable box blur via cumulative sums (edges clamped)."""
    out = a
    for axis in (0, 1):
        pad = [(0, 0)] * out.ndim
        pad[axis] = (r + 1, r)
        c = np.cumsum(np.pad(out, pad, mode="edge"), axis=axis)
        hi = np.take(c, np.arange(2 * r + 1, c.shape[axis]), axis=axis)
        lo = np.take(c, np.arange(0, c.shape[axis] - 2 * r - 1), axis=axis)
        out = (hi - lo) / (2 * r + 1)
    return out


def _clean_texture(path: Path) -> Path:
    stem = path.stem
    if stem not in LOGO_CLEAN:
        return path
    out = MH / "derived" / f"{stem}_clean.png"
    if out.exists():
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    im = bpy.data.images.load(str(path))
    w, h = im.size
    px = np.empty(w * h * 4, dtype=np.float32)
    im.pixels.foreach_get(px)
    px = px.reshape(h, w, 4)
    y0 = int(h * LOGO_CLEAN[stem])
    reg = px[y0:, :, :3]
    lum = reg.mean(-1)
    sat = reg.max(-1) - reg.min(-1)
    base_l = float(np.median(lum))
    mask = (sat > 0.10) | (lum < base_l - 0.10)
    for _i in range(8):  # dilate so anti-aliased logo edges go too
        mask = mask | np.roll(mask, 1, 0) | np.roll(mask, -1, 0) | np.roll(mask, 1, 1) | np.roll(mask, -1, 1)
    keep = (~mask).astype(np.float32)[..., None]
    fill = reg.copy()
    for r in (12, 32, 96):  # normalized convolution, widening until every hole is filled
        num = _box_blur(reg * keep, r)
        den = _box_blur(keep, r)
        ok = den[..., 0] > 0.05
        fill = np.where((mask & ok)[..., None], num / np.maximum(den, 1e-4), fill)
    reg[mask] = fill[mask]
    px[y0:, :, :3] = reg
    im.pixels.foreach_set(px.ravel())
    im.filepath_raw = str(out)
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)
    return out


# --- Blender mesh construction --------------------------------------------------------------

def _mesh_part(name: str, col, co_mh: np.ndarray, faces: list, face_uvs: list, uvs, W: np.ndarray,
               mat: bpy.types.Material) -> bpy.types.Object:
    used = sorted({i for f in faces for i in f})
    remap = {o: n for n, o in enumerate(used)}
    co = to_bl(co_mh[used])
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(c) for c in co], [], [[remap[i] for i in f] for f in faces])
    uv = me.uv_layers.new(name="src")
    loops = [uvi for fu in face_uvs for uvi in fu]
    flat = np.array([uvs[i] if i < len(uvs) else (0.0, 0.0) for i in loops], dtype=np.float32)
    uv.data.foreach_set("uv", flat.ravel())
    me.materials.append(mat)
    for p in me.polygons:
        p.use_smooth = True
    obj = bpy.data.objects.new(name, me)
    link_to_collection(obj, col)
    for b in BONE_NAMES:
        obj.vertex_groups.new(name=b)
    for new_i, old_i in enumerate(used):
        for bi in np.nonzero(W[old_i] > 0.01)[0]:
            obj.vertex_groups[int(bi)].add([new_i], float(W[old_i, bi]), "REPLACE")
    return obj


def _co(o: bpy.types.Object) -> np.ndarray:
    a = np.empty(len(o.data.vertices) * 3)
    o.data.vertices.foreach_get("co", a)
    return a.reshape(-1, 3)


def _set_co(o: bpy.types.Object, co: np.ndarray) -> None:
    o.data.vertices.foreach_set("co", co.ravel())
    o.data.update()


def _refine(obj: bpy.types.Object) -> None:
    """One smoothing subdivision, for the source hair caps whose outline is visibly polygonal."""
    mod = obj.modifiers.new("Refine", "SUBSURF")
    mod.levels = 1
    deps = bpy.context.evaluated_depsgraph_get()
    new_me = bpy.data.meshes.new_from_object(obj.evaluated_get(deps), preserve_all_data_layers=True, depsgraph=deps)
    obj.modifiers.remove(mod)
    old = obj.data
    obj.data = new_me
    bpy.data.meshes.remove(old)


def _decimate(obj: bpy.types.Object, target_tris: int) -> None:
    obj.data.calc_loop_triangles()
    n = len(obj.data.loop_triangles)
    if n <= target_tris:
        return
    mod = obj.modifiers.new("Decimate", "DECIMATE")
    mod.ratio = target_tris / n
    mod.use_collapse_triangulate = False
    deps = bpy.context.evaluated_depsgraph_get()
    new_me = bpy.data.meshes.new_from_object(obj.evaluated_get(deps), preserve_all_data_layers=True, depsgraph=deps)
    obj.modifiers.remove(mod)
    old = obj.data
    obj.data = new_me
    bpy.data.meshes.remove(old)
    for p in new_me.polygons:
        p.use_smooth = True


def _img(path: Path, non_color: bool = False) -> bpy.types.Image | None:
    if not path.exists():
        return None
    im = bpy.data.images.load(str(path), check_existing=True)
    if non_color:
        im.colorspace_settings.name = "Non-Color"
    return im


@dataclass
class _BakeMat:
    mat: bpy.types.Material
    color: bpy.types.NodeSocket
    alpha: bpy.types.NodeSocket
    bsdf: bpy.types.Node
    emit: bpy.types.Node
    out: bpy.types.Node


BELT_RGB, BUCKLE_RGB = (0.022, 0.014, 0.010), (0.42, 0.36, 0.24)


@dataclass
class Tuck:
    line: float                                # height of the waist line in the open pose, m
    trousers: tuple[float, float, float]
    belt: bool


def _mean_tex_color(info: dict, uv: np.ndarray) -> tuple[float, float, float]:
    """Average linear colour a texture shows at the given UVs."""
    im = _img(info["dir"] / info["diffuseTexture"])
    w, h = im.size
    px = np.empty(w * h * 4, dtype=np.float32)
    im.pixels.foreach_get(px)
    c = px.reshape(h, w, 4)[(np.clip(uv[:, 1] % 1.0, 0, 0.999) * h).astype(int), (np.clip(uv[:, 0] % 1.0, 0, 0.999) * w).astype(int), :3]
    m = np.median(c, axis=0)
    return tuple(float(x) for x in np.where(m <= 0.04045, m / 12.92, ((m + 0.055) / 1.055) ** 2.4))


def _tuck_in(nt, color, tuck: Tuck):
    """Paints the shirt below the waist line as trousers (and a belt on the line). Seated, an
    untucked shirt tail would hang between the thighs like a leotard."""
    pos = nt.nodes.new("ShaderNodeNewGeometry")
    xyz = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(pos.outputs["Position"], xyz.inputs[0])

    def step(sock, lo: float, hi: float):
        n = nt.nodes.new("ShaderNodeMapRange")
        n.inputs["From Min"].default_value, n.inputs["From Max"].default_value = lo, hi
        nt.links.new(sock, n.inputs["Value"])
        return n.outputs["Result"]

    def mul(a, b):
        n = nt.nodes.new("ShaderNodeMath")
        n.operation = "MULTIPLY"
        nt.links.new(a, n.inputs[0])
        nt.links.new(b, n.inputs[1])
        return n.outputs[0]

    def paint(base, fac, rgb):
        n = nt.nodes.new("ShaderNodeMix")
        n.data_type = "RGBA"
        nt.links.new(fac, n.inputs["Factor"])
        nt.links.new(base, n.inputs["A"])
        n.inputs["B"].default_value = (*rgb, 1.0)
        return n.outputs["Result"]

    ax = nt.nodes.new("ShaderNodeMath")
    ax.operation = "ABSOLUTE"
    nt.links.new(xyz.outputs["X"], ax.inputs[0])
    trunk = step(ax.outputs[0], 0.262, 0.258)        # not the cuffs beside it
    z, e = tuck.line, 0.0015
    low = mul(mul(step(xyz.outputs["Z"], z + e, z - e), step(xyz.outputs["Z"], z - 0.17, z - 0.14)), trunk)
    color = paint(color, low, tuck.trousers)
    if tuck.belt:
        band = mul(mul(step(xyz.outputs["Z"], z - e, z + e), step(xyz.outputs["Z"], z + 0.034 + e, z + 0.034 - e)), trunk)
        color = paint(color, band, BELT_RGB)
        front = mul(mul(band, step(ax.outputs[0], 0.022, 0.020)), step(xyz.outputs["Y"], 0.0, 0.01))
        color = paint(color, front, BUCKLE_RGB)
    return color


def _bake_material(name: str, info: dict, tint=(1.0, 1.0, 1.0), flat_color=None, saturation: float = 1.0, tuck: Tuck | None = None,
                   even_to: tuple[float, float, float] | None = None) -> _BakeMat:
    """Material used only for baking: src-UV textures → emission (colour / alpha passes) or BSDF (normals)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    uvn = nt.nodes.new("ShaderNodeUVMap")
    uvn.uv_map = "src"
    d: Path = info.get("dir", SYS)
    col_sock = None
    alpha_sock = None
    tex = _img(_clean_texture(d / info["diffuseTexture"])) if "diffuseTexture" in info and flat_color is None else None
    if tex is not None:
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = tex
        nt.links.new(uvn.outputs["UV"], tn.inputs["Vector"])
        col_sock = tn.outputs["Color"]
        alpha_sock = tn.outputs["Alpha"] if info.get("transparent", "False") == "True" else None
    ao = _img(d / info["aomapTexture"], True) if "aomapTexture" in info else None
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 1.0
    if col_sock is not None:
        nt.links.new(col_sock, mix.inputs["A"])
    else:
        mix.inputs["A"].default_value = (*(flat_color or (0.5, 0.5, 0.5)), 1.0)
    mix.inputs["B"].default_value = (*tint, 1.0)
    color = mix.outputs["Result"]
    if ao is not None:
        an = nt.nodes.new("ShaderNodeTexImage")
        an.image = ao
        nt.links.new(uvn.outputs["UV"], an.inputs["Vector"])
        mix2 = nt.nodes.new("ShaderNodeMix")
        mix2.data_type = "RGBA"
        mix2.blend_type = "MULTIPLY"
        mix2.inputs["Factor"].default_value = 0.85
        nt.links.new(color, mix2.inputs["A"])
        nt.links.new(an.outputs["Color"], mix2.inputs["B"])
        color = mix2.outputs["Result"]
    if saturation != 1.0:
        hs = nt.nodes.new("ShaderNodeHueSaturation")
        hs.inputs["Saturation"].default_value = saturation
        nt.links.new(color, hs.inputs["Color"])
        color = hs.outputs["Color"]
    if even_to is not None:
        ev = nt.nodes.new("ShaderNodeMix")
        ev.data_type = "RGBA"
        ev.inputs["Factor"].default_value = GREY_EVEN
        nt.links.new(color, ev.inputs["A"])
        ev.inputs["B"].default_value = (*even_to, 1.0)
        color = ev.outputs["Result"]
    if tuck is not None:
        color = _tuck_in(nt, color, tuck)
    nt.links.new(color, bsdf.inputs["Base Color"])
    nrm = _img(d / info["normalmapTexture"], True) if "normalmapTexture" in info else None
    if nrm is not None:
        nn = nt.nodes.new("ShaderNodeTexImage")
        nn.image = nrm
        nt.links.new(uvn.outputs["UV"], nn.inputs["Vector"])
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.uv_map = "src"
        nm.inputs["Strength"].default_value = 0.8
        nt.links.new(nn.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    if alpha_sock is None:
        val = nt.nodes.new("ShaderNodeValue")
        val.outputs[0].default_value = 1.0
        alpha_sock = val.outputs[0]
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    return _BakeMat(m, color, alpha_sock, bsdf, emit, out)


# --- posing into the rig rest pose ----------------------------------------------------------

def _dir(a, b) -> Vector:
    return (Vector(b) - Vector(a)).normalized()


def _target_dirs(seated: bool) -> dict[str, Vector]:
    """Bone directions taken from lf_human's verified standing / seated pose tables."""
    p = H.seated_pose() if seated else H.standing_pose()
    lay = H.bone_layout(p)
    want = ["arm_l", "forearm_l", "arm_r", "forearm_r", "leg_l", "shin_l", "leg_r", "shin_r"]
    if seated:
        want += ["hips", "spine", "chest"]
    return {b: _dir(*lay[b]) for b in want}


def _rest_joints(V_bl: np.ndarray) -> dict[str, tuple[Vector, Vector]]:
    B = base()

    def j(name: str) -> Vector:
        return Vector(to_bl(V_bl_mh[B.joint_verts[name]]).mean(0))

    V_bl_mh = V_bl  # MH coordinates (morphed)

    def bone(mh: str) -> tuple[Vector, Vector]:
        d = B.bones[mh]
        return j(d["head"]), j(d["tail"])

    head_top = bone("head")[1]
    out = {
        "hips": (bone("spine05")[0], bone("spine03")[0]),
        "spine": (bone("spine03")[0], bone("spine01")[0]),
        "chest": (bone("spine01")[0], bone("neck01")[0]),
        "head": (bone("neck01")[0], head_top),
    }
    for s, S in (("_l", ".L"), ("_r", ".R")):
        out["arm" + s] = (bone("upperarm01" + S)[0], bone("lowerarm01" + S)[0])
        out["forearm" + s] = (bone("lowerarm01" + S)[0], bone("wrist" + S)[0])
        k, i5, i2 = bone("finger3-1" + S)[0], bone("finger5-1" + S)[0], bone("finger2-1" + S)[0]
        out["hand" + s] = (bone("wrist" + S)[0], k)
        n = (i5 - i2).cross(k - bone("wrist" + S)[0]).normalized()
        if n.dot(bone("finger1-3" + S)[1] - i2) < 0.0:
            n = -n
        # middle of whatever the closed hand holds
        out["_grip" + s] = (k + n * 0.026 + (k - bone("wrist" + S)[0]).normalized() * 0.012,) * 2
        out["leg" + s] = (bone("upperleg01" + S)[0], bone("lowerleg01" + S)[0])
        out["shin" + s] = (bone("lowerleg01" + S)[0], bone("foot" + S)[0])
    out["_neck_top"] = (bone("head")[0], bone("head")[0])
    out["_eye_l"] = (bone("eye.L")[0],) * 2
    out["_eye_r"] = (bone("eye.R")[0],) * 2
    out["_toe_l"] = (bone("toe1-1.L")[0], bone("toe1-1.L")[0])
    out["_toe_r"] = (bone("toe1-1.R")[0], bone("toe1-1.R")[0])
    return out


def _pose_parts(parts: list[bpy.types.Object], rest: dict, seated: bool, col) -> dict[str, Vector]:
    """Rigid per-bone rotations (parent-first) toward the target directions, applied with a
    preserve-volume armature; returns the posed joint table for the final rig."""
    dirs = _target_dirs(seated)
    parent = dict(H.BONES)
    R: dict[str, Matrix] = {"root": Matrix.Identity(3)}
    head_pos: dict[str, Vector] = {"root": Vector((0, 0, 0))}
    rest_head = {b: rest[b][0] for b in BONE_NAMES if b != "root"}
    rest_head["root"] = Vector((0, 0, 0))
    for b in BONE_NAMES[1:]:
        p = parent[b]
        Rp = R[p]
        if b == "hips":
            hp = rest_head["hips"].copy()
        else:
            hp = Rp @ (rest_head[b] - rest_head[p]) + head_pos[p]
        cur = Rp @ (rest[b][1] - rest[b][0]).normalized()
        q = cur.rotation_difference(dirs[b]).to_matrix() if b in dirs else Matrix.Identity(3)
        R[b] = q @ Rp
        head_pos[b] = hp

    # temporary armature in the MakeHuman rest layout
    arm_data = bpy.data.armatures.new("PoseTmpData")
    arm = bpy.data.objects.new("PoseTmp", arm_data)
    col.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for b, pb in H.BONES:
        eb = arm_data.edit_bones.new(b)
        if b == "root":
            eb.head, eb.tail = (0, 0, 0), (0, 0.15, 0)
        else:
            eb.head, eb.tail = rest[b]
        if pb is not None:
            eb.parent = arm_data.edit_bones[pb]
    bpy.ops.object.mode_set(mode="OBJECT")
    for b in BONE_NAMES:
        pbone = arm.pose.bones[b]
        rest_m = arm.data.bones[b].matrix_local
        X = Matrix.Translation(head_pos[b]) @ R[b].to_4x4() @ Matrix.Translation(-rest_head[b])
        pbone.matrix = X @ rest_m
        bpy.context.view_layer.update()
    for o in parts:
        mod = o.modifiers.new("PoseTmp", "ARMATURE")
        mod.object = arm
        mod.use_deform_preserve_volume = True
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    for o in parts:
        new_me = bpy.data.meshes.new_from_object(o.evaluated_get(deps), preserve_all_data_layers=True, depsgraph=deps)
        o.modifiers.clear()
        old = o.data
        o.data = new_me
        bpy.data.meshes.remove(old)
    bpy.data.objects.remove(arm, do_unlink=True)
    bpy.data.armatures.remove(arm_data)

    def posed(b: str, point: Vector) -> Vector:
        return R[b] @ (point - rest_head[b]) + head_pos[b]

    J = {
        "pelvis": head_pos["hips"], "waist": head_pos["spine"], "chest": head_pos["chest"], "neck_base": head_pos["head"],
        "neck_top": posed("head", rest["_neck_top"][0]),
    }
    top = posed("head", rest["head"][1])
    J["head_c"] = top - Vector((0, 0, 0.14))
    J["head_top"] = top
    J["eye_l"], J["eye_r"] = posed("head", rest["_eye_l"][0]), posed("head", rest["_eye_r"][0])
    for s in ("_l", "_r"):
        J["shoulder" + s] = head_pos["arm" + s]
        J["elbow" + s] = head_pos["forearm" + s]
        J["wrist" + s] = head_pos["hand" + s]
        J["hand" + s] = posed("hand" + s, rest["hand" + s][1])
        J["grip" + s] = posed("hand" + s, rest["_grip" + s][0])
        J["hip" + s] = head_pos["leg" + s]
        J["knee" + s] = head_pos["shin" + s]
        J["ankle" + s] = posed("shin" + s, rest["shin" + s][1])
        J["toe" + s] = posed("shin" + s, rest["_toe" + s][0])
        J["heel" + s] = J["ankle" + s] + Vector((0, -0.05, -0.05))
    return J


# --- atlas bake ---------------------------------------------------------------------------

def _fill(px: np.ndarray, covered: np.ndarray) -> np.ndarray:
    """Push-pull fill: every texel no ray landed on takes the colour of its nearest neighbours, so
    seams never bleed in the mip-maps and a missed texel can never show up as a black speck."""
    levels = [(px * covered[..., None], covered.astype(np.float32))]
    while levels[-1][1].shape[0] > 1:
        c, w = levels[-1]
        h = c.shape[0] // 2
        cs = c.reshape(h, 2, h, 2, -1).sum((1, 3))
        ws = w.reshape(h, 2, h, 2).sum((1, 3))
        k = np.maximum(ws, 1e-6)
        levels.append((cs / k[..., None] * np.minimum(ws, 1.0)[..., None], np.minimum(ws, 1.0)))
    out = levels[-1][0]
    for c, w in levels[-2::-1]:
        up = out.repeat(2, 0).repeat(2, 1)
        up = (up + np.roll(up, 1, 0) + np.roll(up, 1, 1) + np.roll(np.roll(up, 1, 0), 1, 1)) * 0.25
        out = c + up * (1.0 - w)[..., None]
    return out


def _bake_atlas(lows: list, highs: list, bake_mats: list[_BakeMat], tag: str) -> tuple[bpy.types.Image, bpy.types.Image, np.ndarray]:
    """Packs one atlas UV across the decimated parts, then bakes every part only from its own
    full-resolution twin (no cross-part ray hits: hair cards never print onto cheeks), margin 0,
    and fills the seams in numpy. Returns (albedo, normal, coverage)."""
    for lo in lows:
        atlas = lo.data.uv_layers.new(name="atlas", do_init=True)
        lo.data.uv_layers.active = atlas
        atlas.active_render = True
    # temporarily enlarge head/hair geometry so averaging gives those islands more texels
    saved = []
    for lo in lows:
        me = lo.data
        co = np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        saved.append(co)
        g = lo.vertex_groups.get("uvboost")
        if g is None:
            continue
        m = np.array([any(x.group == g.index for x in v.groups) for v in me.vertices], dtype=bool)
        if m.any():
            big = co.copy()
            c = co[m].mean(0)
            big[m] = c + (co[m] - c) * FACE_UV_BOOST
            me.vertices.foreach_set("co", big.ravel())
    bpy.ops.object.select_all(action="DESELECT")
    for lo in lows:
        lo.select_set(True)
    bpy.context.view_layer.objects.active = lows[0]
    bpy.ops.object.mode_set(mode="EDIT")  # multi-object edit: one shared UV space
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    try:
        bpy.ops.uv.pack_islands(rotate=True, margin=0.004, shape_method="CONCAVE", scale=True)
    except TypeError:
        bpy.ops.uv.pack_islands(rotate=True, margin=0.004)
    bpy.ops.object.mode_set(mode="OBJECT")
    for lo, co in zip(lows, saved):
        lo.data.vertices.foreach_set("co", co.ravel())

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    _enable_gpu_cycles(scene)
    scene.cycles.samples = 8
    scene.render.bake.margin = 0
    images = {}

    def img(kind: str, non_color: bool) -> bpy.types.Image:
        if kind not in images:
            im = bpy.data.images.new(f"tmp_{tag}_{kind}", ATLAS_PX, ATLAS_PX, alpha=False)
            if non_color:
                im.colorspace_settings.name = "Non-Color"
            images[kind] = im
        im = images[kind]
        for bm in bake_mats:
            nt = bm.mat.node_tree
            n = nt.nodes.get("BakeTarget") or nt.nodes.new("ShaderNodeTexImage")
            n.name = "BakeTarget"
            n.image = im
            nt.nodes.active = n
        return im

    def route(kind: str) -> None:
        for bm in bake_mats:
            nt = bm.mat.node_tree
            if kind == "color":
                nt.links.new(bm.color, bm.emit.inputs["Color"])
            elif kind == "mask":   # red = texture alpha, green = "a ray landed here"
                cb = nt.nodes.get("MaskMix") or nt.nodes.new("ShaderNodeCombineColor")
                cb.name = "MaskMix"
                cb.inputs["Green"].default_value = 1.0
                nt.links.new(bm.alpha, cb.inputs["Red"])
                nt.links.new(cb.outputs["Color"], bm.emit.inputs["Color"])
            if kind == "normal":
                nt.links.new(bm.bsdf.outputs["BSDF"], bm.out.inputs["Surface"])
            else:
                nt.links.new(bm.emit.outputs["Emission"], bm.out.inputs["Surface"])

    s2a = {"use_selected_to_active": True, "cage_extrusion": BAKE_CAGE_M, "max_ray_distance": BAKE_RAY_M, "margin": 0}
    for kind, bake_type, non_color in (("color", "EMIT", False), ("mask", "EMIT", True), ("normal", "NORMAL", True)):
        img(kind, non_color)
        route(kind)
        for i, (lo, hi) in enumerate(zip(lows, highs)):
            bpy.ops.object.select_all(action="DESELECT")
            hi.select_set(True)
            lo.select_set(True)
            bpy.context.view_layer.objects.active = lo
            extra = {"normal_space": "TANGENT"} if bake_type == "NORMAL" else {}
            bpy.ops.object.bake(type=bake_type, use_clear=(i == 0), **s2a, **extra)

    def arr(kind: str) -> np.ndarray:
        px = np.empty(ATLAS_PX * ATLAS_PX * 4, dtype=np.float32)
        images[kind].pixels.foreach_get(px)
        return px.reshape(ATLAS_PX, ATLAS_PX, 4)

    dbg = os.environ.get("LF_BAKE_DEBUG")
    if dbg:
        for k, im in images.items():
            im.filepath_raw = f"{dbg}/{tag}_{k}.png"
            im.file_format = "PNG"
            im.save()
    mask = arr("mask")
    cover = mask[..., 1] > 0.5
    rgba = arr("color")
    rgba[..., 3] = mask[..., 0]
    rgba = _fill(rgba, cover)
    nrm = _fill(arr("normal"), cover)
    for im in images.values():
        bpy.data.images.remove(im)
    alb = bpy.data.images.new(f"tex_chr_{tag}_alb", ATLAS_PX, ATLAS_PX, alpha=True)
    alb.pixels.foreach_set(rgba.ravel())
    nim = bpy.data.images.new(f"tex_chr_{tag}_nrm", ATLAS_PX, ATLAS_PX, alpha=False)
    nim.colorspace_settings.name = "Non-Color"
    nim.pixels.foreach_set(nrm.ravel())
    return alb, nim, cover


def _bake_self_ao(obj: bpy.types.Object, alb: bpy.types.Image, cover: np.ndarray, tag: str) -> None:
    """Cycles AO of the joined low body (contact shadow under chin, collars, armpits) × albedo."""
    scene = bpy.context.scene
    ao = bpy.data.images.new(f"tmp_{tag}_ao", ATLAS_PX, ATLAS_PX, alpha=False)
    ao.colorspace_settings.name = "Non-Color"
    for slot in obj.material_slots:
        nt = slot.material.node_tree
        n = nt.nodes.get("BakeTarget") or nt.nodes.new("ShaderNodeTexImage")
        n.name = "BakeTarget"
        n.image = ao
        nt.nodes.active = n
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    scene.cycles.samples = 48
    if scene.world is None:
        scene.world = bpy.data.worlds.new("BakeWorld")
    old_dist = scene.world.light_settings.distance
    scene.world.light_settings.distance = SELF_AO_DISTANCE_M
    bpy.ops.object.bake(type="AO", use_selected_to_active=False, margin=0, use_clear=True)
    scene.world.light_settings.distance = old_dist
    o = np.empty(ATLAS_PX * ATLAS_PX * 4, dtype=np.float32)
    ao.pixels.foreach_get(o)
    o = _fill(o.reshape(ATLAS_PX, ATLAS_PX, 4), cover)[..., 0]
    px = np.empty(ATLAS_PX * ATLAS_PX * 4, dtype=np.float32)
    alb.pixels.foreach_get(px)
    px = px.reshape(ATLAS_PX, ATLAS_PX, 4)
    px[..., :3] *= (1.0 - SELF_AO_STRENGTH * (1.0 - o))[..., None]
    alb.pixels.foreach_set(px.ravel())
    bpy.data.images.remove(ao)
    scene.cycles.samples = 8


def _final_material(tag: str, alb: bpy.types.Image, nrm: bpy.types.Image) -> bpy.types.Material:
    m = bpy.data.materials.new(f"mat_chr_{tag}")
    m.use_nodes = True
    m.use_backface_culling = False
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = alb
    nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
    rnd = nt.nodes.new("ShaderNodeMath")
    rnd.operation = "ROUND"
    nt.links.new(t.outputs["Alpha"], rnd.inputs[0])
    nt.links.new(rnd.outputs[0], bsdf.inputs["Alpha"])
    n = nt.nodes.new("ShaderNodeTexImage")
    n.image = nrm
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(n.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    bsdf.inputs["Roughness"].default_value = 0.72
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.35
    try:
        m.surface_render_method = "DITHERED"
    except AttributeError:
        pass
    return m


def _touch_points(parts: list[bpy.types.Object], J: dict, seated: bool) -> None:
    """Where the clothed body actually is: lap, belly, chest pocket and belt line, for hands and gear."""
    co, fa = [], []
    for o in parts:
        n = len(co)
        co.extend(v.co.copy() for v in o.data.vertices)
        fa.extend([i + n for i in p.vertices] for p in o.data.polygons)
    bvh = BVHTree.FromPolygons(co, fa)

    def cast(frm: Vector, d: tuple, fallback: Vector) -> Vector:
        hit = bvh.ray_cast(frm, Vector(d), 3.0)[0]
        return hit if hit is not None else fallback
    for s in ("_l", "_r"):
        at = J["hip" + s].lerp(J["knee" + s], 0.66)
        J["lap" + s] = cast(at + Vector((0, 0, 0.35)), (0, 0, -1), at + Vector((0, 0, 0.08))) if seated else at
        J["knee_top" + s] = cast(J["knee" + s] + Vector((0, -0.02, 0.35)), (0, 0, -1), J["knee" + s] + Vector((0, 0, 0.06)))
    mid = J["pelvis"].lerp(J["chest"], 0.55)
    J["belly"] = cast(Vector((0.0, mid.y + 0.7, mid.z)), (0, -1, 0), mid + Vector((0, 0.12, 0)))
    b = J["chest"].lerp(J["neck_base"], 0.45)
    J["breast_r"] = cast(Vector((0.085, b.y + 0.7, b.z)), (0, -1, 0), b + Vector((0.085, 0.12, 0)))
    J["breast_l"] = cast(Vector((-0.085, b.y + 0.7, b.z)), (0, -1, 0), b + Vector((-0.085, 0.12, 0)))
    ring, c = [], J["pelvis"].lerp(J["waist"], 0.62)
    for i in range(32):
        a = math.tau * i / 32
        d = Vector((math.sin(a), math.cos(a), 0.0))
        h = bvh.ray_cast(c + d * 0.26, -d, 0.3)[0]
        ring.append((h if h is not None else c + d * 0.13) + d * 0.004)
    J["belt"] = [ring[i] * 0.5 + (ring[i - 1] + ring[(i + 1) % 32]) * 0.25 for i in range(32)]


def _gear_part(name: str, col, it) -> bpy.types.Object:
    """A gear mesh as a bake part: box-projected UVs in metres, one bone."""
    bm = it.bm
    uv = bm.loops.layers.uv.get("UVMap")
    made = uv is None
    uv = bm.loops.layers.uv.verify()
    if made:
        bm.normal_update()
        for f in bm.faces:
            k = max(range(3), key=lambda i: abs(f.normal[i]))
            a, b = [(1, 2), (0, 2), (0, 1)][k]
            off = (k * 2 + (f.normal[k] > 0)) * 7.0
            for lp in f.loops:
                lp[uv].uv = (lp.vert.co[a] + off, lp.vert.co[b])
    me = bpy.data.meshes.new(f"{name}_{it.name}")
    bm.to_mesh(me)
    bm.free()
    me.uv_layers[0].name = "src"
    for p in me.polygons:
        p.use_smooth = True
    me.set_sharp_from_angle(angle=math.radians(40))
    o = bpy.data.objects.new(me.name, me)
    col.objects.link(o)
    for b in BONE_NAMES:
        o.vertex_groups.new(name=b)
    o.vertex_groups[it.bone].add(list(range(len(me.vertices))), 1.0, "REPLACE")
    return o


FACE_FULL_DM = 0.42          # how far a blank face curves out
FACE_CORE_DM = 0.55          # centre of the skull behind the rim of the face
FACE_DOME_DM = 0.10          # how far its middle stands out past the rim's own distance
FACE_RINGS = 9
FACE_RIM_PASSES = 14
SHOE_TOP_DM = 0.30           # how far a shoe goes up inside the trouser leg
GREY_FROM, GREY_EVEN = 0.05, 0.62         # hair lighter than this loses most of its glints
TUCK_BELT_DM, TUCK_TEE_DM = 0.80, 0.84   # waist line above the hip joint


def _smooth_face(V: np.ndarray, B: _Base) -> tuple[np.ndarray, set[int]]:
    """Solves the front of the head as a membrane stretched over its own edge. The mouth and the eye
    sockets are closed bags in this mesh, so they flatten into the sheet.
    Returns the new vertices and the ones of the old face, which `_face_patch` replaces."""
    eye = V[B.joint_verts["eye.L____head"]].mean(0)
    head = B.weights[:, BONE_IDX["head"]] > 0.5
    head[13380:] = False
    r = V - eye
    front = head & (r[:, 1] > -1.15) & (r[:, 1] < 0.72) & (np.abs(V[:, 0]) < 0.62) & (r[:, 2] > -0.55)
    bag = head & (r[:, 1] > -1.20) & (r[:, 1] < -0.40) & (np.abs(V[:, 0]) < 0.36) & (r[:, 2] > -1.3)
    e, cnt, _rim = G._neighbours(B.faces, len(V))
    free = np.nonzero((front | bag) & (cnt > 0))[0]
    row = np.full(len(V), -1)
    row[free] = np.arange(len(free))
    A = np.zeros((len(free), len(free)))
    A[np.arange(len(free)), np.arange(len(free))] = cnt[free]
    rhs = np.zeros((len(free), 3))
    for i, j in np.concatenate([e, e[:, ::-1]]):
        if row[i] >= 0:
            if row[j] >= 0:
                A[row[i], row[j]] -= 1.0
            else:
                rhs[row[i]] += V[j]
    out = V.copy()
    out[free] = np.linalg.solve(A, rhs)
    # a membrane is flat: give the head its fullness back
    k = np.clip(1.0 - (out[free, 0] / 0.62) ** 2, 0, 1) * np.clip(1.0 - ((out[free, 1] - eye[1] + 0.2) / 0.95) ** 2, 0, 1)
    out[free, 2] += FACE_FULL_DM * k
    out = G._smooth(out, e, cnt, ~np.isin(np.arange(len(V)), free), 3)
    return out, set(free.tolist())


def _face_patch(V: np.ndarray, B: _Base, faces: list, fuvs: list) -> tuple[np.ndarray, list, list, np.ndarray, np.ndarray]:
    """The mouth bag, eyelids and nostrils stay a knot of folded faces however far they are smoothed, so
    the smoothed sheet only dresses the hair: here the hole it leaves is closed with a clean new skin,
    rings that shrink from the rim to the middle of the face and keep the roundness of the skull.
    `faces` come without the old front. Returns vertices, faces, their uvs, the uv table and weights with the skin added."""
    head = B.weights[:, BONE_IDX["head"]] > 0.5
    # pieces cut off from the head (tongue side of the lips, eye sockets) go with the face
    parent = np.arange(len(V))

    def root(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = int(parent[i])
        return i
    for f in faces:
        for i in f[1:]:
            parent[root(i)] = root(f[0])
    roots = np.array([root(f[0]) for f in faces])
    in_head = np.array([head[f[0]] for f in faces])
    kinds, counts = np.unique(roots[in_head], return_counts=True)
    skull = kinds[counts.argmax()]
    keep = [k for k in range(len(faces)) if not in_head[k] or roots[k] == skull]
    faces, fuvs = [faces[k] for k in keep], [fuvs[k] for k in keep]
    edges = {(f[k], f[(k + 1) % len(f)]) for f in faces for k in range(len(f))}
    nxt = {b: a for a, b in edges if (b, a) not in edges and head[a] and head[b]}
    loops = []
    while nxt:
        i = next(iter(nxt))
        loop = []
        while i in nxt:
            loop.append(i)
            i = nxt.pop(i)
        loops.append(loop)
    rim = max(loops, key=lambda l: np.ptp(V[l], axis=0).sum())
    V = V.copy()
    for _ in range(FACE_RIM_PASSES):       # the cut follows whole faces, so it has teeth
        V[rim] = 0.5 * V[rim] + 0.25 * (V[np.roll(rim, 1)] + V[np.roll(rim, -1)])
    c = V[rim].mean(0) - np.array([0.0, 0.0, FACE_CORE_DM])
    d = V[rim] - c
    r = np.linalg.norm(d, axis=1)
    ang = np.arccos(np.clip(d[:, 2] / r, -1, 1))
    side = d[:, :2] / np.maximum(np.linalg.norm(d[:, :2], axis=1, keepdims=True), 1e-6)
    n = len(rim)
    turn = np.arange(n) * (2.0 * np.pi / n)
    rings = [np.array(rim)]
    new = []
    for k in range(1, FACE_RINGS):
        t = k / FACE_RINGS
        a = ang * (1.0 - t)
        w = t * t * (3.0 - 2.0 * t)
        length = r * (1.0 - w) + (r.mean() + FACE_DOME_DM) * w
        p = np.column_stack([side * np.sin(a)[:, None], np.cos(a)]) * length[:, None] + c
        rings.append(len(V) + (k - 1) * n + np.arange(n))
        new.append(p)
    tip = len(V) + (FACE_RINGS - 1) * n
    new.append(c[None] + np.array([[0.0, 0.0, r.mean() + FACE_DOME_DM]]))
    # laid out as a disc, so the atlas gives the new skin its own room
    t0 = len(B.uvs)
    disc = [np.column_stack([np.cos(turn), np.sin(turn)]) * 0.1 * (1.0 - k / FACE_RINGS) + 0.5 for k in range(FACE_RINGS)]
    uvs = np.concatenate([np.asarray(B.uvs), *disc, [[0.5, 0.5]]])
    for k, (a, b) in enumerate(zip(rings, rings[1:])):
        for i in range(n):
            j = (i + 1) % n
            faces.append([int(a[i]), int(a[j]), int(b[j]), int(b[i])])
            fuvs.append([t0 + k * n + i, t0 + k * n + j, t0 + (k + 1) * n + j, t0 + (k + 1) * n + i])
    for i in range(n):
        faces.append([int(rings[-1][i]), int(rings[-1][(i + 1) % n]), tip])
        fuvs.append([t0 + (FACE_RINGS - 1) * n + i, t0 + (FACE_RINGS - 1) * n + (i + 1) % n, len(uvs) - 1])
    added = np.concatenate(new)
    W = np.zeros((len(added), B.weights.shape[1]))
    W[:, BONE_IDX["head"]] = 1.0
    return np.concatenate([V, added]), faces, fuvs, uvs, np.concatenate([B.weights, W])


# --- public API ---------------------------------------------------------------------------

@dataclass
class Look:
    """Everything that makes one character. Paths are relative to the system asset folder."""
    body: Body
    skin: str                              # e.g. "skins/young_african_male/young_darkskinned_male_diffuse.png"
    clothes: list[str]                     # e.g. ["clothes/male_casualsuit03", "clothes/shoes04"]
    hair: str | None = "hair/short02"
    eyebrows: str | None = "eyebrows/eyebrow001"
    eyelashes: str | None = "eyelashes/eyelashes01"
    eyes: str = "brown"
    skin_tint: tuple[float, float, float] = (1.0, 1.0, 1.0)
    hair_tint: tuple[float, float, float] = (0.012, 0.010, 0.009)   # wanted average colour (linear)
    cloth_tints: dict = field(default_factory=dict)   # clothes dir -> rgb multiply
    faceless: bool = False
    tuck: str = ""                                    # "belt" or "plain": shirt tucked in (seated suits)
    garments: list = field(default_factory=list)      # lf_garments.Cloth, worn over the suits
    cloth_tex: dict = field(default_factory=dict)     # clothes dir -> build_clothes.py outfit name
    gear: list = field(default_factory=list)          # lf_gear names, or (name, kwargs)
    hands: tuple[str, str] = ("relaxed", "relaxed")   # HAND_POSES, left and right
    lids: float = 0.22                                # nobody is wide awake on the last local
    budget: dict = field(default_factory=lambda: {"body": 2600, "clothes": 2800, "shoes": 600, "hair": 3000})


def build_character(name: str, col, look: Look, seated: bool) -> tuple[list[bpy.types.Object], H.Pose, int]:
    """Builds the fitted, posed, baked body with everything it wears and carries.
    Returns (meshes: body first, then glowing parts; rig pose for create_armature; tris)."""
    B = base()
    Vmh = articulate(morph(look.body), look.hands, look.lids)
    inside: set[int] = set()
    if look.faceless:
        Vmh, inside = _smooth_face(Vmh, B)
    parts: list[bpy.types.Object] = []
    bake_mats: list[_BakeMat] = []
    budget: dict[str, int] = {}

    # clothes first: they decide which body skin to hide
    deleted: set[int] = set(inside)
    cloth_objs = []
    hem_y = 99.0
    for cdir in look.clothes:
        p = load_proxy(cdir)
        deleted |= p.delete
        pos, W = fit_proxy(p, Vmh)
        if cdir in look.cloth_tex:
            p.material = dict(p.material, diffuseTexture=str(MH / "derived/cloth" / f"{look.cloth_tex[cdir]}.png"))
        tuck = None
        if "shoes" in cdir:
            # the shaft of a shoe is hidden by the trousers, and pokes through them when it is kept
            keep = [k for k, f in enumerate(p.faces) if pos[f, 1].min() < hem_y + SHOE_TOP_DM]
            p.faces, p.face_uvs = [p.faces[k] for k in keep], [p.face_uvs[k] for k in keep]
        else:
            hem_y = min(hem_y, float(pos[:, 1].min()))
            if look.tuck:
                knee = Vmh[B.joint_verts["lowerleg01.L____head"]].mean(0)[1]
                hip = Vmh[B.joint_verts["upperleg01.L____head"]].mean(0)
                legs = np.array([p.verts_uv[t] for f, fu in zip(p.faces, p.face_uvs) if pos[f, 1].max() < knee for t in fu])
                line = float(to_bl(np.array([0.0, hip[1] + (TUCK_BELT_DM if look.tuck == "belt" else TUCK_TEE_DM), 0.0]))[2])
                tuck = Tuck(line, _mean_tex_color(p.material, legs), look.tuck == "belt")
        bm = _bake_material(f"bake_{name}_{Path(cdir).name}", p.material, look.cloth_tints.get(cdir, (1.0, 1.0, 1.0)), tuck=tuck)
        o = _mesh_part(f"{name}_{Path(cdir).name}", col, pos, p.faces, p.face_uvs, p.verts_uv, W, bm.mat)
        budget[o.name] = look.budget["shoes" if "shoes" in cdir else "clothes"]
        cloth_objs.append(o)
        bake_mats.append(bm)

    if look.garments:
        tailor = G.Tailor(B, Vmh, BONE_IDX, seed=sum(map(ord, name)))
        tailor.make(look.garments)
        deleted |= tailor.hidden
        for k, g in enumerate(tailor.parts):
            info = {"dir": MH / "derived/fabrics", "diffuseTexture": f"{g.fabric}.png"}
            bm = _bake_material(f"bake_{name}_{g.name}{k}", info, look.cloth_tints.get(g.name, (1.0, 1.0, 1.0)))
            o = _mesh_part(f"{name}_{g.name}{k}", col, g.pos, g.faces, g.face_uvs, g.uvs, g.W, bm.mat)
            budget[o.name] = g.budget
            cloth_objs.append(o)
            bake_mats.append(bm)

    skin_info = {"dir": SYS / Path(look.skin).parent, "diffuseTexture": Path(look.skin).name}
    skin_bm = _bake_material(f"bake_{name}_skin", skin_info, look.skin_tint)
    bake_mats.append(skin_bm)
    faces = [f for f in B.faces if not any(i in deleted for i in f)]
    fuvs = [fu for f, fu in zip(B.faces, B.face_uvs) if not any(i in deleted for i in f)]
    skin_v, skin_uv, skin_w = Vmh, B.uvs, B.weights
    if look.faceless:
        skin_v, faces, fuvs, skin_uv, skin_w = _face_patch(Vmh, B, faces, fuvs)
    body = _mesh_part(f"{name}_Skin", col, skin_v, faces, fuvs, skin_uv, skin_w, skin_bm.mat)
    if look.faceless:
        # an eerie, featureless face: front-of-head polygons get flat averaged skin colour
        fl = _bake_material(f"bake_{name}_faceless", {"dir": SYS}, (1.0, 1.0, 1.0), flat_color=_avg_color(skin_info, look.skin_tint))
        bake_mats.append(fl)
        body.data.materials.append(fl.mat)
        # down to the collar: a line between two skins across the throat would look like a mask
        hg = body.vertex_groups["head"].index
        throat = float(to_bl(Vmh[B.joint_verts["neck01____head"]].mean(0))[2]) - 0.09
        for poly in body.data.polygons:
            v = body.data.vertices[poly.vertices[0]]
            if any(g.group == hg and g.weight > 0.12 for g in v.groups) or (v.co.z > throat and abs(v.co.x) < 0.13):
                poly.material_index = 1
    budget[body.name] = look.budget["body"]
    parts.append(body)
    parts.extend(cloth_objs)

    extras = []
    if look.hair:
        extras.append((look.hair, look.hair_tint, look.budget["hair"]))
    if not look.faceless:
        if look.eyebrows:
            extras.append((look.eyebrows, look.hair_tint, 400))
        if look.eyelashes:
            extras.append((look.eyelashes, (1.0, 1.0, 1.0), 400))
        extras.append(("eyes/low-poly", EYE_TINT, 400))
    for rel, tint, part_budget in extras:
        p = load_proxy(rel)
        if rel.startswith("eyes"):
            p.material = _mhmat(SYS / "eyes/materials" / f"{look.eyes}.mhmat")
        pos, W = fit_proxy(p, Vmh)
        if rel.startswith(("hair", "eyebrows")):
            m = _avg_color(p.material, (1.0, 1.0, 1.0), opaque_only=True)
            tint = tuple(t / max(c, 1e-4) for t, c in zip(tint, m))
        # the strand pictures are dark hair with bright glints: brightened to grey they look like tin
        grey = look.hair_tint if rel.startswith("hair") and max(look.hair_tint) > GREY_FROM else None
        bm = _bake_material(f"bake_{name}_{Path(rel).name}", p.material, tint, saturation=0.85 if rel.startswith("eyes") else 1.0, even_to=grey)
        o = _mesh_part(f"{name}_{Path(rel).name}", col, pos, p.faces, p.face_uvs, p.verts_uv, W, bm.mat)
        budget[o.name] = part_budget
        if rel.startswith("hair"):
            _refine(o)
        parts.append(o)
        bake_mats.append(bm)

    # Decimated twins are cut in the open-armed source pose, and baked there too: with the arms
    # down, rays from a sleeve would hit the shirt next to it.
    lows: list[bpy.types.Object] = []
    for o in parts:
        lo = o.copy()
        lo.data = o.data.copy()
        col.objects.link(lo)
        _decimate(lo, budget[o.name])
        lows.append(lo)
    open_pose = {o.name: _co(o) for o in parts + lows}

    # pose into the LAST FAST rig rest pose, then sit the feet (or the soles under them) on z = 0
    rest = _rest_joints(Vmh)
    J = _pose_parts(parts + lows, rest, seated, col)
    zmin = min(float(_co(o)[:, 2].min()) for o in parts)
    shift = Vector((0.0, 0.0, (lf_gear.SOLE_M if "chappals" in look.gear else 0.0) - zmin))
    for o in parts + lows:
        o.data.transform(Matrix.Translation(shift))
    for k in J:
        J[k] = J[k] + shift
    _touch_points(parts, J, seated)
    J["_skin"] = body
    glows: list[bpy.types.Object] = []
    for it in lf_gear.make(look.gear, J):
        o = _gear_part(name, col, it)
        if it.glow:
            o.data.materials.append(lf_gear.glow_material(it.glow))
            o.data.uv_layers[0].name = "atlas"
            glows.append(o)
            continue
        info = {"dir": MH / "derived", "diffuseTexture": it.texture} if it.texture else {"dir": MH}
        bm = _bake_material(f"bake_{name}_{it.name}", info, flat_color=None if it.texture else it.color)
        o.data.materials.append(bm.mat)
        parts.append(o)
        bake_mats.append(bm)
        lo = o.copy()
        lo.data = o.data.copy()
        col.objects.link(lo)
        _decimate(lo, it.budget)
        lows.append(lo)
    J.pop("_skin")

    # Face and hair islands get more texels; then bake in the open pose and go back to the posed shape.
    head_names = {f"{name}_{Path(r).name}" for r, _t, _b in extras} | {f"{name}_specs"}
    for o, lo in zip(parts, lows):
        g = lo.vertex_groups.new(name="uvboost")
        if o.name in head_names:
            g.add(list(range(len(lo.data.vertices))), 1.0, "REPLACE")
        elif o is body:
            hg = lo.vertex_groups["head"].index
            g.add([v.index for v in lo.data.vertices if any(x.group == hg and x.weight > 0.5 for x in v.groups)], 1.0, "REPLACE")
    posed = [_co(lo) for lo in lows]
    for o in parts + lows:
        if o.name in open_pose:
            _set_co(o, open_pose[o.name])

    tag = name.lower()
    alb, nrm, cover = _bake_atlas(lows, parts, bake_mats, tag)
    for lo, co in zip(lows, posed):
        _set_co(lo, co)
    for hi in parts:
        me_hi = hi.data
        bpy.data.objects.remove(hi, do_unlink=True)
        bpy.data.meshes.remove(me_hi)
    bpy.ops.object.select_all(action="DESELECT")
    for lo in lows:
        lo.select_set(True)
    bpy.context.view_layer.objects.active = lows[0]
    bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    obj.name = f"{name}_Body"
    obj.data.name = f"{name}_BodyMesh"
    obj.vertex_groups.remove(obj.vertex_groups["uvboost"])
    if SELF_AO_STRENGTH > 0.0:
        _bake_self_ao(obj, alb, cover, tag)
    alb.pack()
    nrm.pack()
    final = _final_material(tag, alb, nrm)
    obj.data.materials.clear()
    obj.data.materials.append(final)
    for poly in obj.data.polygons:
        poly.material_index = 0
    obj.data.uv_layers.remove(obj.data.uv_layers["src"])
    for bm in bake_mats:
        bpy.data.materials.remove(bm.mat)
    obj.data.calc_loop_triangles()
    tris = len(obj.data.loop_triangles)
    pose = H.Pose({k: tuple(v) for k, v in J.items() if k != "belt"}, seated)
    return [obj] + glows, pose, tris


def _avg_color(info: dict, tint, opaque_only: bool = False) -> tuple[float, float, float]:
    im = _img(info["dir"] / info["diffuseTexture"])
    if im is None:
        return (0.5, 0.36, 0.28)
    if opaque_only:
        px = np.empty(im.size[0] * im.size[1] * 4, dtype=np.float32)
        im.pixels.foreach_get(px)
        px = px.reshape(-1, 4)
        c = px[px[:, 3] > 0.6][:, :3]
        c = (c if len(c) else px[:, :3])
        c = (np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)).mean(0)   # pixels are sRGB, tints linear
        return (float(c[0] * tint[0]), float(c[1] * tint[1]), float(c[2] * tint[2]))
    small = im.copy()
    small.scale(32, 32)
    px = np.empty(32 * 32 * 4, dtype=np.float32)
    small.pixels.foreach_get(px)
    c = px.reshape(-1, 4)[:, :3]
    c = c[c.sum(1) > 0.15].mean(0)  # ignore black UV gutters
    bpy.data.images.remove(small)
    return (float(c[0] * tint[0]), float(c[1] * tint[1]), float(c[2] * tint[2]))
