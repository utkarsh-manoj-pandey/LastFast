"""Build all 10 character/entity meshes (<= 2,500 / 5,000 tris) and all 15 small props (<= 300 tris each)."""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bmesh
from mathutils import Euler, Matrix, Vector
import bpy

from lf_common import (
    BLEND_DIR,
    TEX_CHR,
    TEX_PROPS,
    add_area_light,
    add_camera,
    add_point_light,
    bm_add_box,
    bm_add_cyl,
    bm_add_sphere,
    bm_add_torus,
    bm_assign_tile_uv,
    export_collection_glb,
    finalize_mesh,
    get_or_create_collection,
    make_pbr_tex_mat,
    make_solid_mat,
    render_preview,
    reset_scene,
    set_world_night,
    swatch_uv,
)


def _add_swatch_box(bm, tile_idx, size, center, rot=(0.0, 0.0, 0.0)):
    verts = bm_add_box(bm, size, center, rot)
    bm_assign_tile_uv(bm, verts, *swatch_uv(tile_idx, 4, 4))
    return verts


def _add_swatch_cyl(bm, tile_idx, r, d, center, rot=(0.0, 0.0, 0.0), segs=10, r_top=None):
    verts = bm_add_cyl(bm, r, d, center, rot, segs=segs, radius_top=r_top)
    bm_assign_tile_uv(bm, verts, *swatch_uv(tile_idx, 4, 4))
    return verts


def _add_swatch_sphere(bm, tile_idx, r, center, scale=(1.0, 1.0, 1.0), segs=10, rings=7):
    verts = bm_add_sphere(bm, r, center, scale=scale, segs=segs, rings=rings)
    bm_assign_tile_uv(bm, verts, *swatch_uv(tile_idx, 4, 4))
    return verts


def _add_swatch_torus(bm, tile_idx, major_r, minor_r, center, rot=(0.0, 0.0, 0.0), major_segs=10, minor_segs=5):
    verts = bm_add_torus(bm, major_r, minor_r, center, rot, major_segs=major_segs, minor_segs=minor_segs)
    bm_assign_tile_uv(bm, verts, *swatch_uv(tile_idx, 4, 4))
    return verts


