"""Build realistic Mumbai Suburban EMU Coach Interior, Coach 13 Overlay, Exterior Shell, Fan & Grab Strap."""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

from lf_common import (
    BLEND_DIR,
    TEX_TRAIN,
    add_area_light,
    add_camera,
    add_point_light,
    bm_add_box,
    bm_add_cyl,
    bm_add_quad_uv,
    bm_add_sphere,
    bm_add_torus,
    count_collection_tris,
    export_collection_glb,
    finalize_mesh,
    get_or_create_collection,
    link_to_collection,
    make_pbr_tex_mat,
    make_solid_mat,
    render_preview,
    reset_scene,
    set_world_night,
    swatch_uv,
)

LENGTH = 20.6
WIDTH = 3.66
HALF_L = LENGTH * 0.5
HALF_W = WIDTH * 0.5
HEIGHT = 2.52
DOOR_YS = (-6.4, 0.0, 6.4)
DOOR_W = 1.85
DOOR_H = 2.08
# Connecting (end-bulkhead) door between coaches; runtime twin: CoachBuilder.END_DOOR_* (keep equal).
END_DOOR_W = 0.92
END_DOOR_H = 2.0
END_DOOR_SLIDE = 0.98
END_DOOR_OPEN_FRAMES = 18


def build_materials() -> dict[str, bpy.types.Material]:
    return {
        "enamel": make_pbr_tex_mat("mat_coach_enamel", TEX_TRAIN, "tex_coach_enamel", normal_strength=1.0, coat_weight=0.06),
        "floor": make_pbr_tex_mat("mat_coach_treadplate", TEX_TRAIN, "tex_coach_treadplate", normal_strength=1.2),
        "teak": make_pbr_tex_mat("mat_coach_teak", TEX_TRAIN, "tex_coach_teak", normal_strength=1.0, coat_weight=0.08),
        "ceiling": make_pbr_tex_mat("mat_coach_ceiling", TEX_TRAIN, "tex_coach_ceiling", normal_strength=0.95),
        "ext": make_pbr_tex_mat("mat_coach_ext_body", TEX_TRAIN, "tex_coach_ext_body", normal_strength=1.25, coat_weight=0.12),
        "ads": make_pbr_tex_mat("mat_coach_ads", TEX_TRAIN, "tex_coach_ads_atlas", roughness_override=0.52, metallic_mult=0.0, emission_strength=0.35),
        "steel": make_solid_mat("mat_stainless_steel", (0.74, 0.77, 0.79), roughness=0.22, metallic=0.94),
        "iron": make_solid_mat("mat_cast_iron", (0.10, 0.11, 0.12), roughness=0.56, metallic=0.78),
        "rubber": make_solid_mat("mat_epdm_rubber", (0.045, 0.048, 0.052), roughness=0.84, metallic=0.02),
        "yellow_slip": make_solid_mat("mat_yellow_threshold", (0.76, 0.56, 0.09), roughness=0.58, metallic=0.12),
        "strap_web": make_solid_mat("mat_strap_webbing", (0.14, 0.13, 0.12), roughness=0.86, metallic=0.0),
        "strap_ring": make_solid_mat("mat_strap_polymer", (0.76, 0.72, 0.62), roughness=0.38, metallic=0.0),
        "red_paint": make_solid_mat("mat_emergency_red", (0.68, 0.09, 0.07), roughness=0.36, metallic=0.18),
        # Clear, slightly smoky glass: night city lights must read through it; reflections come from specular.
        "glass": make_solid_mat("mat_coach_glass", (0.035, 0.045, 0.05), roughness=0.04, metallic=0.0, alpha=0.07),
        "tube_emi": make_solid_mat("mat_tubelight_emi", (0.88, 0.98, 1.0), roughness=0.12, emission=(0.76, 0.96, 1.0), emission_strength=9.5),
        "red_emi": make_solid_mat("mat_coach13_red_emi", (0.95, 0.10, 0.08), roughness=0.18, emission=(1.0, 0.12, 0.08), emission_strength=10.0),
        "headlight_emi": make_solid_mat("mat_headlight_emi", (1.0, 0.92, 0.74), roughness=0.1, emission=(1.0, 0.88, 0.62), emission_strength=14.0),
        "amber_emi": make_solid_mat("mat_amber_emi", (1.0, 0.56, 0.12), roughness=0.15, emission=(1.0, 0.52, 0.10), emission_strength=8.0),
        "rust_chain": make_solid_mat("mat_rust_chain", (0.28, 0.12, 0.07), roughness=0.72, metallic=0.68),
        "cab_glass": make_solid_mat("mat_cab_windscreen", (0.015, 0.02, 0.025), roughness=0.06, metallic=0.0),
        # Connecting door: worn grey-green railway paint; the next coach's window glows tubelight-warm.
        "door_paint": make_solid_mat("mat_end_door_paint", (0.20, 0.24, 0.22), roughness=0.48, metallic=0.32),
        "far_window_emi": make_solid_mat("mat_far_window_emi", (0.78, 0.86, 0.80), roughness=0.2, emission=(0.80, 0.92, 0.86), emission_strength=2.2),
        "bulb_emi": make_solid_mat("mat_gangway_bulb_emi", (1.0, 0.78, 0.48), roughness=0.2, emission=(1.0, 0.70, 0.38), emission_strength=6.0),
    }


def _vault_point(t: float) -> tuple[float, float]:
    """Curved barrel-vault ceiling cross section: t in [-1, 1] -> (x, z)."""
    x = t * HALF_W
    arch = math.sqrt(max(0.0, 1.0 - (t * 0.94) ** 2))
    z = 2.02 + arch * 0.54  # springs from 2.02 at walls to ~2.56 at crown
    return x, z


