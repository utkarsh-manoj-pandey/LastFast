"""Build exterior biome scroll segments (18m modules, <= 3,000 tris each) and Hero CSMT-inspired Gothic Terminus Arch Bay."""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bmesh
import bpy
from mathutils import Vector

from lf_common import (
    BLEND_DIR,
    TEX_ENV,
    add_camera,
    add_point_light,
    bm_add_box,
    bm_add_cyl,
    bm_add_sphere,
    export_collection_glb,
    finalize_mesh,
    get_or_create_collection,
    make_pbr_tex_mat,
    make_solid_mat,
    render_preview,
    reset_scene,
    set_world_night,
)

SEG_LEN = 18.0


def build_materials() -> dict[str, bpy.types.Material]:
    return {
        "apts": make_pbr_tex_mat("mat_mumbai_apartments", TEX_ENV, "tex_mumbai_apartments", normal_strength=1.25, emission_strength=3.6),
        "harbour": make_pbr_tex_mat("mat_harbour_industrial", TEX_ENV, "tex_harbour_industrial", normal_strength=1.35),
        "gothic": make_pbr_tex_mat("mat_gothic_stone", TEX_ENV, "tex_gothic_stone", normal_strength=1.4),
        "rock": make_pbr_tex_mat("mat_ghats_rock_bark", TEX_ENV, "tex_ghats_rock_bark", normal_strength=1.5),
        "tarp": make_pbr_tex_mat("mat_wood_tarp_concrete", TEX_ENV, "tex_wood_tarp_concrete", normal_strength=1.3),
        "steel": make_pbr_tex_mat("mat_rusted_steel", TEX_ENV, "tex_rusted_steel", normal_strength=1.25),
        "roof": make_pbr_tex_mat("mat_corrugated_iron", TEX_ENV, "tex_corrugated_iron", normal_strength=1.35),
        "wall": make_pbr_tex_mat("mat_station_wall", TEX_ENV, "tex_station_wall", normal_strength=1.2),
        "platform": make_pbr_tex_mat("mat_station_platform", TEX_ENV, "tex_station_platform", normal_strength=1.1),
        "slab": make_pbr_tex_mat("mat_platform_slab", TEX_ENV, "tex_platform_slab", normal_strength=1.1),
        "ballast": make_pbr_tex_mat("mat_ballast_track", TEX_ENV, "tex_ballast_track", normal_strength=1.4),
        "rail": make_solid_mat("mat_rail_head", (0.48, 0.50, 0.52), roughness=0.25, metallic=0.92),
        "water": make_solid_mat("mat_monsoon_sea", (0.015, 0.045, 0.072), roughness=0.12, metallic=0.45, coat_weight=0.75),
        "foliage": make_solid_mat("mat_monsoon_foliage", (0.055, 0.11, 0.058), roughness=0.78),
        "beacon_red": make_solid_mat("mat_beacon_red_emi", (1.0, 0.12, 0.10), roughness=0.15, emission=(1.0, 0.10, 0.08), emission_strength=14.0),
        "sodium_emi": make_solid_mat("mat_sodium_emi", (1.0, 0.72, 0.28), roughness=0.15, emission=(1.0, 0.60, 0.16), emission_strength=11.0),
        "flare_emi": make_solid_mat("mat_flare_emi", (1.0, 0.44, 0.10), roughness=0.2, emission=(1.0, 0.42, 0.08), emission_strength=16.0),
        "globe_emi": make_solid_mat("mat_heritage_globe_emi", (1.0, 0.84, 0.52), roughness=0.16, emission=(1.0, 0.76, 0.40), emission_strength=10.0),
        "metro_white": make_solid_mat("mat_metro_concrete", (0.62, 0.66, 0.68), roughness=0.62),
        "tank": make_solid_mat("mat_water_tank_plastic", (0.035, 0.036, 0.04), roughness=0.55),
    }


FLOOR_H = 3.0          # one tex_mumbai_apartments cell = one 3 m floor x one 3 m bay
FACADE_CELLS = 16      # 16x16 cells per texture; 4 plaster groups of 4 columns
GROUND_Z = -1.55


def _cell_uv(col_i: int, row_i: int) -> tuple[float, float, float, float]:
    """UV rect of a facade cell (row 0 = top row of the image)."""
    u0 = col_i / FACADE_CELLS
    v1 = 1.0 - row_i / FACADE_CELLS
    return u0, v1 - 1.0 / FACADE_CELLS, u0 + 1.0 / FACADE_CELLS, v1


def _quad(bm: bmesh.types.BMesh, uvl, pts, uvs) -> None:
    f = bm.faces.new([bm.verts.new(p) for p in pts])
    for loop, uv in zip(f.loops, uvs):
        loop[uvl].uv = uv


def _plaster_uv(group: int) -> tuple[float, float, float, float]:
    """A window-free patch (slab-ledge band) inside a plaster group, for roofs/parapets/chajjas."""
    u0, v0, u1, v1 = _cell_uv(group * 4, 3)
    return u0 + (u1 - u0) * 0.02, v1 - (v1 - v0) * 0.09, u0 + (u1 - u0) * 0.18, v1 - (v1 - v0) * 0.01