def _build_human(
    name: str,
    col: bpy.types.Collection,
    chr_mat: bpy.types.Material,
    shirt_idx: int,
    pants_idx: int,
    skin_idx: int,
    seated: bool = False,
    head_tilt_x: float = 0.0,
    faceless_mat: bpy.types.Material | None = None,
    extras_cb=None,
) -> None:
    bm = bmesh.new()
    if seated:
        # Seated commuter silhouette (hips resting on z = 0.48 m bench surface) with rounded joints
        hip_z = 0.50
        _add_swatch_sphere(bm, pants_idx, 0.175, (0.0, 0.02, hip_z + 0.02), scale=(1.08, 0.85, 0.62), segs=10, rings=6)
        for sx in (-0.11, 0.11):
            _add_swatch_cyl(bm, pants_idx, 0.080, 0.36, (sx, 0.20, hip_z + 0.02), (math.pi * 0.5, 0.0, 0.0), segs=10, r_top=0.068)
            _add_swatch_sphere(bm, pants_idx, 0.069, (sx, 0.37, hip_z + 0.01), segs=8, rings=5)
            _add_swatch_cyl(bm, pants_idx, 0.064, 0.40, (sx, 0.38, 0.25), segs=10, r_top=0.052)
            _add_swatch_box(bm, 8, (0.095, 0.22, 0.065), (sx, 0.44, 0.032))
        torso_z = hip_z + 0.34
        _add_swatch_sphere(bm, shirt_idx, 0.19, (0.0, 0.0, torso_z), scale=(1.08, 0.72, 1.48), segs=12, rings=8)
        for sx in (-0.185, 0.185):
            _add_swatch_sphere(bm, shirt_idx, 0.066, (sx, 0.0, torso_z + 0.19), segs=8, rings=6)
            _add_swatch_cyl(bm, shirt_idx, 0.054, 0.28, (sx * 1.07, 0.05, torso_z + 0.06), (0.35, 0.0, sx * -0.35), segs=8)
            _add_swatch_sphere(bm, shirt_idx, 0.048, (sx * 1.0, 0.12, torso_z - 0.07), segs=7, rings=5)
            _add_swatch_cyl(bm, skin_idx, 0.044, 0.24, (sx * 0.85, 0.22, hip_z + 0.16), (1.15, 0.0, sx * 0.2), segs=7)
            _add_swatch_sphere(bm, skin_idx, 0.044, (sx * 0.65, 0.34, hip_z + 0.12), segs=7, rings=5)
        neck_z = torso_z + 0.31
    else:
        # Standing full human (1.72 m tall, feet resting exactly on z = 0) with realistic rounded torso/shoulders/joints
        for sx in (-0.105, 0.105):
            _add_swatch_box(bm, 8, (0.098, 0.23, 0.072), (sx, 0.05, 0.036))
            _add_swatch_sphere(bm, pants_idx, 0.060, (sx, 0.0, 0.09), segs=8, rings=5)
            _add_swatch_cyl(bm, pants_idx, 0.064, 0.38, (sx, 0.0, 0.28), segs=10, r_top=0.076)
            _add_swatch_sphere(bm, pants_idx, 0.076, (sx, 0.0, 0.48), segs=8, rings=5)
            _add_swatch_cyl(bm, pants_idx, 0.078, 0.38, (sx, 0.0, 0.69), segs=10, r_top=0.092)
        _add_swatch_sphere(bm, pants_idx, 0.175, (0.0, 0.0, 0.92), scale=(1.08, 0.72, 0.78), segs=12, rings=7)
        _add_swatch_sphere(bm, shirt_idx, 0.20, (0.0, 0.0, 1.24), scale=(1.08, 0.68, 1.46), segs=12, rings=8)
        for sx in (-0.188, 0.188):
            _add_swatch_sphere(bm, shirt_idx, 0.068, (sx, 0.0, 1.43), segs=9, rings=6)
            _add_swatch_cyl(bm, shirt_idx, 0.056, 0.28, (sx * 1.12, 0.0, 1.29), segs=8, r_top=0.050)
            _add_swatch_sphere(bm, skin_idx, 0.048, (sx * 1.14, 0.0, 1.14), segs=7, rings=5)
            _add_swatch_cyl(bm, skin_idx, 0.044, 0.27, (sx * 1.15, 0.02, 1.00), (0.12, 0.0, 0.0), segs=8)
            _add_swatch_sphere(bm, skin_idx, 0.044, (sx * 1.16, 0.04, 0.85), segs=7, rings=5)
        neck_z = 1.54

    # Neck + Sculpted oval head + hair cap
    _add_swatch_cyl(bm, skin_idx, 0.052, 0.09, (0.0, 0.0, neck_z), segs=8)
    hy = 0.025 if head_tilt_x > 0.0 else 0.0
    hz = neck_z + 0.125
    head_mat = faceless_mat if faceless_mat is not None else chr_mat
    if faceless_mat is None:
        _add_swatch_sphere(bm, skin_idx, 0.108, (0.0, hy, hz), scale=(0.88, 0.98, 1.15), segs=12, rings=8)
        _add_swatch_sphere(bm, 8, 0.112, (0.0, hy - 0.018, hz + 0.042), scale=(0.90, 0.96, 0.72), segs=10, rings=6)
    else:
        bm_f = bmesh.new()
        bm_add_sphere(bm_f, 0.11, (0.0, hy, hz), scale=(0.88, 0.98, 1.16), segs=12, rings=8)
        finalize_mesh(bm_f, f"{name}_HeadSlot", col, head_mat, smooth=True, ao_min=0.45)

    if extras_cb is not None:
        extras_cb(bm, neck_z, torso_z if seated else 1.24)

    finalize_mesh(bm, f"{name}_Body", col, chr_mat, smooth=True, box_uv=False, ao_min=0.48, ao_height_span=1.8)


