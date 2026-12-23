"""The station dog: an Indian street dog, sculpted as one implicit surface, skinned to a real
quadruped rig and animated (specs §10.5). Writes assets/models/chr/chr_dog.glb.

    blender -b --factory-startup -P tools/blender/build_dog.py -- [--clips] [--preview DIR]

--clips keeps the saved sculpt and only makes the movement again.

The V cut in his left ear is what the city's sterilisation drives leave; the reflective collar is
what the people who feed station dogs put on them. It also makes him easy to follow in the dark.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bmesh
import bpy
import numpy as np
import openvdb as vdb
from mathutils import Vector

import lf_anim as A
from build_animated_characters import _export_rigged_col
from lf_common import BLEND_DIR, get_or_create_collection, link_to_collection, reset_scene

BLEND = BLEND_DIR / "dog.blend"
LOW_TRIS = 6000
TEX = 1024
VOXEL = 0.0026
LO, HI = np.array((-0.135, -0.375, -0.012)), np.array((0.135, 0.565, 0.815))
SX = {"l": -1.0, "r": 1.0}

# --- joints (metres, facing +Y) ----------------------------------------------------------------
HIP, KNEE, HOCK, TOE_H = (-0.185, 0.425), (-0.128, 0.285), (-0.252, 0.160), (-0.228, 0.036)
SHO, ELB, WRIST, TOE_F = (0.150, 0.435), (0.128, 0.282), (0.152, 0.112), (0.166, 0.036)
LEG_X = 0.064
NECK0, HEAD0 = (0.0, 0.215, 0.465), (0.0, 0.345, 0.618)
TAIL = [(0.0, -0.262, 0.472), (0.004, -0.318, 0.520), (0.010, -0.342, 0.585), (0.016, -0.318, 0.642), (0.022, -0.264, 0.662), (0.028, -0.220, 0.636)]


# --- the implicit body -------------------------------------------------------------------------

def cone(p, a, b, ra, rb):
    """Rounded cone between two points."""
    a, b = np.asarray(a, np.float32), np.asarray(b, np.float32)
    ab = b - a
    t = np.clip(((p - a) @ ab) / float(ab @ ab), 0.0, 1.0)
    return np.linalg.norm(p - a - t[..., None] * ab, axis=-1) - (ra + (rb - ra) * t)


def egg(p, c, r, pitch=0.0):
    """Ellipsoid, pitched about X."""
    q = p - np.asarray(c, np.float32)
    if pitch:
        cs, sn = math.cos(pitch), math.sin(pitch)
        q = np.stack((q[..., 0], q[..., 1] * cs + q[..., 2] * sn, -q[..., 1] * sn + q[..., 2] * cs), -1)
    r = np.asarray(r, np.float32)
    k0, k1 = np.linalg.norm(q / r, axis=-1), np.linalg.norm(q / (r * r), axis=-1)
    return k0 * (k0 - 1.0) / np.maximum(k1, 1e-6)


def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b + (a - b) * h - k * h * (1.0 - h)


def smax(a, b, k):
    return -smin(-a, -b, k)


def _ear(p, s):
    """A pricked ear: a cupped leaf, wide at the skull, turned a little outwards."""
    base, tip = np.array((s * 0.034, 0.362, 0.672)), np.array((s * 0.060, 0.352, 0.760))
    ax = tip - base
    ln = float(np.linalg.norm(ax))
    ax = ax / ln
    front = np.array((s * 0.42, 0.90, 0.10))
    front = front - ax * float(front @ ax)
    front /= np.linalg.norm(front)
    side = np.cross(ax, front)
    q = p - base
    u, w, d = q @ ax / ln, q @ side, q @ front
    half = 0.0265 * np.sqrt(np.clip(1.0 - np.clip(u, 0.0, 1.0) ** 1.7, 0.0, 1.0)) + 0.0012
    cup = d + 9.0 * w * w - 0.004 * np.clip(u, 0.0, 1.0)
    leaf = np.maximum(np.abs(w) - half, np.abs(cup) - (0.0062 - 0.0030 * np.clip(u, 0.0, 1.0)))
    leaf = np.maximum(leaf, np.maximum(-0.22 - u, u - 1.0) * ln)
    if s < 0.0:                                                            # the clinic's notch
        leaf = np.maximum(leaf, 0.0060 - (np.abs(w) * 0.8 + (1.02 - u) * ln * 0.55))
    return leaf - 0.0014


TAIL_STEPS = 4
TAIL_R = (0.0190, 0.0200, 0.0220, 0.0210, 0.0160, 0.0060)


def _tail(t: float) -> np.ndarray:
    """Point on the smooth curve through the tail's joints (Catmull-Rom)."""
    p = np.array([TAIL[0]] + TAIL + [TAIL[-1]])
    i = min(int(t), len(TAIL) - 2)
    u = t - i
    a, b, c, d = p[i], p[i + 1], p[i + 2], p[i + 3]
    return 0.5 * (2.0 * b + (c - a) * u + (2.0 * a - 5.0 * b + 4.0 * c - d) * u * u + (3.0 * b - a - 3.0 * c + d) * u ** 3)


