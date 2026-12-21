"""Build RIGGED & ANIMATED characters/entities (idle, walk, sit, turn_head, act @ 24 fps) per specs.md §10.5."""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bmesh
import bpy
from mathutils import Euler, Vector

import lf_anim as A
import lf_human as H
import lf_makehuman as M
from lf_common import (
    BLEND_DIR,
    MODELS_DIR,
    ROOT,
    TEX_CHR,
    bm_add_box,
    bm_add_cyl,
    bm_add_sphere,
    bm_assign_tile_uv,
    get_or_create_collection,
    link_to_collection,
    make_pbr_tex_mat,
    make_solid_mat,
    reset_scene,
    set_world_night,
    swatch_uv,
)

FPS = 24


def _tag_verts(bm: bmesh.types.BMesh, vlist: list, bone_idx: int, group_layer, tile_idx: int) -> None:
    vset = set(vlist)
    bm_assign_tile_uv(bm, vlist, *swatch_uv(tile_idx, 4, 4))
    for v in vset:
        v[group_layer][bone_idx] = 1.0


def _b_box(bm, gl, bidx, tidx, size, center, rot=(0.0, 0.0, 0.0)):
    vs = bm_add_box(bm, size, center, rot)
    _tag_verts(bm, vs, bidx, gl, tidx)


def _b_cyl(bm, gl, bidx, tidx, r, d, center, rot=(0.0, 0.0, 0.0), segs=10, r_top=None):
    vs = bm_add_cyl(bm, r, d, center, rot, segs=segs, radius_top=r_top)
    _tag_verts(bm, vs, bidx, gl, tidx)


def _b_sph(bm, gl, bidx, tidx, r, center, scale=(1.0, 1.0, 1.0), segs=10, rings=7):
    vs = bm_add_sphere(bm, r, center, scale=scale, segs=segs, rings=rings)
    _tag_verts(bm, vs, bidx, gl, tidx)


def _bind_to_armature(mesh_obj, arm_obj, bone_names: list[str]) -> None:
    mesh_obj.parent = arm_obj
    mod = mesh_obj.modifiers.new(name="Armature", type="ARMATURE")
    mod.object = arm_obj


def _build_rigged_human(
    name: str,
    col_name: str,
    chr_mat: bpy.types.Material,
    shirt_idx: int,
    pants_idx: int,
    skin_idx: int,
    role: str,
    seated: bool = False,
    head_tilt_x: float = 0.0,
    faceless_mat: bpy.types.Material | None = None,
    lantern_emi: bpy.types.Material | None = None,
    kurta: bool = False,
    long_sleeves: bool = True,
    girth: float = 1.0,
    height: float = 1.68,
    hair: str = "short",
) -> dict:
    """Continuous skinned body (lf_human) + sculpted head + role gear, all on the shared rig."""
    col = get_or_create_collection(col_name)
    pose = H.seated_pose() if seated else H.standing_pose(height, girth)
    arm = H.create_armature(f"Rig_{name}", col, pose)
    outfit = H.Outfit(shirt_idx, pants_idx, skin_idx, long_sleeves=long_sleeves, kurta=kurta, girth=girth)
    body = H.build_body(name, col, pose, outfit, chr_mat)
    H.bind(body, arm)
    head = H.build_head(name, col, pose, skin_idx, 8, faceless_mat if faceless_mat is not None else chr_mat,
                        hair=hair, tilt_x=head_tilt_x, faceless=faceless_mat is not None)
    H.bind(head, arm)

    _add_role_gear(col, arm, pose, role, seated, chr_mat, lantern_emi)

    A.add_human_actions(arm, role, seated)
    return _export_rigged_col(col, f"chr/{col_name}.glb")