def build_characters(chr_mat: bpy.types.Material, lantern_emi: bpy.types.Material, faceless_mat: bpy.types.Material) -> list[tuple[str, str]]:
    exports: list[tuple[str, str]] = []

    def reg(name: str) -> bpy.types.Collection:
        exports.append((name, f"chr/{name}.glb"))
        return get_or_create_collection(name)

    # 1-3: Seated commuters (A: office worker, B: maroon sari/sweater, C: slumped sleeper)
    _build_human("PassengerA", reg("chr_passenger_a"), chr_mat, shirt_idx=5, pants_idx=1, skin_idx=6, seated=True,
                 extras_cb=lambda bm, nz, tz: _add_swatch_box(bm, 9, (0.28, 0.12, 0.34), (0.0, 0.24, 0.68)))
    _build_human("PassengerB", reg("chr_passenger_b"), chr_mat, shirt_idx=3, pants_idx=4, skin_idx=7, seated=True)
    _build_human("PassengerSleeper", reg("chr_passenger_sleeper"), chr_mat, shirt_idx=4, pants_idx=2, skin_idx=6, seated=True, head_tilt_x=0.35)

    # 4: The TC (Ticket Checker) — black wool coat, peaked cap, brass buttons, leather satchel, puncher
    def tc_extras(bm, nz, tz):
        _add_swatch_box(bm, 0, (0.42, 0.28, 0.42), (0.0, 0.0, 0.88))  # long coat tails
        for bz in (1.16, 1.26, 1.36):
            _add_swatch_sphere(bm, 10, 0.014, (0.0, 0.19, bz), segs=6, rings=4)
        _add_swatch_cyl(bm, 0, 0.122, 0.07, (0.0, 0.01, nz + 0.24), segs=10)  # peaked cap crown
        _add_swatch_box(bm, 8, (0.19, 0.11, 0.016), (0.0, 0.11, nz + 0.21))  # visor
        _add_swatch_box(bm, 9, (0.10, 0.26, 0.24), (-0.26, 0.02, 0.96))     # satchel
        _add_swatch_box(bm, 10, (0.04, 0.12, 0.05), (0.26, 0.12, 0.86))     # ticket puncher

    _build_human("EntityTC", reg("chr_tc"), chr_mat, shirt_idx=0, pants_idx=0, skin_idx=6, seated=False, extras_cb=tc_extras)

    # 5: Darwaza Wala (hanging door silhouette in dark navy windbreaker)
    _build_human("EntityDarwazaWala", reg("chr_darwaza_wala"), chr_mat, shirt_idx=1, pants_idx=8, skin_idx=7, seated=False)

    # 6: Pheriwala / Hawker (neck-slung wooden tray loaded with clips/boxes)
    def hawker_extras(bm, nz, tz):
        _add_swatch_box(bm, 9, (0.56, 0.34, 0.08), (0.0, 0.28, 1.06))
        for cx in (-0.16, 0.0, 0.16):
            _add_swatch_box(bm, 10, (0.11, 0.18, 0.06), (cx, 0.28, 1.13))

    _build_human("EntityHawker", reg("chr_hawker"), chr_mat, shirt_idx=15, pants_idx=2, skin_idx=7, seated=False, extras_cb=hawker_extras)

    # 7: The Sleeper (separate entity silhouette with smooth head slot for swap!)
    _build_human("EntitySleeper", reg("chr_sleeper"), chr_mat, shirt_idx=2, pants_idx=1, skin_idx=6, seated=True, faceless_mat=faceless_mat)

    # 8: The Trackwalker (rain poncho, yellow safety helmet, swinging glowing oil lantern)
    def tw_extras(bm, nz, tz):
        _add_swatch_cyl(bm, 13, 0.28, 0.65, (0.0, 0.0, 1.08), segs=10, r_top=0.19)  # rain cape
        _add_swatch_sphere(bm, 14, 0.128, (0.0, 0.0, nz + 0.19), scale=(1.0, 1.08, 0.72), segs=10, rings=6)  # helmet
        _add_swatch_cyl(bm, 10, 0.06, 0.16, (0.28, 0.18, 0.72), segs=8)  # lantern cage
    tw_col = reg("chr_trackwalker")
    _build_human("EntityTrackwalker", tw_col, chr_mat, shirt_idx=13, pants_idx=8, skin_idx=7, seated=False, extras_cb=tw_extras)
    bm_lg = bmesh.new()
    bm_add_sphere(bm_lg, 0.045, (0.28, 0.18, 0.72), segs=8, rings=6)
    finalize_mesh(bm_lg, "TrackwalkerLanternGlow", tw_col, lantern_emi, bake_ao=False)

    # 9: Chaiwala (prologue vendor in faded white shirt & khaki lungi)
    _build_human("NPCChaiwala", reg("chr_chaiwala"), chr_mat, shirt_idx=15, pants_idx=2, skin_idx=7, seated=False)

    # 10: The Stray Dog (iconic Indian pariah/Indie sentinel — smooth rounded anatomy, alert ears, curled tail)
    dog_col = reg("chr_dog")
    bm_d = bmesh.new()
    _add_swatch_sphere(bm_d, 11, 0.135, (0.0, 0.15, 0.43), scale=(0.88, 1.25, 0.95), segs=10, rings=7)  # chest
    _add_swatch_cyl(bm_d, 11, 0.122, 0.46, (0.0, -0.04, 0.42), (math.pi * 0.5, 0.0, 0.0), segs=10, r_top=0.115)  # ribcage
    _add_swatch_sphere(bm_d, 11, 0.118, (0.0, -0.24, 0.42), scale=(0.86, 1.05, 0.92), segs=9, rings=6)  # rump
    _add_swatch_cyl(bm_d, 11, 0.082, 0.22, (0.0, 0.27, 0.53), (-0.65, 0.0, 0.0), segs=9)  # neck
    _add_swatch_sphere(bm_d, 11, 0.092, (0.0, 0.37, 0.62), scale=(0.86, 1.15, 0.88), segs=10, rings=7)  # skull
    _add_swatch_cyl(bm_d, 12, 0.045, 0.13, (0.0, 0.49, 0.59), (math.pi * 0.5, 0.0, 0.0), segs=8, r_top=0.026)  # snout
    for ex in (-0.058, 0.058):
        _add_swatch_cyl(bm_d, 12, 0.034, 0.095, (ex, 0.35, 0.72), (0.12, ex * 2.5, 0.0), segs=6, r_top=0.008)  # alert ears
    for lx in (-0.082, 0.082):
        for ly in (-0.21, 0.18):
            _add_swatch_sphere(bm_d, 11, 0.048, (lx, ly, 0.36), segs=7, rings=5)
            _add_swatch_cyl(bm_d, 11, 0.032, 0.34, (lx, ly, 0.19), segs=8, r_top=0.040)
            _add_swatch_sphere(bm_d, 12, 0.036, (lx, ly + 0.02, 0.03), scale=(0.9, 1.3, 0.7), segs=6, rings=5)
    # Curled Indie tail (3 curved segments)
    _add_swatch_cyl(bm_d, 11, 0.024, 0.16, (0.0, -0.34, 0.50), (-0.6, 0.0, 0.0), segs=7, r_top=0.018)
    _add_swatch_cyl(bm_d, 11, 0.018, 0.15, (0.0, -0.37, 0.62), (0.25, 0.0, 0.0), segs=7, r_top=0.012)
    finalize_mesh(bm_d, "GuardianStrayDog", dog_col, chr_mat, smooth=True, box_uv=False, ao_min=0.52, ao_height_span=0.8)

    return exports


