"""Build ALL 24 modular station kit pieces from specs.md §10.7 (<= 1,500 tris each, 10m / 0.5m grid)."""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bmesh
import bpy

from lf_common import (
    BLEND_DIR,
    TEX_ENV,
    TEX_PROPS,
    TEX_TRAIN,
    add_area_light,
    add_camera,
    add_point_light,
    bm_add_box,
    bm_add_cyl,
    bm_add_torus,
    export_collection_glb,
    finalize_mesh,
    get_or_create_collection,
    make_pbr_tex_mat,
    make_solid_mat,
    render_preview,
    reset_scene,
    set_world_night,
)


def build_materials() -> dict[str, bpy.types.Material]:
    return {
        "platform": make_pbr_tex_mat("mat_station_platform", TEX_ENV, "tex_station_platform", normal_strength=1.1),
        "slab": make_pbr_tex_mat("mat_platform_slab", TEX_ENV, "tex_platform_slab", normal_strength=1.1),
        "wall": make_pbr_tex_mat("mat_station_wall", TEX_ENV, "tex_station_wall", normal_strength=1.25),
        "roof": make_pbr_tex_mat("mat_corrugated_iron", TEX_ENV, "tex_corrugated_iron", normal_strength=1.45),
        "steel": make_pbr_tex_mat("mat_rusted_steel", TEX_ENV, "tex_rusted_steel", normal_strength=1.25),
        "ballast": make_pbr_tex_mat("mat_ballast_track", TEX_ENV, "tex_ballast_track", normal_strength=1.45),
        "tarp_conc": make_pbr_tex_mat("mat_wood_tarp_concrete", TEX_ENV, "tex_wood_tarp_concrete", normal_strength=1.3),
        "teak": make_pbr_tex_mat("mat_coach_teak", TEX_TRAIN, "tex_coach_teak", normal_strength=1.15),
        "rail_steel": make_solid_mat("mat_rail_head", (0.48, 0.50, 0.52), roughness=0.26, metallic=0.92),
        "sleeper": make_solid_mat("mat_psc_sleeper", (0.28, 0.27, 0.25), roughness=0.88, metallic=0.02),
        "yellow_board": make_solid_mat("mat_board_yellow", (0.86, 0.66, 0.08), roughness=0.45, metallic=0.08),
        "led_bezel": make_solid_mat("mat_led_bezel", (0.04, 0.04, 0.045), roughness=0.42, metallic=0.45),
        "led_face": make_solid_mat("mat_led_face_emi", (0.08, 0.025, 0.015), roughness=0.22, emission=(0.95, 0.26, 0.06), emission_strength=0.18),
        "sodium_emi": make_solid_mat("mat_sodium_lamp_emi", (1.0, 0.72, 0.28), roughness=0.14, emission=(1.0, 0.60, 0.16), emission_strength=12.0),
        "warm_stove": make_solid_mat("mat_stove_glow_emi", (1.0, 0.50, 0.14), roughness=0.2, emission=(1.0, 0.44, 0.12), emission_strength=8.0),
        "atvm_screen": make_solid_mat("mat_atvm_screen_emi", (0.22, 0.62, 0.78), roughness=0.16, emission=(0.24, 0.68, 0.86), emission_strength=4.5),
        "atvm_body": make_solid_mat("mat_atvm_casing", (0.22, 0.28, 0.34), roughness=0.38, metallic=0.58),
        "green_bin": make_solid_mat("mat_dustbin_green", (0.14, 0.32, 0.19), roughness=0.52, metallic=0.18),
        "shutter": make_solid_mat("mat_rolling_shutter", (0.26, 0.28, 0.30), roughness=0.56, metallic=0.72),
    }


def _place_col(name: str, grid_x: float = 0.0, grid_y: float = 0.0) -> bpy.types.Collection:
    return get_or_create_collection(name)