def _add_role_gear(col, arm, pose, role: str, seated: bool, chr_mat, lantern_emi=None, realistic: bool = False) -> None:
    """Rigid role props (one bone each). `realistic`: the MakeHuman outfit already supplies the
    coat, buttons and poncho-like layers, so only hand-held items, caps and helmets are added."""
    name = arm.name.removeprefix("Rig_")
    bone_names = [b for b, _p in H.BONES]
    B = {n: i for i, n in enumerate(bone_names)}
    bm = bmesh.new()
    gl = bm.verts.layers.deform.verify()
    J = pose.j
    neck_z = J["neck_top"][2]
    head_c = J["head_c"]
    if role == "passenger_a":
        # leather office satchel on the lap
        _b_box(bm, gl, B["hips"], 9, (0.30, 0.10, 0.24), (0.0, J["knee_l"][1] * 0.55, J["hip_l"][2] + 0.19) if seated else (0.24, 0.02, 0.98))
    elif role == "tc":
        # wool coat skirt, peaked cap with visor, brass buttons, ticket bag, punch in the right hand
        if not realistic:
            _b_cyl(bm, gl, B["hips"], 0, 0.205, 0.40, (0.0, 0.0, 0.86), (0, 0, 0), 14, 0.175)
            for bz in (1.13, 1.23, 1.33):
                _b_sph(bm, gl, B["spine"], 10, 0.011, (0.0, 0.122, bz), (1, 1, 1), 6, 4)
        _b_cyl(bm, gl, B["head"], 0, 0.098, 0.065, (0.0, head_c[1] - 0.005, head_c[2] + 0.085), (0, 0, 0), 14, 0.108)
        _b_box(bm, gl, B["head"], 8, (0.17, 0.075, 0.012), (0.0, head_c[1] + 0.10, head_c[2] + 0.06), (0.25, 0, 0))
        _b_box(bm, gl, B["hips"], 9, (0.08, 0.24, 0.22), (-0.22, 0.02, 0.92))
        _b_box(bm, gl, B["forearm_r"], 10, (0.03, 0.10, 0.04), tuple(J["hand_r"]))
    elif role == "hawker":
        # wooden tray of hair-clips & combs held at the belly
        _b_box(bm, gl, B["spine"], 12, (0.50, 0.30, 0.035), (0.0, 0.26, 1.02))
        for cx in (-0.15, 0.0, 0.15):
            _b_box(bm, gl, B["spine"], 13, (0.11, 0.16, 0.03), (cx, 0.26, 1.05))
        _b_cyl(bm, gl, B["spine"], 9, 0.008, 0.62, (0.0, 0.10, 1.30), (0.55, 0.0, 0.0), 5)
    elif role == "trackwalker":
        # rain poncho, safety helmet, hurricane lantern in the right hand
        if not realistic:
            _b_cyl(bm, gl, B["spine"], 13, 0.30, 0.72, (0.0, 0.0, 1.08), (0, 0, 0), 14, 0.14)
        _b_sph(bm, gl, B["head"], 14, 0.118, (head_c[0], head_c[1], head_c[2] + 0.05), (1.0, 1.1, 0.70), 14, 8)
        _b_cyl(bm, gl, B["head"], 14, 0.135, 0.01, (head_c[0], head_c[1] + 0.01, head_c[2] + 0.02), (0, 0, 0), 16)
        hx, hy, hz = J["hand_r"]
        _b_cyl(bm, gl, B["forearm_r"], 8, 0.055, 0.02, (hx, hy, hz - 0.10), (0, 0, 0), 10)
        _b_cyl(bm, gl, B["forearm_r"], 10, 0.05, 0.02, (hx, hy, hz - 0.25), (0, 0, 0), 10)
        for ang in range(4):
            a = ang * math.pi * 0.5 + 0.4
            _b_cyl(bm, gl, B["forearm_r"], 8, 0.004, 0.15, (hx + math.cos(a) * 0.045, hy + math.sin(a) * 0.045, hz - 0.175), (0, 0, 0), 4)
        if lantern_emi is not None:
            bm_lg = bmesh.new()
            bm_add_sphere(bm_lg, 0.04, (hx, hy, hz - 0.175), (1, 1, 1.3), 10, 8)
            mesh_lg = bpy.data.meshes.new("TrackwalkerLanternGlow")
            bm_lg.to_mesh(mesh_lg)
            bm_lg.free()
            mesh_lg.materials.append(lantern_emi)
            obj_lg = bpy.data.objects.new("TrackwalkerLanternGlow", mesh_lg)
            link_to_collection(obj_lg, col)
            vg = obj_lg.vertex_groups.new(name="forearm_r")
            vg.add(list(range(len(mesh_lg.vertices))), 1.0, "REPLACE")
            H.bind(obj_lg, arm)
    elif role == "chaiwala":
        # aluminium kettle in the right hand
        hx, hy, hz = J["hand_r"]
        _b_cyl(bm, gl, B["forearm_r"], 15, 0.075, 0.16, (hx, hy + 0.02, hz - 0.13), (0, 0, 0), 12, 0.06)
        _b_cyl(bm, gl, B["forearm_r"], 15, 0.012, 0.12, (hx, hy + 0.10, hz - 0.10), (0.9, 0, 0), 6, 0.008)

    if len(bm.verts) > 0:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        mesh = bpy.data.meshes.new(f"{name}_Gear")
        bm.to_mesh(mesh)
        mesh.materials.append(chr_mat)
        for poly in mesh.polygons:
            poly.use_smooth = True
        gear = bpy.data.objects.new(f"{name}_Gear", mesh)
        link_to_collection(gear, col)
        for bname in bone_names:
            gear.vertex_groups.new(name=bname)
        H.bind(gear, arm)
    bm.free()