def _mumbai_building(bm: bmesh.types.BMesh, bm_tank: bmesh.types.BMesh, rng, x_face: float, side: float,
                     y0: float, y1: float, depth: float, floors: int, group: int) -> None:
    """One Mumbai housing block. side=-1: building lies at x < x_face (its facade faces +x, the track)."""
    uvl = bm.loops.layers.uv.verify()
    x_back = x_face + side * depth
    z0, z1 = GROUND_Z, GROUND_Z + floors * FLOOR_H
    width = y1 - y0
    row0 = rng.randrange(0, FACADE_CELLS - floors + 1)

    def facade(p_a, p_b, length: float) -> None:
        # split into chunks of <= 4 bays so the UVs stay inside this building's plaster group
        bays = max(1, round(length / FLOOR_H))
        start = 0
        while start < bays:
            n = min(4, bays - start)
            c0 = group * 4 + rng.randrange(0, 4 - n + 1)
            t0, t1 = start / bays, (start + n) / bays
            a = p_a.lerp(p_b, t0)
            b = p_a.lerp(p_b, t1)
            u0, _v, _u, v_top = _cell_uv(c0, row0)
            u1 = (c0 + n) / FACADE_CELLS
            v_bot = v_top - floors / FACADE_CELLS
            _quad(bm, uvl, [(a.x, a.y, z0), (b.x, b.y, z0), (b.x, b.y, z1), (a.x, a.y, z1)],
                  [(u0, v_bot), (u1, v_bot), (u1, v_top), (u0, v_top)])
            start += n

    from mathutils import Vector as V
    # front (towards the track), two side walls; the back is never visible from the train.
    if side < 0:
        facade(V((x_face, y1, 0)), V((x_face, y0, 0)), width)
        facade(V((x_back, y1, 0)), V((x_face, y1, 0)), depth)
        facade(V((x_face, y0, 0)), V((x_back, y0, 0)), depth)
    else:
        facade(V((x_face, y0, 0)), V((x_face, y1, 0)), width)
        facade(V((x_face, y1, 0)), V((x_back, y1, 0)), depth)
        facade(V((x_back, y0, 0)), V((x_face, y0, 0)), depth)
    pu0, pv0, pu1, pv1 = _plaster_uv(group)
    puv = [(pu0, pv0), (pu1, pv0), (pu1, pv1), (pu0, pv1)]
    xa, xb = min(x_face, x_back), max(x_face, x_back)
    _quad(bm, uvl, [(xa, y0, z1), (xb, y0, z1), (xb, y1, z1), (xa, y1, z1)], puv)  # roof

    def plaster_box(size, center) -> None:
        vs = bm_add_box(bm, size, center)
        vset = set(vs)
        for f in bm.faces:
            if all(v in vset for v in f.verts):
                for loop, uv in zip(f.loops, puv):
                    loop[uvl].uv = uv

    # chajja sunshades over every upper-floor window band on the track side
    for fl in range(1, floors):
        zc = GROUND_Z + fl * FLOOR_H - 0.62
        plaster_box((0.55, width + 0.3, 0.09), (x_face - side * 0.27, (y0 + y1) * 0.5, zc))
    # roof parapet, lift machine room, black plastic water tanks
    for yy in (y0 + 0.08, y1 - 0.08):
        plaster_box((depth, 0.16, 0.95), ((xa + xb) * 0.5, yy, z1 + 0.47))
    plaster_box((0.16, width, 0.95), (x_face - side * 0.08, (y0 + y1) * 0.5, z1 + 0.47))
    plaster_box((2.4, 2.6, 2.6), (x_back - side * 1.6, y0 + 2.0, z1 + 1.3))
    for _ in range(rng.randrange(1, 3)):
        ty = rng.uniform(y0 + 1.0, y1 - 1.0)
        bm_add_cyl(bm_tank, 0.62, 1.3, (x_back - side * rng.uniform(2.0, depth - 1.0), ty, z1 + 0.65), segs=10)


def _noise_cliff(bm: bmesh.types.BMesh, x_near: float, x_far: float, z_near: float, z_far: float, nx: int, ny: int,
                 amp: float, seed: int) -> None:
    """Rock cutting beside the track: a displaced grid rising from x_near (at z_near) to x_far (z_far),
    with horizontal basalt ledges. Spans the whole segment so neighbouring copies meet edge to edge."""
    from mathutils import noise
    half = SEG_LEN * 0.5
    grid = []
    for j in range(ny + 1):
        y = -half + SEG_LEN * j / ny
        row = []
        for i in range(nx + 1):
            t = i / nx
            x = x_near + (x_far - x_near) * t
            z = z_near + (z_far - z_near) * (t ** 0.7)
            # periodic in y (sin/cos of the segment phase) so the seam between copies matches
            ph = (y + half) / SEG_LEN * math.tau
            n = noise.fractal(Vector((math.cos(ph) * 2.2 + seed, math.sin(ph) * 2.2, z * 0.18)), 0.6, 2.2, 4)
            ledge = 0.35 * math.sin(z * 1.6 + seed)
            edge = 0.0 if i in (0,) else 1.0
            row.append(bm.verts.new((x + math.copysign(1.0, x_far - x_near) * (n * amp + ledge) * edge, y, z + n * amp * 0.4 * edge)))
        grid.append(row)
    for j in range(ny):
        for i in range(nx):
            q = (grid[j][i], grid[j + 1][i], grid[j + 1][i + 1], grid[j][i + 1])
            bm.faces.new(q if x_far > x_near else tuple(reversed(q)))


def _monsoon_tree(bm_trunk: bmesh.types.BMesh, bm_leaf: bmesh.types.BMesh, rng, x: float, y: float, z: float, h: float) -> None:
    """Forked hardwood: tapered trunk, two limbs, three lumpy canopy clumps."""
    from mathutils import noise
    lean = rng.uniform(-0.12, 0.12)
    bm_add_cyl(bm_trunk, 0.24 * h / 7.0, h * 0.55, (x, y, z + h * 0.275), (lean, 0.0, 0.0), segs=6, radius_top=0.15 * h / 7.0)
    top = Vector((x, y + math.sin(lean) * h * 0.55, z + h * 0.55))
    clumps = []
    for k in range(3):
        a = rng.uniform(0.0, math.tau) if k else rng.uniform(-0.6, 0.6)
        ln = h * rng.uniform(0.28, 0.38)
        d = Vector((math.cos(a) * 0.55, math.sin(a) * 0.55, 0.85)).normalized()
        end = top + d * ln
        mid = (top + end) * 0.5
        rot = Vector((0.0, 0.0, 1.0)).rotation_difference(d).to_euler()
        if k < 2:
            bm_add_cyl(bm_trunk, 0.10 * h / 7.0, ln, tuple(mid), tuple(rot), segs=5, radius_top=0.05)
        clumps.append(end)
    for c in clumps:
        r = h * rng.uniform(0.20, 0.27)
        res = bmesh.ops.create_icosphere(bm_leaf, subdivisions=1, radius=r)
        for v in res["verts"]:
            n = noise.noise(v.co * (2.6 / r) + Vector((c.x, c.y, 0.0)))
            v.co = v.co * Vector((1.15, 1.15, 0.78)) * (1.0 + 0.32 * n) + c