def build_coach_interior(col: bpy.types.Collection, mats: dict[str, bpy.types.Material]) -> None:
    # 1. Floor (diamond steel treadplate + recessed doorway threshold strips)
    bm_floor = bmesh.new()
    bm_add_box(bm_floor, (WIDTH, LENGTH, 0.10), (0.0, 0.0, -0.05))
    finalize_mesh(bm_floor, "CoachFloor-col", col, mats["floor"], uv_scale=1.1, ao_min=0.58)

    # Anti-slip yellow threshold plates + grooved aluminum door sill channels
    bm_yel = bmesh.new()
    bm_steel_trim = bmesh.new()
    for sx in (-1.0, 1.0):
        for dy in DOOR_YS:
            bm_add_box(bm_yel, (0.24, DOOR_W - 0.06, 0.016), (sx * (HALF_W - 0.16), dy, 0.008), bevel=0.004)
            for rib in range(-3, 4):
                bm_add_box(bm_steel_trim, (0.016, DOOR_W - 0.10, 0.012), (sx * (HALF_W - 0.16 + rib * 0.03), dy, 0.016))
    finalize_mesh(bm_yel, "DoorThresholds", col, mats["yellow_slip"], uv_scale=1.0, ao_min=0.65)

    # 2. Curved barrel-vault ceiling shell + transverse arched ribs + conduit trunking
    bm_ceil = bmesh.new()
    segs = 14
    y_steps = 8
    verts_grid = []
    for iy in range(y_steps + 1):
        y = -HALF_L + (iy / y_steps) * LENGTH
        row = []
        for ix in range(segs + 1):
            t = -1.0 + (ix / segs) * 2.0
            vx, vz = _vault_point(t)
            row.append(bm_ceil.verts.new((vx, y, vz)))
        verts_grid.append(row)
    for iy in range(y_steps):
        for ix in range(segs):
            # Face normal pointing DOWN inside coach
            bm_ceil.faces.new((verts_grid[iy][ix], verts_grid[iy + 1][ix], verts_grid[iy + 1][ix + 1], verts_grid[iy][ix + 1]))
    finalize_mesh(bm_ceil, "CeilingVault", col, mats["ceiling"], smooth=True, uv_scale=0.35, ao_min=0.72, ao_height_span=2.8)

    bm_ribs = bmesh.new()
    for ry in (-9.8, -7.8, -5.2, -3.2, -1.2, 1.2, 3.2, 5.2, 7.8, 9.8):
        for ix in range(segs):
            t0 = -1.0 + (ix / segs) * 2.0
            t1 = -1.0 + ((ix + 1) / segs) * 2.0
            p0 = Vector((_vault_point(t0)[0], ry, _vault_point(t0)[1] - 0.018))
            p1 = Vector((_vault_point(t1)[0], ry, _vault_point(t1)[1] - 0.018))
            mid = (p0 + p1) * 0.5
            vec = p1 - p0
            ang = math.atan2(vec.z, vec.x)
            bm_add_box(bm_ribs, (vec.length + 0.02, 0.075, 0.036), tuple(mid), (0.0, -ang, 0.0))
    # Longitudinal center conduit rail for fans/tubelights
    bm_add_box(bm_ribs, (0.28, LENGTH - 0.2, 0.04), (0.0, 0.0, 2.52))
    finalize_mesh(bm_ribs, "CeilingRibs", col, mats["iron"], uv_scale=1.0, ao_min=0.55)

    # 3. Side walls with real window bays, recessed sills, mullions, rubber gaskets, security bars & glass
    bays = [
        (-HALF_L + 0.14, -6.4 - DOOR_W * 0.5),
        (-6.4 + DOOR_W * 0.5, 0.0 - DOOR_W * 0.5),
        (0.0 + DOOR_W * 0.5, 6.4 - DOOR_W * 0.5),
        (6.4 + DOOR_W * 0.5, HALF_L - 0.14),
    ]
    bm_wall = bmesh.new()
    bm_rubber = bmesh.new()
    bm_glass = bmesh.new()

    wall_t = 0.13
    for sx in (-1.0, 1.0):
        wx = sx * (HALF_W - wall_t * 0.5)
        # Continuous cant-rail header above doors/windows
        bm_add_box(bm_wall, (wall_t, LENGTH, 0.34), (wx, 0.0, 2.08))
        # Rain drip gutter outside doors
        bm_add_box(bm_ribs_tmp := bm_steel_trim, (0.06, LENGTH, 0.035), (sx * (HALF_W + 0.02), 0.0, 2.12))

        for y0, y1 in bays:
            ly = y1 - y0
            cy = (y0 + y1) * 0.5
            # Lower fluted wall dado (z = 0..1.04)
            bm_add_box(bm_wall, (wall_t, ly, 1.04), (wx, cy, 0.52))
            # Waist sill bevel
            bm_add_box(bm_steel_trim, (wall_t + 0.04, ly, 0.032), (wx, cy, 1.05))
            # Upper frieze above window (z = 1.84..1.96)
            bm_add_box(bm_wall, (wall_t, ly, 0.14), (wx, cy, 1.88))
            # Rubber baseboard kick strip
            bm_add_box(bm_rubber, (0.035, ly, 0.12), (sx * (HALF_W - wall_t - 0.01), cy, 0.06))

            # Sub-divide each bay into 2 or 3 crisp window openings with mullions
            n_wins = 2 if ly < 3.4 else 3
            post_w = 0.11
            win_span = (ly - post_w * (n_wins + 1)) / n_wins
            for wi in range(n_wins + 1):
                py = y0 + post_w * 0.5 + wi * (win_span + post_w)
                bm_add_box(bm_wall, (wall_t, post_w, 0.80), (wx, py, 1.44))
            for wi in range(n_wins):
                wy = y0 + post_w + win_span * 0.5 + wi * (win_span + post_w)
                # EPDM rubber gasket perimeter frame
                for fz in (1.075, 1.805):
                    bm_add_box(bm_rubber, (0.055, win_span, 0.032), (wx, wy, fz))
                for fy in (wy - win_span * 0.5 + 0.016, wy + win_span * 0.5 - 0.016):
                    bm_add_box(bm_rubber, (0.055, 0.032, 0.76), (wx, fy, 1.44))
                # 3 iconic horizontal stainless-steel window guard bars
                for gz in (1.20, 1.40, 1.60):
                    bm_add_cyl(bm_steel_trim, 0.011, win_span + 0.02, (sx * (HALF_W - wall_t - 0.015), wy, gz), (math.pi * 0.5, 0.0, 0.0), segs=6)
                # Slightly tinted rain glass pane
                bm_add_box(bm_glass, (0.012, win_span - 0.04, 0.71), (sx * (HALF_W - wall_t * 0.3), wy, 1.44))

        # Doorway jambs, curved vertical grab handles & central door pole
        for dy in DOOR_YS:
            for side_d in (-1.0, 1.0):
                jy = dy + side_d * (DOOR_W * 0.5)
                bm_add_box(bm_rubber, (0.16, 0.055, DOOR_H), (wx, jy, DOOR_H * 0.5))
                # Inside curved stainless grab handle beside door jamb
                bm_add_cyl(bm_steel_trim, 0.016, 0.85, (sx * (HALF_W - 0.24), jy + side_d * 0.08, 1.25), segs=8)
                for hz in (0.85, 1.65):
                    bm_add_cyl(bm_steel_trim, 0.012, 0.14, (sx * (HALF_W - 0.17), jy + side_d * 0.08, hz), (0.0, math.pi * 0.5, 0.0), segs=6)
            # Central vertical stainless pole (the most iconic spot in a Mumbai local!)
            px = sx * (HALF_W - 0.54)
            bm_add_cyl(bm_steel_trim, 0.024, 2.42, (px, dy, 1.21), segs=10)
            bm_add_cyl(bm_rubber, 0.055, 0.04, (px, dy, 0.02), segs=10)
            bm_add_cyl(bm_rubber, 0.058, 0.05, (px, dy, 2.40), segs=10)

    # 4. End Bulkheads: Front Motorman Cab (+Y = +10.3) and Rear Vestibule/Coach 13 (-Y = -10.3)
    # A real walk-through opening (END_DOOR_W × END_DOOR_H) in each bulkhead; the sliding leaf and
    # the gangway behind it are the separate animated trn_door_end.glb (build_end_door).
    side_w = (WIDTH - END_DOOR_W) * 0.5
    for end_s in (1.0, -1.0):
        ey = end_s * (HALF_L - 0.08)
        for sx_e in (-1.0, 1.0):
            bm_add_box(bm_wall, (side_w, 0.16, HEIGHT), (sx_e * (END_DOOR_W * 0.5 + side_w * 0.5), ey, HEIGHT * 0.5))
        bm_add_box(bm_wall, (END_DOOR_W, 0.16, HEIGHT - END_DOOR_H), (0.0, ey, END_DOOR_H + (HEIGHT - END_DOOR_H) * 0.5))
        # Rubber-lined stainless door frame around the opening (jambs + head), sill plate
        for sx_e in (-1.0, 1.0):
            bm_add_box(bm_rubber, (0.07, 0.22, END_DOOR_H + 0.04), (sx_e * (END_DOOR_W * 0.5 + 0.035), ey - end_s * 0.03, END_DOOR_H * 0.5))
            bm_add_box(bm_steel_trim, (0.035, 0.24, END_DOOR_H), (sx_e * (END_DOOR_W * 0.5 + 0.09), ey - end_s * 0.04, END_DOOR_H * 0.5))
        bm_add_box(bm_rubber, (END_DOOR_W + 0.14, 0.22, 0.07), (0.0, ey - end_s * 0.03, END_DOOR_H + 0.035))
        bm_add_box(bm_steel_trim, (END_DOOR_W, 0.30, 0.012), (0.0, ey, 0.006))
        # Electrical breaker cabinet next to bulkhead door
        bm_add_box(bm_ribs_tmp, (0.42, 0.12, 0.56), (1.18, ey - end_s * 0.12, 1.48), bevel=0.01)
        bm_add_cyl(bm_steel_trim, 0.018, HEIGHT - 0.2, (-1.18, ey - end_s * 0.11, HEIGHT * 0.5), segs=6)

    finalize_mesh(bm_wall, "CoachWalls-col", col, mats["enamel"], uv_scale=0.38, ao_min=0.52)
    finalize_mesh(bm_rubber, "WindowDoorGaskets", col, mats["rubber"], uv_scale=1.0, ao_min=0.45)
    finalize_mesh(bm_glass, "WindowGlass", col, mats["glass"], uv_scale=1.0, bake_ao=False)

    # 5. Contoured slatted teak benches, cast-iron stanchions & armrests + overhead luggage racks
    bm_wood = bmesh.new()
    bm_iron = bmesh.new()
    benches = [(-8.8, 2.3), (-3.2, 3.85), (3.2, 3.85), (8.8, 2.3)]
    for sx in (-1.0, 1.0):
        for by, bl in benches:
            bx = sx * (HALF_W - 0.44)
            # Seat cushion slats (5 contoured teak slats + rolled front lip)
            for si in range(5):
                slat_x = bx - sx * (-0.22 + si * 0.11)
                slat_z = 0.455 + (0.012 if si == 4 else 0.0)
                bm_add_box(bm_wood, (0.095, bl, 0.036), (slat_x, by, slat_z), bevel=0.008)
            # Ergonomically angled backrest slats
            for bi in range(4):
                bz = 0.58 + bi * 0.115
                bx_back = sx * (HALF_W - 0.18 + bi * 0.012)
                bm_add_box(bm_wood, (0.032, bl, 0.096), (bx_back, by, bz), (0.0, sx * 0.14, 0.0), bevel=0.006)
            # Cast-iron leg pedestals & floor flanges + end divider loops
            n_legs = 2 if bl < 2.8 else 3
            for li in range(n_legs):
                ly_pos = by + (-bl * 0.40 + (li / (n_legs - 1)) * bl * 0.80)
                bm_add_box(bm_iron, (0.48, 0.055, 0.42), (bx, ly_pos, 0.21), bevel=0.006)
                bm_add_box(bm_iron, (0.54, 0.11, 0.025), (bx, ly_pos, 0.012))
            for end_b in (-1.0, 1.0):
                ey_b = by + end_b * (bl * 0.5 - 0.02)
                bm_add_box(bm_steel_trim, (0.52, 0.032, 0.032), (bx, ey_b, 0.64), bevel=0.006)
                bm_add_cyl(bm_steel_trim, 0.014, 0.22, (sx * (HALF_W - 0.68), ey_b, 0.54), segs=6)

            # Overhead stainless luggage rack (front rail, 4 cross bars, cast wall brackets)
            rack_z = 1.88
            for rx_off in (0.28, 0.40, 0.52, 0.62):
                bm_add_cyl(bm_steel_trim, 0.010, bl, (sx * (HALF_W - rx_off), by, rack_z), (math.pi * 0.5, 0.0, 0.0), segs=6)
            bm_add_cyl(bm_steel_trim, 0.016, bl, (sx * (HALF_W - 0.65), by, rack_z + 0.04), (math.pi * 0.5, 0.0, 0.0), segs=8)
            for li in range(n_legs):
                ly_pos = by + (-bl * 0.42 + (li / (n_legs - 1)) * bl * 0.84)
                bm_add_box(bm_iron, (0.54, 0.028, 0.034), (sx * (HALF_W - 0.40), ly_pos, rack_z - 0.02))
                bm_add_box(bm_iron, (0.34, 0.024, 0.024), (sx * (HALF_W - 0.28), ly_pos, rack_z - 0.14), (0.0, sx * -0.58, 0.0))

        # Overhead twin longitudinal stainless grab rails + ceiling drop hangers
        rx = sx * 0.72
        bm_add_cyl(bm_steel_trim, 0.017, LENGTH - 1.4, (rx, 0.0, 2.08), (math.pi * 0.5, 0.0, 0.0), segs=8)
        for hy in (-8.2, -5.2, -2.0, 1.2, 4.4, 7.6):
            bm_add_cyl(bm_steel_trim, 0.012, 0.42, (rx, hy, 2.28), segs=6)
            bm_add_cyl(bm_iron, 0.038, 0.028, (rx, hy, 2.47), segs=8)

    finalize_mesh(bm_wood, "CoachBenches-col", col, mats["teak"], uv_scale=0.9, ao_min=0.52, uv_major_axis="Y")
    finalize_mesh(bm_iron, "CoachStanchions", col, mats["iron"], uv_scale=1.0, ao_min=0.48)
    finalize_mesh(bm_steel_trim, "StainlessHardware", col, mats["steel"], smooth=True, uv_scale=1.0, ao_min=0.72)

    # 6. Hanging grab straps (30 iconic Mumbai local straps along both rails)
    bm_web = bmesh.new()
    bm_ring = bmesh.new()
    for sx in (-1.0, 1.0):
        rx = sx * 0.72
        for si in range(-7, 8):
            sy = si * 1.18
            bm_add_cyl(bm_web, 0.022, 0.032, (rx, sy, 2.08), (math.pi * 0.5, 0.0, 0.0), segs=6)
            bm_add_box(bm_web, (0.012, 0.032, 0.21), (rx, sy, 1.965))
            bm_add_torus(bm_ring, 0.044, 0.011, (rx, sy, 1.82), (0.0, math.pi * 0.5, 0.0), major_segs=10, minor_segs=6)
    finalize_mesh(bm_web, "GrabStrapWebbing", col, mats["strap_web"], ao_min=0.65)
    finalize_mesh(bm_ring, "GrabStrapRings", col, mats["strap_ring"], smooth=True, ao_min=0.72)

    # 7. Twin-tube fluorescent light battens (5 down the ceiling spine)
    bm_house = bmesh.new()
    bm_tubes = bmesh.new()
    for ly in (-8.0, -4.0, 0.0, 4.0, 8.0):
        bm_add_box(bm_house, (0.28, 1.48, 0.055), (0.0, ly, 2.49), bevel=0.008)
        for end_t in (-0.70, 0.70):
            bm_add_box(bm_house, (0.22, 0.045, 0.065), (0.0, ly + end_t, 2.45))
        for tx in (-0.062, 0.062):
            bm_add_cyl(bm_tubes, 0.020, 1.36, (tx, ly, 2.445), (math.pi * 0.5, 0.0, 0.0), segs=8)
    finalize_mesh(bm_house, "TubelightHousings", col, mats["iron"], ao_min=0.6)
    finalize_mesh(bm_tubes, "TubelightTubes", col, mats["tube_emi"], smooth=True, bake_ao=False)

    # 8. Caged railway ceiling fans (4 fixed housings + spinning blades)
    bm_fcage = bmesh.new()
    bm_fblade = bmesh.new()
    for fy in (-7.2, -2.4, 2.4, 7.2):
        # Mounting stem + protective wire cage (static)
        bm_add_cyl(bm_fcage, 0.075, 0.09, (0.0, fy, 2.46), segs=10)
        bm_add_torus(bm_fcage, 0.34, 0.009, (0.0, fy, 2.34), major_segs=14, minor_segs=5)
        bm_add_torus(bm_fcage, 0.34, 0.009, (0.0, fy, 2.42), major_segs=14, minor_segs=5)
        for sp in range(4):
            a = sp * math.tau / 4.0
            bm_add_cyl(bm_fcage, 0.007, 0.68, (0.0, fy, 2.33), (math.pi * 0.5, 0.0, a), segs=5)
        # Motor dome + 3 pitched metallic blades
        bm_add_cyl(bm_fblade, 0.095, 0.065, (0.0, fy, 2.39), segs=12)
        for bi in range(3):
            a = bi * math.tau / 3.0 + 0.3
            bx = math.cos(a) * 0.19
            by = fy + math.sin(a) * 0.19
            bm_add_box(bm_fblade, (0.28, 0.092, 0.010), (bx, by, 2.385), (0.18, 0.0, a))
    finalize_mesh(bm_fcage, "CeilingFanCages", col, mats["iron"], ao_min=0.58)
    finalize_mesh(bm_fblade, "CeilingFanBlades", col, mats["steel"], ao_min=0.72)

    # 9. Emergency alarm chain pull handle
    bm_chain = bmesh.new()
    bm_red = bmesh.new()
    bm_add_box(bm_red, (0.14, 0.24, 0.11), (0.94, 3.2, 2.30), bevel=0.01)
    for link in range(5):
        bm_add_torus(bm_chain, 0.018, 0.005, (0.94, 3.2, 2.20 - link * 0.036), (math.pi * 0.5 if link % 2 else 0.0, math.pi * 0.5, 0.0), major_segs=8, minor_segs=4)
    bm_add_box(bm_red, (0.025, 0.13, 0.09), (0.94, 3.2, 1.98), bevel=0.008)
    finalize_mesh(bm_chain, "AlarmChainLinks", col, mats["steel"], ao_min=0.7)
    finalize_mesh(bm_red, "AlarmChainHandle", col, mats["red_paint"], ao_min=0.68)

    # 10. Framed Fictional Posters, Route Map, Rules Sheet, No Smoking, Coach Number
    bm_ads = bmesh.new()
    bm_frames = bmesh.new()
    # Helper to place upright poster facing along +X or -X or +Y or -Y
    poster_specs = [
        # (center_x, center_y, center_z, w, h, facing, tile_idx)  (cols=4, rows=2 -> tile 0..7)
        (-HALF_W + 0.148, 3.2, 2.08, 0.42, 0.22, "+X", 5),    # Harbour Route Strip above left rack
        (HALF_W - 0.148, 3.2, 2.08, 0.42, 0.22, "-X", 0),     # Kadak Chai ad above right rack
        (-HALF_W + 0.148, -3.2, 2.08, 0.42, 0.22, "+X", 7),   # Night Clinic ad
        (HALF_W - 0.148, -3.2, 2.08, 0.42, 0.22, "-X", 3),    # Missing Person poster
        (-1.26, HALF_L - 0.17, 1.48, 0.58, 0.88, "-Y", 4),    # Rules of the Last Fast (front bulkhead!)
        (1.22, HALF_L - 0.17, 1.88, 0.36, 0.52, "-Y", 1),     # No Smoking plate
        (-1.22, -HALF_L + 0.17, 1.56, 0.44, 0.64, "+Y", 2),   # Emergency Alarm Chain plate
        (1.18, HALF_L - 0.17, 1.02, 0.34, 0.34, "-Y", 6),     # Coach 07 plate (top half of tile 6)
    ]
    for cx, cy, cz, pw, ph, facing, tidx in poster_specs:
        u0, v0, u1, v1 = swatch_uv(tidx, cols=4, rows=2)
        if tidx == 6:
            v0 = v0 + (v1 - v0) * 0.5  # use Coach 07 half
        hw, hh = pw * 0.5, ph * 0.5
        if facing == "+X":
            bm_add_quad_uv(bm_ads, (cx, cy - hw, cz - hh), (cx, cy + hw, cz - hh), (cx, cy + hw, cz + hh), (cx, cy - hw, cz + hh), u0, v0, u1, v1)
            bm_add_box(bm_frames, (0.018, pw + 0.04, ph + 0.04), (cx - 0.01, cy, cz))
        elif facing == "-X":
            bm_add_quad_uv(bm_ads, (cx, cy + hw, cz - hh), (cx, cy - hw, cz - hh), (cx, cy - hw, cz + hh), (cx, cy + hw, cz + hh), u0, v0, u1, v1)
            bm_add_box(bm_frames, (0.018, pw + 0.04, ph + 0.04), (cx + 0.01, cy, cz))
        elif facing == "-Y":
            bm_add_quad_uv(bm_ads, (cx - hw, cy, cz - hh), (cx + hw, cy, cz - hh), (cx + hw, cy, cz + hh), (cx - hw, cy, cz + hh), u0, v0, u1, v1)
            bm_add_box(bm_frames, (pw + 0.04, 0.018, ph + 0.04), (cx, cy + 0.01, cz))
        else:  # "+Y"
            bm_add_quad_uv(bm_ads, (cx + hw, cy, cz - hh), (cx - hw, cy, cz - hh), (cx - hw, cy, cz + hh), (cx + hw, cy, cz + hh), u0, v0, u1, v1)
            bm_add_box(bm_frames, (pw + 0.04, 0.018, ph + 0.04), (cx, cy - 0.01, cz))

    finalize_mesh(bm_ads, "CoachPosters", col, mats["ads"], box_uv=False, recalc_normals=False, ao_min=0.82)
    finalize_mesh(bm_frames, "PosterFrames", col, mats["iron"], ao_min=0.58)