def _build_mh_human(name: str, col_name: str, look, role: str, seated: bool, chr_mat, lantern_emi=None) -> dict:
    """Realistic CC0 MakeHuman body (lf_makehuman) on the shared rig, plus role gear and clips."""
    col = get_or_create_collection(col_name)
    body, pose, _tris = M.build_character(name, col, look, seated)
    arm = H.create_armature(f"Rig_{name}", col, pose)
    H.bind(body, arm)
    _add_role_gear(col, arm, pose, role, seated, chr_mat, lantern_emi, realistic=True)
    A.add_human_actions(arm, role, seated)
    return _export_rigged_col(col, f"chr/{col_name}.glb")


def _build_rigged_dog(chr_mat: bpy.types.Material) -> dict:
    col = get_or_create_collection("chr_dog")
    bone_names = ["root", "body", "head", "tail", "leg_fl", "leg_fr", "leg_bl", "leg_br"]
    B = {n: i for i, n in enumerate(bone_names)}

    arm_data = bpy.data.armatures.new("Rig_DogData")
    arm = bpy.data.objects.new("Rig_GuardianDog", arm_data)
    link_to_collection(arm, col)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones
    b_root = eb.new("root"); b_root.head = (0, 0, 0); b_root.tail = (0, 0.2, 0)
    b_body = eb.new("body"); b_body.head = (0, -0.1, 0.42); b_body.tail = (0, 0.22, 0.44); b_body.parent = b_root
    b_head = eb.new("head"); b_head.head = (0, 0.26, 0.52); b_head.tail = (0, 0.44, 0.63); b_head.parent = b_body
    b_tail = eb.new("tail"); b_tail.head = (0, -0.28, 0.46); b_tail.tail = (0, -0.37, 0.66); b_tail.parent = b_body
    for bn, lx, ly in (("leg_fl", -0.082, 0.18), ("leg_fr", 0.082, 0.18), ("leg_bl", -0.082, -0.21), ("leg_br", 0.082, -0.21)):
        bl = eb.new(bn); bl.head = (lx, ly, 0.36); bl.tail = (lx, ly, 0.02); bl.parent = b_body
    bpy.ops.object.mode_set(mode="OBJECT")

    # Indian pariah dog: deep chest, tucked belly, upright ears, tail curled over the back.
    J = {
        "chest": (0.0, 0.15, 0.47), "belly": (0.0, -0.03, 0.46), "pelvis": (0.0, -0.21, 0.46),
        "neck": (0.0, 0.27, 0.56), "skull": (0.0, 0.355, 0.625), "snout": (0.0, 0.47, 0.595), "nose": (0.0, 0.525, 0.585),
        "ear_l": (-0.045, 0.34, 0.69), "eartip_l": (-0.058, 0.335, 0.765), "ear_r": (0.045, 0.34, 0.69), "eartip_r": (0.058, 0.335, 0.765),
        "tail0": (0.0, -0.29, 0.49), "tail1": (0.0, -0.36, 0.57), "tail2": (0.0, -0.36, 0.66), "tail3": (0.0, -0.31, 0.69),
    }
    legs = {"fl": (-0.068, 0.17, "front"), "fr": (0.068, 0.17, "front"), "bl": (-0.07, -0.21, "back"), "br": (0.07, -0.21, "back")}
    segs = [("chest", "belly", "body", "body"), ("belly", "pelvis", "body", "body"), ("chest", "neck", "neck", "head"),
            ("neck", "skull", "head", "head"), ("skull", "snout", "muzzle", "head"), ("snout", "nose", "muzzle", "head"),
            ("skull", "ear_l", "ear", "head"), ("ear_l", "eartip_l", "ear", "head"), ("skull", "ear_r", "ear", "head"), ("ear_r", "eartip_r", "ear", "head"),
            ("pelvis", "tail0", "tail", "tail"), ("tail0", "tail1", "tail", "tail"), ("tail1", "tail2", "tail", "tail"), ("tail2", "tail3", "tail", "tail")]
    R = {"chest": 0.105, "belly": 0.085, "pelvis": 0.08, "neck": 0.06, "skull": 0.068, "snout": 0.036, "nose": 0.022,
         "ear_l": 0.022, "eartip_l": 0.006, "ear_r": 0.022, "eartip_r": 0.006, "tail0": 0.022, "tail1": 0.018, "tail2": 0.014, "tail3": 0.008}
    for key, (lx, ly, kind) in legs.items():
        top = "chest" if kind == "front" else "pelvis"
        if kind == "front":
            pts = [(lx, ly, 0.40), (lx * 1.08, ly - 0.03, 0.26), (lx * 1.1, ly + 0.0, 0.09), (lx * 1.1, ly + 0.035, 0.02)]
            rr = [0.045, 0.028, 0.019, 0.024]
        else:
            pts = [(lx, ly, 0.42), (lx * 1.08, ly + 0.07, 0.28), (lx * 1.1, ly - 0.06, 0.13), (lx * 1.1, ly - 0.03, 0.02)]
            rr = [0.055, 0.032, 0.019, 0.023]
        names = [f"{key}_{i}" for i in range(4)]
        for n, pt, r in zip(names, pts, rr):
            J[n] = pt
            R[n] = r
        segs.append((top, names[0], "body", "body"))
        for a, b in zip(names[:-1], names[1:]):
            segs.append((a, b, "paw" if b.endswith("_3") else "leg", f"leg_{key}"))
    mesh_obj = H.build_skin_creature(
        "GuardianStrayDog", col, J, segs, R,
        {"body": (0.72, 1.0, 1.0), "neck": (0.85, 1.0, 1.0), "head": (0.92, 1.0, 0.95), "muzzle": (0.95, 1.0, 0.85), "ear": (0.45, 1.0, 1.0)},
        {"body": 11, "neck": 11, "head": 11, "muzzle": 12, "ear": 12, "tail": 11, "leg": 11, "paw": 12},
        {b: None for b in bone_names}, chr_mat, 1400)
    _bind_to_armature(mesh_obj, arm, bone_names)

    A.add_dog_actions(arm)

    return _export_rigged_col(col, "chr/chr_dog.glb")