def build_all_kit(mats: dict[str, bpy.types.Material]) -> list[tuple[str, str]]:
    """Builds all 24 station kit collections at origin (for clean individual GLB export)."""
    exports: list[tuple[str, str]] = []

    def reg(name: str) -> bpy.types.Collection:
        exports.append((name, f"env/{name}.glb"))
        return _place_col(name)

    # 1. env_platform_straight_10m (4.5 m wide x 10 m long, top at z = 0.90 m, bottom at 0)
    c = reg("env_platform_straight_10m")
    bm = bmesh.new()
    bm_add_box(bm, (4.5, 10.0, 0.88), (0.0, 0.0, 0.44))
    bm_add_box(bm, (0.36, 10.0, 0.08), (2.14, 0.0, 0.88))  # coping edge overhang over rail
    obj_pf = finalize_mesh(bm, "PlatformDeck-col", c, mats["platform"], box_uv=False, ao_min=0.52, ao_height_span=1.0)
    # Explicit top-face UV: yellow tactile blister strip (V in [0.0, 0.14]) strictly along +X track edge!
    bm_puv = bmesh.new()
    bm_puv.from_mesh(obj_pf.data)
    uvl = bm_puv.loops.layers.uv.verify()
    for f in bm_puv.faces:
        if f.normal.z > 0.7:
            for loop in f.loops:
                co = loop.vert.co
                u = (co.y + 5.0) * 0.25
                v = max(0.0, min(1.0, (2.32 - co.x) / 4.57))
                loop[uvl].uv = (u, v)
        else:
            for loop in f.loops:
                co = loop.vert.co
                # Keep vertical risers in the dark stone upper region (V in [0.3, 0.9])
                loop[uvl].uv = ((co.y + co.x) * 0.25, 0.35 + (co.z / 0.92) * 0.50)
    bm_puv.to_mesh(obj_pf.data)
    bm_puv.free()
    bm_w = bmesh.new()
    bm_add_box(bm_w, (0.16, 10.0, 0.80), (1.96, 0.0, 0.40))  # recessed riser wall
    finalize_mesh(bm_w, "PlatformRiser", c, mats["wall"], uv_scale=0.35, ao_min=0.45)

    # 2. env_platform_end (tapered end apron + end railing)
    c = reg("env_platform_end")
    bm = bmesh.new()
    bm_add_box(bm, (4.5, 3.0, 0.88), (0.0, 0.0, 0.44))
    bm_add_box(bm, (4.5, 0.24, 0.10), (0.0, 1.46, 0.88))
    finalize_mesh(bm, "PlatformEnd-col", c, mats["slab"], uv_scale=0.25, ao_min=0.52)
    bm_r = bmesh.new()
    for px in (-1.8, -0.6, 0.6, 1.8):
        bm_add_cyl(bm_r, 0.035, 1.05, (px, 1.42, 1.40), segs=6)
    for hz in (1.35, 1.88):
        bm_add_box(bm_r, (3.8, 0.06, 0.06), (0.0, 1.42, hz))
    finalize_mesh(bm_r, "PlatformEndRail", c, mats["steel"], ao_min=0.55)

    # 3. env_platform_ramp (10 m sloped concrete ramp from 0 -> 0.90 m)
    c = reg("env_platform_ramp")
    bm = bmesh.new()
    verts = [
        bm.verts.new((-2.25, -5.0, 0.0)), bm.verts.new((2.25, -5.0, 0.0)),
        bm.verts.new((2.25, 5.0, 0.0)), bm.verts.new((-2.25, 5.0, 0.0)),
        bm.verts.new((-2.25, 5.0, 0.90)), bm.verts.new((2.25, 5.0, 0.90)),
    ]
    bm.faces.new((verts[0], verts[1], verts[5], verts[4]))
    bm.faces.new((verts[3], verts[2], verts[5], verts[4]))
    bm.faces.new((verts[0], verts[4], verts[3]))
    bm.faces.new((verts[1], verts[2], verts[5]))
    bm.faces.new((verts[0], verts[3], verts[2], verts[1]))
    finalize_mesh(bm, "PlatformRamp-col", c, mats["slab"], uv_scale=0.25, ao_min=0.55)

    # 4. env_roof_10m (corrugated shed roof canopy + steel Fink truss ribs + gutter)
    c = reg("env_roof_10m")
    bm = bmesh.new()
    for sx, ang in ((-1.35, -0.18), (1.35, 0.18)):
        bm_add_box(bm, (2.85, 10.0, 0.08), (sx, 0.0, 3.85), (0.0, ang, 0.0))
    finalize_mesh(bm, "RoofSheet", c, mats["roof"], uv_scale=0.32, ao_min=0.58)
    bm_t = bmesh.new()
    for ty in (-4.8, 0.0, 4.8):
        bm_add_box(bm_t, (5.2, 0.12, 0.14), (0.0, ty, 3.55))
        bm_add_box(bm_t, (2.6, 0.09, 0.09), (-1.25, ty, 3.74), (0.0, -0.18, 0.0))
        bm_add_box(bm_t, (2.6, 0.09, 0.09), (1.25, ty, 3.74), (0.0, 0.18, 0.0))
    bm_add_box(bm_t, (0.18, 10.0, 0.16), (2.70, 0.0, 3.58))  # rainwater gutter
    bm_add_box(bm_t, (0.18, 10.0, 0.16), (-2.70, 0.0, 3.58))
    finalize_mesh(bm_t, "RoofTruss", c, mats["steel"], ao_min=0.52)

    # 5. env_roof_end (gable fascia end piece)
    c = reg("env_roof_end")
    bm = bmesh.new()
    bm_add_box(bm, (5.4, 0.18, 0.56), (0.0, 0.0, 3.68), bevel=0.02)
    bm_add_box(bm, (5.6, 0.24, 0.14), (0.0, 0.0, 3.44))
    finalize_mesh(bm, "RoofEndFascia", c, mats["steel"], ao_min=0.52)

    # 6. env_pillar (fluted riveted iron platform column w/ base plinth & capital)
    c = reg("env_pillar")
    bm = bmesh.new()
    bm_add_box(bm, (0.42, 0.42, 0.52), (0.0, 0.0, 0.26), bevel=0.02)
    bm_add_box(bm, (0.24, 0.24, 2.86), (0.0, 0.0, 1.94))
    bm_add_box(bm, (0.34, 0.10, 2.86), (0.0, 0.0, 1.94))  # H-column flanges
    bm_add_box(bm, (0.38, 0.38, 0.18), (0.0, 0.0, 3.44))
    finalize_mesh(bm, "StationPillar-col", c, mats["steel"], uv_scale=0.6, ao_min=0.48)

    # 7. env_bench (iconic curved slatted platform bench with cast-iron legs)
    c = reg("env_bench")
    bm_w = bmesh.new()
    for i in range(4):
        bm_add_box(bm_w, (0.10, 2.20, 0.04), (-0.18 + i * 0.12, 0.0, 0.46), bevel=0.006)
    for i in range(3):
        bm_add_box(bm_w, (0.035, 2.20, 0.10), (-0.26 - i * 0.02, 0.0, 0.62 + i * 0.12), (0.0, -0.15, 0.0), bevel=0.005)
    finalize_mesh(bm_w, "BenchSlats-col", c, mats["teak"], uv_scale=0.9, uv_major_axis="Y", ao_min=0.55)
    bm_i = bmesh.new()
    for ly in (-0.86, 0.0, 0.86):
        bm_add_box(bm_i, (0.46, 0.06, 0.44), (0.0, ly, 0.22))
        bm_add_box(bm_i, (0.06, 0.05, 0.56), (-0.26, ly, 0.66), (0.0, -0.15, 0.0))
    finalize_mesh(bm_i, "BenchLegs", c, mats["steel"], ao_min=0.48)

    # 8. env_stall_chai (Mumbai platform chai stall: kiosk, counter, rolled awning, glowing stove!)
    c = reg("env_stall_chai")
    bm_k = bmesh.new()
    bm_add_box(bm_k, (1.55, 2.80, 0.96), (0.0, 0.0, 0.48))  # base counter
    bm_add_box(bm_k, (1.70, 2.95, 0.08), (0.06, 0.0, 0.98))  # marble/steel counter slab
    bm_add_box(bm_k, (0.14, 2.80, 2.20), (-0.70, 0.0, 1.10))  # back wall
    for sy in (-1.34, 1.34):
        bm_add_box(bm_k, (1.55, 0.10, 2.20), (0.0, sy, 1.10))  # side panels
    bm_add_box(bm_k, (1.85, 3.10, 0.12), (0.12, 0.0, 2.28), (0.0, 0.14, 0.0))  # angled awning
    finalize_mesh(bm_k, "ChaiStallBody-col", c, mats["wall"], uv_scale=0.5, ao_min=0.48)
    bm_s = bmesh.new()
    bm_add_box(bm_s, (1.82, 3.06, 0.06), (0.12, 0.0, 2.34), (0.0, 0.14, 0.0))
    bm_add_cyl(bm_s, 0.16, 0.24, (0.28, -0.35, 1.14), segs=10)  # kettle
    bm_add_box(bm_s, (0.40, 0.44, 0.12), (0.28, 0.45, 1.08))   # gas stove
    finalize_mesh(bm_s, "ChaiStallSteel", c, mats["steel"], ao_min=0.6)
    bm_g = bmesh.new()
    bm_add_cyl(bm_g, 0.09, 0.04, (0.28, 0.45, 1.16), segs=10)
    bm_add_box(bm_g, (0.08, 2.20, 0.06), (0.0, 0.0, 2.08))  # under-awning warm bulb bar
    finalize_mesh(bm_g, "ChaiStallFlame", c, mats["warm_stove"], bake_ao=False)

    # 9. env_stall_closed (shuttered kiosk with padlock bar)
    c = reg("env_stall_closed")
    bm = bmesh.new()
    bm_add_box(bm, (1.45, 2.75, 2.25), (0.0, 0.0, 1.125))
    bm_add_box(bm, (1.70, 2.95, 0.12), (0.10, 0.0, 2.28), (0.0, 0.12, 0.0))
    finalize_mesh(bm, "StallClosedBody-col", c, mats["wall"], uv_scale=0.5, ao_min=0.45)
    bm_sh = bmesh.new()
    bm_add_box(bm_sh, (0.08, 2.42, 1.95), (0.72, 0.0, 0.98))
    bm_add_box(bm_sh, (0.12, 2.52, 0.08), (0.75, 0.0, 0.25))
    finalize_mesh(bm_sh, "StallRollingShutter", c, mats["shutter"], uv_scale=0.7, ao_min=0.48)

    # 10. env_board_name (iconic yellow concrete/steel Mumbai station name board, text via Label3D in Godot!)
    c = reg("env_board_name")
    bm_y = bmesh.new()
    bm_add_box(bm_y, (0.12, 3.00, 0.92), (0.0, 0.0, 2.25), bevel=0.015)
    finalize_mesh(bm_y, "NameBoardFace", c, mats["yellow_board"], ao_min=0.78)
    bm_p = bmesh.new()
    for py in (-1.20, 1.20):
        bm_add_cyl(bm_p, 0.055, 2.72, (0.0, py, 1.36), segs=8)
    bm_add_box(bm_p, (0.16, 3.12, 0.08), (0.0, 0.0, 2.74))
    bm_add_box(bm_p, (0.16, 3.12, 0.08), (0.0, 0.0, 1.76))
    finalize_mesh(bm_p, "NameBoardFrame", c, mats["steel"], ao_min=0.55)

    # 11. env_board_indicator (overhead hanging LED train indicator housing)
    c = reg("env_board_indicator")
    bm_b = bmesh.new()
    bm_add_box(bm_b, (0.28, 2.50, 0.62), (0.0, 0.0, 0.0), bevel=0.02)
    for py in (-0.95, 0.95):
        bm_add_cyl(bm_b, 0.032, 0.80, (0.0, py, 0.68), segs=6)
    finalize_mesh(bm_b, "IndicatorHousing", c, mats["led_bezel"], ao_min=0.6)
    bm_f = bmesh.new()
    bm_add_box(bm_f, (0.30, 2.34, 0.44), (0.0, 0.0, 0.0))
    finalize_mesh(bm_f, "IndicatorFace", c, mats["led_face"], bake_ao=False)

    # 12. env_fob_stair (concrete stair flight climbing 4.5 m height with steel handrails)
    c = reg("env_fob_stair")
    bm = bmesh.new()
    steps = 15
    run_per = 0.42
    rise_per = 0.30
    for i in range(steps):
        bm_add_box(bm, (2.8, run_per + 0.04, rise_per), (0.0, i * run_per, (i + 0.5) * rise_per))
    finalize_mesh(bm, "FOBStairSteps-col", c, mats["slab"], uv_scale=0.35, ao_min=0.48)
    bm_r = bmesh.new()
    for sx in (-1.34, 1.34):
        bm_add_cyl(bm_r, 0.032, 7.6, (sx, 3.0, 3.25), (0.94, 0.0, 0.0), segs=6)
        for pi in (0, 5, 10, 14):
            bm_add_cyl(bm_r, 0.028, 1.05, (sx, pi * run_per, (pi + 1) * rise_per + 0.45), segs=6)
    finalize_mesh(bm_r, "FOBStairRails", c, mats["steel"], ao_min=0.55)

    # 13. env_fob_span_10m (overpass steel truss footbridge deck + lattice railings + canopy roof)
    c = reg("env_fob_span_10m")
    bm = bmesh.new()
    bm_add_box(bm, (3.2, 10.0, 0.28), (0.0, 0.0, 0.14))
    finalize_mesh(bm, "FOBSpanDeck-col", c, mats["slab"], uv_scale=0.3, ao_min=0.52)
    bm_s = bmesh.new()
    for sx in (-1.54, 1.54):
        bm_add_box(bm_s, (0.14, 10.0, 0.16), (sx, 0.0, 1.15))
        bm_add_box(bm_s, (0.16, 10.0, 0.18), (sx, 0.0, 2.75))
        for py in (-4.8, -2.4, 0.0, 2.4, 4.8):
            bm_add_box(bm_s, (0.14, 0.14, 2.75), (sx, py, 1.38))
        for py in (-3.6, -1.2, 1.2, 3.6):
            bm_add_box(bm_s, (0.08, 3.2, 0.08), (sx, py, 0.65), (0.42, 0.0, 0.0))
    finalize_mesh(bm_s, "FOBSpanTruss", c, mats["steel"], ao_min=0.48)
    bm_rf = bmesh.new()
    bm_add_box(bm_rf, (3.6, 10.0, 0.08), (0.0, 0.0, 2.86))
    finalize_mesh(bm_rf, "FOBSpanRoof", c, mats["roof"], uv_scale=0.35, ao_min=0.55)

    # 14. env_fob_landing (3.4 x 3.4 concrete bridge landing deck w/ corner posts)
    c = reg("env_fob_landing")
    bm = bmesh.new()
    bm_add_box(bm, (3.4, 3.4, 0.28), (0.0, 0.0, 0.14))
    finalize_mesh(bm, "FOBLandingDeck-col", c, mats["slab"], uv_scale=0.3, ao_min=0.55)
    bm_s = bmesh.new()
    for sx in (-1.6, 1.6):
        for sy in (-1.6, 1.6):
            bm_add_box(bm_s, (0.16, 0.16, 2.8), (sx, sy, 1.4))
    finalize_mesh(bm_s, "FOBLandingPosts", c, mats["steel"], ao_min=0.5)

    # 15. env_fence (trackside iron security railing panel 5 m)
    c = reg("env_fence")
    bm = bmesh.new()
    bm_add_box(bm, (0.10, 5.0, 0.06), (0.0, 0.0, 1.15))
    bm_add_box(bm, (0.10, 5.0, 0.06), (0.0, 0.0, 0.25))
    for i in range(-8, 9):
        bm_add_box(bm, (0.035, 0.035, 1.24), (0.0, i * 0.30, 0.62))
    finalize_mesh(bm, "TrackFence-col", c, mats["steel"], ao_min=0.5)

    # 16. env_lamp_sodium (tall crooked Mumbai sodium vapour lamp post)
    c = reg("env_lamp_sodium")
    bm_p = bmesh.new()
    bm_add_cyl(bm_p, 0.11, 0.55, (0.0, 0.0, 0.275), segs=8)
    bm_add_cyl(bm_p, 0.065, 4.10, (0.0, 0.0, 2.55), segs=8, radius_top=0.045)
    bm_add_box(bm_p, (0.95, 0.08, 0.08), (0.42, 0.0, 4.55), (0.0, -0.18, 0.0))
    bm_add_box(bm_p, (0.42, 0.28, 0.12), (0.86, 0.0, 4.62), bevel=0.02)
    finalize_mesh(bm_p, "SodiumPole", c, mats["steel"], ao_min=0.52)
    bm_l = bmesh.new()
    bm_add_box(bm_l, (0.34, 0.20, 0.04), (0.86, 0.0, 4.55))
    finalize_mesh(bm_l, "SodiumEmitter", c, mats["sodium_emi"], bake_ao=False)

    # 17. env_dustbin (green municipal cylinder bin on steel stand)
    c = reg("env_dustbin")
    bm_d = bmesh.new()
    bm_add_cyl(bm_d, 0.22, 0.66, (0.0, 0.0, 0.52), segs=10)
    bm_add_torus(bm_d, 0.22, 0.02, (0.0, 0.0, 0.85), major_segs=10, minor_segs=5)
    finalize_mesh(bm_d, "DustbinCan-col", c, mats["green_bin"], ao_min=0.55)
    bm_s = bmesh.new()
    for sx in (-0.25, 0.25):
        bm_add_cyl(bm_s, 0.02, 0.72, (sx, 0.0, 0.36), segs=6)
    bm_add_box(bm_s, (0.52, 0.06, 0.06), (0.0, 0.0, 0.03))
    finalize_mesh(bm_s, "DustbinFrame", c, mats["steel"], ao_min=0.52)

    # 18. env_atvm (Automatic Ticket Vending Machine kiosk)
    c = reg("env_atvm")
    bm_a = bmesh.new()
    bm_add_box(bm_a, (0.64, 0.68, 1.72), (0.0, 0.0, 0.86), bevel=0.025)
    bm_add_box(bm_a, (0.72, 0.76, 0.10), (0.0, 0.0, 0.05))
    finalize_mesh(bm_a, "ATVMBody-col", c, mats["atvm_body"], ao_min=0.55)
    bm_sc = bmesh.new()
    bm_add_box(bm_sc, (0.04, 0.44, 0.36), (0.32, 0.0, 1.24))
    finalize_mesh(bm_sc, "ATVMScreen", c, mats["atvm_screen"], bake_ao=False)

    # 19. env_wall_back_10m (grimy concrete back wall w/ pilasters & coping)
    c = reg("env_wall_back_10m")
    bm = bmesh.new()
    bm_add_box(bm, (0.28, 10.0, 3.60), (0.0, 0.0, 1.80))
    bm_add_box(bm, (0.42, 10.0, 0.16), (0.0, 0.0, 3.64))
    for py in (-4.8, 0.0, 4.8):
        bm_add_box(bm, (0.46, 0.38, 3.62), (0.0, py, 1.81))
    finalize_mesh(bm, "BackWall-col", c, mats["wall"], uv_scale=0.28, ao_min=0.45)

    # 20. env_track_10m (broad-gauge 1.676 m track module: ballast bed + PSC sleepers + I-rails)
    c = reg("env_track_10m")
    bm_bl = bmesh.new()
    bm_add_box(bm_bl, (3.4, 10.0, 0.24), (0.0, 0.0, 0.12))
    finalize_mesh(bm_bl, "TrackBallast", c, mats["ballast"], uv_scale=0.4, ao_min=0.52)
    bm_sl = bmesh.new()
    for i in range(15):
        sy = -4.66 + i * 0.666
        bm_add_box(bm_sl, (2.48, 0.24, 0.12), (0.0, sy, 0.26))
    finalize_mesh(bm_sl, "TrackSleepers", c, mats["sleeper"], uv_scale=0.5, ao_min=0.48)
    bm_rl = bmesh.new()
    for sx in (-0.838, 0.838):
        bm_add_box(bm_rl, (0.14, 10.0, 0.03), (sx, 0.0, 0.335))  # foot
        bm_add_box(bm_rl, (0.04, 10.0, 0.09), (sx, 0.0, 0.39))   # web
        bm_add_box(bm_rl, (0.08, 10.0, 0.04), (sx, 0.0, 0.45))   # head
    finalize_mesh(bm_rl, "TrackRails", c, mats["rail_steel"], uv_scale=0.5, ao_min=0.65)

    # 21. env_track_points (crossover turnout rail switch section)
    c = reg("env_track_points")
    bm_bl = bmesh.new()
    bm_add_box(bm_bl, (5.2, 10.0, 0.24), (0.0, 0.0, 0.12))
    finalize_mesh(bm_bl, "PointsBallast", c, mats["ballast"], uv_scale=0.4, ao_min=0.5)
    bm_rl = bmesh.new()
    for sx in (-0.838, 0.838):
        bm_add_box(bm_rl, (0.09, 10.0, 0.12), (sx, 0.0, 0.38))
        bm_add_box(bm_rl, (0.09, 10.3, 0.12), (sx + 1.0, 0.0, 0.38), (0.0, 0.0, -0.20))
    finalize_mesh(bm_rl, "PointsRails", c, mats["rail_steel"], ao_min=0.65)

    # 22. env_overhead_mast (iconic OHE galvanized lattice mast + cantilever bracket + ceramic insulators)
    c = reg("env_overhead_mast")
    bm = bmesh.new()
    bm_add_box(bm, (0.58, 0.58, 0.42), (0.0, 0.0, 0.21))  # concrete footing
    bm_add_box(bm, (0.28, 0.14, 6.80), (0.0, 0.0, 3.80))
    bm_add_box(bm, (0.08, 0.28, 6.80), (0.0, 0.0, 3.80))
    bm_add_box(bm, (3.65, 0.10, 0.10), (1.82, 0.0, 5.95), (0.0, -0.18, 0.0))  # angled stay tube
    bm_add_box(bm, (3.60, 0.08, 0.08), (1.80, 0.0, 5.35))                      # lower register arm
    for ix in (0.65, 0.85, 1.05):
        bm_add_cyl(bm, 0.11, 0.08, (ix, 0.0, 5.35), (0.0, math.pi * 0.5, 0.0), segs=8)  # insulators
    finalize_mesh(bm, "OHEMast", c, mats["steel"], ao_min=0.52)

    # 23. env_half_built_shell (Uran "Under Construction" raw concrete column grid + slab + blue tarp)
    c = reg("env_half_built_shell")
    bm = bmesh.new()
    bm_add_box(bm, (4.8, 10.0, 0.42), (0.0, 0.0, 0.21))
    for sx in (-2.0, 2.0):
        for sy in (-4.4, 0.0, 4.4):
            bm_add_box(bm, (0.48, 0.48, 4.2), (sx, sy, 2.1))
            # Exposed rebar stubs at column tops
            for rx in (-0.12, 0.12):
                bm_add_cyl(bm, 0.015, 0.65, (sx + rx, sy, 4.45), segs=5)
    bm_add_box(bm, (4.6, 10.0, 0.26), (0.0, 0.0, 4.15))
    finalize_mesh(bm, "HalfBuiltShell-col", c, mats["tarp_conc"], uv_scale=0.18, ao_min=0.45, ao_res=3.0)

    # 24. env_scaffold (tubular construction scaffolding bay 4 m wide)
    c = reg("env_scaffold")
    bm = bmesh.new()
    for sx in (-0.65, 0.65):
        for sy in (-2.0, 0.0, 2.0):
            bm_add_cyl(bm, 0.025, 4.4, (sx, sy, 2.2), segs=6)
    for hz in (1.2, 2.4, 3.6):
        for sx in (-0.65, 0.65):
            bm_add_cyl(bm, 0.020, 4.2, (sx, 0.0, hz), (math.pi * 0.5, 0.0, 0.0), segs=6)
        bm_add_box(bm, (1.15, 4.0, 0.05), (0.0, 0.0, hz + 0.04))
    finalize_mesh(bm, "ScaffoldBay", c, mats["steel"], ao_min=0.52)

    return exports