def prims() -> list[tuple[str, float, callable]]:
    """(bone, blend, distance) in the order they are melted together."""
    out = [
        ("chest", 0.040, lambda p: egg(p, (0.0, 0.108, 0.412), (0.079, 0.168, 0.112), -0.10)),
        ("chest", 0.040, lambda p: egg(p, (0.0, 0.215, 0.415), (0.060, 0.062, 0.080), 0.25)),
        ("spine", 0.050, lambda p: cone(p, (0.0, 0.02, 0.432), (0.0, -0.140, 0.448), 0.072, 0.060)),
        ("spine", 0.040, lambda p: cone(p, (0.0, 0.05, 0.474), (0.0, -0.14, 0.474), 0.040, 0.038)),
        ("hips", 0.040, lambda p: egg(p, (0.0, -0.192, 0.446), (0.064, 0.082, 0.066), -0.25)),
        ("chest", 0.040, lambda p: cone(p, (0.0, 0.185, 0.478), (0.0, 0.05, 0.476), 0.044, 0.040)),
        ("neck", 0.040, lambda p: cone(p, (0.0, 0.205, 0.462), (0.0, 0.318, 0.592), 0.074, 0.047)),
        ("head", 0.028, lambda p: egg(p, (0.0, 0.372, 0.640), (0.049, 0.062, 0.044), 0.10)),
        ("head", 0.024, lambda p: cone(p, (0.0, 0.405, 0.638), (0.0, 0.508, 0.619), 0.0300, 0.0185)),
        ("head", 0.012, lambda p: cone(p, (0.0, 0.395, 0.612), (0.0, 0.492, 0.600), 0.0240, 0.0125)),
        ("head", 0.010, lambda p: egg(p, (0.0, 0.512, 0.620), (0.0165, 0.0150, 0.0135))),
    ]
    for i in range(5 * TAIL_STEPS):
        t0, t1 = i / TAIL_STEPS, (i + 1) / TAIL_STEPS
        out.append((f"tail{min(int(t0), 3) + 1}", 0.022 if i < 2 else 0.006, lambda p, a=_tail(t0), b=_tail(t1), r0=float(np.interp(t0, range(6), TAIL_R)), r1=float(np.interp(t1, range(6), TAIL_R)): cone(p, a, b, r0, r1)))
    for n, s in SX.items():
        x = s * LEG_X
        out += [
            ("head", 0.016, lambda p, s=s: egg(p, (s * 0.027, 0.372, 0.622), (0.024, 0.034, 0.024))),              # jaw muscle
            ("head", 0.010, lambda p, s=s: egg(p, (s * 0.0225, 0.415, 0.6625), (0.0135, 0.0170, 0.0090), -0.35)),  # brow
            ("head", 0.008, lambda p, s=s: egg(p, (s * 0.0125, 0.496, 0.612), (0.0120, 0.0200, 0.0120))),          # flews
            (f"ear_{n}", 0.010, lambda p, s=s: _ear(p, s)),
            ("chest", 0.030, lambda p, s=s: egg(p, (s * 0.056, 0.158, 0.418), (0.030, 0.056, 0.080), -0.25)),      # shoulder blade
            (f"uparm_{n}", 0.026, lambda p, x=x: cone(p, (x * 0.94, 0.166, 0.378), (x, *ELB), 0.0410, 0.0260)),
            (f"forearm_{n}", 0.016, lambda p, x=x: cone(p, (x, *ELB), (x, *WRIST), 0.0250, 0.0155)),
            (f"forearm_{n}", 0.010, lambda p, x=x: egg(p, (x, ELB[0] - 0.012, ELB[1] + 0.006), (0.0150, 0.0150, 0.0190))),
            (f"pastern_{n}", 0.010, lambda p, x=x: cone(p, (x, *WRIST), (x, *TOE_F), 0.0165, 0.0165)),
            (f"foot_f{n}", 0.012, lambda p, x=x: egg(p, (x, TOE_F[0] + 0.014, 0.0190), (0.0225, 0.0300, 0.0175))),
            (f"thigh_{n}", 0.034, lambda p, x=x: cone(p, (x * 0.80, HIP[0], HIP[1]), (x * 1.02, KNEE[0], KNEE[1]), 0.0600, 0.0330)),
            (f"thigh_{n}", 0.026, lambda p, x=x: cone(p, (x * 0.82, HIP[0] - 0.035, HIP[1] - 0.02), (x, KNEE[0] - 0.052, KNEE[1] - 0.020), 0.0440, 0.0230)),
            (f"shin_{n}", 0.022, lambda p, x=x: cone(p, (x * 1.02, *KNEE), (x, *HOCK), 0.0310, 0.0135)),
            (f"shin_{n}", 0.010, lambda p, x=x: egg(p, (x, HOCK[0] - 0.007, HOCK[1] + 0.004), (0.0110, 0.0120, 0.0170))),
            (f"hock_{n}", 0.010, lambda p, x=x: cone(p, (x, *HOCK), (x, *TOE_H), 0.0145, 0.0160)),
            (f"foot_h{n}", 0.012, lambda p, x=x: egg(p, (x, TOE_H[0] + 0.014, 0.0185), (0.0215, 0.0290, 0.0170))),
        ]
        for kind, (ty, _) in (("f", TOE_F), ("h", TOE_H)):
            for dx, dy in ((-0.0155, 0.030), (-0.0058, 0.040), (0.0058, 0.040), (0.0155, 0.030)):
                out.append((f"foot_{kind}{n}", 0.0045, lambda p, x=x, ty=ty, dx=dx, dy=dy: egg(p, (x + dx, ty + dy, 0.0125), (0.0082, 0.0125, 0.0115))))
    return out


EYE_AT, EYE_R = (0.0262, 0.4185, 0.6470), 0.0098