def _tile(bm, verts, tile_idx: int) -> None:
    """Maps every face whose verts are all in `verts` into one atlas swatch (works for tris & quads)."""
    uvl = bm.loops.layers.uv.verify()
    u0, v0, u1, v1 = swatch_uv(tile_idx, 4, 4)
    vset = set(verts)
    for f in bm.faces:
        if all(v in vset for v in f.verts):
            n = len(f.loops)
            for i, loop in enumerate(f.loops):
                a = (i / n) * math.tau
                loop[uvl].uv = ((u0 + u1) * 0.5 + math.cos(a) * (u1 - u0) * 0.38, (v0 + v1) * 0.5 + math.sin(a) * (v1 - v0) * 0.38)


def _lathe(bm, tile_idx: int, profile: list[tuple[float, float]], segs: int = 12, center=(0.0, 0.0, 0.0),
           star: tuple[int, float] | None = None, cap_bottom: bool = True, cap_top: bool = True, rot=(0.0, 0.0, 0.0)) -> list:
    """Surface of revolution around Z from (radius, z) pairs, bottom to top. star=(points, depth) flutes it."""
    xf = Matrix.Translation(center) @ Euler(rot, "XYZ").to_matrix().to_4x4()
    rings = []
    for r, z in profile:
        ring = []
        for i in range(segs):
            a = i / segs * math.tau
            rr = r
            if star is not None and i % 2 == 1:
                rr = r * (1.0 - star[1])
            ring.append(bm.verts.new(xf @ Vector((math.cos(a) * rr, math.sin(a) * rr, z))))
        rings.append(ring)
    verts = [v for ring in rings for v in ring]
    for ra, rb in zip(rings[:-1], rings[1:]):
        for i in range(segs):
            j = (i + 1) % segs
            bm.faces.new((ra[i], ra[j], rb[j], rb[i]))
    if cap_bottom and profile[0][0] > 1e-5:
        c = bm.verts.new(xf @ Vector((0.0, 0.0, profile[0][1])))
        verts.append(c)
        for i in range(segs):
            bm.faces.new((rings[0][(i + 1) % segs], rings[0][i], c))
    if cap_top and profile[-1][0] > 1e-5:
        c = bm.verts.new(xf @ Vector((0.0, 0.0, profile[-1][1])))
        verts.append(c)
        for i in range(segs):
            bm.faces.new((rings[-1][i], rings[-1][(i + 1) % segs], c))
    _tile(bm, verts, tile_idx)
    return verts