def main(render_dir: Path | None = None) -> dict:
    # Kit pieces are capped at 1,500 tris each (specs §10.3): 1 m AO grid keeps them inside it.
    import lf_common
    lf_common.AO_EDGE_RES = 1.0
    scene = reset_scene("LastFast_StationKit")
    set_world_night(scene, (0.015, 0.025, 0.048), 0.85)
    mats = build_materials()
    exports_spec = build_all_kit(mats)

    BLEND_DIR.mkdir(parents=True, exist_ok=True)
    blend_path = BLEND_DIR / "station_kit.blend"

    # Export each piece cleanly at (0,0,0) FIRST before arranging them for showcase render!
    exports = []
    for col_name, rel_path in exports_spec:
        exports.append(export_collection_glb(col_name, rel_path))

    # Arrange a clean assembled station bay preview (leaving individual blend export scripts pure?
    # Better: save the clean origin-aligned kit in station_kit.blend, and shift objects temporarily for the render.)
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    previews = []
    if render_dir is not None:
        # Temporarily move kit pieces into a realistic assembled Harbour platform diorama for visual QA!
        layout = {
            "env_platform_straight_10m": (-3.6, 0.0, 0.0),
            "env_wall_back_10m": (-5.75, 0.0, 0.90),
            "env_roof_10m": (-3.4, 0.0, 0.90),
            "env_pillar": (-4.8, -3.5, 0.90),
            "env_bench": (-4.6, 2.2, 0.90),
            "env_stall_chai": (-4.8, -0.5, 0.90),
            "env_board_name": (-2.4, 3.8, 0.90),
            "env_board_indicator": (-2.1, -1.8, 3.85),
            "env_lamp_sodium": (-2.0, -4.5, 0.90),
            "env_dustbin": (-5.1, 4.0, 0.90),
            "env_atvm": (-5.2, -3.9, 0.90),
            "env_track_10m": (0.0, 0.0, -0.34),
            "env_overhead_mast": (2.2, 0.0, -0.34),
        }
        orig_locs = {}
        for col_name, offset in layout.items():
            c = bpy.data.collections.get(col_name)
            if c is None:
                continue
            for o in c.objects:
                orig_locs[o.name] = o.location.copy()
                o.location = o.location + type(o.location)(offset)
        # Hide unplaced duplicates at origin
        for col_name, _ in exports_spec:
            if col_name not in layout:
                bpy.data.collections[col_name].hide_render = True

        stage = get_or_create_collection("_preview_stage")
        add_point_light("SodiumKey", stage, (-1.1, -4.2, 4.8), 650.0, (1.0, 0.62, 0.22), 0.45)
        add_point_light("ChaiWarm", stage, (-4.1, -0.5, 2.8), 210.0, (1.0, 0.56, 0.18), 0.3)
        add_point_light("CoolFill", stage, (4.0, 5.0, 3.8), 180.0, (0.55, 0.78, 1.0), 0.6)
        cam = add_camera("CamStationKit", stage, (2.6, -7.8, 2.45), (-3.8, 2.0, 2.1), lens_mm=26.0)
        previews.append(render_preview(scene, cam, render_dir / "station_kit_assembled.png", 960, 540, 24))

        # Restore origin positions & clean up stage before final save? Keep assembled in _preview note? No, restore cleanly!
        for o_name, oloc in orig_locs.items():
            bpy.data.objects[o_name].location = oloc
        for col_name, _ in exports_spec:
            bpy.data.collections[col_name].hide_render = False
        bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    return {"blend": str(blend_path), "exports": exports, "previews": previews}


if __name__ == "__main__":
    pdir = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    print(main(pdir))