def surface(p: np.ndarray, parts: list) -> np.ndarray:
    d = None
    for _, k, f in parts:
        e = f(p).astype(np.float32)
        d = e if d is None else smin(d, e, k)
    for s in SX.values():
        q = (s * EYE_AT[0], *EYE_AT[1:])
        d = smax(d, -egg(p, (q[0] + s * 0.004, q[1] + 0.002, q[2]), (0.0105, 0.0125, 0.0085)), 0.004)                  # eye socket
        d = np.minimum(d, np.maximum(egg(p, q, (0.0125,) * 3), -egg(p, (q[0] + s * 0.0062, q[1] + 0.0058, q[2] - 0.0002), (0.0092, 0.0100, 0.0074))))   # lids
        d = smax(d, -cone(p, (s * 0.0062, 0.5265, 0.6215), (s * 0.0095, 0.5220, 0.6200), 0.0028, 0.0016), 0.002)   # nostril
        mouth = cone(p, (s * 0.0235, 0.4300, 0.6100), (s * 0.0125, 0.5120, 0.6060), 0.0022, 0.0018)
        d = smax(d, -mouth, 0.004)
    d = smax(d, -cone(p, (0.0, 0.5160, 0.6060), (0.0, 0.5290, 0.6170), 0.0010, 0.0012), 0.003)                    # under the nose
    return np.maximum(d, -p[..., 2] + 0.0005)


def sculpt(parts: list) -> tuple[np.ndarray, np.ndarray]:
    n = np.ceil((HI - LO) / VOXEL).astype(int)
    ax = [LO[i] + VOXEL * np.arange(n[i]) for i in range(3)]
    grid = np.empty(tuple(n), np.float32)
    for i in range(0, n[0], 8):                                            # in slabs: small arrays stay in cache
        g = np.stack(np.meshgrid(ax[0][i:i + 8], ax[1], ax[2], indexing="ij"), -1).astype(np.float32)
        grid[i:i + 8] = surface(g, parts)
    vol = vdb.FloatGrid(1.0)
    vol.copyFromArray(np.clip(grid, -0.02, 0.02))
    pts, quads = vol.convertToQuads(isovalue=0.0)
    return np.asarray(pts) * VOXEL + LO, np.asarray(quads)


# --- the coat ----------------------------------------------------------------------------------

def _lin(*rgb: int) -> np.ndarray:
    c = np.array(rgb) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


FAWN, SADDLE, CREAM, MASK, PINK = _lin(170, 118, 72), _lin(112, 74, 46), _lin(222, 200, 170), _lin(52, 40, 34), _lin(150, 108, 92)