def build_standalone_fan(col: bpy.types.Collection, mats: dict[str, bpy.types.Material]) -> None:
    """Standalone spinning ceiling fan rotor (origin at mount hub) for anomaly spin reversal."""
    bm = bmesh.new()
    bm_add_cyl(bm, 0.095, 0.07, (0.0, 0.0, -0.02), segs=14)
    bm_add_cyl(bm, 0.025, 0.08, (0.0, 0.0, 0.03), segs=10)
    for bi in range(3):
        a = bi * math.tau / 3.0
        bm_add_box(bm, (0.30, 0.095, 0.010), (math.cos(a) * 0.19, math.sin(a) * 0.19, -0.02), (0.18, 0.0, a))
    finalize_mesh(bm, "CeilingFanRotor", col, mats["steel"], smooth=True, ao_min=0.72)


def build_standalone_strap(col: bpy.types.Collection, mats: dict[str, bpy.types.Material]) -> None:
    """Standalone hanging strap (origin at grab rail pivot) for dynamic sway."""
    bm_w = bmesh.new()
    bm_add_cyl(bm_w, 0.022, 0.034, (0.0, 0.0, 0.0), (math.pi * 0.5, 0.0, 0.0), segs=8)
    bm_add_box(bm_w, (0.012, 0.032, 0.22), (0.0, 0.0, -0.11))
    finalize_mesh(bm_w, "GrabStrapWeb", col, mats["strap_web"], ao_min=0.68)
    bm_r = bmesh.new()
    bm_add_torus(bm_r, 0.046, 0.012, (0.0, 0.0, -0.26), (0.0, math.pi * 0.5, 0.0), major_segs=14, minor_segs=8)
    finalize_mesh(bm_r, "GrabStrapHandle", col, mats["strap_ring"], smooth=True, ao_min=0.75)