def _soft_box(bm, tile_idx: int, size, center, bevel: float, segs: int = 2, rot=(0.0, 0.0, 0.0), taper_top: float = 1.0) -> list:
    before = set(bm.verts)
    bm_add_box(bm, size, center, rot, bevel=bevel, segments=segs)
    all_v = [v for v in bm.verts if v not in before]  # bevel replaces the cube's original verts
    if taper_top != 1.0:
        cz = center[2]
        for v in all_v:
            k = (v.co.z - (cz - size[2] * 0.5)) / max(size[2], 1e-4)
            v.co.x = center[0] + (v.co.x - center[0]) * (1.0 + (taper_top - 1.0) * k)
    _tile(bm, all_v, tile_idx)
    return all_v


def _sheet(bm, tile_idx: int, w: float, l: float, thick: float, center, z_fn, nx: int = 4, ny: int = 5) -> list:
    """Thin bent sheet (paper, card) with a real thickness; z_fn(u, v) in metres, u/v in [-0.5, 0.5]."""
    top, bot = [], []
    for j in range(ny + 1):
        rt, rb = [], []
        for i in range(nx + 1):
            u, v = i / nx - 0.5, j / ny - 0.5
            x, y = center[0] + u * w, center[1] + v * l
            z = center[2] + z_fn(u, v)
            rt.append(bm.verts.new((x, y, z + thick)))
            rb.append(bm.verts.new((x, y, z)))
        top.append(rt)
        bot.append(rb)
    for j in range(ny):
        for i in range(nx):
            bm.faces.new((top[j][i], top[j][i + 1], top[j + 1][i + 1], top[j + 1][i]))
            bm.faces.new((bot[j][i], bot[j + 1][i], bot[j + 1][i + 1], bot[j][i + 1]))
    border = [(0, i) for i in range(nx)] + [(j, nx) for j in range(ny)] + [(ny, i) for i in range(nx, 0, -1)] + [(j, 0) for j in range(ny, 0, -1)]
    for k in range(len(border)):
        (j0, i0), (j1, i1) = border[k], border[(k + 1) % len(border)]
        bm.faces.new((bot[j0][i0], bot[j1][i1], top[j1][i1], top[j0][i0]))
    verts = [v for row in top + bot for v in row]
    _tile(bm, verts, tile_idx)
    return verts