def _step(a: float, b: float, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _wobble(p: np.ndarray, freq: float, seed: int) -> np.ndarray:
    """Cheap smooth noise in −1…1 for irregular coat borders."""
    r = np.random.default_rng(seed)
    v = np.zeros(len(p))
    for _ in range(7):
        k = r.normal(size=3)
        v += np.sin(p @ (k / np.linalg.norm(k)) * freq * r.uniform(0.6, 1.5) + r.uniform(0.0, 6.28))
    return v / 3.5


def coat(p: np.ndarray, n: np.ndarray) -> np.ndarray:
    """Colour of the coat: fawn, darker along the back, cream below, white socks, dark mask."""
    x, y, z = p.T
    w, w2 = _wobble(p, 55.0, 1), _wobble(p, 160.0, 2)
    c = np.tile(FAWN, (len(p), 1))

    def mix(col, a):
        nonlocal c
        a = np.clip(a, 0.0, 1.0)[:, None]
        c = c * (1.0 - a) + col * a

    body = y < 0.30
    tail = (y < -0.262) & (z > 0.45) | (y < -0.20) & (z > 0.575)
    mix(SADDLE, 0.75 * _step(0.35, 0.95, n[:, 2] + 0.18 * w) * _step(0.42, 0.50, z) * (body & ~tail))
    mix(CREAM, _step(-0.15, -0.75, n[:, 2] + 0.22 * w) * _step(0.24, 0.32, z) * body * ~tail)                       # belly
    mix(CREAM, _step(0.40, 0.80, n[:, 1] + 0.16 * w) * _step(0.26, 0.34, z) * (z < 0.52) * _step(0.12, 0.2, y) * (y < 0.33))   # chest blaze
    mix(CREAM, 0.6 * _step(0.35, 0.9, -np.sign(x) * n[:, 0]) * (np.abs(x) > 0.02) * (z < 0.36) * body)              # inside of the legs
    mix(CREAM, _step(0.135, 0.085, z + 0.022 * w) * (z < 0.2))                                                      # socks
    mix(CREAM * 0.9, 0.9 * _step(0.1, 0.8, (y + 0.27) * 9.0 + 0.3 * w) * tail * _step(0.60, 0.65, z))                    # tail tip
    mix(SADDLE, 0.55 * _step(0.2, 0.9, -n[:, 1]) * tail)
    head = (y > 0.315) & (z > 0.56)
    mix(CREAM, 0.75 * _step(-0.05, -0.7, n[:, 2] + 0.2 * w) * head)                                                 # throat and cheeks
    mix(MASK, _step(0.452, 0.498, y + 0.009 * w) * head * 0.92)                                                     # muzzle
    for s in SX.values():
        e = np.linalg.norm(p - np.array((s * EYE_AT[0], *EYE_AT[1:])), axis=1)
        mix(MASK * 0.6, _step(0.0185, 0.0118, e + 0.0012 * w2))
        mix(CREAM, 0.42 * _step(0.010, 0.004, np.linalg.norm(p - np.array((s * 0.0205, 0.4170, 0.6720)), axis=1)))  # brow spot
        m = cone(p, (s * 0.0235, 0.4300, 0.6100), (s * 0.0125, 0.5120, 0.6060), 0.0, 0.0)
        mix(MASK * 0.25, _step(0.0052, 0.0026, m) * head)                                                           # lip line
    ear = (z > 0.688) & (np.abs(x) > 0.02) & (y > 0.30)
    mix(PINK, 0.75 * _step(0.35, 0.85, n[:, 1]) * ear * _step(0.690, 0.705, z))
    mix(SADDLE, 0.8 * _step(0.735, 0.775, z + 0.006 * w) * ear * (n[:, 1] < 0.35))
    c *= (1.0 + 0.10 * w2)[:, None]
    return np.clip(c * (0.86 + 0.14 * _step(0.0, 0.05, z))[:, None], 0.0, 1.0)


# --- meshes --------------------------------------------------------------------------------------

def mesh(name: str, v: np.ndarray, f: np.ndarray, col: bpy.types.Collection) -> bpy.types.Object:
    m = bpy.data.meshes.new(name)
    m.from_pydata(v.tolist(), [], f.tolist())
    m.validate()
    m.shade_smooth()
    return link_to_collection(bpy.data.objects.new(name, m), col)


def arrays(o: bpy.types.Object) -> tuple[np.ndarray, np.ndarray]:
    m = o.data
    v, n = np.empty(len(m.vertices) * 3), np.empty(len(m.vertices) * 3)
    m.vertices.foreach_get("co", v)
    m.vertices.foreach_get("normal", n)
    return v.reshape(-1, 3), n.reshape(-1, 3)


def paint(o: bpy.types.Object, rgb: np.ndarray) -> None:
    a = o.data.color_attributes.new("Coat", "FLOAT_COLOR", "POINT")
    a.data.foreach_set("color", np.hstack((rgb, np.ones((len(rgb), 1)))).astype(np.float32).ravel())


COLLAR_T, COLLAR_W = 0.50, 0.0105


def collar(parts: list, col: bpy.types.Collection, around: int, across: int, name: str) -> bpy.types.Object:
    """A webbing band laid on the neck, with a reflective stripe woven in."""
    a, b = np.array((0.0, 0.205, 0.462)), np.array((0.0, 0.330, 0.606))
    ax = (b - a) / np.linalg.norm(b - a)
    c = a + (b - a) * COLLAR_T
    e1 = np.array((1.0, 0.0, 0.0))
    e2 = np.cross(ax, e1)
    prof = [(-1.0, 0.0), (-1.0, 1.0)] + [(-1.0 + 2.0 * i / across, 1.0) for i in range(1, across)] + [(1.0, 1.0), (1.0, 0.0)]
    v = []
    for i in range(around):
        t = math.tau * i / around
        d = e1 * math.cos(t) + e2 * math.sin(t)
        r = 0.02
        for _ in range(40):
            r += 0.8 * float(surface((c + d * r)[None].astype(np.float32), parts)[0]) * -1.0
        for w, h in prof:
            v.append(c + ax * (w * COLLAR_W) + d * (r - 0.001 + 0.0048 * h))
    k = len(prof)
    f = [(i * k + j, ((i + 1) % around) * k + j, ((i + 1) % around) * k + j + 1, i * k + j + 1) for i in range(around) for j in range(k - 1)]
    o = mesh(name, np.array(v), np.array(f), col)
    w = np.array([p[0] for _ in range(around) for p in prof])
    red, silver = _lin(176, 58, 34), _lin(214, 216, 210)
    paint(o, np.where((np.abs(w) < 0.36)[:, None], silver, red))
    return o


def eyes_and_nose(col: bpy.types.Collection) -> bpy.types.Object:
    """The wet parts: two dark brown eyes and the nose leather."""
    bm = bmesh.new()
    for s in SX.values():
        bmesh.ops.create_uvsphere(bm, u_segments=14, v_segments=9, radius=EYE_R)
        for v in bm.verts:
            if not v.tag:
                v.co += Vector((s * EYE_AT[0], *EYE_AT[1:]))
                v.tag = True
    bmesh.ops.create_uvsphere(bm, u_segments=14, v_segments=9, radius=1.0)
    for v in bm.verts:
        if not v.tag:
            low = max(0.0, -v.co.z)
            v.co = Vector((v.co.x * 0.0125 * (1.0 - 0.45 * low), 0.5205 + v.co.y * 0.0088, 0.6235 + v.co.z * 0.0088))
            v.tag = True
    m = bpy.data.meshes.new("DogWet")
    bm.to_mesh(m)
    bm.free()
    m.shade_smooth()
    m.uv_layers.new(name="UVMap")
    return link_to_collection(bpy.data.objects.new("DogWet", m), col)


def wet_mat() -> bpy.types.Material:
    m = bpy.data.materials.new("mat_dog_wet")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*_lin(34, 20, 13), 1.0)
    b.inputs["Roughness"].default_value = 0.10
    return m