def _export_rigged_col(col: bpy.types.Collection, rel_out: str) -> dict:
    out_path = MODELS_DIR / rel_out
    out_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    tris = 0
    for o in col.all_objects:
        o.select_set(True)
        if o.type == "MESH":
            o.data.calc_loop_triangles()
            tris += len(o.data.loop_triangles)
    bpy.context.view_layer.objects.active = [o for o in col.all_objects if o.type == "ARMATURE"][0]
    bpy.ops.export_scene.gltf(
        filepath=str(out_path),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=False,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        export_skins=True,
        export_animations=True,
        export_animation_mode="NLA_TRACKS",
        export_nla_strips=True,
        # keep constant channels: every clip must key every bone or Godot crossfades leave
        # bones stuck in the previous clip's pose (lf_anim keys all bones for this reason)
        export_optimize_animation_size=False,
        export_force_sampling=True,
    )
    return {
        "file": str(out_path.relative_to(ROOT)),
        "tris": tris,
        "size_kb": round(out_path.stat().st_size / 1024.0, 1),
    }


# Skin textures (CC0 MakeHuman): "darkskinned" = deep brown; tints are linear multipliers that
# move them toward the range of Mumbai skin tones. Hair textures are tinted to near-black.
_SKIN_DARK_M = "skins/young_african_male/young_darkskinned_male_diffuse.png"
_SKIN_MID_M = "skins/middleage_african_male/middleage_darkskinned_male_diffuse.png"
_SKIN_OLD_M = "skins/old_african_male/old_darkskinned_male_diffuse.png"
_SKIN_LIGHT_F = "skins/young_caucasian_female/young_lightskinned_female_diffuse.png"
_SKIN_LIGHT_M = "skins/young_caucasian_male/young_lightskinned_male_diffuse.png"
_BLACK_HAIR = (0.10, 0.085, 0.075)
_GREY_HAIR = (0.55, 0.53, 0.52)
_WARM_BROWN = (0.62, 0.42, 0.30)   # on light skin textures → wheatish brown


