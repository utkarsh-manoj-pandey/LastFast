"""Assemble source_assets/blender/last_fast_master.blend from saved asset libraries and audit all 66 GLBs."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy

from lf_common import (
    BLEND_DIR,
    MODELS_DIR,
    ROOT,
    add_area_light,
    add_camera,
    add_point_light,
    get_or_create_collection,
    render_preview,
    reset_scene,
    set_world_night,
)


def audit_blends() -> dict:
    stats = {}
    for fname, key in (
        ("coach_interior.blend", "coach"),
        ("station_kit.blend", "station_kit"),
        ("biomes_exterior.blend", "biomes_hero"),
        ("characters_props.blend", "characters_props"),
    ):
        rows = []
        cur_fp = Path(bpy.data.filepath).resolve() if bpy.data.filepath else None
        target_fp = (BLEND_DIR / fname).resolve()
        if cur_fp == target_fp:
            loaded_cols = [c for c in bpy.data.collections if not c.name.startswith("_")]
        else:
            with bpy.data.libraries.load(str(target_fp), link=False) as (src, dst):
                dst.collections = [c for c in src.collections if not c.startswith("_")]
            loaded_cols = dst.collections
        for col in loaded_cols:
            if col is None:
                continue
            tris = 0
            mats = set()
            objs = 0
            for o in col.all_objects:
                if o.type == "MESH" and o.data is not None:
                    objs += 1
                    o.data.calc_loop_triangles()
                    tris += len(o.data.loop_triangles)
                    for m in o.data.materials:
                        if m is not None:
                            mats.add(m.name)
            if col.name.startswith("trn_"):
                rel_sub = "train"
            elif col.name.startswith("chr_"):
                rel_sub = "chr"
            elif col.name.startswith("prop_"):
                rel_sub = "props"
            else:
                rel_sub = "env"
            glb_p = MODELS_DIR / rel_sub / f"{col.name}.glb"
            rows.append({
                "collection": col.name,
                "objects": objs,
                "triangles": tris,
                "materials": len(mats),
                "path": str(glb_p.relative_to(ROOT)),
                "size_kb": round(glb_p.stat().st_size / 1024.0, 1) if glb_p.exists() else 0.0,
                "exported": glb_p.exists(),
            })
        stats[key] = sorted(rows, key=lambda r: r["collection"])
    return stats


def main(render_dir: Path | None = None, stats_out: Path | None = None) -> dict:
    # Audit first inside clean state
    reset_scene("Audit")
    stats = audit_blends()
    if stats_out is not None:
        stats_out.parent.mkdir(parents=True, exist_ok=True)
        stats_out.write_text(json.dumps(stats, indent=2))

    # Build unified Master Showcase scene
    scene = reset_scene("LastFast_MasterShowcase")
    set_world_night(scene, (0.012, 0.022, 0.044), 0.78)

    def append_col(blend_file: str, col_name: str, offset=(0.0, 0.0, 0.0), rot_z=0.0):
        cur_fp = Path(bpy.data.filepath).resolve() if bpy.data.filepath else None
        target_fp = (BLEND_DIR / blend_file).resolve()
        if cur_fp == target_fp:
            col = bpy.data.collections.get(col_name)
            if col is None:
                return None
            if col.name not in scene.collection.children:
                scene.collection.children.link(col)
        else:
            with bpy.data.libraries.load(str(target_fp), link=False) as (src, dst):
                if col_name not in src.collections:
                    return None
                dst.collections = [col_name]
            col = dst.collections[0]
            scene.collection.children.link(col)
        if offset != (0.0, 0.0, 0.0) or rot_z != 0.0:
            emp = bpy.data.objects.new(f"ROOT_{col_name}", None)
            emp.location = offset
            emp.rotation_euler = (0.0, 0.0, rot_z)
            col.objects.link(emp)
            for o in list(col.objects):
                if o != emp and o.parent is None:
                    o.parent = emp
        return col

    append_col("coach_interior.blend", "trn_coach_interior")
    append_col("coach_interior.blend", "trn_coach_exterior")
    c_c13 = append_col("coach_interior.blend", "trn_coach_13_overlay")
    if c_c13:
        c_c13.hide_viewport = True
        c_c13.hide_render = True

    for py in (-10.0, 0.0, 10.0):
        append_col("station_kit.blend", "env_platform_straight_10m", (-4.1, py, -1.20))
        append_col("station_kit.blend", "env_wall_back_10m", (-6.25, py, -0.30))
        append_col("station_kit.blend", "env_roof_10m", (-3.9, py, -0.30))
        append_col("station_kit.blend", "env_track_10m", (0.0, py, -1.65))
    append_col("station_kit.blend", "env_stall_chai", (-5.2, 2.0, -0.30))
    append_col("station_kit.blend", "env_bench", (-5.1, -3.5, -0.30))
    append_col("station_kit.blend", "env_board_name", (-2.6, 5.2, -0.30))
    append_col("station_kit.blend", "env_board_indicator", (-2.4, -1.2, 2.65))
    append_col("station_kit.blend", "env_lamp_sodium", (-2.4, -7.8, -0.30))
    append_col("station_kit.blend", "env_atvm", (-5.5, -7.2, -0.30))
    append_col("station_kit.blend", "env_overhead_mast", (2.4, 0.0, -1.65))

    append_col("characters_animated.blend", "chr_passenger_a", (-1.35, -3.2, 0.0), rot_z=-1.5708)
    append_col("characters_animated.blend", "chr_passenger_b", (1.35, 3.0, 0.0), rot_z=1.5708)
    append_col("characters_animated.blend", "chr_passenger_sleeper", (-1.35, 8.2, 0.0), rot_z=-1.5708)
    append_col("characters_animated.blend", "chr_tc", (0.0, 7.2, 0.0), rot_z=3.1416)
    append_col("characters_animated.blend", "chr_darwaza_wala", (-1.45, -6.4, 0.0), rot_z=1.5708)
    append_col("characters_animated.blend", "chr_dog", (-3.1, -6.3, -0.30), rot_z=0.35)
    append_col("characters_animated.blend", "chr_chaiwala", (-5.2, 2.0, -0.30), rot_z=-1.5708)
    # Rigged characters come from characters_animated.blend (the GLB source). Their NLA tracks all
    # evaluate at once, so solo one resting action per rig for a clean showcase pose.
    for arm in [o for o in bpy.data.objects if o.type == "ARMATURE" and o.animation_data is not None]:
        names = [t.name for t in arm.animation_data.nla_tracks]
        keep = "sit" if "sit" in names and arm.name.startswith("Rig_Passenger") else ("idle" if "idle" in names else None)
        for t in arm.animation_data.nla_tracks:
            t.mute = t.name != keep
    append_col("characters_props.blend", "prop_tiffin_box", (1.28, -2.5, 0.48))
    append_col("characters_props.blend", "prop_umbrella", (-1.28, 3.8, 0.48), rot_z=0.6)
    append_col("characters_props.blend", "prop_backpack", (1.28, 2.3, 0.48))

    stage = get_or_create_collection("_master_stage")
    for ly in (-8.0, -4.0, 0.0, 4.0, 8.0):
        add_area_light(f"Tube_{ly}", stage, (0.0, ly, 2.38), (0.0, 0.0, 0.0), 120.0, (0.76, 0.96, 1.0), 0.22, 1.35)
    add_point_light("SodiumPlat1", stage, (-2.8, -7.8, 3.2), 680.0, (1.0, 0.62, 0.22), 0.4)
    add_point_light("ChaiWarm", stage, (-4.3, 2.0, 1.7), 240.0, (1.0, 0.56, 0.18), 0.3)
    add_point_light("MoonFill", stage, (6.5, -14.0, 6.0), 500.0, (0.45, 0.68, 1.0), 0.9)

    cam_hero = add_camera("CamHeroShowcase", stage, (-3.1, -10.8, 1.55), (-0.4, 3.8, 1.15), lens_mm=24.0)
    cam_inside = add_camera("CamHeroInside", stage, (0.45, -6.5, 1.46), (-0.35, 6.8, 1.24), lens_mm=24.0)
    scene.camera = cam_hero

    master_path = BLEND_DIR / "last_fast_master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(master_path))

    previews = []
    if render_dir is not None:
        previews.append(render_preview(scene, cam_hero, render_dir / "master_showcase_door.png", 1280, 720, 32))
        previews.append(render_preview(scene, cam_inside, render_dir / "master_showcase_inside.png", 1280, 720, 32))
        scene.camera = cam_hero
        bpy.ops.wm.save_as_mainfile(filepath=str(master_path))

    all_rows = [r for grp in stats.values() for r in grp]
    return {
        "master_blend": str(master_path),
        "total_assets": len(all_rows),
        "all_exported_ok": all(r["exported"] for r in all_rows),
        "total_size_mb": round(sum(r["size_kb"] for r in all_rows) / 1024.0, 2),
        "previews": previews,
    }


if __name__ == "__main__":
    pdir = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    sout = Path(sys.argv[2]) if len(sys.argv) > 2 else None
    print(main(pdir, sout))