def bake(high: list, low: bpy.types.Object, tag: str) -> bpy.types.Material:
    """Coat colour (with hair strokes) and normals of the sculpt onto the light mesh."""
    m = bpy.data.materials.new("bake_coat")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    at, co = nt.nodes.new("ShaderNodeAttribute"), nt.nodes.new("ShaderNodeTexCoord")
    at.attribute_name = "Coat"
    hair = []
    for scale, stretch in ((900.0, (1.0, 0.10, 0.22)), (260.0, (1.0, 0.16, 0.30))):       # strokes run back and down
        mp, no = nt.nodes.new("ShaderNodeMapping"), nt.nodes.new("ShaderNodeTexNoise")
        mp.inputs["Scale"].default_value, mp.inputs["Rotation"].default_value = stretch, (0.5, 0.0, 0.0)
        no.inputs["Scale"].default_value, no.inputs["Detail"].default_value = scale, 3.0
        nt.links.new(co.outputs["Object"], mp.inputs[0])
        nt.links.new(mp.outputs[0], no.inputs["Vector"])
        hair.append(no.outputs[0])
    add = nt.nodes.new("ShaderNodeMath")
    nt.links.new(hair[0], add.inputs[0])
    nt.links.new(hair[1], add.inputs[1])
    ramp = nt.nodes.new("ShaderNodeMapRange")
    for i, v in ((1, 0.62), (2, 1.38), (3, 0.70), (4, 1.28)):
        ramp.inputs[i].default_value = v
    nt.links.new(add.outputs[0], ramp.inputs[0])
    mul = nt.nodes.new("ShaderNodeVectorMath")
    mul.operation = "SCALE"
    nt.links.new(at.outputs["Color"], mul.inputs[0])
    nt.links.new(ramp.outputs[0], mul.inputs["Scale"])
    nt.links.new(mul.outputs[0], b.inputs["Base Color"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value, bump.inputs["Strength"].default_value = 0.0011, 0.65
    nt.links.new(add.outputs[0], bump.inputs["Height"])
    nt.links.new(bump.outputs[0], b.inputs["Normal"])
    for h in high:
        h.data.materials.clear()
        h.data.materials.append(m)

    out = bpy.data.materials.new("mat_dog_coat")
    out.use_nodes = True
    ot = out.node_tree
    bs = ot.nodes["Principled BSDF"]
    bs.inputs["Roughness"].default_value = 0.82
    low.data.materials.clear()
    low.data.materials.append(out)
    sc = bpy.context.scene
    sc.render.engine, sc.cycles.device, sc.cycles.samples = "CYCLES", "CPU", 8
    sc.render.bake.use_selected_to_active = True
    sc.render.bake.cage_extrusion, sc.render.bake.max_ray_distance = 0.006, 0.014
    sc.render.bake.margin = 12
    imgs = {}
    for kind, space in (("alb", "sRGB"), ("nrm", "Non-Color")):
        im = bpy.data.images.new(f"tex_{tag}_{kind}", TEX, TEX, alpha=False)
        im.colorspace_settings.name = space
        tn = ot.nodes.new("ShaderNodeTexImage")
        tn.image = im
        ot.nodes.active = tn
        bpy.ops.object.select_all(action="DESELECT")
        for h in high:
            h.select_set(True)
        low.select_set(True)
        bpy.context.view_layer.objects.active = low
        if kind == "alb":
            bpy.ops.object.bake(type="DIFFUSE", pass_filter={"COLOR"})
        else:
            bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT")
        im.pack()
        imgs[kind] = tn
    ot.links.new(imgs["alb"].outputs[0], bs.inputs["Base Color"])
    nm = ot.nodes.new("ShaderNodeNormalMap")
    ot.links.new(imgs["nrm"].outputs[0], nm.inputs["Color"])
    ot.links.new(nm.outputs[0], bs.inputs["Normal"])
    return out


# --- the rig ---------------------------------------------------------------------------------------

def bones() -> list[tuple[str, str, tuple, tuple]]:
    """(name, parent, head, tail)."""
    out = [
        ("root", "", (0, 0, 0), (0, 0.2, 0)),
        ("hips", "root", (0, -0.185, 0.445), (0, -0.095, 0.452)),
        ("spine", "hips", (0, -0.095, 0.452), (0, 0.055, 0.452)),
        ("chest", "spine", (0, 0.055, 0.452), (0, 0.205, 0.455)),
        ("neck", "chest", NECK0, HEAD0),
        ("head", "neck", HEAD0, (0, 0.505, 0.620)),
    ]
    tail_pts = TAIL[:4] + [TAIL[5]]
    for i in range(4):
        out.append((f"tail{i + 1}", f"tail{i}" if i else "hips", (0, *tail_pts[i][1:]), (0, *tail_pts[i + 1][1:])))
    for n, s in SX.items():
        x = s * LEG_X
        out += [
            (f"ear_{n}", "head", (s * 0.034, 0.362, 0.672), (s * 0.060, 0.352, 0.760)),
            (f"uparm_{n}", "chest", (x, *SHO), (x, *ELB)), (f"forearm_{n}", f"uparm_{n}", (x, *ELB), (x, *WRIST)),
            (f"pastern_{n}", f"forearm_{n}", (x, *WRIST), (x, *TOE_F)), (f"foot_f{n}", f"pastern_{n}", (x, *TOE_F), (x, TOE_F[0] + 0.045, 0.012)),
            (f"thigh_{n}", "hips", (x, *HIP), (x, *KNEE)), (f"shin_{n}", f"thigh_{n}", (x, *KNEE), (x, *HOCK)),
            (f"hock_{n}", f"shin_{n}", (x, *HOCK), (x, *TOE_H)), (f"foot_h{n}", f"hock_{n}", (x, *TOE_H), (x, TOE_H[0] + 0.045, 0.012)),
        ]
    return out


def armature(col: bpy.types.Collection) -> bpy.types.Object:
    data = bpy.data.armatures.new("Rig_DogData")
    arm = link_to_collection(bpy.data.objects.new("Rig_GuardianDog", data), col)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for name, parent, a, b in bones():
        e = data.edit_bones.new(name)
        e.head, e.tail = a, b
        e.align_roll(Vector((1.0, 0.0, 0.0)).cross(e.tail - e.head))                      # local X is the world's X
        if parent:
            e.parent = data.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    return arm


def bind(o: bpy.types.Object, arm: bpy.types.Object, parts: list, only: str = "") -> None:
    """Weights from the sculpt itself: a point belongs to the forms it is closest to."""
    v, _ = arrays(o)
    names = [b[0] for b in bones()]
    w = np.zeros((len(v), len(names)))
    if only:
        w[:, names.index(only)] = 1.0
    else:
        p = v.astype(np.float32)
        d = np.stack([f(p) for _, _, f in parts], 1)
        near = d.min(1, keepdims=True)
        s = np.exp(-(d - near) / 0.0075)
        for i, (bone, _, _) in enumerate(parts):
            k = np.ones(len(v))
            if bone[-2:] in ("_l", "_r") or bone.startswith("foot_"):                    # never across the middle
                k = _step(-0.012, 0.012, v[:, 0] * SX[bone[-1]])
            w[:, names.index(bone)] = np.maximum(w[:, names.index(bone)], s[:, i] * k)
        e = np.array([l.vertices[:] for l in o.data.edges])
        for _ in range(5):                                                                # soft joints
            acc, cnt = w.copy(), np.ones(len(v))
            np.add.at(acc, e[:, 0], w[e[:, 1]])
            np.add.at(acc, e[:, 1], w[e[:, 0]])
            np.add.at(cnt, e.ravel(), 1.0)
            w = acc / cnt[:, None]
    order = np.argsort(-w, 1)[:, 4:]
    np.put_along_axis(w, order, 0.0, 1)
    w /= np.maximum(w.sum(1, keepdims=True), 1e-9)
    for i, n in enumerate(names):
        g = o.vertex_groups.new(name=n)
        for j in np.nonzero(w[:, i] > 0.004)[0]:
            g.add([int(j)], float(w[j, i]), "REPLACE")
    o.modifiers.new("Rig", "ARMATURE").object = arm
    o.parent = arm


# --- moving ----------------------------------------------------------------------------------------

def _ang(a, b) -> float:
    return math.atan2(b[1] - a[1], b[0] - a[0])


def _len(a, b) -> float:
    return math.hypot(b[0] - a[0], b[1] - a[1])


def _knee(a, c, l1: float, l2: float, side: float):
    """Middle joint of a two-bone limb from a to c; `side` picks which way it bends."""
    d = min(_len(a, c), (l1 + l2) * 0.9985)
    t = _ang(a, c)
    k = math.acos(max(-1.0, min(1.0, (l1 * l1 + d * d - l2 * l2) / (2.0 * l1 * d))))
    m = (a[0] + l1 * math.cos(t + side * k), a[1] + l1 * math.sin(t + side * k))
    end = (a[0] + d * math.cos(t), a[1] + d * math.sin(t))
    return m, end


class Stance:
    """One pose of the dog, given the way an animator thinks of it: where the body is, where the
    paws are. Everything turns about the X axis; yaw and roll come on top (`extra`)."""

    def __init__(self) -> None:
        self.dy = self.dz = 0.0                      # hips
        self.hips = self.spine = self.chest = 0.0    # pitch, + is nose up, in the world
        self.neck = self.head = 0.0
        self.paw = {k: [0.0, 0.0, 0.0, 0.0] for k in ("fl", "fr", "hl", "hr")}      # y, z off the ground, lean of the lowest long bone, toe bend
        self.tail = [0.0] * 4
        self.extra: A.Pose = {}

    def pose(self) -> A.Pose:
        rest = {n: _ang(a[1:], b[1:]) for n, _, a, b in bones()}
        heads = {n: a[1:] for n, _, a, b in bones()}
        parent = {n: p for n, p, _, _ in bones()}
        turn = {"root": 0.0, "hips": self.hips, "spine": self.spine, "chest": self.chest}
        at = {"hips": (heads["hips"][0] + self.dy, heads["hips"][1] + self.dz)}

        def carry(child: str, by: str):
            """Where a joint ends up when the bone above it has moved."""
            (hy, hz), (cy, cz), a = heads[by], heads[child], turn[by]
            y, z = cy - hy, cz - hz
            return (at[by][0] + y * math.cos(a) - z * math.sin(a), at[by][1] + y * math.sin(a) + z * math.cos(a))

        at["spine"] = carry("spine", "hips")
        at["chest"] = carry("chest", "spine")
        turn["neck"] = self.chest + self.neck
        turn["head"] = turn["neck"] + self.head
        prev = "hips"
        for i in range(4):
            turn[f"tail{i + 1}"] = turn[prev] + self.tail[i]
            prev = f"tail{i + 1}"
        for n in SX:
            for kind, up, mid, low, foot, by, toe, side in (("f", "uparm_", "forearm_", "pastern_", "foot_f", "chest", TOE_F, -1.0), ("h", "thigh_", "shin_", "hock_", "foot_h", "hips", TOE_H, 1.0)):
                y, z, lean, bend = self.paw[kind + n]
                a = carry(up + n, by)
                t = (toe[0] + y, toe[1] + z)
                l3 = _len(heads[low + n], toe)
                r3 = rest[low + n] + lean
                c = (t[0] - l3 * math.cos(r3), t[1] - l3 * math.sin(r3))
                m, end = _knee(a, c, _len(heads[up + n], heads[mid + n]), _len(heads[mid + n], heads[low + n]), side)
                turn[up + n] = _ang(a, m) - rest[up + n]
                turn[mid + n] = _ang(m, end) - rest[mid + n]
                turn[low + n] = lean
                turn[foot + n] = bend
        p: A.Pose = {}
        for n, up, a, b in bones():
            if n in turn and up:
                d = (turn[n] - turn[up] + math.pi) % math.tau - math.pi
                p[n] = (d, 0.0, 0.0)
        # The hips carry the body. Bone space of the hips: Y along the bone, Z = X × Y.
        c, s = math.cos(rest["hips"]), math.sin(rest["hips"])
        p["hips"] = (p["hips"], (0.0, self.dy * c + self.dz * s, -self.dy * s + self.dz * c))
        for n, r in self.extra.items():
            A._add(p, n, r)
        return p


def _breath(s: Stance, t: float, cycles: float) -> None:
    s.extra["chest"] = (0.008 * A.wave(t, cycles), 0.0, 0.0)


def _ears(s: Stance, t: float, flicks: tuple[tuple[str, float], ...], back: float = 0.0) -> None:
    for n in SX:
        f = sum(A.bump(t, c, 0.012) for e, c in flicks if e == n)
        s.extra[f"ear_{n}"] = (-back - 0.35 * f, 0.0, SX[n] * 0.45 * f)


def idle(t: float) -> A.Pose:
    """Standing about: weight from side to side, a look each way, an ear for the train."""
    s = Stance()
    s.dz = -0.010 + 0.002 * A.wave(t, 1.0)
    s.dy = 0.006 * A.wave(t, 1.0, 0.2)
    s.neck = -0.10 + 0.05 * A.wave(t, 1.0, 0.6) - 0.30 * A.bump(t, 0.52, 0.07)
    s.head = -0.06 + 0.16 * A.bump(t, 0.52, 0.07)
    s.tail = [0.05 * A.wave(t, 2.0), 0.0, 0.05 * A.wave(t, 1.0), 0.0]
    look = 0.50 * A.bump(t, 0.24, 0.075) - 0.42 * A.bump(t, 0.78, 0.07)
    s.extra = {"neck": (0.0, 0.0, 0.45 * look), "head": (0.0, 0.10 * look, 0.65 * look), "hips": (0.0, 0.018 * A.wave(t), 0.0),
               "tail1": (0.0, 0.0, 0.16 * A.wave(t, 3.0)), "tail2": (0.0, 0.0, 0.12 * A.wave(t, 3.0, -0.1))}
    _breath(s, t, 6.0)
    _ears(s, t, (("l", 0.13), ("l", 0.17), ("r", 0.40), ("r", 0.66), ("l", 0.69)))
    return s.pose()


STRIDE = 0.65           # metres in half the clip: 24 frames at 24 fps cover 1.3 m (balance homecoming.dog_mps)


def walk(t: float) -> A.Pose:
    """An easy trot: diagonal pairs, two strides a second."""
    s = Stance()
    u = (t * 2.0) % 1.0
    s.dz = -0.022 + 0.009 * A.cwave(u, 2.0, 0.10)
    s.hips = 0.020 * A.wave(u, 2.0, 0.1)
    s.spine = s.hips * 0.5
    s.chest = -0.016 * A.wave(u, 2.0, 0.1)
    s.neck = -0.20 + 0.035 * A.wave(u, 2.0, 0.35)
    s.head = 0.10 - 0.03 * A.wave(u, 2.0, 0.35)
    for k, ph in (("fl", 0.0), ("hr", 0.03), ("fr", 0.5), ("hl", 0.53)):
        v = (u + ph) % 1.0
        front = k[0] == "f"
        reach = STRIDE * 0.25
        mid = -0.012 if front else 0.020
        if v < 0.5:                                                  # on the ground, going back under him
            q = v / 0.5
            y, z = reach * (1.0 - 2.0 * q), 0.0
            off = A.bump(q * 0.5, 0.5, 0.10) if q > 0.4 else 0.0    # heel comes up before the paw leaves
            lean = (0.10 - 0.75 * q * q) * (1.0 if front else 0.75)
            s.paw[k] = [mid + y, z + 0.010 * off, lean, 0.35 * off * -1.0]
        else:
            q = (v - 0.5) / 0.5
            e = q * q * (3.0 - 2.0 * q)
            arc = math.sin(math.pi * q)
            y = -reach + 2.0 * reach * e
            fold = math.sin(math.pi * min(1.0, q * 1.25)) if q < 0.8 else 0.0
            lean = (-0.65 + 0.75 * e) * (1.0 if front else 0.75) - (1.10 if front else 0.45) * fold
            s.paw[k] = [mid + y, (0.060 if front else 0.045) * arc + 0.010 * (1.0 - q), lean, -0.5 * fold]
    s.tail = [0.06 * A.wave(u, 2.0), 0.03, 0.0, 0.0]
    s.extra = {"hips": (0.0, 0.035 * A.wave(u), 0.035 * A.cwave(u)), "spine": (0.0, -0.02 * A.wave(u), -0.05 * A.cwave(u)), "chest": (0.0, -0.02 * A.wave(u), 0.0),
               "head": (0.0, 0.0, 0.05 * A.wave(t)), "tail1": (0.0, 0.0, 0.14 * A.wave(u)), "tail2": (0.0, 0.0, 0.12 * A.wave(u, 1.0, -0.12))}
    _ears(s, t, (), 0.12 + 0.05 * A.wave(u, 2.0))
    return s.pose()


def act(t: float) -> A.Pose:
    """You again! The whole back half wags, front paws dance, nose up."""
    s = Stance()
    s.dz = -0.016 + 0.006 * A.wave(t, 4.0)
    s.chest = -0.05 - 0.05 * A.hold(t, 0.30, 0.55, 0.12)
    s.spine = -0.03
    s.neck = 0.16 + 0.10 * A.wave(t, 1.0)
    s.head = 0.02
    for k, c in (("fl", 0.36), ("fr", 0.48), ("fl", 0.60)):
        b = A.bump(t, c, 0.035)
        s.paw[k][1] += 0.050 * b
        s.paw[k][2] += -0.9 * b
        s.paw[k][3] += -0.5 * b
    wag = A.wave(t, 6.0)
    s.tail = [0.10, 0.0, 0.0, 0.0]
    s.extra = {"hips": (0.0, 0.05 * wag, 0.085 * wag), "spine": (0.0, -0.02 * wag, -0.07 * wag), "chest": (0.0, 0.0, -0.03 * wag),
               "tail1": (0.0, 0.10 * wag, 0.55 * wag), "tail2": (0.0, 0.0, 0.35 * A.wave(t, 6.0, -0.10)), "tail3": (0.0, 0.0, 0.25 * A.wave(t, 6.0, -0.18)),
               "neck": (0.0, 0.0, 0.06 * wag), "head": (0.0, 0.22 * A.wave(t, 1.0, 0.1), 0.05 * wag)}
    _ears(s, t, (("r", 0.8),), 0.22)
    return s.pose()


def sit(t: float) -> A.Pose:
    """Sitting, front legs straight, watching you. He has waited here before."""
    s = Stance()
    s.hips, s.spine, s.chest = 1.02, 0.92, 0.72
    s.dy, s.dz = 0.045, -0.300
    s.neck = -0.36 + 0.03 * A.wave(t, 1.0)
    s.head = -0.34 - 0.02 * A.wave(t, 1.0)
    for n in SX:
        s.paw["f" + n] = [-0.078, 0.0, 0.0, 0.0]
        s.paw["h" + n] = [0.225, 0.0, 1.20, 0.0]
    s.tail = [-0.30, 0.10, 0.10, 0.0]
    look = 0.35 * A.bump(t, 0.35, 0.09) - 0.30 * A.bump(t, 0.74, 0.07)
    s.extra = {"neck": (0.0, 0.0, 0.4 * look), "head": (0.0, 0.16 * A.bump(t, 0.55, 0.06), 0.6 * look),
               "tail1": (0.0, 0.0, 0.30 * A.wave(t, 4.0) * A.hold(t, 0.2, 0.8, 0.15)), "tail2": (0.0, 0.0, 0.25 * A.wave(t, 4.0, -0.1) * A.hold(t, 0.2, 0.8, 0.15))}
    for n in SX:                                                        # knees fall open
        s.extra["thigh_" + n], s.extra["shin_" + n] = (0.0, 0.0, -0.30 * SX[n]), (0.0, 0.0, 0.16 * SX[n])
    _breath(s, t, 5.0)
    _ears(s, t, (("r", 0.12), ("l", 0.47), ("l", 0.50), ("r", 0.88)))
    return s.pose()


CLIPS = {"idle": (idle, 144, 2), "walk": (walk, 24, 1), "act": (act, 48, 1), "sit": (sit, 120, 2)}


def build() -> dict:
    col = get_or_create_collection("chr_dog")
    parts = prims()
    v, f = sculpt(parts)
    high = mesh("DogSculpt", v, f, col)
    paint(high, coat(*arrays(high)))
    band = collar(parts, col, 220, 8, "CollarHigh")
    low = mesh("GuardianStrayDog", v, f, col)
    bpy.context.view_layer.objects.active = low
    dec = low.modifiers.new("Decimate", "DECIMATE")
    dec.ratio = LOW_TRIS / (2.0 * len(f))
    bpy.ops.object.modifier_apply(modifier=dec.name)
    ring = collar(parts, col, 28, 2, "CollarLow")
    ring.data.color_attributes.remove(ring.data.color_attributes["Coat"])
    bpy.ops.object.select_all(action="DESELECT")
    low.select_set(True)
    ring.select_set(True)
    bpy.context.view_layer.objects.active = low
    bpy.ops.object.join()
    low.data.shade_smooth()
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(64.0), island_margin=0.006, area_weight=0.4)
    bpy.ops.object.mode_set(mode="OBJECT")
    low.data.uv_layers[0].name = "UVMap"
    bake([high, band], low, "chr_dog")
    for o in (high, band):
        bpy.data.objects.remove(o)
    arm = armature(col)
    wet = eyes_and_nose(col)
    wet.data.materials.append(wet_mat())
    bind(low, arm, parts)
    bind(wet, arm, parts, "head")
    BLEND_DIR.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND), compress=True)
    return animate()