def build_end_door(col: bpy.types.Collection, mats: dict[str, bpy.types.Material]) -> None:
    """Connecting door at the front (+Y) bulkhead: a sliding leaf (animated, action `open`) plus the
    short rubber-bellows gangway behind it, ending in the next coach's closed, lit door.
    The game places one at each end (the rear one rotated 180°) and plays `open` / backwards."""
    face_y = HALF_L  # outer face of the bulkhead
    # --- sliding leaf (object origin on the hinge-free sliding axis; mesh local to it)
    bm_leaf = bmesh.new()
    bm_kick = bmesh.new()
    bm_gask = bmesh.new()
    bm_lglass = bmesh.new()
    lw, lt = END_DOOR_W + 0.06, 0.045
    win_w, win_z0, win_z1 = 0.54, 1.22, 1.80
    bm_add_box(bm_leaf, (lw, lt, win_z0), (0.0, 0.0, win_z0 * 0.5), bevel=0.006)
    bm_add_box(bm_leaf, (lw, lt, END_DOOR_H - win_z1), (0.0, 0.0, (win_z1 + END_DOOR_H) * 0.5), bevel=0.006)
    stile = (lw - win_w) * 0.5
    for sx in (-1.0, 1.0):
        bm_add_box(bm_leaf, (stile, lt, win_z1 - win_z0), (sx * (win_w * 0.5 + stile * 0.5), 0.0, (win_z0 + win_z1) * 0.5))
        # Rubber window gasket
        bm_add_box(bm_gask, (0.026, lt + 0.012, win_z1 - win_z0), (sx * (win_w * 0.5 - 0.013), 0.0, (win_z0 + win_z1) * 0.5))
    for gz in (win_z0 + 0.013, win_z1 - 0.013):
        bm_add_box(bm_gask, (win_w, lt + 0.012, 0.026), (0.0, 0.0, gz))
    bm_add_box(bm_lglass, (win_w - 0.04, 0.010, win_z1 - win_z0 - 0.04), (0.0, 0.0, (win_z0 + win_z1) * 0.5))
    # Stainless kick plate both faces + vertical pull handles on the leading (−X) edge
    for fy in (-1.0, 1.0):
        bm_add_box(bm_kick, (lw - 0.04, 0.004, 0.24), (0.0, fy * (lt * 0.5 + 0.002), 0.14))
        bm_add_cyl(bm_kick, 0.013, 0.34, (-lw * 0.5 + 0.09, fy * (lt * 0.5 + 0.045), 1.02), segs=8)
        for hz in (0.87, 1.17):
            bm_add_cyl(bm_kick, 0.009, 0.045, (-lw * 0.5 + 0.09, fy * (lt * 0.5 + 0.022), hz), (math.pi * 0.5, 0.0, 0.0), segs=6)
    leaf_loc = (0.0, face_y + 0.035, 0.0)
    leaf = finalize_mesh(bm_leaf, "EndDoorLeaf", col, mats["door_paint"], uv_scale=0.9, ao_min=0.6, location=leaf_loc)
    for bm_part, nm, mat, ao in ((bm_kick, "EndDoorLeafSteel", mats["steel"], True), (bm_gask, "EndDoorLeafGasket", mats["rubber"], True), (bm_lglass, "EndDoorLeafGlass", mats["glass"], False)):
        part = finalize_mesh(bm_part, nm, col, mat, smooth=(nm == "EndDoorLeafSteel"), bake_ao=ao, ao_min=0.7)
        part.parent = leaf

    # --- gangway: tread floor, rubber bellows ribs, roof, a caged bulb and the next coach's door
    gw_len = 1.15
    gw_w = END_DOOR_W + 0.30
    bm_gw = bmesh.new()
    bm_floor = bmesh.new()
    bm_add_box(bm_floor, (gw_w, gw_len, 0.04), (0.0, face_y + gw_len * 0.5, -0.02))
    for i in range(9):
        y = face_y + 0.08 + i * (gw_len - 0.16) / 8.0
        depth = 0.10 if i % 2 == 0 else 0.04
        for sx in (-1.0, 1.0):
            bm_add_box(bm_gw, (depth, 0.07, END_DOOR_H + 0.25), (sx * (gw_w * 0.5 + depth * 0.5), y, (END_DOOR_H + 0.25) * 0.5))
        bm_add_box(bm_gw, (gw_w + 0.2, 0.07, depth), (0.0, y, END_DOOR_H + 0.25 + depth * 0.5))
    finalize_mesh(bm_gw, "GangwayBellows", col, mats["rubber"], uv_scale=1.0, ao_min=0.3)
    finalize_mesh(bm_floor, "GangwayFloor", col, mats["floor"], uv_scale=1.1, ao_min=0.35)
    # The neighbouring coach's own (closed) door, lit warm from inside
    bm_far = bmesh.new()
    far_y = face_y + gw_len + 0.03
    bm_add_box(bm_far, (gw_w + 0.4, 0.06, END_DOOR_H + 0.4), (0.0, far_y + 0.03, (END_DOOR_H + 0.4) * 0.5))
    finalize_mesh(bm_far, "GangwayFarDoor", col, mats["door_paint"], uv_scale=0.9, ao_min=0.35)
    bm_far_win = bmesh.new()
    bm_add_box(bm_far_win, (win_w - 0.04, 0.012, win_z1 - win_z0 - 0.04), (0.0, far_y - 0.004, (win_z0 + win_z1) * 0.5))
    finalize_mesh(bm_far_win, "GangwayFarWindow", col, mats["far_window_emi"], bake_ao=False)
    bm_bulb = bmesh.new()
    bm_add_sphere(bm_bulb, 0.05, (0.0, face_y + gw_len * 0.5, END_DOOR_H + 0.12), segs=8, rings=6)
    finalize_mesh(bm_bulb, "GangwayBulb", col, mats["bulb_emi"], smooth=True, bake_ao=False)

    # --- animation: unlatch nudge, then slide into the bulkhead pocket (24 fps, Godot plays it backwards to close)
    scene = bpy.context.scene
    scene.render.fps = 24
    leaf.animation_data_create()
    keys = ((1, 0.0), (4, 0.035), (7, 0.02), (END_DOOR_OPEN_FRAMES, END_DOOR_SLIDE))
    for frame, x in keys:
        leaf.location.x = x
        leaf.keyframe_insert(data_path="location", index=0, frame=frame)
    leaf.location.x = 0.0
    act = leaf.animation_data.action
    act.name = "open"
    leaf.animation_data.action = None
    track = leaf.animation_data.nla_tracks.new()
    track.name = "open"
    track.strips.new("open", 1, act)