def _cast() -> list:
    """(name, collection/glb, role, seated, Look). Names, glb files and roles are runtime contracts."""
    B, L = M.Body, M.Look
    return [
        ("PassengerA", "chr_passenger_a", "passenger_a", True, L(
            B(male=1.0, age_years=31, weight=0.5, muscle=0.5, african=0.35, asian=0.15, caucasian=0.5),
            _SKIN_LIGHT_M, ["clothes/male_casualsuit01", "clothes/shoes04"], "hair/short02",
            skin_tint=_WARM_BROWN, hair_tint=_BLACK_HAIR)),
        ("PassengerB", "chr_passenger_b", "passenger_b", True, L(
            B(male=1.0, age_years=52, weight=0.78, muscle=0.4, african=0.4, asian=0.1, caucasian=0.5),
            _SKIN_MID_M, ["clothes/male_casualsuit06", "clothes/shoes01"], "hair/short04",
            skin_tint=(1.18, 1.02, 0.9), hair_tint=_GREY_HAIR, cloth_tints={"clothes/male_casualsuit06": (0.92, 0.88, 0.80)})),
        ("PassengerSleeper", "chr_passenger_sleeper", "passenger_sleeper", True, L(
            B(male=0.0, age_years=27, weight=0.45, african=0.3, asian=0.2, caucasian=0.5),
            _SKIN_LIGHT_F, ["clothes/female_elegantsuit01", "clothes/shoes04"], "hair/braid01",
            skin_tint=_WARM_BROWN, hair_tint=_BLACK_HAIR, eyebrows="eyebrows/eyebrow010")),
        ("PassengerStanding", "chr_passenger_standing", "passenger_standing", False, L(
            B(male=1.0, age_years=38, weight=0.55, muscle=0.5, height=0.55, african=0.4, asian=0.15, caucasian=0.45),
            _SKIN_MID_M, ["clothes/male_casualsuit01", "clothes/shoes01"], "hair/short01",
            skin_tint=(1.1, 0.96, 0.86), hair_tint=_BLACK_HAIR,
            cloth_tints={"clothes/male_casualsuit01": (0.62, 0.70, 0.82)})),
        ("EntityTC", "chr_tc", "tc", False, L(
            B(male=1.0, age_years=48, weight=0.6, muscle=0.55, height=0.6, african=0.4, asian=0.1, caucasian=0.5),
            _SKIN_MID_M, ["clothes/male_elegantsuit01", "clothes/shoes04"], "hair/short04",
            skin_tint=(1.12, 0.98, 0.88), hair_tint=_BLACK_HAIR,
            cloth_tints={"clothes/male_elegantsuit01": (0.55, 0.55, 0.58)})),
        ("EntityDarwazaWala", "chr_darwaza_wala", "darwaza", False, L(
            B(male=1.0, age_years=23, weight=0.42, muscle=0.62, height=0.65, african=0.4, asian=0.15, caucasian=0.45),
            _SKIN_DARK_M, ["clothes/male_casualsuit05", "clothes/shoes04"], "hair/short01",
            skin_tint=(1.25, 1.06, 0.92), hair_tint=_BLACK_HAIR)),
        ("EntityHawker", "chr_hawker", "hawker", False, L(
            B(male=1.0, age_years=44, weight=0.3, muscle=0.45, height=0.38, african=0.45, asian=0.15, caucasian=0.4),
            _SKIN_MID_M, ["clothes/male_casualsuit03", "clothes/shoes01"], "hair/short03",
            skin_tint=(1.05, 0.92, 0.82), hair_tint=_BLACK_HAIR)),
        ("EntitySleeper", "chr_sleeper", "sleeper", True, L(
            B(male=1.0, age_years=30, weight=0.5, african=0.35, asian=0.15, caucasian=0.5),
            _SKIN_LIGHT_M, ["clothes/male_casualsuit01", "clothes/shoes04"], "hair/short02",
            skin_tint=(0.52, 0.42, 0.36), hair_tint=_BLACK_HAIR, faceless=True,
            cloth_tints={"clothes/male_casualsuit01": (0.55, 0.55, 0.58)})),
        ("EntityTrackwalker", "chr_trackwalker", "trackwalker", False, L(
            B(male=1.0, age_years=56, weight=0.4, muscle=0.6, height=0.5, african=0.5, asian=0.1, caucasian=0.4),
            _SKIN_OLD_M, ["clothes/male_worksuit01", "clothes/shoes03"], None,
            skin_tint=(1.1, 0.96, 0.86), hair_tint=_GREY_HAIR)),
        ("NPCChaiwala", "chr_chaiwala", "chaiwala", False, L(
            B(male=1.0, age_years=64, weight=0.68, muscle=0.35, height=0.3, african=0.45, asian=0.1, caucasian=0.45),
            _SKIN_OLD_M, ["clothes/male_casualsuit06", "clothes/shoes01"], None,
            skin_tint=(1.12, 0.98, 0.86), hair_tint=_GREY_HAIR,
            cloth_tints={"clothes/male_casualsuit06": (0.95, 0.9, 0.78)})),
    ]