def build_props(prop_mat: bpy.types.Material, lantern_emi: bpy.types.Material) -> list[tuple[str, str]]:
    """15 small props modelled from real references, each <= 300 tris (specs §10.3), pivot bottom-centre."""
    exports: list[tuple[str, str]] = []

    def reg(name: str) -> bpy.types.Collection:
        exports.append((name, f"props/{name}.glb"))
        return get_or_create_collection(name)

    def fin(bm, name, col, smooth=True):
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
        return finalize_mesh(bm, name, col, prop_mat, smooth=smooth, box_uv=False, ao_min=0.55, ao_height_span=0.5, ao_res=0.0)

    # 1. "Cutting chai": small fluted glass tumbler, half full
    bm = bmesh.new()
    # the atlas is opaque, so the tea shows through as the colour of the lower glass, like a real tumbler
    _lathe(bm, 1, [(0.022, 0.0), (0.024, 0.006), (0.0265, 0.045), (0.0283, 0.064)], 16, star=(8, 0.06), cap_top=False)
    _lathe(bm, 2, [(0.0283, 0.064), (0.0305, 0.088), (0.0285, 0.088), (0.0272, 0.066)], 16, star=(8, 0.06), cap_bottom=False, cap_top=False)
    _lathe(bm, 1, [(0.0272, 0.060), (0.0, 0.061)], 12, cap_bottom=False, cap_top=False)  # tea surface
    fin(bm, "PropChaiGlass", reg("prop_chai_glass"))

    # 2. Dented aluminium chai kettle: bulged body, lid + knob, spout, wire bail handle
    bm = bmesh.new()
    _lathe(bm, 0, [(0.085, 0.0), (0.105, 0.03), (0.112, 0.08), (0.10, 0.14), (0.07, 0.165), (0.072, 0.172)], 12, cap_top=True)
    _lathe(bm, 0, [(0.012, 0.172), (0.014, 0.185), (0.0, 0.192)], 6, cap_bottom=False, cap_top=False)
    _add_swatch_cyl(bm, 0, 0.022, 0.14, (0.12, 0.0, 0.10), (0.0, 0.95, 0.0), segs=6, r_top=0.011)
    _add_swatch_torus(bm, 0, 0.09, 0.0045, (0.0, 0.0, 0.17), (math.pi * 0.5, 0.0, 0.0), major_segs=12, minor_segs=4)
    fin(bm, "PropChaiKettle", reg("prop_chai_kettle"))

    # 3. 1-litre PET water bottle: grip ridges, label band, shoulder, neck ring, orange cap
    bm = bmesh.new()
    prof = [(0.03, 0.0), (0.035, 0.008), (0.036, 0.05), (0.033, 0.06), (0.036, 0.07), (0.033, 0.08), (0.036, 0.09),
            (0.036, 0.15), (0.03, 0.19), (0.016, 0.215), (0.0145, 0.222)]
    _lathe(bm, 2, prof, 12, cap_top=False)
    _lathe(bm, 13, [(0.0165, 0.222), (0.0165, 0.24), (0.0, 0.242)], 12, cap_bottom=True, cap_top=False)
    fin(bm, "PropWaterBottle", reg("prop_water_bottle"))

    # 4. Vada pav on crumpled wax paper: split bun, vada, fried green chilli
    bm = bmesh.new()
    _sheet(bm, 14, 0.15, 0.15, 0.0008, (0.0, 0.0, 0.0), lambda u, v: 0.004 * (math.sin(u * 9.0) * math.cos(v * 7.0) + abs(u) * 2.0), 3, 3)
    _lathe(bm, 3, [(0.044, 0.006), (0.048, 0.014), (0.046, 0.022), (0.0, 0.024)], 10, cap_top=False)
    _lathe(bm, 4, [(0.040, 0.021), (0.043, 0.030), (0.040, 0.040), (0.0, 0.041)], 10, cap_top=False)
    _lathe(bm, 3, [(0.045, 0.038), (0.047, 0.046), (0.038, 0.062), (0.02, 0.070), (0.0, 0.072)], 10, cap_top=False)
    _add_swatch_cyl(bm, 5, 0.0065, 0.06, (0.05, 0.02, 0.012), (0.2, math.pi * 0.5, 0.5), segs=5, r_top=0.003)
    fin(bm, "PropVadaPav", reg("prop_vada_pav"))

    # 5. Power bank: rounded slab, USB ports, LED dots
    bm = bmesh.new()
    _soft_box(bm, 11, (0.072, 0.142, 0.021), (0.0, 0.0, 0.0105), 0.007, 2)
    _add_swatch_box(bm, 7, (0.012, 0.004, 0.006), (0.015, 0.0715, 0.0105))
    _add_swatch_box(bm, 7, (0.009, 0.004, 0.004), (-0.012, 0.0715, 0.0105))
    fin(bm, "PropPowerBank", reg("prop_power_bank"))

    # 6. Smartphone face-down-ish on the seat: rounded body, inset glass, camera island
    bm = bmesh.new()
    _soft_box(bm, 7, (0.074, 0.156, 0.0085), (0.0, 0.0, 0.00425), 0.004, 2)
    _soft_box(bm, 2, (0.069, 0.150, 0.0012), (0.0, 0.0, 0.0088), 0.0006, 1)
    _soft_box(bm, 7, (0.026, 0.03, 0.002), (-0.018, 0.05, -0.0004), 0.003, 1)
    fin(bm, "PropPhone", reg("prop_phone"))

    # 7. Paper ticket, curled from being in a pocket
    bm = bmesh.new()
    _sheet(bm, 6, 0.058, 0.092, 0.0004, (0.0, 0.0, 0.0), lambda u, v: 0.006 * (u * u * 4.0) + 0.003 * max(0.0, v) * v * 4.0, 3, 4)
    fin(bm, "PropTicket", reg("prop_ticket"))

    # 8. Monthly season pass in a maroon rexine folder, slightly open
    bm = bmesh.new()
    _sheet(bm, 10, 0.098, 0.07, 0.0015, (0.0, 0.0, 0.0), lambda u, v: 0.0, 2, 2)
    _sheet(bm, 10, 0.098, 0.07, 0.0015, (0.0, 0.0, 0.0016), lambda u, v: 0.010 * max(0.0, u + 0.5) ** 2, 3, 2)
    _sheet(bm, 6, 0.086, 0.058, 0.0006, (0.0, 0.0, 0.0018), lambda u, v: 0.0, 1, 1)
    fin(bm, "PropSeasonPass", reg("prop_season_pass"))

    # 9. 3-tier stainless-steel dabba with rolled rims, side clamp straps and carry handle
    bm = bmesh.new()
    for ti in range(3):
        z0 = ti * 0.066
        _lathe(bm, 0, [(0.060, z0), (0.064, z0 + 0.004), (0.064, z0 + 0.058), (0.067, z0 + 0.063)], 10, cap_bottom=(ti == 0), cap_top=False)
    _lathe(bm, 0, [(0.066, 0.198), (0.05, 0.205), (0.0, 0.208)], 10, cap_bottom=False, cap_top=False)
    for sx in (-1.0, 1.0):
        _add_swatch_box(bm, 0, (0.006, 0.018, 0.215), (sx * 0.069, 0.0, 0.11))
    _add_swatch_torus(bm, 0, 0.069, 0.0045, (0.0, 0.0, 0.22), (math.pi * 0.5, 0.0, 0.0), major_segs=8, minor_segs=3)
    fin(bm, "PropTiffinBox", reg("prop_tiffin_box"))

    # 10. Motorman's brass cab key (bow, shank, bit) — unchanged design, softer edges
    bm = bmesh.new()
    _add_swatch_torus(bm, 8, 0.024, 0.006, (0.0, -0.04, 0.012), major_segs=10, minor_segs=5)
    _soft_box(bm, 8, (0.012, 0.09, 0.009), (0.0, 0.025, 0.012), 0.002, 1)
    _soft_box(bm, 8, (0.032, 0.022, 0.009), (0.016, 0.056, 0.012), 0.002, 1)
    fin(bm, "PropCabKey", reg("prop_cab_key"))

    # 11. Hurricane lantern: fount, guard wires, cap, bail
    lc = reg("prop_lantern")
    bm = bmesh.new()
    _lathe(bm, 8, [(0.07, 0.0), (0.078, 0.02), (0.07, 0.05), (0.05, 0.06)], 10, cap_top=True)
    _lathe(bm, 8, [(0.05, 0.215), (0.066, 0.225), (0.05, 0.25), (0.0, 0.27)], 10, cap_top=False)
    for k in range(4):
        a = k * math.pi * 0.5 + math.pi * 0.25
        _add_swatch_cyl(bm, 8, 0.0035, 0.16, (math.cos(a) * 0.062, math.sin(a) * 0.062, 0.138), segs=4)
    _add_swatch_torus(bm, 8, 0.075, 0.003, (0.0, 0.0, 0.25), (math.pi * 0.5, 0.0, 0.0), major_segs=10, minor_segs=3)
    fin(bm, "PropLanternFrame", lc)
    bm_g = bmesh.new()
    _lathe(bm_g, 15, [(0.032, 0.06), (0.051, 0.12), (0.034, 0.215)], 8)
    finalize_mesh(bm_g, "PropLanternGlass", lc, lantern_emi, smooth=True, box_uv=False, bake_ao=False)

    # 12. Commuter backpack: soft padded body, front pocket, top grab loop, shoulder straps
    bm = bmesh.new()
    _soft_box(bm, 9, (0.29, 0.15, 0.42), (0.0, 0.0, 0.21), 0.045, 2, taper_top=0.85)
    _soft_box(bm, 9, (0.22, 0.06, 0.17), (0.0, 0.085, 0.13), 0.025, 1)
    _add_swatch_torus(bm, 7, 0.03, 0.006, (0.0, -0.02, 0.425), (math.pi * 0.5, 0.0, 0.0), major_segs=6, minor_segs=3)
    for sx in (-0.08, 0.08):
        _soft_box(bm, 7, (0.05, 0.02, 0.34), (sx, -0.085, 0.21), 0.006, 1)
    fin(bm, "PropBackpack", reg("prop_backpack"))

    # 13. Folded wet umbrella: pleated canopy, tie strap, ferrule, J handle
    bm = bmesh.new()
    _lathe(bm, 7, [(0.014, 0.10), (0.036, 0.16), (0.042, 0.30), (0.03, 0.46), (0.008, 0.58)], 12, star=(6, 0.35), cap_bottom=True, cap_top=False)
    _add_swatch_cyl(bm, 7, 0.006, 0.05, (0.0, 0.0, 0.6), segs=5)
    _add_swatch_cyl(bm, 7, 0.0075, 0.1, (0.0, 0.0, 0.05), segs=6)
    _add_swatch_torus(bm, 13, 0.039, 0.004, (0.0, 0.0, 0.30), major_segs=8, minor_segs=3)
    _add_swatch_torus(bm, 7, 0.035, 0.0085, (0.035, 0.0, 0.0), (math.pi * 0.5, 0.0, 0.0), major_segs=8, minor_segs=4)
    fin(bm, "PropUmbrella", reg("prop_umbrella"))

    # 14. Folded newspaper: two leaves with a soft spine fold
    bm = bmesh.new()
    _sheet(bm, 6, 0.27, 0.36, 0.002, (0.0, 0.0, 0.0), lambda u, v: 0.008 * (1.0 - (2.0 * u) ** 2) * 0.4, 4, 4)
    _sheet(bm, 6, 0.27, 0.36, 0.002, (0.004, -0.006, 0.0042), lambda u, v: 0.008 * (1.0 - (2.0 * u) ** 2) * 0.5 + 0.004 * max(0.0, v) ** 2, 4, 4)
    fin(bm, "PropNewspaper", reg("prop_newspaper"))

    # 15. Lost handbag: trapezoid soft leather body, flap, twin handles
    bm = bmesh.new()
    _soft_box(bm, 10, (0.32, 0.12, 0.22), (0.0, 0.0, 0.11), 0.03, 2, taper_top=0.8)
    _soft_box(bm, 10, (0.24, 0.012, 0.10), (0.0, 0.064, 0.16), 0.006, 1)
    for sx in (-0.06, 0.06):
        _add_swatch_torus(bm, 10, 0.07, 0.007, (sx * 0.4, 0.0, 0.22), (math.pi * 0.5, 0.0, math.pi * 0.5 + sx * 2.0), major_segs=10, minor_segs=4)
    fin(bm, "PropLostHandbag", reg("prop_lost_handbag"))

    return exports