def build_coach13_overlay(col: bpy.types.Collection, mats: dict[str, bpy.types.Material]) -> None:
    """Horror overlay delta for Coach 13 (<= 3,000 tris): rusted chains, red strobes, Coach 13 glowing sign."""
    bm_chain = bmesh.new()
    # Crossed heavy interlocking rusted chains sealing the Coach 13 vestibule door
    for z_start, z_end in ((1.68, 0.58), (0.58, 1.68)):
        steps = 22
        for i in range(steps):
            t = i / (steps - 1)
            x = -0.58 + t * 1.16
            z = z_start + (z_end - z_start) * t
            bm_add_torus(bm_chain, 0.038, 0.012, (x, -HALF_L + 0.27, z), (0.0 if i % 2 else math.pi * 0.5, 0.65, 0.0), major_segs=6, minor_segs=4)
    # Loose sagging ceiling conduit + peeling plate
    bm_add_box(bm_chain, (0.85, 1.25, 0.02), (0.35, -3.5, 2.28), (0.28, -0.22, 0.14))
    finalize_mesh(bm_chain, "Coach13Chains", col, mats["rust_chain"], ao_min=0.45)

    # Red glowing emergency strips along ceiling spine (kept clear above Coach 13 sign!)
    bm_red = bmesh.new()
    for ly in (-8.0, -4.0, 0.0, 4.0, 8.0):
        bm_add_box(bm_red, (0.18, 1.40, 0.035), (0.0, ly, 2.43))
    bm_add_box(bm_red, (0.64, 0.04, 0.055), (0.0, -HALF_L + 0.24, 2.34))
    finalize_mesh(bm_red, "Coach13RedStrips", col, mats["red_emi"], bake_ao=False)

    # Glowing Coach 13 placard (lower half of tile 6)
    bm_sign = bmesh.new()
    u0, v0, u1, v1 = swatch_uv(6, cols=4, rows=2)
    v1 = v0 + (v1 - v0) * 0.5
    bm_add_quad_uv(bm_sign, (0.28, -HALF_L + 0.23, 1.72), (-0.28, -HALF_L + 0.23, 1.72), (-0.28, -HALF_L + 0.23, 2.28), (0.28, -HALF_L + 0.23, 2.28), u0, v0, u1, v1)
    finalize_mesh(bm_sign, "Coach13NumberSign", col, mats["ads"], box_uv=False, recalc_normals=False, bake_ao=False)