def _add_dual_track(col: bpy.types.Collection, mats: dict[str, bpy.types.Material], name_prefix: str) -> None:
    bm_bl = bmesh.new()
    bm_add_box(bm_bl, (10.2, SEG_LEN, 0.26), (1.8, 0.0, -1.32))
    finalize_mesh(bm_bl, f"{name_prefix}_Ballast", col, mats["ballast"], uv_scale=0.35, ao_min=0.45)
    bm_rl = bmesh.new()
    for tx in (0.0, 4.4):
        for dx in (-0.838, 0.838):
            bm_add_box(bm_rl, (0.09, SEG_LEN, 0.12), (tx + dx, 0.0, -1.14))
    finalize_mesh(bm_rl, f"{name_prefix}_Rails", col, mats["rail"], ao_min=0.65)
    bm_m = bmesh.new()
    bm_add_box(bm_m, (0.24, 0.24, 6.8), (-3.15, 0.0, 2.0))
    bm_add_box(bm_m, (3.8, 0.14, 0.14), (-1.4, 0.0, 4.95))
    bm_add_cyl(bm_m, 0.016, SEG_LEN, (0.0, 0.0, 4.46), (math.pi * 0.5, 0.0, 0.0), segs=5)
    bm_add_cyl(bm_m, 0.014, SEG_LEN, (0.0, 0.0, 5.10), (math.pi * 0.5, 0.0, 0.0), segs=5)
    finalize_mesh(bm_m, f"{name_prefix}_OHE", col, mats["steel"], ao_min=0.52)


# --- night city layer -----------------------------------------------------------------------
# At night the outside of a Mumbai local is mostly *lights*: lit flats far across the nullah,
# sodium lamps along the line. These blocks are cheap (front + one side + roof ≈ 8 tris each)
# and use whole facade cells, so the apartment texture's emissive windows glow through the fog.

def _far_block(bm: bmesh.types.BMesh, rng, x_face: float, side: float, y0: float, y1: float,
               depth: float, floors: int) -> None:
    uvl = bm.loops.layers.uv.verify()
    x_back = x_face + side * depth
    z0, z1 = GROUND_Z, GROUND_Z + floors * FLOOR_H
    row0 = rng.randrange(0, FACADE_CELLS - floors + 1)

    def face(ax: float, ay: float, bx: float, by: float, length: float) -> None:
        bays = min(4, max(1, round(length / FLOOR_H)))
        c0 = rng.randrange(0, FACADE_CELLS - bays + 1)
        u0, _v, _u, v_top = _cell_uv(c0, row0)
        u1 = (c0 + bays) / FACADE_CELLS
        v_bot = v_top - floors / FACADE_CELLS
        _quad(bm, uvl, [(ax, ay, z0), (bx, by, z0), (bx, by, z1), (ax, ay, z1)],
              [(u0, v_bot), (u1, v_bot), (u1, v_top), (u0, v_top)])

    if side < 0:
        face(x_face, y1, x_face, y0, y1 - y0)
        face(x_back, y1, x_face, y1, depth)
    else:
        face(x_face, y0, x_face, y1, y1 - y0)
        face(x_face, y1, x_back, y1, depth)
    pu0, pv0, pu1, pv1 = _plaster_uv(rng.randrange(0, 4))
    xa, xb = min(x_face, x_back), max(x_face, x_back)
    _quad(bm, uvl, [(xa, y0, z1), (xb, y0, z1), (xb, y1, z1), (xa, y1, z1)],
          [(pu0, pv0), (pu1, pv0), (pu1, pv1), (pu0, pv1)])


def _add_night_city(col: bpy.types.Collection, mats: dict[str, bpy.types.Material], seed: int, prefix: str,
                    skyline_sides: tuple[float, ...] = (), skyline_x: tuple[float, float] = (34.0, 52.0),
                    floors: tuple[int, int] = (6, 13), lamp_sides: tuple[float, ...] = (), masts: bool = False) -> None:
    import random
    rng = random.Random(seed)
    half = SEG_LEN * 0.5
    if skyline_sides:
        bm = bmesh.new()
        for side in skyline_sides:
            y = -half
            while y < half - 2.0:
                w = min(rng.uniform(6.0, 11.5), half - y)
                x_face = side * rng.uniform(*skyline_x)
                _far_block(bm, rng, x_face, side, y, y + w, rng.uniform(8.0, 14.0), rng.randrange(floors[0], floors[1] + 1))
                y += w + rng.uniform(0.5, 3.0)
        finalize_mesh(bm, f"{prefix}_NightSkyline", col, mats["apts"], box_uv=False, bake_ao=False)
    if lamp_sides or masts:
        bm_p, bm_h = bmesh.new(), bmesh.new()
        for i, side in enumerate(lamp_sides):
            x = -5.9 if side < 0 else 8.6
            y = -half * 0.5 if i % 2 == 0 else half * 0.5
            bm_add_box(bm_p, (0.14, 0.14, 7.2), (x, y, GROUND_Z + 3.6))
            bm_add_box(bm_p, (1.3, 0.09, 0.09), (x - side * 0.6, y, GROUND_Z + 7.1))
            bm_add_box(bm_h, (0.55, 0.26, 0.14), (x - side * 1.2, y, GROUND_Z + 7.0))
        if masts:  # yard floodlight masts: tall lattice pole, a row of sodium heads
            for mx, my in ((24.0, -4.0), (-20.0, 5.0)):
                bm_add_box(bm_p, (0.5, 0.5, 22.0), (mx, my, GROUND_Z + 11.0))
                bm_add_box(bm_p, (3.2, 0.3, 0.3), (mx, my, GROUND_Z + 22.0))
                for k in (-1.2, 0.0, 1.2):
                    bm_add_box(bm_h, (0.7, 0.5, 0.35), (mx + k, my - 0.3, GROUND_Z + 21.6))
        finalize_mesh(bm_p, f"{prefix}_LampPoles", col, mats["steel"], ao_min=0.6)
        finalize_mesh(bm_h, f"{prefix}_LampHeads", col, mats["sodium_emi"], bake_ao=False)


