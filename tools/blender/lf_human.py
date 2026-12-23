"""Procedural realistic human bodies for LAST FAST (no external add-ons; output is our own CC0 work).

A body is a joint graph (anatomical proportions, metres, character faces +Y) turned into one
continuous mesh with Blender's Skin modifier + subdivision, given elliptical cross-sections,
coloured by clothing region via the character swatch atlas, decimated to the triangle budget
(specs §10.3) and smooth-weighted to the shared humanoid rig. Heads are sculpted separately
(brow, eye sockets, nose, cheekbones, jaw, ears, hair cap) so the Sleeper can swap a faceless one.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import bmesh
import bpy
from mathutils import Vector
from mathutils.geometry import intersect_point_line

from lf_common import link_to_collection, swatch_uv

HEAD_TRIS = 560

# Rig bones: name -> parent. Bone positions come from the pose tables below.
BONES: tuple[tuple[str, str | None], ...] = (
    ("root", None), ("hips", "root"), ("spine", "hips"), ("chest", "spine"), ("head", "chest"),
    ("arm_l", "chest"), ("forearm_l", "arm_l"), ("arm_r", "chest"), ("forearm_r", "arm_r"),
    ("hand_l", "forearm_l"), ("hand_r", "forearm_r"),
    ("leg_l", "hips"), ("shin_l", "leg_l"), ("leg_r", "hips"), ("shin_r", "leg_r"),
)


@dataclass
class Pose:
    """Joint positions for one body pose (x right, y forward, z up; feet on z=0)."""
    j: dict[str, tuple[float, float, float]]
    seated: bool


def _mirror(d: dict[str, tuple[float, float, float]]) -> dict[str, tuple[float, float, float]]:
    out = dict(d)
    for k, (x, y, z) in d.items():
        if k.endswith("_l"):
            out[k[:-2] + "_r"] = (-x, y, z)
    return out


def standing_pose(height: float = 1.68, girth: float = 1.0) -> Pose:
    s = height / 1.68
    j = {
        "pelvis": (0.0, 0.0, 0.94), "waist": (0.0, 0.005, 1.08), "chest": (0.0, 0.012, 1.27),
        "neck_base": (0.0, -0.01, 1.455), "neck_top": (0.0, 0.0, 1.53), "head_c": (0.0, 0.015, 1.615),
        "shoulder_l": (-0.185, -0.01, 1.415), "elbow_l": (-0.215, -0.02, 1.135), "wrist_l": (-0.225, 0.02, 0.885),
        "hand_l": (-0.228, 0.035, 0.79), "thumb_l": (-0.205, 0.075, 0.845),
        "clav_l": (-0.12, 0.0, 1.435), "bicep_l": (-0.205, -0.012, 1.28), "farm_l": (-0.222, 0.0, 1.03),
        "thigh_l": (-0.096, 0.012, 0.74), "calf_l": (-0.10, -0.012, 0.37),
        "hip_l": (-0.092, 0.0, 0.905), "knee_l": (-0.098, 0.018, 0.505), "ankle_l": (-0.10, -0.01, 0.085),
        "heel_l": (-0.10, -0.05, 0.035), "toe_l": (-0.108, 0.17, 0.03),
    }
    j = {k: (x * s * (girth if abs(x) > 0.05 and k.startswith(("hip", "knee", "ankle", "heel", "toe")) else 1.0), y * s, z * s) for k, (x, y, z) in j.items()}
    return Pose(_mirror(j), False)


def seated_pose() -> Pose:
    """Seated on a ~0.46 m bench: hips at z=0.50 (coach_builder.gd places the root on the floor)."""
    j = {
        "pelvis": (0.0, 0.0, 0.53), "waist": (0.0, -0.015, 0.66), "chest": (0.0, -0.025, 0.85),
        "neck_base": (0.0, -0.035, 1.03), "neck_top": (0.0, -0.022, 1.105), "head_c": (0.0, -0.002, 1.19),
        "shoulder_l": (-0.185, -0.04, 0.995), "elbow_l": (-0.21, 0.02, 0.73), "wrist_l": (-0.16, 0.25, 0.60),
        "hand_l": (-0.135, 0.34, 0.575), "thumb_l": (-0.11, 0.29, 0.60),
        "clav_l": (-0.12, -0.035, 1.015), "bicep_l": (-0.20, -0.012, 0.865), "farm_l": (-0.19, 0.13, 0.665),
        "thigh_l": (-0.10, 0.22, 0.505), "calf_l": (-0.113, 0.425, 0.33),
        "hip_l": (-0.095, 0.03, 0.50), "knee_l": (-0.11, 0.44, 0.50), "ankle_l": (-0.115, 0.47, 0.085),
        "heel_l": (-0.115, 0.43, 0.035), "toe_l": (-0.12, 0.64, 0.03),
    }
    return Pose(_mirror(j), True)


# Bone head/tail per pose, derived from joints so mesh and rig always agree.
def bone_layout(p: Pose) -> dict[str, tuple[tuple[float, float, float], tuple[float, float, float]]]:
    J = p.j
    return {
        "root": ((0.0, 0.0, 0.0), (0.0, 0.15, 0.0)),
        "hips": (J["pelvis"], J["waist"]),
        "spine": (J["waist"], J["chest"]),
        "chest": (J["chest"], J["neck_base"]),
        "head": (J["neck_base"], (J["head_c"][0], J["head_c"][1], J["head_c"][2] + 0.14)),
        "arm_l": (J["shoulder_l"], J["elbow_l"]), "forearm_l": (J["elbow_l"], J["wrist_l"]),
        "arm_r": (J["shoulder_r"], J["elbow_r"]), "forearm_r": (J["elbow_r"], J["wrist_r"]),
        "hand_l": (J["wrist_l"], J["hand_l"]), "hand_r": (J["wrist_r"], J["hand_r"]),
        "leg_l": (J["hip_l"], J["knee_l"]), "shin_l": (J["knee_l"], J["ankle_l"]),
        "leg_r": (J["hip_r"], J["knee_r"]), "shin_r": (J["knee_r"], J["ankle_r"]),
    }


def create_armature(name: str, col: bpy.types.Collection, pose: Pose) -> bpy.types.Object:
    arm_data = bpy.data.armatures.new(f"{name}_ArmData")
    arm_obj = bpy.data.objects.new(name, arm_data)
    link_to_collection(arm_obj, col)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones
    lay = bone_layout(pose)
    made = {}
    for bname, parent in BONES:
        b = eb.new(bname)
        b.head, b.tail = Vector(lay[bname][0]), Vector(lay[bname][1])
        if parent is not None:
            b.parent = made[parent]
            b.use_connect = False
        made[bname] = b
    bpy.ops.object.mode_set(mode="OBJECT")
    return arm_obj


# --- Body ------------------------------------------------------------------

# (joint_a, joint_b, region, bone) chain segments. Regions drive clothing colour; bone drives weights.
SEGMENTS: tuple[tuple[str, str, str, str], ...] = (
    ("pelvis", "waist", "pelvis", "hips"), ("waist", "chest", "torso", "spine"), ("chest", "neck_base", "torso", "chest"),
    ("neck_base", "neck_top", "neck", "head"),
    ("chest", "clav_l", "torso", "chest"), ("clav_l", "shoulder_l", "torso", "chest"),
    ("shoulder_l", "bicep_l", "upper_arm", "arm_l"), ("bicep_l", "elbow_l", "upper_arm", "arm_l"),
    ("elbow_l", "farm_l", "forearm", "forearm_l"), ("farm_l", "wrist_l", "forearm", "forearm_l"),
    ("wrist_l", "hand_l", "hand", "forearm_l"), ("wrist_l", "thumb_l", "hand", "forearm_l"),
    ("chest", "clav_r", "torso", "chest"), ("clav_r", "shoulder_r", "torso", "chest"),
    ("shoulder_r", "bicep_r", "upper_arm", "arm_r"), ("bicep_r", "elbow_r", "upper_arm", "arm_r"),
    ("elbow_r", "farm_r", "forearm", "forearm_r"), ("farm_r", "wrist_r", "forearm", "forearm_r"),
    ("wrist_r", "hand_r", "hand", "forearm_r"), ("wrist_r", "thumb_r", "hand", "forearm_r"),
    ("pelvis", "hip_l", "pelvis", "hips"), ("hip_l", "thigh_l", "thigh", "leg_l"), ("thigh_l", "knee_l", "thigh", "leg_l"),
    ("knee_l", "calf_l", "shin", "shin_l"), ("calf_l", "ankle_l", "shin", "shin_l"),
    ("ankle_l", "toe_l", "foot", "shin_l"), ("ankle_l", "heel_l", "foot", "shin_l"),
    ("pelvis", "hip_r", "pelvis", "hips"), ("hip_r", "thigh_r", "thigh", "leg_r"), ("thigh_r", "knee_r", "thigh", "leg_r"),
    ("knee_r", "calf_r", "shin", "shin_r"), ("calf_r", "ankle_r", "shin", "shin_r"),
    ("ankle_r", "toe_r", "foot", "shin_r"), ("ankle_r", "heel_r", "foot", "shin_r"),
)

# Skin radius per joint (metres) and front-back flattening of the cross-section near it.
RADIUS: dict[str, float] = {
    "pelvis": 0.155, "waist": 0.140, "chest": 0.160, "neck_base": 0.060, "neck_top": 0.052, "head_c": 0.05,
    "clav": 0.075, "shoulder": 0.060, "bicep": 0.048, "elbow": 0.040, "farm": 0.039, "wrist": 0.029, "hand": 0.033, "thumb": 0.013,
    "hip": 0.090, "thigh": 0.078, "knee": 0.056, "calf": 0.056, "ankle": 0.038, "heel": 0.034, "toe": 0.040,
}
FLATTEN: dict[str, float] = {  # y-scale of the cross-section around each region
    "pelvis": 0.80, "torso": 0.72, "neck": 1.0, "upper_arm": 1.0, "forearm": 0.9, "hand": 0.42,
    "thigh": 1.0, "shin": 1.0, "foot": 0.62,
}


@dataclass
class Outfit:
    """Swatch indices (tex_chr_atlas 4x4) for each body region plus silhouette tweaks."""
    shirt: int
    pants: int
    skin: int
    shoes: int = 8
    long_sleeves: bool = True
    kurta: bool = False          # shirt colour runs down over the thighs
    girth: float = 1.0           # belly/hip fullness
    extra: dict = field(default_factory=dict)


def _radius_for(jname: str, girth: float) -> float:
    base = jname.rsplit("_", 1)[0] if jname.endswith(("_l", "_r")) else jname
    r = RADIUS.get(base, 0.05)
    if base in ("pelvis", "waist"):
        r *= girth
    return r


def _region_swatch(region: str, z_rel: float, o: Outfit) -> int:
    if region in ("hand",):
        return o.skin
    if region == "neck":
        return o.skin
    if region == "forearm":
        return o.shirt if o.long_sleeves else o.skin
    if region in ("torso", "upper_arm"):
        return o.shirt
    if region == "pelvis":
        return o.shirt if (o.kurta or z_rel > 0.75) else o.pants
    if region == "thigh":
        return o.shirt if o.kurta else o.pants
    if region == "shin":
        return o.pants
    if region == "foot":
        return o.shoes
    return o.shirt


def build_body(name: str, col: bpy.types.Collection, pose: Pose, outfit: Outfit, mat: bpy.types.Material, target_tris: int = 1850) -> bpy.types.Object:
    J = pose.j
    names = list(J.keys())
    idx = {n: i for i, n in enumerate(names)}
    edges = []
    for a, b, _r, _b in SEGMENTS:
        edges.append((idx[a], idx[b]))
    me = bpy.data.meshes.new(f"{name}_SkinGraph")
    used = sorted({i for e in edges for i in e})
    remap = {old: new for new, old in enumerate(used)}
    me.from_pydata([J[names[i]] for i in used], [(remap[a], remap[b]) for a, b in edges], [])
    graph = bpy.data.objects.new(f"{name}_SkinGraph", me)
    col.objects.link(graph)
    skin = graph.modifiers.new("Skin", "SKIN")
    skin.use_smooth_shade = True
    skin.branch_smoothing = 0.6
    for new_i, old_i in enumerate(used):
        r = _radius_for(names[old_i], outfit.girth)
        me.skin_vertices[0].data[new_i].radius = (r, r)
    me.skin_vertices[0].data[remap[idx["pelvis"]]].use_root = True
    sub = graph.modifiers.new("Sub", "SUBSURF")
    sub.levels = 1
    sub.render_levels = 1
    deps = bpy.context.evaluated_depsgraph_get()
    body_me = bpy.data.meshes.new_from_object(graph.evaluated_get(deps))
    bpy.data.objects.remove(graph, do_unlink=True)
    bpy.data.meshes.remove(me)
    body_me.name = f"{name}_BodyMesh"

    seg_pts = [(Vector(J[a]), Vector(J[b]), region, bone, _radius_for(a, outfit.girth), _radius_for(b, outfit.girth)) for a, b, region, bone in SEGMENTS]
    pelvis_z, chest_z = J["pelvis"][2], J["neck_base"][2]

    def nearest(co: Vector, k: int = 2):
        """Nearest segments by distance *relative to the limb radius there*, so a thigh surface right
        next to a hanging hand still belongs to the thigh."""
        res = []
        for a, b, region, bone, ra, rb in seg_pts:
            p, t = intersect_point_line(co, a, b)
            t = max(0.0, min(1.0, t))
            p = a.lerp(b, t)
            r = ra + (rb - ra) * t
            res.append(((co - p).length / max(r, 0.01), p, region, bone, t))
        res.sort(key=lambda r: r[0])
        return res[:k]

    bm = bmesh.new()
    bm.from_mesh(body_me)
    # Elliptical cross-sections: squash the front-back offset from the bone axis per region.
    belly = outfit.girth - 1.0
    for v in bm.verts:
        d, p, region, _bone, _t = nearest(v.co, 1)[0]
        off = v.co - p
        f = FLATTEN.get(region, 1.0)
        if region in ("torso", "pelvis"):
            # chest fuller at the front, shoulder blades flat, slight belly for fuller builds
            f = f * (1.05 if off.y > 0 else 0.92) + (belly * 0.6 if off.y > 0 and region == "pelvis" else 0.0)
        v.co = p + Vector((off.x, off.y * f, off.z))
    bm.normal_update()

    # Clothing regions → atlas swatch per face (decided before decimation so borders stay crisp).
    uv = bm.loops.layers.uv.verify()
    reg_layer = bm.faces.layers.int.new("region")
    for f in bm.faces:
        c = f.calc_center_median()
        _d, _p, region, _bone, _t = nearest(c, 1)[0]
        z_rel = (c.z - pelvis_z) / max(chest_z - pelvis_z, 0.1) if region in ("pelvis", "torso") else (
            (c.z - J["knee_l"][2]) / max(J["hip_l"][2] - J["knee_l"][2], 0.05) if region == "thigh" else 0.5)
        if region == "thigh" and pose.seated:
            z_rel = 1.0 - min(1.0, max(0.0, (c.y - J["hip_l"][1]) / max(J["knee_l"][1] - J["hip_l"][1], 0.05)))
        sw = _region_swatch(region, z_rel, outfit)
        f[reg_layer] = sw
        u0, v0, u1, v1 = swatch_uv(sw, 4, 4)
        pu, pv = (u1 - u0) * 0.1, (v1 - v0) * 0.1
        for li, loop in enumerate(f.loops):
            # project inside the swatch so fabric detail keeps a consistent scale across faces
            co = loop.vert.co
            fu = abs(((co.x * 3.1 + co.y * 1.7) % 2.0) - 1.0)
            fv = abs(((co.z * 3.1) % 2.0) - 1.0)
            loop[uv].uv = (u0 + pu + fu * (u1 - u0 - 2 * pu), v0 + pv + fv * (v1 - v0 - 2 * pv))
    # Faces whose loops wrapped across the modulo seam get a plain per-face mapping instead.
    for f in bm.faces:
        us = [l[uv].uv.x for l in f.loops]
        vs = [l[uv].uv.y for l in f.loops]
        sw = f[reg_layer]
        u0, v0, u1, v1 = swatch_uv(sw, 4, 4)
        if max(us) - min(us) > (u1 - u0) * 0.5 or max(vs) - min(vs) > (v1 - v0) * 0.5:
            cu, cv = (u0 + u1) * 0.5, (v0 + v1) * 0.5
            for li, loop in enumerate(f.loops):
                loop[uv].uv = (cu + (u1 - u0) * 0.12 * (1 if li in (1, 2) else -1), cv + (v1 - v0) * 0.12 * (1 if li >= 2 else -1))
    bm.to_mesh(body_me)
    bm.free()

    obj = bpy.data.objects.new(f"{name}_Body", body_me)
    link_to_collection(obj, col)
    body_me.materials.append(mat)
    for poly in body_me.polygons:
        poly.use_smooth = True

    # Decimate to budget while keeping UV seams (clothing borders).
    body_me.calc_loop_triangles()
    tris = len(body_me.loop_triangles)
    if tris > target_tris:  # passenger budget 2,500 = body + head (HEAD_TRIS) + gear
        dec = obj.modifiers.new("Decimate", "DECIMATE")
        dec.ratio = target_tris / tris
        dec.use_collapse_triangulate = False
        deps = bpy.context.evaluated_depsgraph_get()
        new_me = bpy.data.meshes.new_from_object(obj.evaluated_get(deps))
        obj.modifiers.remove(dec)
        old = obj.data
        obj.data = new_me
        bpy.data.meshes.remove(old)
        new_me.name = f"{name}_BodyMesh"
        for poly in new_me.polygons:
            poly.use_smooth = True

    # Smooth skin weights: inverse-distance blend of the two nearest bone segments.
    for bname, _p in BONES:
        obj.vertex_groups.new(name=bname)
    groups = {g.name: g for g in obj.vertex_groups}
    parent = dict(BONES)
    for v in obj.data.vertices:
        near = nearest(v.co, 3)
        main_bone = near[0][3]
        bones: dict[str, float] = {}
        for d, _p, _region, bone, _t in near:
            # only blend across real joints (same bone, parent or child) — no hand→thigh leaks
            if bone != main_bone and parent.get(bone) != main_bone and parent.get(main_bone) != bone:
                continue
            bones[bone] = bones.get(bone, 0.0) + 1.0 / max(d, 0.02) ** 6
        # never let a limb influence the opposite side (the rig's left side is at negative x)
        side = "_l" if v.co.x < -0.03 else ("_r" if v.co.x > 0.03 else "")
        for b in list(bones):
            if (b.endswith("_l") and side == "_r") or (b.endswith("_r") and side == "_l"):
                bones.pop(b)
        if not bones:  # a vertex must always follow some bone
            bones[main_bone] = 1.0
        total = sum(bones.values()) or 1.0
        for b, w in bones.items():
            if w / total > 0.02:
                groups[b].add([v.index], w / total, "REPLACE")
    return obj


# --- Head ------------------------------------------------------------------

def build_head(name: str, col: bpy.types.Collection, pose: Pose, skin_idx: int, hair_idx: int, mat: bpy.types.Material,
               hair: str = "short", tilt_x: float = 0.0, faceless: bool = False) -> bpy.types.Object:
    """Sculpted head (~600 tris). hair: 'short' | 'bald' | 'covered' (cap/helmet supplies its own)."""
    hc = Vector(pose.j["head_c"])
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=40, v_segments=30, radius=1.0)
    rx, ry, rz = 0.077, 0.095, 0.102
    hair_faces = []
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z  # unit sphere, +Y = face
        front = max(0.0, y)
        # jaw narrows and chin comes forward below the cheekbones
        if z < -0.30:  # jaw line → chin
            x *= 1.0 - 0.55 * (-z - 0.30) ** 1.2
        if z < 0.0:
            y *= 1.0 - 0.10 * (-z)
            if y > 0:
                y += 0.10 * (-z) * front
        # skull: fuller at the back, flatter temples
        if y < 0:
            y *= 1.06
        if z > 0.45:
            x *= 1.0 - 0.10 * (z - 0.45)
        px, py, pz = x * rx, y * ry, z * rz
        n = Vector((x, y, z)).normalized()
        bump = 0.0
        if not faceless:
            # brow ridge
            bump += 0.0075 * math.exp(-((z - 0.30) / 0.09) ** 2) * math.exp(-(x / 0.55) ** 2) * front ** 2
            # eye sockets
            for ex in (-0.36, 0.36):
                bump -= 0.014 * math.exp(-(((x - ex) / 0.19) ** 2 + ((z - 0.16) / 0.13) ** 2)) * front ** 3
                bump += 0.004 * math.exp(-(((x - ex) / 0.09) ** 2 + ((z - 0.15) / 0.07) ** 2)) * front ** 3  # eyeball
            # nose: bridge to tip, with a little width at the nostrils
            nose_z = -0.05
            bump += 0.024 * math.exp(-((x / 0.11) ** 2 + ((z - nose_z) / 0.19) ** 2)) * front ** 6
            bump += 0.008 * math.exp(-((abs(x) - 0.13) / 0.07) ** 2 - ((z + 0.17) / 0.06) ** 2) * front ** 4
            # cheekbones
            for cx in (-0.55, 0.55):
                bump += 0.005 * math.exp(-(((x - cx) / 0.2) ** 2 + ((z - 0.0) / 0.15) ** 2)) * front
            # lips and mouth line
            bump += 0.0045 * math.exp(-((x / 0.25) ** 2 + ((z + 0.38) / 0.06) ** 2)) * front ** 4
            bump -= 0.0025 * math.exp(-((x / 0.28) ** 2 + ((z + 0.45) / 0.02) ** 2)) * front ** 4
        else:
            # featureless: smooth, slightly sunken where the eyes should be
            bump -= 0.004 * math.exp(-((x / 0.6) ** 2 + ((z - 0.15) / 0.15) ** 2)) * front ** 3
        # ears
        for sx in (-1.0, 1.0):
            bump += 0.013 * math.exp(-(((x - sx) / 0.10) ** 2 + ((z - 0.05) / 0.22) ** 2 + ((y + 0.08) / 0.2) ** 2))
        v.co = Vector((px, py, pz)) + n * bump
    bm.normal_update()
    uv = bm.loops.layers.uv.verify()
    hairline_front = 0.42
    for f in bm.faces:
        c = f.calc_center_median()
        nx, ny, nz = c.x / rx, c.y / ry, c.z / rz
        is_hair = hair == "short" and (nz > hairline_front - 0.40 * max(0.0, -ny) - 0.25 * (1.0 - abs(ny))) and not (abs(nx) > 0.80 and -0.05 < nz < 0.30 and ny > -0.4)
        sw = hair_idx if is_hair else skin_idx
        if is_hair:
            hair_faces.append(f)
        u0, v0, u1, v1 = swatch_uv(sw, 4, 4)
        cu, cv = (u0 + u1) * 0.5, (v0 + v1) * 0.5
        for li, loop in enumerate(f.loops):
            loop[uv].uv = (cu + (u1 - u0) * 0.3 * (nx * 0.5), cv + (v1 - v0) * 0.3 * (nz * 0.5))
    # hair volume: push hair-cap verts outwards a few millimetres
    hv = {v for f in hair_faces for v in f.verts}
    for v in hv:
        v.co += v.normal * 0.0075
    # pose the head on the neck
    from mathutils import Matrix
    xf = Matrix.Translation(hc) @ Matrix.Rotation(tilt_x, 4, "X")
    bmesh.ops.transform(bm, matrix=xf, verts=bm.verts)
    me = bpy.data.meshes.new(f"{name}_HeadMesh")
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(mat)
    obj = bpy.data.objects.new(f"{name}_HeadSlot" if faceless else f"{name}_Head", me)
    link_to_collection(obj, col)
    dec = obj.modifiers.new("Decimate", "DECIMATE")
    me.calc_loop_triangles()
    dec.ratio = min(1.0, HEAD_TRIS / max(len(me.loop_triangles), 1))
    deps = bpy.context.evaluated_depsgraph_get()
    new_me = bpy.data.meshes.new_from_object(obj.evaluated_get(deps))
    obj.modifiers.remove(dec)
    obj.data = new_me
    bpy.data.meshes.remove(me)
    new_me.name = f"{name}_HeadMesh"
    for p in new_me.polygons:
        p.use_smooth = True
    vg = obj.vertex_groups.new(name="head")
    vg.add(list(range(len(obj.data.vertices))), 1.0, "REPLACE")
    return obj


def bind(mesh_obj: bpy.types.Object, arm_obj: bpy.types.Object) -> None:
    mesh_obj.parent = arm_obj
    mod = mesh_obj.modifiers.new(name="Armature", type="ARMATURE")
    mod.object = arm_obj


# --- Generic skinned creature (used for the stray dog) ------------------------------------

def build_skin_creature(name: str, col: bpy.types.Collection, joints: dict[str, tuple[float, float, float]],
                        segments: list[tuple[str, str, str, str]], radii: dict[str, float],
                        region_scale: dict[str, tuple[float, float, float]], region_swatch: dict[str, int],
                        bone_parent: dict[str, str | None], mat: bpy.types.Material, target_tris: int = 1400) -> bpy.types.Object:
    """Skin-modifier mesh from a joint graph; segments = (joint_a, joint_b, region, bone)."""
    names = list(joints.keys())
    idx = {n: i for i, n in enumerate(names)}
    me = bpy.data.meshes.new(f"{name}_SkinGraph")
    me.from_pydata([joints[n] for n in names], [(idx[a], idx[b]) for a, b, _r, _b in segments], [])
    graph = bpy.data.objects.new(f"{name}_SkinGraph", me)
    col.objects.link(graph)
    skin = graph.modifiers.new("Skin", "SKIN")
    skin.branch_smoothing = 0.6
    for n, i in idx.items():
        r = radii.get(n, 0.03)
        me.skin_vertices[0].data[i].radius = (r, r)
    me.skin_vertices[0].data[0].use_root = True
    graph.modifiers.new("Sub", "SUBSURF").levels = 1
    deps = bpy.context.evaluated_depsgraph_get()
    out_me = bpy.data.meshes.new_from_object(graph.evaluated_get(deps))
    bpy.data.objects.remove(graph, do_unlink=True)
    bpy.data.meshes.remove(me)
    segs = [(Vector(joints[a]), Vector(joints[b]), region, bone, radii.get(a, 0.03), radii.get(b, 0.03)) for a, b, region, bone in segments]

    def nearest(co: Vector):
        best = None
        for a, b, region, bone, ra, rb in segs:
            p, t = intersect_point_line(co, a, b)
            t = max(0.0, min(1.0, t))
            p = a.lerp(b, t)
            d = (co - p).length / max(ra + (rb - ra) * t, 0.008)
            if best is None or d < best[0]:
                best = (d, p, region, bone)
        return best

    bm = bmesh.new()
    bm.from_mesh(out_me)
    for v in bm.verts:
        _d, p, region, _b = nearest(v.co)
        sx, sy, sz = region_scale.get(region, (1.0, 1.0, 1.0))
        off = v.co - p
        v.co = p + Vector((off.x * sx, off.y * sy, off.z * sz))
    uv = bm.loops.layers.uv.verify()
    for f in bm.faces:
        _d, _p, region, _b = nearest(f.calc_center_median())
        u0, v0, u1, v1 = swatch_uv(region_swatch.get(region, 0), 4, 4)
        for loop in f.loops:
            co = loop.vert.co
            fu = abs(((co.x * 4.0 + co.y * 2.3) % 2.0) - 1.0)
            fv = abs(((co.z * 4.0 + co.y * 1.1) % 2.0) - 1.0)
            loop[uv].uv = (u0 + (u1 - u0) * (0.1 + 0.8 * fu), v0 + (v1 - v0) * (0.1 + 0.8 * fv))
    bm.to_mesh(out_me)
    bm.free()
    out_me.name = f"{name}_Mesh"
    out_me.materials.append(mat)
    for poly in out_me.polygons:
        poly.use_smooth = True
    obj = bpy.data.objects.new(name, out_me)
    link_to_collection(obj, col)
    out_me.calc_loop_triangles()
    if len(out_me.loop_triangles) > target_tris * 1.25:
        dec = obj.modifiers.new("Decimate", "DECIMATE")
        dec.ratio = target_tris / len(out_me.loop_triangles)
        deps = bpy.context.evaluated_depsgraph_get()
        new_me = bpy.data.meshes.new_from_object(obj.evaluated_get(deps))
        obj.modifiers.remove(dec)
        obj.data = new_me
        for poly in new_me.polygons:
            poly.use_smooth = True
    for bname in bone_parent:
        obj.vertex_groups.new(name=bname)
    groups = {g.name: g for g in obj.vertex_groups}
    for v in obj.data.vertices:
        _d, _p, _region, bone = nearest(v.co)
        groups[bone].add([v.index], 1.0, "REPLACE")
    return obj