def build_coach_exterior(col: bpy.types.Collection, mats: dict[str, bpy.types.Material]) -> None:
    """Complete weathered EMU exterior shell, motorman nose, twin bogies, wheels, pantograph."""
    bm_body = bmesh.new()
    # Exterior corrugated side skirt & outer shell slightly outside interior walls
    bm_add_box(bm_body, (WIDTH + 0.08, LENGTH + 0.08, 0.52), (0.0, 0.0, -0.34))  # underframe skirt
    for sx in (-1.0, 1.0):
        bays = [(-HALF_L, -6.4 - DOOR_W * 0.5), (-6.4 + DOOR_W * 0.5, -DOOR_W * 0.5), (DOOR_W * 0.5, 6.4 - DOOR_W * 0.5), (6.4 + DOOR_W * 0.5, HALF_L)]
        for y0, y1 in bays:
            cy = (y0 + y1) * 0.5
            ly = y1 - y0
            bm_add_box(bm_body, (0.06, ly, 1.08), (sx * (HALF_W + 0.03), cy, 0.50))
            bm_add_box(bm_body, (0.06, ly, 0.28), (sx * (HALF_W + 0.03), cy, 1.98))
        bm_add_box(bm_body, (0.06, LENGTH + 0.06, 0.24), (sx * (HALF_W + 0.03), 0.0, 2.18))
    # Rounded exterior roof shell
    segs = 12
    prev_row = None
    for iy in range(2):
        y = -HALF_L - 0.05 if iy == 0 else HALF_L + 0.05
        row = [bm_body.verts.new((_vault_point(-1.0 + (ix / segs) * 2.0)[0] * 1.02, y, _vault_point(-1.0 + (ix / segs) * 2.0)[1] + 0.09)) for ix in range(segs + 1)]
        if prev_row is not None:
            for ix in range(segs):
                bm_body.faces.new((prev_row[ix], prev_row[ix + 1], row[ix + 1], row[ix]))
        prev_row = row

    # Front motorman cab nose (+Y) with flush roof cap, sloped mask, recessed windshield & wipers
    # Cab front: lower nose block + raked upper face with two windscreen openings (glass added below).
    # The ends are their own object (CoachExteriorEnds): the game rides a middle coach and hides them
    # so its connecting doors open into the gangway; the intro film's lead coach keeps its cab.
    bm_ends = bmesh.new()
    bm_add_box(bm_ends, (WIDTH + 0.04, 0.30, 1.22), (0.0, HALF_L + 0.14, 0.53), bevel=0.05, segments=2)
    rake = 0.12  # the windscreen band leans back ~7°
    for wx0, wx1 in ((-HALF_W - 0.02, -1.42), (-0.07, 0.07), (1.42, HALF_W + 0.02)):  # side posts + centre pillar
        bm_add_box(bm_ends, (wx1 - wx0, 0.22, 0.86), ((wx0 + wx1) * 0.5, HALF_L + 0.13, 1.57), (rake, 0.0, 0.0), bevel=0.02)
    bm_add_box(bm_ends, (WIDTH + 0.04, 0.24, 0.36), (0.0, HALF_L + 0.08, 2.17), (rake, 0.0, 0.0), bevel=0.04, segments=2)  # header
    bm_add_box(bm_ends, (WIDTH + 0.04, 0.16, 2.16), (0.0, -HALF_L - 0.08, 1.00), bevel=0.03)
    finalize_mesh(bm_ends, "CoachExteriorEnds", col, mats["ext"], uv_scale=0.18, ao_min=0.45)
    obj_ext = finalize_mesh(bm_body, "CoachExteriorBody", col, mats["ext"], uv_scale=0.18, box_uv=False, ao_min=0.45)
    # Height-aligned UV projection so ochre livery stripe & corrugated lower skirt wrap cleanly!
    bm_uv = bmesh.new()
    bm_uv.from_mesh(obj_ext.data)
    uvl = bm_uv.loops.layers.uv.verify()
    for f in bm_uv.faces:
        n = f.normal
        for loop in f.loops:
            co = loop.vert.co
            v = max(0.0, min(1.0, (co.z + 0.62) / 3.22))
            u = (co.y * 0.18) if abs(n.x) >= abs(n.y) else (co.x * 0.28)
            loop[uvl].uv = (u, v)
    bm_uv.to_mesh(obj_ext.data)
    bm_uv.free()

    # Bogies (2 twin-axle bogies resting at rail head z = -1.20), underframe equipment, cowcatcher, pantograph
    bm_mech = bmesh.new()
    bm_add_box(bm_mech, (3.20, 0.36, 0.38), (0.0, HALF_L + 0.22, -0.78), (0.22, 0.0, 0.0))  # cowcatcher
    bm_add_box(bm_mech, (0.34, 0.42, 0.22), (0.0, HALF_L + 0.38, -0.45))  # front coupler
    bm_add_box(bm_mech, (0.34, 0.42, 0.22), (0.0, -HALF_L - 0.30, -0.45))  # rear coupler
    for by in (-6.8, 6.8):
        # Side bogie frames
        for sx in (-1.0, 1.0):
            bm_add_box(bm_mech, (0.14, 3.60, 0.28), (sx * 1.12, by, -0.76))
            for sy in (-0.9, 0.9):
                bm_add_cyl(bm_mech, 0.11, 0.28, (sx * 1.12, by + sy, -0.60), segs=8)  # spring coil
        # Axles + flanged broad-gauge wheelsets (gauge 1.676 m -> x = +-0.838)
        for ay in (-1.35, 1.35):
            bm_add_cyl(bm_mech, 0.08, 2.28, (0.0, by + ay, -0.78), (0.0, math.pi * 0.5, 0.0), segs=8)
            for sx in (-1.0, 1.0):
                bm_add_cyl(bm_mech, 0.42, 0.12, (sx * 0.838, by + ay, -0.78), (0.0, math.pi * 0.5, 0.0), segs=16)
                bm_add_cyl(bm_mech, 0.46, 0.03, (sx * 0.775, by + ay, -0.78), (0.0, math.pi * 0.5, 0.0), segs=16)
    # Underframe battery boxes & air tanks
    bm_add_box(bm_mech, (2.4, 2.8, 0.46), (0.0, 0.0, -0.72))
    for tx in (-0.9, 0.9):
        bm_add_cyl(bm_mech, 0.18, 1.8, (tx, -2.8, -0.68), (math.pi * 0.5, 0.0, 0.0), segs=10)
    # Roof resistor banks + pantograph diamond frame
    bm_add_box(bm_mech, (1.6, 2.2, 0.22), (0.0, 4.2, 2.74))
    bm_add_box(bm_mech, (1.4, 1.6, 0.16), (0.0, -4.5, 2.72))
    bm_add_cyl(bm_mech, 0.035, 1.5, (-0.5, -4.5, 3.22), (0.55, 0.0, 0.0), segs=6)
    bm_add_cyl(bm_mech, 0.035, 1.5, (0.5, -4.5, 3.22), (0.55, 0.0, 0.0), segs=6)
    bm_add_cyl(bm_mech, 0.032, 1.5, (-0.5, -4.1, 4.02), (-0.55, 0.0, 0.0), segs=6)
    bm_add_cyl(bm_mech, 0.032, 1.5, (0.5, -4.1, 4.02), (-0.55, 0.0, 0.0), segs=6)
    bm_add_box(bm_mech, (1.68, 0.14, 0.05), (0.0, -4.5, 4.46))  # collector bow contacting OHE at ~4.45m
    finalize_mesh(bm_mech, "CoachBogiesAndRoof", col, mats["iron"], smooth=False, ao_min=0.45)

    # Windscreens, wipers, destination strip and roof horns
    bm_ws = bmesh.new()
    for cx in (-0.745, 0.745):
        bm_add_box(bm_ws, (1.33, 0.02, 0.78), (cx, HALF_L + 0.17, 1.57), (rake, 0.0, 0.0))
    finalize_mesh(bm_ws, "CabWindscreens", col, mats["cab_glass"], bake_ao=False)
    bm_wp = bmesh.new()
    for cx in (-0.62, 0.86):
        bm_add_box(bm_wp, (0.62, 0.015, 0.018), (cx, HALF_L + 0.205, 1.24), (rake, 0.0, 0.35))
    for hx in (-0.35, 0.35):
        bm_add_cyl(bm_wp, 0.045, 0.28, (hx, HALF_L - 0.35, 2.78), (math.pi * 0.5, 0.0, 0.0), segs=8, radius_top=0.075)
    finalize_mesh(bm_wp, "CabWipersHorns", col, mats["iron"], ao_min=0.6)
    bm_ds = bmesh.new()
    bm_add_box(bm_ds, (1.1, 0.02, 0.16), (0.0, HALF_L + 0.215, 2.17), (rake, 0.0, 0.0))
    finalize_mesh(bm_ds, "CabDestinationStrip", col, mats["amber_emi"], bake_ao=False)

    # Twin front headlights & amber marker lights
    bm_hl = bmesh.new()
    for hx in (-0.98, 0.98):
        bm_add_cyl(bm_hl, 0.13, 0.08, (hx, HALF_L + 0.30, 0.52), (math.pi * 0.5, 0.0, 0.0), segs=12)
    bm_add_cyl(bm_hl, 0.12, 0.08, (0.0, HALF_L + 0.06, 2.45), (math.pi * 0.5, 0.0, 0.0), segs=12)
    finalize_mesh(bm_hl, "Headlights", col, mats["headlight_emi"], bake_ao=False)
    bm_mk = bmesh.new()
    for mx in (-1.28, 1.28):
        bm_add_box(bm_mk, (0.18, 0.06, 0.10), (mx, HALF_L + 0.30, 0.80))
    finalize_mesh(bm_mk, "MarkerLights", col, mats["amber_emi"], bake_ao=False)