# Which biomes get which night lights. Ghats / tunnel stay dark on purpose: that contrast is the point.
NIGHT_CITY = {
    "env_seg_harbour_docks": dict(seed=11, skyline_sides=(-1.0,), skyline_x=(42.0, 60.0), floors=(5, 10), masts=True),
    "env_seg_city_dense": dict(seed=12, skyline_sides=(-1.0, 1.0), skyline_x=(30.0, 46.0), floors=(8, 15), lamp_sides=(-1.0, 1.0)),
    "env_seg_sea_front": dict(seed=13, skyline_sides=(1.0,), skyline_x=(26.0, 40.0), floors=(7, 14)),
    "env_seg_creek_bridge": dict(seed=14, skyline_sides=(-1.0, 1.0), skyline_x=(60.0, 85.0), floors=(6, 14)),
    "env_seg_midc_industrial": dict(seed=15, lamp_sides=(-1.0, 1.0), masts=True),
    "env_seg_freight_corridor": dict(seed=16, skyline_sides=(1.0,), skyline_x=(55.0, 75.0), floors=(4, 9), lamp_sides=(-1.0,)),
    "env_seg_half_built": dict(seed=17, skyline_sides=(-1.0,), skyline_x=(45.0, 65.0), floors=(10, 15)),
    "env_seg_rural_karjat": dict(seed=18, lamp_sides=(1.0,)),
}