def main(render_dir: Path | None = None) -> dict:
    import lf_common
    lf_common.AO_EDGE_RES = 0.6  # props are small; only a few large faces get densified
    scene = reset_scene("LastFast_CharactersAndProps")
    set_world_night(scene, (0.018, 0.028, 0.048), 1.0)
    chr_mat = make_pbr_tex_mat("mat_chr_atlas", TEX_CHR, "tex_chr_atlas", normal_strength=0.8)
    prop_mat = make_pbr_tex_mat("mat_props_atlas", TEX_PROPS, "tex_props_atlas", normal_strength=0.7)
    lantern_emi = make_solid_mat("mat_lantern_flame_emi", (1.0, 0.65, 0.24), roughness=0.1, emission=(1.0, 0.58, 0.18), emission_strength=14.0)
    faceless_mat = make_solid_mat("mat_entity_faceless", (0.22, 0.18, 0.16), roughness=0.92)

    chr_spec = build_characters(chr_mat, lantern_emi, faceless_mat)
    prop_spec = build_props(prop_mat, lantern_emi)

    BLEND_DIR.mkdir(parents=True, exist_ok=True)
    blend_path = BLEND_DIR / "characters_props.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    exports = []
    # chr_*.glb are owned by build_animated_characters.py (rigged, skinned bodies). This file only
    # keeps its static characters for the line-up preview, so exporting them here would overwrite
    # the animated versions.
    for col_name, rel_path in prop_spec:
        exports.append(export_collection_glb(col_name, rel_path))

    previews = []
    if render_dir is not None:
        # Line up characters cleanly for visual inspection
        orig = {}
        orig_rot = {}
        lineup = ["chr_tc", "chr_darwaza_wala", "chr_hawker", "chr_trackwalker", "chr_chaiwala", "chr_dog", "chr_passenger_a"]
        for i, cname in enumerate(lineup):
            c = bpy.data.collections[cname]
            dx = (i - 3.0) * 1.15
            for o in c.objects:
                orig[o.name] = o.location.copy()
                orig_rot[o.name] = o.rotation_euler.copy()
                o.location.x += dx
                o.rotation_euler.z += math.pi  # face toward camera!
        for cname, _ in chr_spec + prop_spec:
            bpy.data.collections[cname].hide_render = cname not in lineup

        stage = get_or_create_collection("_preview_stage")
        bm_g = bmesh.new()
        bm_add_box(bm_g, (12.0, 6.0, 0.1), (0.0, 0.0, -0.05))
        finalize_mesh(bm_g, "FloorStage", stage, make_solid_mat("mat_stage", (0.09, 0.10, 0.12), roughness=0.55), ao_min=0.8)
        add_area_light("KeyLight", stage, (-2.5, -4.5, 4.2), (0.85, 0.0, -0.5), 460.0, (0.95, 0.90, 0.82), 2.5, 1.5)
        add_point_light("RimLight", stage, (4.0, 3.0, 3.0), 340.0, (0.55, 0.82, 1.0), 0.5)
        cam = add_camera("CamLineup", stage, (0.0, -8.4, 1.75), (0.0, 0.0, 0.92), lens_mm=30.0)
        previews.append(render_preview(scene, cam, render_dir / "characters_lineup.png", 960, 540, 24))

        # Restore origins and visibility
        for o_name, oloc in orig.items():
            bpy.data.objects[o_name].location = oloc
            bpy.data.objects[o_name].rotation_euler = orig_rot[o_name]
        for cname, _ in chr_spec + prop_spec:
            bpy.data.collections[cname].hide_render = False
        bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    return {"blend": str(blend_path), "exports": exports, "previews": previews}


if __name__ == "__main__":
    pdir = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    print(main(pdir))