def main(render_dir: Path | None = None) -> dict:
    import lf_common
    lf_common.AO_EDGE_RES = 0.6  # coach interior budget 25,000 tris; build_all runs builders in one session
    scene = reset_scene("LastFast_Coach")
    set_world_night(scene, (0.012, 0.022, 0.044), 0.75)
    mats = build_materials()

    col_int = get_or_create_collection("trn_coach_interior")
    col_c13 = get_or_create_collection("trn_coach_13_overlay")
    col_ext = get_or_create_collection("trn_coach_exterior")
    col_fan = get_or_create_collection("trn_ceiling_fan")
    col_str = get_or_create_collection("trn_grab_strap")
    col_door = get_or_create_collection("trn_door_end")
    col_cam = get_or_create_collection("_preview_stage")

    build_coach_interior(col_int, mats)
    # The game hides these static meshes and spawns animated trn_grab_strap / trn_ceiling_fan instances
    # instead (coach_builder.gd), so keep them only for the preview render, not in the exported GLB.
    for preview_only in ("GrabStrapWebbing", "GrabStrapRings", "CeilingFanBlades"):
        obj = bpy.data.objects.get(preview_only)
        if obj is not None:
            link_to_collection(obj, col_cam)
    build_coach13_overlay(col_c13, mats)
    build_coach_exterior(col_ext, mats)
    build_standalone_fan(col_fan, mats)
    build_standalone_strap(col_str, mats)
    build_end_door(col_door, mats)

    # Position standalone exports off-origin only if previewing? Better: keep at origin and hide during preview!
    col_fan.hide_render = True
    col_str.hide_render = True
    col_c13.hide_render = True
    col_ext.hide_render = False

    # Realistic fluorescent + sodium exterior spill lighting for preview renders
    for ly in (-8.0, -4.0, 0.0, 4.0, 8.0):
        add_area_light(f"TubeLight_{ly}", col_cam, (0.0, ly, 2.38), (0.0, 0.0, 0.0), 115.0, (0.76, 0.96, 1.0), 0.22, 1.35)
    add_point_light("SodiumSpillL", col_cam, (-4.2, 0.0, 2.4), 260.0, (1.0, 0.58, 0.20), 0.35)
    add_point_light("SodiumSpillR", col_cam, (4.2, 6.4, 2.2), 180.0, (1.0, 0.52, 0.16), 0.35)

    # Save master coach .blend
    BLEND_DIR.mkdir(parents=True, exist_ok=True)
    blend_path = BLEND_DIR / "coach_interior.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    # Export all 6 GLBs
    exports = [
        export_collection_glb("trn_coach_interior", "train/trn_coach_interior.glb"),
        export_collection_glb("trn_coach_13_overlay", "train/trn_coach_13_overlay.glb"),
        export_collection_glb("trn_coach_exterior", "train/trn_coach_exterior.glb"),
        export_collection_glb("trn_ceiling_fan", "train/trn_ceiling_fan.glb"),
        export_collection_glb("trn_grab_strap", "train/trn_grab_strap.glb"),
        export_collection_glb("trn_door_end", "train/trn_door_end.glb"),
    ]

    # Render stunning interior & exterior preview shots
    previews = []
    if render_dir is not None:
        cam_int = add_camera("CamInterior", col_cam, (0.48, -6.2, 1.48), (-0.42, 4.5, 1.24), lens_mm=24.0)
        previews.append(render_preview(scene, cam_int, render_dir / "coach_interior.png", 960, 540, 24))

        # Coach 13 red preview
        col_c13.hide_render = False
        red_l = add_area_light("RedC13", col_cam, (0.0, -2.0, 2.2), (0.0, 0.0, 0.0), 160.0, (1.0, 0.12, 0.08), 0.4, 8.0)
        for o in col_cam.objects:
            if o.name.startswith("TubeLight_"):
                o.data.energy = 10.0
                o.data.color = (1.0, 0.14, 0.10)
        cam_c13 = add_camera("CamCoach13", col_cam, (-0.35, -3.5, 1.38), (0.0, -10.2, 1.45), lens_mm=26.0)
        previews.append(render_preview(scene, cam_c13, render_dir / "coach_13.png", 960, 540, 24))
        bpy.data.objects.remove(red_l, do_unlink=True)
        col_c13.hide_render = True
        for o in col_cam.objects:
            if o.name.startswith("TubeLight_"):
                o.data.energy = 115.0
                o.data.color = (0.76, 0.96, 1.0)

        # Exterior 3/4 night shot
        cam_ext = add_camera("CamExterior", col_cam, (-10.5, 17.5, 2.2), (0.0, 4.0, 0.9), lens_mm=32.0)
        add_point_light("ExtKey", col_cam, (-11.0, 14.0, 5.5), 1400.0, (1.0, 0.66, 0.30), 0.8)
        previews.append(render_preview(scene, cam_ext, render_dir / "coach_exterior.png", 960, 540, 24))

    # Re-save with nice default interior camera view
    scene.camera = bpy.data.objects.get("CamInterior")
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    return {"blend": str(blend_path), "exports": exports, "previews": previews}


if __name__ == "__main__":
    pdir = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    print(main(pdir))