def build_biomes(mats: dict[str, bpy.types.Material]) -> list[tuple[str, str]]:
    exports: list[tuple[str, str]] = []

    def reg(name: str) -> bpy.types.Collection:
        exports.append((name, f"env/{name}.glb"))
        return get_or_create_collection(name)

    # 1. Harbour Docks (dockyard apron, gantry crane w/ bracing & cab, single-tile containers, red beacon)
    c = reg("env_seg_harbour_docks")
    _add_dual_track(c, mats, "Harbour")
    bm_apron = bmesh.new()
    bm_add_box(bm_apron, (44.0, SEG_LEN, 0.3), (2.0, 0.0, -1.50))
    finalize_mesh(bm_apron, "HarbourQuayGround", c, mats["slab"], uv_scale=0.14, ao_min=0.42)
    bm_cnt = bmesh.new()
    cnt_specs = [
        ((11.5, -3.5, 0.05), 0),
        ((11.5, -3.5, 2.65), 1),
        ((11.5, 3.8, 0.05), 2),
        ((-10.5, 2.0, 0.05), 3),
    ]
    for cpos, tile_i in cnt_specs:
        verts = bm_add_box(bm_cnt, (2.5, 6.2, 2.6), cpos)
        u0 = (tile_i % 2) * 0.5 + 0.03
        u1 = (tile_i % 2) * 0.5 + 0.47
        v1 = 1.0 - (tile_i // 2) * 0.5 - 0.03
        v0 = 1.0 - (tile_i // 2) * 0.5 - 0.47
        uvl_c = bm_cnt.loops.layers.uv.verify()
        vset = set(verts)
        for f in bm_cnt.faces:
            if all(v in vset for v in f.verts):
                for loop in f.loops:
                    co = loop.vert.co
                    tx = (co.y - cpos[1] + 3.1) / 6.2 if abs(f.normal.x) >= abs(f.normal.y) else (co.x - cpos[0] + 1.25) / 2.5
                    ty = (co.z - cpos[2] + 1.3) / 2.6 if abs(f.normal.z) < 0.7 else (co.x - cpos[0] + 1.25) / 2.5
                    loop[uvl_c].uv = (u0 + max(0.0, min(1.0, tx)) * (u1 - u0), v0 + max(0.0, min(1.0, ty)) * (v1 - v0))
    finalize_mesh(bm_cnt, "HarbourContainers", c, mats["harbour"], box_uv=False, ao_min=0.42)
    bm_cr = bmesh.new()
    for lx in (15.5, 19.5):
        for ly in (-3.2, 3.2):
            bm_add_box(bm_cr, (0.65, 0.65, 18.0), (lx, ly, 7.6))
        bm_add_box(bm_cr, (0.35, 8.8, 0.35), (lx, 0.0, 4.5), (0.62, 0.0, 0.0))
        bm_add_box(bm_cr, (0.35, 8.8, 0.35), (lx, 0.0, 4.5), (-0.62, 0.0, 0.0))
    bm_add_box(bm_cr, (20.0, 0.95, 0.95), (12.0, 0.0, 15.6))
    bm_add_box(bm_cr, (1.8, 1.6, 1.8), (13.5, -1.6, 13.8))  # operator cab
    bm_add_box(bm_cr, (0.85, 6.8, 0.85), (17.5, 0.0, 9.5))
    finalize_mesh(bm_cr, "DockGantryCrane", c, mats["steel"], ao_min=0.45)
    bm_bc = bmesh.new()
    bm_add_sphere(bm_bc, 0.28, (15.5, 0.0, 16.9), segs=8, rings=6)
    finalize_mesh(bm_bc, "HarbourBeacon", c, mats["beacon_red"], bake_ao=False)

    # 2. City Dense (Mumbai apartments with ledges, rooftop water tanks, chawl wall, sodium lamp)
    c = reg("env_seg_city_dense")
    _add_dual_track(c, mats, "City")
    import random
    rng = random.Random(4471)  # fixed seed: the exported segment is deterministic
    bm_b = bmesh.new()
    bm_tank = bmesh.new()
    half = SEG_LEN * 0.5
    # left side (x < 0): two blocks with a 1 m gully; right side: one long block + a lower chawl
    _mumbai_building(bm_b, bm_tank, rng, -10.8, -1.0, -half, -half + 8.4, 9.0, 6, 0)
    _mumbai_building(bm_b, bm_tank, rng, -11.6, -1.0, -half + 9.4, half, 8.0, 4, 1)
    _mumbai_building(bm_b, bm_tank, rng, 13.0, 1.0, -half, half - 6.4, 10.0, 7, 2)
    _mumbai_building(bm_b, bm_tank, rng, 12.2, 1.0, half - 5.6, half, 7.0, 3, 3)
    finalize_mesh(bm_b, "MumbaiApartments", c, mats["apts"], box_uv=False, ao_min=0.45, ao_res=0.0)
    finalize_mesh(bm_tank, "RooftopWaterTanks", c, mats["tank"], ao_min=0.5, ao_res=0.0)
    bm_gnd = bmesh.new()
    for xa, xb in ((-24.0, -3.4), (7.0, 28.0)):  # paved lanes between the track bed and the blocks
        bm_add_box(bm_gnd, (xb - xa, SEG_LEN, 0.1), ((xa + xb) * 0.5, 0.0, GROUND_Z - 0.05))
    finalize_mesh(bm_gnd, "CityGround", c, mats["slab"], uv_scale=0.3, ao_min=0.5, ao_res=0.0)
    bm_w = bmesh.new()
    bm_add_box(bm_w, (0.35, SEG_LEN, 2.1), (-5.8, 0.0, -0.2))
    finalize_mesh(bm_w, "CompoundWall", c, mats["wall"], uv_scale=0.35, ao_min=0.45)

    # 3. Sea Front (Marine Drive promenade parapet, tetrapods, curving sodium lamps, dark sea)
    c = reg("env_seg_sea_front")
    _add_dual_track(c, mats, "Sea")
    bm_pr = bmesh.new()
    bm_add_box(bm_pr, (5.5, SEG_LEN, 1.0), (-7.2, 0.0, -0.7))
    bm_add_box(bm_pr, (0.45, SEG_LEN, 0.95), (-9.7, 0.0, 0.25))  # promenade seawall
    finalize_mesh(bm_pr, "SeaPromenade", c, mats["slab"], uv_scale=0.25, ao_min=0.48)
    bm_sea = bmesh.new()
    bm_add_box(bm_sea, (36.0, SEG_LEN, 0.2), (-28.0, 0.0, -1.9))
    finalize_mesh(bm_sea, "ArabianSea", c, mats["water"], ao_min=0.7)
    bm_tp = bmesh.new()
    for iy in range(-6, 7, 3):
        bm_add_box(bm_tp, (0.9, 0.9, 0.9), (-11.0, iy, -1.3), (0.5, 0.4, iy * 0.7))
        bm_add_box(bm_tp, (0.8, 0.8, 0.8), (-11.6, iy + 1.1, -1.45), (0.2, 0.8, iy * 0.5))
    finalize_mesh(bm_tp, "Tetrapods", c, mats["wall"], ao_min=0.42)
    bm_s = bmesh.new()
    bm_add_sphere(bm_s, 0.22, (-9.2, 0.0, 4.6), segs=8, rings=6)
    finalize_mesh(bm_s, "QueensNecklaceLamp", c, mats["sodium_emi"], bake_ao=False)

    # 4. Creek Bridge (Vashi / Mahim steel girder truss bridge over dark tidal water)
    c = reg("env_seg_creek_bridge")
    _add_dual_track(c, mats, "Creek")
    bm_g = bmesh.new()
    for gx in (-2.8, 6.8):
        bm_add_box(bm_g, (0.42, SEG_LEN, 0.65), (gx, 0.0, 3.85))
        bm_add_box(bm_g, (0.42, SEG_LEN, 0.65), (gx, 0.0, -1.15))
        for vy in (-9.0, -4.5, 0.0, 4.5, 9.0):
            bm_add_box(bm_g, (0.32, 0.32, 5.0), (gx, vy, 1.35))
        for dy in (-6.75, -2.25, 2.25, 6.75):
            bm_add_box(bm_g, (0.24, 6.2, 0.24), (gx, dy, 1.35), (0.78, 0.0, 0.0))
    bm_add_cyl(bm_g, 0.85, 6.5, (2.0, 0.0, -4.5), segs=10)  # concrete bridge pier
    finalize_mesh(bm_g, "BridgeGirderTruss", c, mats["steel"], ao_min=0.45)
    bm_w = bmesh.new()
    bm_add_box(bm_w, (48.0, SEG_LEN, 0.2), (0.0, 0.0, -2.6))
    finalize_mesh(bm_w, "CreekWater", c, mats["water"], ao_min=0.65)

    # 5. Ghats Forest (Kasara / Khopoli basalt rock slope + monsoon jungle trees)
    c = reg("env_seg_ghats_forest")
    _add_dual_track(c, mats, "Ghats")
    import random
    rng = random.Random(9031)
    bm_rk = bmesh.new()
    _noise_cliff(bm_rk, -5.6, -19.0, -1.45, 13.0, 10, 9, 0.9, 3.0)   # cutting face on the left
    _noise_cliff(bm_rk, 7.4, 22.0, -1.45, 6.5, 8, 9, 0.7, 11.0)      # lower slope falling away on the right
    finalize_mesh(bm_rk, "GhatsBasaltSlope", c, mats["rock"], uv_scale=0.14, ao_min=0.40, smooth=True, ao_res=0.0)
    bm_tr = bmesh.new()
    bm_fl = bmesh.new()
    for tx, ty, tz, h in ((-8.0, -5.5, 1.2, 7.5), (-11.5, 3.8, 4.0, 8.5), (9.6, -4.0, 0.6, 7.0), (11.8, 5.2, 1.6, 9.0), (14.5, -0.5, 2.6, 6.0)):
        _monsoon_tree(bm_tr, bm_fl, rng, tx, ty, tz, h)
    finalize_mesh(bm_tr, "GhatsTrunks", c, mats["rock"], ao_min=0.45, ao_res=0.0)
    finalize_mesh(bm_fl, "GhatsCanopy", c, mats["foliage"], ao_min=0.40, smooth=True, ao_res=0.0)

    # 6. Tunnel Portal (Mumbra / Kalwa basalt arch tunnel)
    c = reg("env_seg_tunnel_portal")
    _add_dual_track(c, mats, "Tunnel")
    bm_tn = bmesh.new()
    bm_add_box(bm_tn, (5.5, SEG_LEN, 8.5), (-6.0, 0.0, 2.8))
    bm_add_box(bm_tn, (5.5, SEG_LEN, 8.5), (10.2, 0.0, 2.8))
    bm_add_box(bm_tn, (16.2, SEG_LEN, 3.6), (2.1, 0.0, 7.2))
    finalize_mesh(bm_tn, "TunnelRockCut", c, mats["rock"], uv_scale=0.18, ao_min=0.36)

    # 7. MIDC Industrial (chemical plant spheres, flare stack, steel piperack)
    c = reg("env_seg_midc_industrial")
    _add_dual_track(c, mats, "MIDC")
    bm_st = bmesh.new()
    bm_add_sphere(bm_st, 3.2, (13.5, -2.5, 2.8), segs=12, rings=8)
    bm_add_cyl(bm_st, 0.65, 20.0, (-13.0, 3.0, 8.5), segs=10, radius_top=0.35)
    bm_add_box(bm_st, (4.0, SEG_LEN, 1.2), (9.5, 0.0, 4.2))  # pipe bridge
    finalize_mesh(bm_st, "MIDCPlant", c, mats["steel"], ao_min=0.45)
    bm_fl = bmesh.new()
    bm_add_sphere(bm_fl, 0.85, (-13.0, 3.0, 19.2), (0.8, 0.8, 1.6), segs=8, rings=6)
    finalize_mesh(bm_fl, "MIDCFlare", c, mats["flare_emi"], bake_ao=False)

    # 8. Freight Corridor (Vasai–Diva–Panvel–Roha goods wagons parked parallel)
    c = reg("env_seg_freight_corridor")
    _add_dual_track(c, mats, "Freight")
    bm_wg = bmesh.new()
    for wy in (-4.8, 4.8):
        bm_add_box(bm_wg, (3.1, 8.8, 2.65), (4.4, wy, 0.65))
        bm_add_box(bm_wg, (2.8, 8.4, 0.45), (4.4, wy, -0.82))
    finalize_mesh(bm_wg, "FreightWagons", c, mats["harbour"], uv_scale=0.18, ao_min=0.42)

    # 9. Half Built (Uran line concrete viaduct columns + flapping blue tarp)
    c = reg("env_seg_half_built")
    _add_dual_track(c, mats, "Uran")
    bm_hb = bmesh.new()
    for sy in (-6.0, 0.0, 6.0):
        bm_add_box(bm_hb, (0.85, 0.85, 6.2), (-6.8, sy, 1.8))
        bm_add_box(bm_hb, (0.85, 0.85, 5.4), (9.2, sy, 1.4))
    bm_add_box(bm_hb, (3.4, SEG_LEN, 0.55), (-6.8, 0.0, 4.8))
    bm_add_box(bm_hb, (2.6, 8.0, 3.2), (9.2, 2.0, 1.2))
    finalize_mesh(bm_hb, "HalfBuiltViaduct", c, mats["tarp"], uv_scale=0.18, ao_min=0.44)

    # 10. Metro Elevated (sterile white concrete guideway + noise barrier)
    c = reg("env_seg_metro_elevated")
    bm_mt = bmesh.new()
    bm_add_box(bm_mt, (8.6, SEG_LEN, 0.65), (0.0, 0.0, -1.4))
    for sx in (-4.1, 4.1):
        bm_add_box(bm_mt, (0.35, SEG_LEN, 1.65), (sx, 0.0, -0.45))
    finalize_mesh(bm_mt, "MetroGuideway", c, mats["metro_white"], uv_scale=0.25, ao_min=0.6)

    # 11. Monorail Elevated (single slim concrete straddle beam)
    c = reg("env_seg_mono_elevated")
    bm_mn = bmesh.new()
    bm_add_box(bm_mn, (0.88, SEG_LEN, 1.55), (0.0, 0.0, -1.9))
    bm_add_cyl(bm_mn, 0.65, 8.5, (0.0, 0.0, -6.5), segs=10)
    finalize_mesh(bm_mn, "MonorailBeam", c, mats["metro_white"], uv_scale=0.25, ao_min=0.58)

    # 12. Rural Karjat (paddy mud bunds, silhouette palm trees, distant hill)
    c = reg("env_seg_rural_karjat")
    _add_dual_track(c, mats, "Karjat")
    # flooded monsoon paddies (water) divided by mud bunds, both sides of the embankment
    bm_gr = bmesh.new()
    bm_wt = bmesh.new()
    for xa, xb in ((-26.0, -5.4), (7.2, 28.0)):
        bm_add_box(bm_wt, (xb - xa, SEG_LEN, 0.05), ((xa + xb) * 0.5, 0.0, -1.70))
        for bx in (xa, xa + (xb - xa) * 0.45, xb):
            bm_add_box(bm_gr, (0.55, SEG_LEN, 0.28), (bx, 0.0, -1.62))
        bm_add_box(bm_gr, (xb - xa, 0.55, 0.28), ((xa + xb) * 0.5, -SEG_LEN * 0.5 + 0.28, -1.62))
    finalize_mesh(bm_gr, "PaddyGround", c, mats["rock"], uv_scale=0.4, ao_min=0.42, ao_res=0.0)
    finalize_mesh(bm_wt, "PaddyWater", c, mats["water"], bake_ao=False)
    # coconut palms: curved tapering trunk, crown of drooping two-sided fronds
    bm_pt = bmesh.new()
    bm_pf = bmesh.new()
    for tx, ty, h, lean in ((-8.6, -4.0, 9.0, 0.9), (-12.4, 5.5, 7.6, -0.6), (10.8, 2.6, 8.4, 1.1)):
        segs_t = 6
        prev = Vector((tx, ty, -1.55))
        for k in range(segs_t):
            t1 = (k + 1) / segs_t
            cur = Vector((tx + lean * t1 ** 2 * 1.4, ty, -1.55 + h * t1))
            mid, d = (prev + cur) * 0.5, cur - prev
            rot = Vector((0.0, 0.0, 1.0)).rotation_difference(d.normalized()).to_euler()
            r0 = 0.20 - 0.07 * (k / segs_t)
            bm_add_cyl(bm_pt, r0, d.length + 0.02, tuple(mid), tuple(rot), segs=6, radius_top=r0 - 0.012, cap=False)
            prev = cur
        crown = prev
        for fi in range(9):
            a = fi * math.tau / 9.0 + 0.3
            dirv = Vector((math.cos(a), math.sin(a), 0.0))
            side = Vector((-math.sin(a), math.cos(a), 0.0))
            pts = []
            for q in range(5):  # frond spine arcs up then droops
                t = q / 4.0
                pts.append(crown + dirv * (t * 3.2) + Vector((0.0, 0.0, 0.7 * math.sin(t * math.pi * 0.8) - 1.5 * t * t)))
            for q in range(4):
                w0 = 0.42 * math.sin((q / 4.0) * math.pi * 0.9 + 0.25)
                w1 = 0.42 * math.sin(((q + 1) / 4.0) * math.pi * 0.9 + 0.25)
                vs = [bm_pf.verts.new(pts[q] - side * w0), bm_pf.verts.new(pts[q + 1] - side * w1),
                      bm_pf.verts.new(pts[q + 1] + side * w1), bm_pf.verts.new(pts[q] + side * w0)]
                bm_pf.faces.new(vs)
    finalize_mesh(bm_pt, "PalmTrunks", c, mats["rock"], ao_min=0.45, ao_res=0.0)
    finalize_mesh(bm_pf, "PalmFronds", c, mats["foliage"], ao_min=0.42, ao_res=0.0, recalc_normals=False)

    for name, cfg in NIGHT_CITY.items():
        if any(n == name for n, _p in exports):
            _add_night_city(get_or_create_collection(name), mats, prefix=name.replace("env_seg_", "").title().replace("_", ""), **cfg)
    return exports


def build_hero_csmt_bay(mats: dict[str, bpy.types.Material]) -> tuple[str, str]:
    """Hero Victorian-Gothic inspired terminus train-shed arch bay (zero real logos, <= 80k tris)."""
    name = "env_hero_csmt_bay"
    c = get_or_create_collection(name)

    # Stone ashlar platform columns + pointed gothic side arcades (16 m span x 18 m bay)
    bm_st = bmesh.new()
    for sx in (-8.2, 8.2):
        for sy in (-7.5, 0.0, 7.5):
            bm_add_box(bm_st, (1.45, 1.45, 0.90), (sx, sy, 0.45), bevel=0.04)  # plinth
            bm_add_box(bm_st, (1.05, 1.05, 5.20), (sx, sy, 3.50), bevel=0.03)  # pilaster
            bm_add_box(bm_st, (1.35, 1.35, 0.42), (sx, sy, 6.25), bevel=0.03)  # carved capital
        bm_add_box(bm_st, (0.92, 18.0, 1.25), (sx, 0.0, 6.95))  # stone cornice lintel
        # Decorative pointed gothic wall arch ribs between columns (pointing UP ^)
        for sy in (-3.75, 3.75):
            for side_a in (-1.0, 1.0):
                bm_add_box(bm_st, (0.65, 3.1, 0.38), (sx, sy + side_a * 1.45, 5.55), (-side_a * 0.52, 0.0, 0.0))
    # Terminus rear buffer arcade wall
    bm_add_box(bm_st, (17.8, 0.95, 7.5), (0.0, 9.0, 3.75))
    finalize_mesh(bm_st, "TerminusGothicStone-col", c, mats["gothic"], uv_scale=0.22, ao_min=0.45, ao_height_span=7.5)

    # Grand riveted cast-iron arched train-shed trusses spanning 16.4 m!
    bm_ir = bmesh.new()
    arch_segs = 16
    for ty in (-7.5, 0.0, 7.5):
        for i in range(arch_segs):
            a0 = math.pi * (i / arch_segs)
            a1 = math.pi * ((i + 1) / arch_segs)
            p0 = (math.cos(a0) * 8.1, ty, 6.8 + math.sin(a0) * 6.4)
            p1 = (math.cos(a1) * 8.1, ty, 6.8 + math.sin(a1) * 6.4)
            mid = ((p0[0] + p1[0]) * 0.5, ty, (p0[2] + p1[2]) * 0.5)
            dx, dz = p1[0] - p0[0], p1[2] - p0[2]
            seg_len = math.hypot(dx, dz)
            ang = math.atan2(dz, dx)
            bm_add_box(bm_ir, (seg_len + 0.08, 0.28, 0.42), mid, (0.0, -ang, 0.0))
        # Bottom tie rod + king-post
        bm_add_cyl(bm_ir, 0.045, 16.0, (0.0, ty, 6.95), (0.0, math.pi * 0.5, 0.0), segs=6)
        bm_add_cyl(bm_ir, 0.038, 6.1, (0.0, ty, 10.0), segs=6)
    # Longitudinal purlins
    for a_deg in (20, 45, 70, 90, 110, 135, 160):
        a = math.radians(a_deg)
        bm_add_box(bm_ir, (0.18, 18.0, 0.18), (math.cos(a) * 8.1, 0.0, 6.95 + math.sin(a) * 6.4))
    finalize_mesh(bm_ir, "TerminusIronTrusses", c, mats["steel"], ao_min=0.48, ao_height_span=13.0)

    # Curved shed roof skin over trusses
    bm_rf = bmesh.new()
    rows = []
    for y in (-9.0, 9.0):
        row = [bm_rf.verts.new((math.cos(math.pi * (i / arch_segs)) * 8.45, y, 6.8 + math.sin(math.pi * (i / arch_segs)) * 6.75)) for i in range(arch_segs + 1)]
        rows.append(row)
    for i in range(arch_segs):
        bm_rf.faces.new((rows[0][i], rows[1][i], rows[1][i + 1], rows[0][i + 1]))
    finalize_mesh(bm_rf, "TerminusRoofCanopy", c, mats["roof"], smooth=True, uv_scale=0.18, ao_min=0.52, ao_height_span=13.5)

    # Warm vintage globe chandeliers suspended on iron drop rods from trusses
    bm_rods = bmesh.new()
    bm_gl = bmesh.new()
    for gx in (-4.4, 0.0, 4.4):
        for gy in (-3.75, 3.75):
            bm_add_sphere(bm_gl, 0.22, (gx, gy, 5.85), segs=10, rings=8)
            bm_add_cyl(bm_rods, 0.025, 2.6, (gx, gy, 7.25), segs=6)
    finalize_mesh(bm_rods, "TerminusChandelierRods", c, mats["steel"], ao_min=0.55)
    finalize_mesh(bm_gl, "TerminusGlobes", c, mats["globe_emi"], bake_ao=False)

    # Platform floor deck (track-edge yellow strip UV) + central ballast track & buffer stop!
    bm_pf = bmesh.new()
    for sx in (-5.8, 5.8):
        bm_add_box(bm_pf, (4.8, 18.0, 0.90), (sx, 0.0, 0.45))
    obj_tpf = finalize_mesh(bm_pf, "TerminusPlatforms-col", c, mats["platform"], box_uv=False, ao_min=0.52)
    bm_tuv = bmesh.new()
    bm_tuv.from_mesh(obj_tpf.data)
    uvl_t = bm_tuv.loops.layers.uv.verify()
    for f in bm_tuv.faces:
        if f.normal.z > 0.7:
            for loop in f.loops:
                co = loop.vert.co
                edge_dist = (-3.4 - co.x) if co.x < 0 else (co.x - 3.4)
                loop[uvl_t].uv = ((co.y + 9.0) * 0.22, max(0.0, min(1.0, abs(edge_dist) / 4.8)))
        else:
            for loop in f.loops:
                co = loop.vert.co
                loop[uvl_t].uv = ((co.y + co.x) * 0.25, 0.35 + (co.z / 0.92) * 0.50)
    bm_tuv.to_mesh(obj_tpf.data)
    bm_tuv.free()

    bm_tb = bmesh.new()
    bm_add_box(bm_tb, (7.0, 18.0, 0.28), (0.0, 0.0, 0.08))
    finalize_mesh(bm_tb, "TerminusBallast", c, mats["ballast"], uv_scale=0.35, ao_min=0.45)
    bm_trl = bmesh.new()
    for tx in (-1.65, 1.65):
        for dx in (-0.838, 0.838):
            bm_add_box(bm_trl, (0.09, 17.5, 0.14), (tx + dx, 0.0, 0.28))
        bm_add_box(bm_trl, (2.2, 0.35, 0.55), (tx, 8.2, 0.62))  # hydraulic buffer stop
    finalize_mesh(bm_trl, "TerminusRailsAndBuffers", c, mats["rail"], ao_min=0.6)

    return (name, f"env/{name}.glb")


def main(render_dir: Path | None = None) -> dict:
    # Scroll segments are seen at distance and capped at 3,000 tris (specs §10.3): coarse AO grid only.
    import lf_common
    lf_common.AO_EDGE_RES = 3.0
    scene = reset_scene("LastFast_BiomesAndHero")
    set_world_night(scene, (0.012, 0.020, 0.042), 0.72)
    mats = build_materials()

    exports_spec = build_biomes(mats)
    hero_spec = build_hero_csmt_bay(mats)

    BLEND_DIR.mkdir(parents=True, exist_ok=True)
    biome_blend = BLEND_DIR / "biomes_exterior.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(biome_blend))

    exports = []
    for col_name, rel_path in exports_spec + [hero_spec]:
        exports.append(export_collection_glb(col_name, rel_path))

    previews = []
    if render_dir is not None:
        stage = get_or_create_collection("_preview_stage")
        # Render 1: Hero Victorian-Gothic Terminus Bay!
        for col_name, _ in exports_spec:
            bpy.data.collections[col_name].hide_render = True
        bpy.data.collections[hero_spec[0]].hide_render = False
        add_point_light("TermL1", stage, (-4.4, -3.75, 5.5), 420.0, (1.0, 0.76, 0.40), 0.35)
        add_point_light("TermL2", stage, (4.4, 3.75, 5.5), 420.0, (1.0, 0.76, 0.40), 0.35)
        add_point_light("TermTop", stage, (0.0, 0.0, 9.8), 650.0, (0.58, 0.78, 1.0), 0.8)
        cam_t = add_camera("CamTerminus", stage, (-3.6, -12.5, 2.5), (0.8, 6.0, 4.6), lens_mm=24.0)
        previews.append(render_preview(scene, cam_t, render_dir / "hero_csmt_bay.png", 960, 540, 24))

        # Render 2: Harbour Docks Scroll Segment!
        bpy.data.collections[hero_spec[0]].hide_render = True
        bpy.data.collections["env_seg_harbour_docks"].hide_render = False
        add_point_light("HarbSodium", stage, (4.0, -5.0, 5.2), 750.0, (1.0, 0.62, 0.22), 0.5)
        cam_h = add_camera("CamHarbour", stage, (-2.5, -13.0, 2.2), (8.5, 2.0, 5.5), lens_mm=24.0)
        previews.append(render_preview(scene, cam_h, render_dir / "biome_harbour_docks.png", 960, 540, 24))

        # Restore visibility and re-save
        for col_name, _ in exports_spec + [hero_spec]:
            bpy.data.collections[col_name].hide_render = False
        bpy.ops.wm.save_as_mainfile(filepath=str(biome_blend))

    return {"blend": str(biome_blend), "exports": exports, "previews": previews}


if __name__ == "__main__":
    pdir = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    print(main(pdir))