def main() -> dict:
    scene = reset_scene("LastFast_AnimatedCharacters")
    scene.render.fps = FPS
    set_world_night(scene, (0.018, 0.028, 0.048), 1.0)
    chr_mat = make_pbr_tex_mat("mat_chr_atlas", TEX_CHR, "tex_chr_atlas", normal_strength=0.8)
    lantern_emi = make_solid_mat("mat_lantern_flame_emi", (1.0, 0.65, 0.24), roughness=0.1, emission=(1.0, 0.58, 0.18), emission_strength=14.0)
    faceless_mat = make_solid_mat("mat_entity_faceless", (0.22, 0.18, 0.16), roughness=0.92)

    if M.available():
        exports = [_build_mh_human(n, c, look, role, seated, chr_mat, lantern_emi) for n, c, role, seated, look in _cast()]
    else:  # no MakeHuman cache (run tools/blender/fetch_makehuman.py): stylised skin-modifier bodies
        exports = [
            _build_rigged_human("PassengerA", "chr_passenger_a", chr_mat, 5, 1, 6, "passenger_a", seated=True, long_sleeves=False),
            _build_rigged_human("PassengerB", "chr_passenger_b", chr_mat, 3, 1, 7, "passenger_b", seated=True, girth=1.12),
            _build_rigged_human("PassengerSleeper", "chr_passenger_sleeper", chr_mat, 4, 2, 6, "passenger_sleeper", seated=True, head_tilt_x=0.35, kurta=True),
            _build_rigged_human("PassengerStanding", "chr_passenger_standing", chr_mat, 6, 3, 7, "passenger_standing", seated=False, height=1.70),
            _build_rigged_human("EntityTC", "chr_tc", chr_mat, 0, 0, 6, "tc", seated=False, height=1.74, hair="covered"),
            _build_rigged_human("EntityDarwazaWala", "chr_darwaza_wala", chr_mat, 1, 8, 7, "darwaza", seated=False, height=1.76, long_sleeves=False),
            _build_rigged_human("EntityHawker", "chr_hawker", chr_mat, 15, 2, 7, "hawker", seated=False, height=1.62, long_sleeves=False),
            _build_rigged_human("EntitySleeper", "chr_sleeper", chr_mat, 2, 1, 6, "sleeper", seated=True, faceless_mat=faceless_mat),
            _build_rigged_human("EntityTrackwalker", "chr_trackwalker", chr_mat, 13, 8, 7, "trackwalker", seated=False, lantern_emi=lantern_emi, hair="covered"),
            _build_rigged_human("NPCChaiwala", "chr_chaiwala", chr_mat, 5, 15, 7, "chaiwala", seated=False, height=1.60, girth=1.1, long_sleeves=False, kurta=False, hair="bald"),
        ]
    exports.append(_build_rigged_dog(chr_mat))

    BLEND_DIR.mkdir(parents=True, exist_ok=True)
    blend_path = BLEND_DIR / "characters_animated.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    return {"blend": str(blend_path), "exports": exports}


if __name__ == "__main__":
    print(main())