def animate() -> dict:
    """Adds the clips to the finished model and exports it."""
    arm = bpy.data.objects["Rig_GuardianDog"]
    for name, (fn, frames, step) in CLIPS.items():
        A.make_clip(arm, name, frames, fn, step=step)
    return _export_rigged_col(bpy.data.collections["chr_dog"], "chr/chr_dog.glb")


def preview(out: Path) -> None:
    """Stills of every clip, on the CPU."""
    sc = bpy.context.scene
    out.mkdir(parents=True, exist_ok=True)
    arm = bpy.data.objects["Rig_GuardianDog"]
    arm.animation_data_clear()
    sc.render.engine, sc.cycles.device, sc.cycles.samples, sc.cycles.use_denoising = "CYCLES", "CPU", 24, True
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 640, 480, 100
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.35, 0.40, 0.48, 1.0)
    sc.world = w
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy, sun.data.angle, sun.rotation_euler = 3.0, 0.1, (0.7, 0.5, 0.4)
    sc.collection.objects.link(sun)
    bpy.ops.mesh.primitive_plane_add(size=6.0)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.lens = 50.0
    views = {"side": ((1.75, 0.1, 0.55), (0.0, 0.08, 0.36)), "q": ((1.0, 1.45, 0.75), (0.0, 0.08, 0.36)), "face": ((0.30, 1.05, 0.78), (0.0, 0.38, 0.62)), "back": ((-0.9, -1.4, 0.9), (0.0, 0.0, 0.36))}
    shots = [("idle", 0.0, v) for v in views] + [("walk", k / 8.0, "q") for k in range(2)] + [("act", 0.36, "q"), ("sit", 0.0, "side"), ("sit", 0.0, "q"), ("sit", 0.0, "face")]
    for i, (clip, t, v) in enumerate(shots):
        A._apply(arm, CLIPS[clip][0](t))
        a, b = (Vector(p) for p in views[v])
        cam.location, cam.rotation_euler = a, (b - a).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = str(out / f"{i:02d}_{clip}_{int(t * 100):02d}_{v}.png")
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if "--clips" in args:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))
        print("[build_dog]", animate())
    else:
        reset_scene("Dog").render.fps = A.FPS
        print("[build_dog]", build())
    if "--preview" in args:
        preview(Path(args[args.index("--preview") + 1]))
