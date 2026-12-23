"""Intro cinematic for LAST FAST (README §2, scenes 1–5): "the night you missed the last train".

Builds nine shots as separate Blender scenes from the game's own assets (station kit, coach, rigged
characters with their NLA clips) plus set dressing made here, saves them all to
source_assets/blender/intro_cinematic.blend and renders PNG frames with EEVEE:

    blender -b -P tools/blender/build_intro_cinematic.py -- [--shots s01,s02] [--quality preview|final]
                                                           [--frames DIR] [--stills] [--no-render]

Then `python3 tools/build_intro_video.py` grades + cuts the frames, mixes the soundtrack and encodes
assets/video/intro_cinematic.ogv. Story text (Aai's messages, the ticket, subtitles) is NOT burned
in: the game overlays it at the cue times in data/lore/prologue.json so it stays localisable and
shows the player's own origin/destination. Signs in-shot are English-only and fictional.

Shots (24 fps): s01 office · s02 road · s03 gate · s04 booking · s05 platform · s06 rain stops ·
s07 train arrives · s08 stove · s09 the open door.
"""
from __future__ import annotations

import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy
from mathutils import Vector

from lf_common import BLEND_DIR, MODELS_DIR, ROOT, make_solid_mat

FPS = 24
CHAR_BLEND = BLEND_DIR / "characters_animated.blend"
FONT_BOLD = ROOT / "assets/fonts/NotoSans-Bold.ttf"
FONT_MONO = ROOT / "assets/fonts/NotoSansMono-Bold.ttf"
DEFAULT_FRAMES = ROOT / "source_assets/video/intro_frames"
WALK_MPS = 1.1  # balance.json animation.walk_anim_stride_mps: one `walk` loop covers this per second

# name → frame count. Order is the cut order (tools/build_intro_video.py reads SHOTS from here).
SHOTS: list[tuple[str, int]] = [
    ("s01_office", 192),
    ("s02_road", 264),
    ("s03_gate", 144),
    ("s04_booking", 120),
    ("s05_platform", 216),
    ("s06_rain_stops", 144),
    ("s07_train", 288),
    ("s08_stove", 96),
    ("s09_door", 168),
]

SODIUM = (1.0, 0.52, 0.16)
TUBE = (0.80, 0.95, 1.0)


# --------------------------------------------------------------------------- scene plumbing
def new_shot_scene(name: str, frames: int) -> bpy.types.Scene:
    sc = bpy.data.scenes.get(name) or bpy.data.scenes.new(name)
    sc.frame_start = 1
    sc.frame_end = frames
    sc.render.fps = FPS
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x = 1280
    sc.render.resolution_y = 720
    sc.render.resolution_percentage = 100
    sc.render.use_motion_blur = True
    sc.render.motion_blur_shutter = 0.5
    sc.render.film_transparent = False
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_depth = "8"
    ev = sc.eevee
    for attr, val in (("use_raytracing", True), ("use_shadows", True), ("use_volumetric_shadows", True),
                      ("volumetric_tile_size", "8"), ("volumetric_samples", 48), ("volumetric_end", 90.0),
                      ("use_fast_gi", True), ("shadow_ray_count", 2), ("shadow_step_count", 8)):
        if hasattr(ev, attr):
            try:
                setattr(ev, attr, val)
            except (TypeError, ValueError):
                pass
    vs = sc.view_settings
    try:
        vs.view_transform = "AgX"
        vs.look = "AgX - Medium High Contrast"
    except TypeError:
        pass
    vs.exposure = 0.0
    return sc


def shot_col(sc: bpy.types.Scene, name: str) -> bpy.types.Collection:
    col = bpy.data.collections.new(name)
    sc.collection.children.link(col)
    return col


def link(obj: bpy.types.Object, col: bpy.types.Collection) -> bpy.types.Object:
    for c in obj.users_collection:
        c.objects.unlink(obj)
    col.objects.link(obj)
    return obj


def night_world(sc: bpy.types.Scene, sky: tuple[float, float, float], strength: float, fog_density: float,
                fog_color: tuple[float, float, float] = (0.55, 0.42, 0.32)) -> None:
    """Sodium-lit low cloud for the sky and a scattering haze, so lamps grow halos and beams."""
    w = bpy.data.worlds.new(sc.name + "_World")
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (*sky, 1.0)
    bg.inputs["Strength"].default_value = strength
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    if fog_density > 0.0:
        vol = nt.nodes.new("ShaderNodeVolumePrincipled")
        vol.inputs["Density"].default_value = fog_density
        vol.inputs["Color"].default_value = (*fog_color, 1.0)
        if "Anisotropy" in vol.inputs:
            vol.inputs["Anisotropy"].default_value = 0.45
        nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])
    sc.world = w


def camera(col: bpy.types.Collection, name: str, lens: float = 35.0, fstop: float = 2.2) -> bpy.types.Object:
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.clip_start = 0.05
    cd.clip_end = 400.0
    cd.sensor_width = 36.0
    cd.dof.use_dof = True
    cd.dof.aperture_fstop = fstop
    cam = bpy.data.objects.new(name, cd)
    col.objects.link(cam)
    return cam


def aim(obj: bpy.types.Object, loc: tuple[float, float, float], target: tuple[float, float, float]) -> None:
    obj.location = loc
    obj.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


def key_cam(cam: bpy.types.Object, frame: int, loc: tuple[float, float, float], target: tuple[float, float, float],
            focus: float | None = None) -> None:
    aim(cam, loc, target)
    cam.keyframe_insert("location", frame=frame)
    cam.keyframe_insert("rotation_euler", frame=frame)
    cam.data.dof.focus_distance = focus if focus is not None else (Vector(target) - Vector(loc)).length
    cam.data.dof.keyframe_insert("focus_distance", frame=frame)


def ease(obj: bpy.types.ID, kind: str = "BEZIER") -> None:
    ad = getattr(obj, "animation_data", None)
    if ad is None or ad.action is None:
        return
    for fc in _fcurves(ad.action):
        for kp in fc.keyframe_points:
            kp.interpolation = kind


def _fcurves(action: bpy.types.Action) -> list:
    if hasattr(action, "fcurves") and len(getattr(action, "fcurves", [])) > 0:
        return list(action.fcurves)
    curves = []
    for layer in getattr(action, "layers", []):
        for strip in layer.strips:
            for bag in getattr(strip, "channelbags", []):
                curves.extend(bag.fcurves)
    return curves


def point(col: bpy.types.Collection, name: str, loc: tuple[float, float, float], energy: float,
          color: tuple[float, float, float], radius: float = 0.1) -> bpy.types.Object:
    ld = bpy.data.lights.new(name, "POINT")
    ld.energy = energy
    ld.color = color
    ld.shadow_soft_size = radius
    ob = bpy.data.objects.new(name, ld)
    ob.location = loc
    col.objects.link(ob)
    return ob


def spot(col: bpy.types.Collection, name: str, loc: tuple[float, float, float], target: tuple[float, float, float],
         energy: float, color: tuple[float, float, float], angle_deg: float = 70.0, radius: float = 0.12) -> bpy.types.Object:
    ld = bpy.data.lights.new(name, "SPOT")
    ld.energy = energy
    ld.color = color
    ld.spot_size = math.radians(angle_deg)
    ld.spot_blend = 0.6
    ld.shadow_soft_size = radius
    ob = bpy.data.objects.new(name, ld)
    aim(ob, loc, target)
    col.objects.link(ob)
    return ob


def area(col: bpy.types.Collection, name: str, loc: tuple[float, float, float], target: tuple[float, float, float],
         energy: float, color: tuple[float, float, float], sx: float = 1.2, sy: float = 0.1) -> bpy.types.Object:
    ld = bpy.data.lights.new(name, "AREA")
    ld.shape = "RECTANGLE"
    ld.size = sx
    ld.size_y = sy
    ld.energy = energy
    ld.color = color
    ob = bpy.data.objects.new(name, ld)
    aim(ob, loc, target)
    col.objects.link(ob)
    return ob


def box(col: bpy.types.Collection, name: str, size: tuple[float, float, float], loc: tuple[float, float, float],
        mat: bpy.types.Material, rot_z: float = 0.0) -> bpy.types.Object:
    me = bpy.data.meshes.new(name)
    sx, sy, sz = (s * 0.5 for s in size)
    v = [(-sx, -sy, -sz), (sx, -sy, -sz), (sx, sy, -sz), (-sx, sy, -sz), (-sx, -sy, sz), (sx, -sy, sz), (sx, sy, sz), (-sx, sy, sz)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    me.from_pydata(v, [], f)
    me.update()
    _box_uv(me)
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    ob.location = loc
    ob.rotation_euler.z = rot_z
    col.objects.link(ob)
    return ob


def _box_uv(me: bpy.types.Mesh) -> None:
    uv = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        n = poly.normal
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            if abs(n.z) >= abs(n.x) and abs(n.z) >= abs(n.y):
                uv.data[li].uv = (co.x, co.y)
            elif abs(n.x) >= abs(n.y):
                uv.data[li].uv = (co.y, co.z)
            else:
                uv.data[li].uv = (co.x, co.z)


def text(col: bpy.types.Collection, name: str, body: str, loc: tuple[float, float, float], size: float,
         mat: bpy.types.Material, rot: tuple[float, float, float] = (math.pi / 2, 0.0, 0.0), font: Path = FONT_BOLD,
         align: str = "CENTER") -> bpy.types.Object:
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body
    cu.size = size
    cu.align_x = align
    cu.align_y = "CENTER"
    cu.extrude = 0.002
    fnt = bpy.data.fonts.load(str(font), check_existing=True)
    cu.font = fnt
    ob = bpy.data.objects.new(name, cu)
    ob.location = loc
    ob.rotation_euler = rot
    cu.materials.append(mat)
    col.objects.link(ob)
    return ob


# --------------------------------------------------------------------------- materials
def mats() -> dict[str, bpy.types.Material]:
    m = {
        "asphalt": _wet_asphalt(),
        "concrete": _grimy("cin_concrete", (0.30, 0.29, 0.27)),
        "kerb": make_solid_mat("cin_kerb", (0.42, 0.40, 0.36), roughness=0.7),
        "shutter": _shutter(),
        "plaster": _grimy("cin_plaster", (0.36, 0.30, 0.24)),
        "plaster_blue": _grimy("cin_plaster_blue", (0.16, 0.24, 0.27)),
        "dark": make_solid_mat("cin_dark", (0.02, 0.02, 0.02), roughness=0.9),
        "carpet": make_solid_mat("cin_carpet", (0.07, 0.075, 0.08), roughness=0.95),
        "office_wall": _grimy("cin_office_wall", (0.42, 0.43, 0.42), 0.35),
        "desk": make_solid_mat("cin_desk", (0.30, 0.26, 0.21), roughness=0.55),
        "metal": make_solid_mat("cin_metal", (0.18, 0.19, 0.2), roughness=0.4, metallic=0.85),
        "plastic": make_solid_mat("cin_plastic", (0.05, 0.05, 0.055), roughness=0.45),
        "screen_off": make_solid_mat("cin_screen_off", (0.01, 0.012, 0.014), roughness=0.12),
        "screen_on": make_solid_mat("cin_screen_on", (0.5, 0.65, 0.8), roughness=0.2, emission=(0.45, 0.62, 0.85), emission_strength=3.0),
        "glass": _glass(),
        "led": make_solid_mat("cin_led", (1.0, 0.3, 0.08), roughness=0.3, emission=(1.0, 0.28, 0.06), emission_strength=14.0),
        "sign_bg": make_solid_mat("cin_sign_bg", (0.07, 0.09, 0.2), roughness=0.5),
        "sign_text": make_solid_mat("cin_sign_text", (0.95, 0.95, 0.9), roughness=0.4, emission=(1.0, 0.98, 0.9), emission_strength=1.2),
        "paper": make_solid_mat("cin_paper", (0.85, 0.82, 0.72), roughness=0.85),
        "ink": make_solid_mat("cin_ink", (0.05, 0.04, 0.035), roughness=0.6),
        "red_paint": make_solid_mat("cin_red_paint", (0.45, 0.05, 0.04), roughness=0.5),
        "window_warm": make_solid_mat("cin_window_warm", (1.0, 0.75, 0.45), roughness=0.5, emission=(1.0, 0.68, 0.38), emission_strength=4.0),
        "window_cool": make_solid_mat("cin_window_cool", (0.7, 0.85, 1.0), roughness=0.5, emission=(0.65, 0.82, 1.0), emission_strength=3.0),
        "tube": make_solid_mat("cin_tube", (0.9, 1.0, 1.0), roughness=0.2, emission=TUBE, emission_strength=12.0),
        "flame": make_solid_mat("cin_flame", (1.0, 0.35, 0.05), roughness=0.5, emission=(1.0, 0.30, 0.04), emission_strength=1.2),
        "headlight": make_solid_mat("cin_headlight", (1.0, 0.95, 0.85), roughness=0.1, emission=(1.0, 0.92, 0.75), emission_strength=60.0),
        "rain": _rain_mat(),
        "gravel": make_solid_mat("cin_gravel", (0.12, 0.11, 0.1), roughness=0.95),
    }
    return m


def _principled(name: str) -> tuple[bpy.types.Material, bpy.types.NodeTree, bpy.types.Node]:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    return mat, nt, nt.nodes.get("Principled BSDF")


def _grimy(name: str, rgb: tuple[float, float, float], dirt: float = 0.7) -> bpy.types.Material:
    """Monsoon-stained paint/plaster: damp streaks running down (stretched noise), blotchy grime,
    wetter (glossier) where it's dirtiest."""
    mat, nt, bsdf = _principled(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (3.0, 3.0, 0.35)  # vertical streaks
    nt.links.new(tc.outputs["Object"], mapping.inputs["Vector"])
    streak = nt.nodes.new("ShaderNodeTexNoise")
    streak.inputs["Scale"].default_value = 2.5
    streak.inputs["Detail"].default_value = 9.0
    nt.links.new(mapping.outputs["Vector"], streak.inputs["Vector"])
    blot = nt.nodes.new("ShaderNodeTexNoise")
    blot.inputs["Scale"].default_value = 0.8
    blot.inputs["Detail"].default_value = 4.0
    nt.links.new(tc.outputs["Object"], blot.inputs["Vector"])
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    nt.links.new(streak.outputs["Fac"], mul.inputs[0])
    nt.links.new(blot.outputs["Fac"], mul.inputs[1])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.12
    ramp.color_ramp.elements[0].color = (*rgb, 1)
    ramp.color_ramp.elements[1].position = 0.42
    ramp.color_ramp.elements[1].color = (rgb[0] * (1 - dirt), rgb[1] * (1 - dirt * 0.95), rgb[2] * (1 - dirt * 0.9), 1)
    nt.links.new(mul.outputs["Value"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    rr = nt.nodes.new("ShaderNodeMapRange")
    rr.inputs["To Min"].default_value = 0.9
    rr.inputs["To Max"].default_value = 0.45
    nt.links.new(mul.outputs["Value"], rr.inputs["Value"])
    nt.links.new(rr.outputs["Result"], bsdf.inputs["Roughness"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.15
    nt.links.new(streak.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _wet_asphalt() -> bpy.types.Material:
    """Dark asphalt with noise-driven puddles: mirror-smooth in the dips, rough on the crowns."""
    mat, nt, bsdf = _principled("cin_wet_asphalt")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 0.35
    noise.inputs["Detail"].default_value = 6.0
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.46
    ramp.color_ramp.elements[0].color = (0.03, 0.03, 0.03, 1)
    ramp.color_ramp.elements[1].position = 0.56
    ramp.color_ramp.elements[1].color = (0.55, 0.55, 0.55, 1)
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Roughness"])
    grit = nt.nodes.new("ShaderNodeTexNoise")
    grit.inputs["Scale"].default_value = 60.0
    nt.links.new(tc.outputs["Object"], grit.inputs["Vector"])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs["A"].default_value = (0.022, 0.021, 0.02, 1)
    mix.inputs["B"].default_value = (0.06, 0.058, 0.055, 1)
    nt.links.new(grit.outputs["Fac"], mix.inputs["Factor"])
    nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.25
    nt.links.new(grit.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _shutter() -> bpy.types.Material:
    """Corrugated roller shutter: horizontal sine ribs, rust streaks."""
    mat, nt, bsdf = _principled("cin_shutter")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "Z"
    wave.inputs["Scale"].default_value = 14.0
    nt.links.new(tc.outputs["Object"], wave.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.6
    nt.links.new(wave.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    rust = nt.nodes.new("ShaderNodeTexNoise")
    rust.inputs["Scale"].default_value = 3.0
    rust.inputs["Detail"].default_value = 8.0
    nt.links.new(tc.outputs["Object"], rust.inputs["Vector"])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs["A"].default_value = (0.26, 0.28, 0.28, 1)
    mix.inputs["B"].default_value = (0.22, 0.10, 0.05, 1)
    nt.links.new(rust.outputs["Fac"], mix.inputs["Factor"])
    nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
    bsdf.inputs["Metallic"].default_value = 0.6
    bsdf.inputs["Roughness"].default_value = 0.5
    return mat


def _glass() -> bpy.types.Material:
    mat, nt, bsdf = _principled("cin_glass_wet")
    bsdf.inputs["Base Color"].default_value = (0.02, 0.025, 0.03, 1)
    bsdf.inputs["Roughness"].default_value = 0.05
    bsdf.inputs["Alpha"].default_value = 0.18
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "BLENDED"
    return mat


def _rain_mat() -> bpy.types.Material:
    mat, nt, bsdf = _principled("cin_rain_streak")
    bsdf.inputs["Base Color"].default_value = (0.8, 0.82, 0.85, 1)
    bsdf.inputs["Roughness"].default_value = 0.1
    bsdf.inputs["Emission Color"].default_value = (0.55, 0.5, 0.45, 1)
    bsdf.inputs["Emission Strength"].default_value = 0.35
    bsdf.inputs["Alpha"].default_value = 0.35
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "BLENDED"
    return mat


# --------------------------------------------------------------------------- kit + characters
_KIT: dict[str, bpy.types.Collection] = {}


def _retire_stale_gltf_groups() -> None:
    """Characters appended from older .blend files carry an older "glTF Material Output" group;
    the importer reuses a group by that name and fails on its missing sockets, so rename those."""
    for ng in bpy.data.node_groups:
        if ng.name.startswith(("glTF Material Output", "glTF Settings")):
            names = {it.name for it in ng.interface.items_tree if getattr(it, "in_out", "") == "INPUT"}
            if "Iridescence Factor" not in names:
                ng.name = "LF_legacy_" + ng.name


def kit(rel: str) -> bpy.types.Collection:
    """Imports a game GLB once into an unlinked library collection; place() instances it."""
    if rel in _KIT:
        return _KIT[rel]
    _retire_stale_gltf_groups()
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(MODELS_DIR / rel))
    col = bpy.data.collections.new("KIT_" + Path(rel).stem)
    for ob in [o for o in bpy.data.objects if o not in before]:
        for c in list(ob.users_collection):
            c.objects.unlink(ob)
        col.objects.link(ob)
    _KIT[rel] = col
    if "stall_chai" in rel:
        # The kit's stove glow is tuned for Godot's tonemap; in AgX it reads as a white block.
        for ob in col.objects:
            if "Flame" in ob.name:
                for slot in ob.material_slots:
                    bsdf = slot.material.node_tree.nodes.get("Principled BSDF") if slot.material else None
                    if bsdf is not None:
                        bsdf.inputs["Emission Color"].default_value = (1.0, 0.32, 0.05, 1.0)
                        bsdf.inputs["Emission Strength"].default_value = 0.9
    return col


def place(rel: str, col: bpy.types.Collection, loc: tuple[float, float, float], rot_z: float = 0.0,
          scale: float = 1.0) -> bpy.types.Object:
    inst = bpy.data.objects.new("I_" + Path(rel).stem, None)
    inst.instance_type = "COLLECTION"
    inst.instance_collection = kit(rel)
    inst.location = loc
    inst.rotation_euler.z = rot_z
    inst.scale = (scale, scale, scale)
    col.objects.link(inst)
    return inst


def character(chr_col_name: str, col: bpy.types.Collection) -> bpy.types.Object:
    """Appends a fresh copy of a rigged character collection (rig + body + gear, NLA clips)."""
    with bpy.data.libraries.load(str(CHAR_BLEND), link=False) as (src, dst):
        dst.collections = [chr_col_name]
    loaded = dst.collections[0]
    rig = None
    for ob in list(loaded.all_objects):
        link(ob, col)
        if ob.type == "ARMATURE":
            rig = ob
    bpy.data.collections.remove(loaded)
    return rig


def clips(rig: bpy.types.Object, plan: list[tuple[str, int, int]]) -> None:
    """Rebuilds the rig's NLA as a sequence of (clip, start_frame, end_frame), each clip looped to
    fill its span, crossfading 6 frames into the next one."""
    ad = rig.animation_data or rig.animation_data_create()
    src = {t.name: t.strips[0].action for t in ad.nla_tracks if len(t.strips) > 0}
    for t in list(ad.nla_tracks):
        ad.nla_tracks.remove(t)
    # The active action holds the object's walk path (walk_path keys); keep it on top of the NLA.
    for i, (clip, f0, f1) in enumerate(plan):
        act = src[clip]
        tr = ad.nla_tracks.new()
        tr.name = f"{i:02d}_{clip}"
        a0, a1 = act.frame_range
        strip = tr.strips.new(clip, int(f0), act)
        last = i == len(plan) - 1
        span = max(1.0, f1 - f0 + (0 if last else 6))  # overlap the next clip's 6-frame blend-in
        strip.repeat = max(1.0, span / max(1.0, a1 - a0))
        strip.blend_in = 6 if i > 0 else 0
        strip.extrapolation = "HOLD_FORWARD" if last else "NOTHING"


def walk_path(ob: bpy.types.Object, keys: list[tuple[int, tuple[float, float, float], float]]) -> None:
    """Keys (frame, location, yaw_deg); linear so the stride matches ground speed."""
    for frame, loc, yaw in keys:
        ob.location = loc
        ob.rotation_euler = (0.0, 0.0, math.radians(yaw))
        ob.keyframe_insert("location", frame=frame)
        ob.keyframe_insert("rotation_euler", frame=frame)
    ease(ob, "LINEAR")


def rain(col: bpy.types.Collection, center: tuple[float, float, float], size: tuple[float, float], count: int,
         frames: int, stop_frame: int | None = None, top: float = 9.0) -> bpy.types.Object:
    """Monsoon rain: a particle emitter instancing thin streaks, falling ~9 m/s; motion blur stretches them.
    `count` = drops alive at any moment."""
    me = bpy.data.meshes.new("RainStreak")
    w, h = 0.004, 0.32
    me.from_pydata([(-w, 0, -h), (w, 0, -h), (w, 0, h), (-w, 0, h), (0, -w, -h), (0, w, -h), (0, w, h), (0, -w, h)], [],
                   [(0, 1, 2, 3), (4, 5, 6, 7)])
    me.materials.append(MATS["rain"])
    streak = bpy.data.objects.new("RainStreak", me)
    col.objects.link(streak)
    streak.hide_render = True
    streak.hide_viewport = True
    em_me = bpy.data.meshes.new("RainEmitter")
    sx, sy = size[0] * 0.5, size[1] * 0.5
    em_me.from_pydata([(-sx, -sy, 0), (sx, -sy, 0), (sx, sy, 0), (-sx, sy, 0)], [], [(0, 1, 2, 3)])
    em = bpy.data.objects.new("RainEmitter", em_me)
    em.location = (center[0], center[1], center[2] + top)
    col.objects.link(em)
    ps_mod = em.modifiers.new("Rain", "PARTICLE_SYSTEM")
    ps = ps_mod.particle_system.settings
    emit_frames = (stop_frame if stop_frame is not None else frames) + 40
    ps.count = int(count * emit_frames / 40)
    ps.frame_start = -40
    ps_mod.particle_system.point_cache.frame_start = -40
    ps_mod.particle_system.point_cache.frame_end = frames
    ps.frame_end = stop_frame if stop_frame is not None else frames
    ps.lifetime = 40
    ps.emit_from = "FACE"
    ps.normal_factor = 0.0
    ps.object_align_factor = (0.0, 0.0, -9.0)
    ps.factor_random = 0.08
    ps.effector_weights.gravity = 0.0
    ps.render_type = "OBJECT"
    ps.instance_object = streak
    ps.particle_size = 1.0
    ps.size_random = 0.4
    ps.use_rotations = False
    ps_mod.particle_system.seed = 13
    em.show_instancer_for_render = False
    if stop_frame is not None:
        # "The rain stops. All at once. Completely." — every drop vanishes on the same frame.
        em.hide_render = False
        em.keyframe_insert("hide_render", frame=stop_frame - 1)
        em.hide_render = True
        em.keyframe_insert("hide_render", frame=stop_frame)
        ease(em, "CONSTANT")
    return em


# --------------------------------------------------------------------------- sets
def street_set(col: bpy.types.Collection, length: float = 90.0, lamp_off_track: list[tuple[float, int]] | None = None,
               gap_left: tuple[float, float] | None = None) -> list[bpy.types.Object]:
    """A monsoon street along +Y: wet asphalt, kerbs, shuttered shops both sides, sodium lamps.
    lamp_off_track: (y, frame) — that lamp dies on that frame (they go dark behind you)."""
    M = MATS
    road = box(col, "Road", (9.0, length, 0.1), (0.0, length * 0.5 - 10.0, -0.05), M["asphalt"])
    for sx in (-1.0, 1.0):
        box(col, f"Kerb_{sx}", (0.25, length, 0.18), (sx * 4.62, length * 0.5 - 10.0, 0.04), M["kerb"])
        box(col, f"Pavement_{sx}", (3.0, length, 0.16), (sx * 6.25, length * 0.5 - 10.0, 0.03), M["concrete"])
    rnd = random.Random(7)
    y = -10.0
    i = 0
    while y < length - 10.0:
        w = rnd.uniform(4.0, 7.0)
        for sx in (-1.0, 1.0):
            h = rnd.uniform(7.0, 16.0)
            if sx < 0 and gap_left is not None and gap_left[0] < y + w * 0.5 < gap_left[1]:
                continue
            mat = M["plaster"] if rnd.random() < 0.6 else M["plaster_blue"]
            box(col, f"Bldg_{i}_{sx}", (6.0, w - 0.15, h), (sx * 10.8, y + w * 0.5, h * 0.5), mat)
            # Shop front: rolled-down shutter, a dark fascia board, a few lit flats upstairs
            box(col, f"Shutter_{i}_{sx}", (0.08, w - 0.9, 2.7), (sx * 7.78, y + w * 0.5, 1.45), M["shutter"])
            box(col, f"Fascia_{i}_{sx}", (0.12, w - 0.6, 0.6), (sx * 7.76, y + w * 0.5, 3.15), M["sign_bg"] if rnd.random() < 0.5 else M["dark"])
            for fl in range(1, int(h // 3.1)):
                if rnd.random() < 0.28:
                    box(col, f"Win_{i}_{sx}_{fl}", (0.05, 1.1, 1.2), (sx * 7.79, y + w * rnd.uniform(0.3, 0.7), fl * 3.1 + 1.6),
                        M["window_warm"] if rnd.random() < 0.75 else M["window_cool"])
        y += w
        i += 1
    lamps = []
    for k, ly in enumerate(range(-6, int(length) - 10, 10)):
        sx = -1.0 if k % 2 == 0 else 1.0
        box(col, f"LampPole_{ly}", (0.12, 0.12, 5.0), (sx * 5.3, float(ly), 2.5), M["metal"])
        box(col, f"LampArm_{ly}", (1.3, 0.08, 0.08), (sx * 4.7, float(ly), 4.95), M["metal"])
        head_mat = make_solid_mat(f"cin_sodium_head_{ly}", (1.0, 0.6, 0.25), roughness=0.3, emission=SODIUM, emission_strength=40.0)
        box(col, f"LampHead_{ly}", (0.5, 0.22, 0.1), (sx * 4.15, float(ly), 4.88), head_mat)
        light = spot(col, f"Sodium_{ly}", (sx * 4.15, float(ly), 4.78), (sx * 2.4, float(ly), 0.0), 2200.0, SODIUM, 100.0, 0.2)
        lamps.append(light)
        for (ty, fr) in (lamp_off_track or []):
            if abs(ty - ly) < 0.1:
                bsdf = head_mat.node_tree.nodes.get("Principled BSDF")
                es = bsdf.inputs["Emission Strength"]
                for f_k, e_l, e_h in ((fr - 1, 2200.0, 40.0), (fr, 250.0, 6.0), (fr + 2, 1200.0, 20.0), (fr + 4, 0.0, 0.0)):
                    light.data.energy = e_l
                    light.data.keyframe_insert("energy", frame=max(1, f_k))
                    es.default_value = e_h
                    es.keyframe_insert("default_value", frame=max(1, f_k))
    # Distant skyline glow at the end of the street
    for j in range(24):
        bx = rnd.uniform(-40, 40)
        box(col, f"FarBlock_{j}", (rnd.uniform(6, 14), 6.0, rnd.uniform(18, 50)), (bx, length + 20 + rnd.uniform(0, 40), 10.0), M["dark"])
    return lamps


def station_set(col: bpy.types.Collection, n_modules: int = 7, sign_text: str = "3") -> dict:
    """Platform along Y: kit deck + roof + pillars + benches + chai stall, track on +X side.
    Platform top z = 0.92; coach floor sits at 0.9; rails at −0.81 (ground)."""
    M = MATS
    out: dict = {}
    box(col, "Ground", (60.0, 260.0, 0.1), (0.0, 0.0, -0.86), M["gravel"])
    box(col, "PlatformFoundation", (4.5, n_modules * 10.0, 0.81), (0.03, 0.0, -0.4), M["concrete"])
    y0 = -(n_modules - 1) * 5.0
    for k in range(n_modules):
        y = y0 + k * 10.0
        place("env/env_platform_straight_10m.glb", col, (0.0, y, 0.0))
        place("env/env_roof_10m.glb", col, (0.35, y, 0.9))
        place("env/env_wall_back_10m.glb", col, (-2.15, y, 0.9))
        place("env/env_pillar.glb", col, (-1.35, y - 2.0, 0.9))
        place("env/env_pillar.glb", col, (-1.35, y + 3.0, 0.9))
    for k in range(-1, 18):
        place("env/env_track_10m.glb", col, (4.25, -120.0 + k * 10.0, -0.81))
        place("env/env_track_10m.glb", col, (9.25, -120.0 + k * 10.0, -0.81))
    for k in range(-3, 4):
        place("env/env_overhead_mast.glb", col, (2.6, k * 30.0, -0.81))
    # Roof tubes (half of them dead) and two sodium lamps over the edge
    for k, y in enumerate(range(int(y0), int(-y0) + 1, 6)):
        if k % 3 != 1:
            box(col, f"PfTube_{y}", (0.08, 1.2, 0.05), (-0.2, float(y), 4.3), M["tube"])
            area(col, f"PfTubeL_{y}", (-0.2, float(y), 4.25), (-0.2, float(y), 0.0), 160.0, TUBE, 1.2, 0.12)
    out["sodium"] = []
    for y in (-18.0, 2.0, 22.0):
        place("env/env_lamp_sodium.glb", col, (1.6, y, 0.9), math.pi)
        out["sodium"].append(spot(col, f"PfSodium_{y}", (1.25, y, 5.5), (1.8, y, 0.0), 1400.0, SODIUM, 100.0, 0.25))
    for y in (-8.0, 14.0):
        place("env/env_bench.glb", col, (-1.15, y, 0.9))
    place("env/env_stall_chai.glb", col, (-1.25, 6.5, 0.9))
    point(col, "StallBulb", (-1.0, 6.5, 3.0), 45.0, (1.0, 0.62, 0.3), 0.06)
    place("env/env_dustbin.glb", col, (-1.6, 10.0, 0.9))
    # Hanging LED indicator with dot-matrix text on both faces
    bx, by, bz = 0.85, -2.0, 3.8
    place("env/env_board_indicator.glb", col, (bx, by, bz))
    # Put the dot-matrix text on the board's real face (read from the kit mesh, not guessed)
    face = next(o for o in kit("env/env_board_indicator.glb").objects if o.name.startswith("IndicatorFace"))
    fxs = [c[0] for c in face.bound_box]
    fys = [c[1] for c in face.bound_box]
    fzs = [c[2] for c in face.bound_box]
    face_x, face_z = max(abs(v) for v in fxs), (min(fzs) + max(fzs)) * 0.5
    face_len = max(fys) - min(fys)
    out["led"] = []
    for side, rz in ((1, math.pi / 2), (-1, -math.pi / 2)):
        t = text(col, f"LED_{side}", "00:34  S  LAST LOCAL  12", (bx + side * (face_x + 0.006), by, bz + face_z),
                 face_len * 0.06, M["led"], rot=(math.pi / 2, 0.0, rz), font=FONT_MONO)
        out["led"].append(t)
    # Platform number sign
    box(col, "PfSignPlate", (0.06, 0.9, 0.7), (0.9, 4.0, 3.55), M["sign_bg"])
    out["pf"] = [text(col, f"PfNumber_{f}", sign_text, (0.9 + f * 0.05, 4.0, 3.55), 0.5, M["sign_text"],
                      rot=(math.pi / 2, 0.0, f * math.pi / 2)) for f in (1, -1)]
    return out


def train_rake(col: bpy.types.Collection, n: int, x: float, lead_y: float, floor_z: float = 0.9) -> bpy.types.Object:
    """An empty carrying n coaches (lead cab at +Y), each with its lit interior; animate the empty."""
    rig = bpy.data.objects.new("TrainRake", None)
    rig.location = (x, lead_y, floor_z)
    col.objects.link(rig)
    for i in range(n):
        for rel in ("train/trn_coach_exterior.glb", "train/trn_coach_interior.glb"):
            # Linked duplicates (shared mesh data) parented to the moving empty: instancing a
            # collection under an animated parent did not render reliably.
            for src in kit(rel).objects:
                if src.parent is not None:
                    continue
                dup = src.copy()
                col.objects.link(dup)
                dup.parent = rig
                dup.location = (src.location.x, src.location.y - i * 21.5, src.location.z)
        for ly in (-8.0, 0.0, 8.0):
            lt = point(col, f"CoachLight_{i}_{ly}", (0.0, -i * 21.5 + ly, 2.2), 120.0, TUBE, 0.5)
            lt.parent = rig
    for hx in (-0.98, 0.98):
        hl = spot(col, f"Headlight_{hx}", (hx, 10.95, 0.52), (hx * 2, 60.0, 0.0), 2500.0, (1.0, 0.93, 0.8), 30.0, 0.05)
        hl.parent = rig
    return rig


# --------------------------------------------------------------------------- shots
def s01_office(sc: bpy.types.Scene, frames: int) -> None:
    """00:21. One tubelight, empty desks, rain on a big window; you stand at it, phone in hand."""
    col = shot_col(sc, "Office")
    M = MATS
    night_world(sc, (0.05, 0.035, 0.03), 0.4, 0.004, (0.6, 0.6, 0.65))
    box(col, "Floor", (14, 12, 0.1), (0, 0, -0.05), M["carpet"])
    box(col, "Ceiling", (14, 12, 0.1), (0, 0, 3.05), M["office_wall"])
    box(col, "WallBack", (14, 0.2, 3.1), (0, -6.0, 1.55), M["office_wall"])
    box(col, "WallL", (0.2, 12, 3.1), (-7.0, 0, 1.55), M["office_wall"])
    # Window wall at +Y: sill, mullions, glass; city beyond
    box(col, "Sill", (14, 0.3, 0.8), (0, 6.0, 0.4), M["office_wall"])
    box(col, "Header", (14, 0.3, 0.5), (0, 6.0, 2.85), M["office_wall"])
    for mx in range(-7, 8, 2):
        box(col, f"Mullion_{mx}", (0.08, 0.2, 2.0), (float(mx), 6.0, 1.8), M["metal"])
    box(col, "WindowGlass", (14, 0.02, 2.0), (0, 6.02, 1.8), M["glass"])
    rnd = random.Random(21)
    for j in range(70):
        bx, by = rnd.uniform(-60, 60), rnd.uniform(40, 160)
        h = rnd.uniform(15, 60)
        box(col, f"City_{j}", (rnd.uniform(8, 20), 8.0, h), (bx, by, h * 0.5 - 20), M["dark"])
        for k in range(rnd.randint(2, 9)):
            box(col, f"CityWin_{j}_{k}", (1.2, 0.1, 0.9), (bx + rnd.uniform(-4, 4), by - 4.1, rnd.uniform(-15, h - 22)),
                M["window_warm"] if rnd.random() < 0.7 else M["window_cool"])
    rain(col, (0, 22, -2), (40, 30), 3000, frames, top=14.0)
    # Desks with dead monitors; one still on
    for row, y in enumerate((-3.5, -0.8, 1.9)):
        for xk, x in enumerate((-4.5, -1.5, 1.5, 4.5)):
            box(col, f"Desk_{row}_{xk}", (2.4, 1.0, 0.05), (x, y, 0.74), M["desk"])
            box(col, f"DeskLeg_{row}_{xk}", (2.3, 0.05, 0.72), (x, y + 0.45, 0.37), M["metal"])
            on = row == 1 and xk == 2
            box(col, f"Mon_{row}_{xk}", (0.62, 0.04, 0.38), (x, y + 0.25, 1.08), M["screen_on"] if on else M["screen_off"])
            box(col, f"MonStand_{row}_{xk}", (0.06, 0.06, 0.3), (x, y + 0.29, 0.88), M["plastic"])
            box(col, f"Chair_{row}_{xk}", (0.5, 0.5, 0.08), (x + 0.2, y - 0.5, 0.48), M["plastic"])
            box(col, f"ChairBack_{row}_{xk}", (0.48, 0.06, 0.55), (x + 0.2, y - 0.78, 0.8), M["plastic"])
    point(col, "MonitorGlow", (1.5, -0.4, 1.1), 18.0, (0.55, 0.7, 1.0), 0.3)
    # The one tubelight, flickering
    box(col, "Tube", (0.06, 1.2, 0.05), (1.0, 2.6, 2.98), M["tube"])
    tl = area(col, "TubeLight", (1.0, 2.6, 2.95), (1.0, 2.6, 0.0), 220.0, TUBE, 1.2, 0.12)
    for f, e in ((1, 220), (44, 220), (46, 40), (48, 220), (51, 15), (55, 220), (120, 220), (122, 60), (124, 220)):
        tl.data.energy = e
        tl.data.keyframe_insert("energy", frame=f)
    ease(tl.data, "CONSTANT")
    area(col, "CityBounce", (0.0, 5.5, 1.8), (0.0, -2.0, 1.2), 140.0, (1.0, 0.6, 0.35), 10.0, 2.0)
    you = character("chr_passenger_standing", col)
    you.location = (1.1, 5.1, 0.0)
    you.rotation_euler.z = 0.0  # facing +Y, out of the window
    clips(you, [("stand_phone", 1, frames)])
    point(col, "PhoneGlow", (1.25, 5.35, 1.25), 6.0, (0.6, 0.75, 1.0), 0.05)
    cam = camera(col, "Cam_s01", 32.0, 2.0)
    key_cam(cam, 1, (-2.2, -2.8, 1.55), (1.1, 5.1, 1.4))
    key_cam(cam, frames, (-0.4, 1.6, 1.62), (1.1, 5.1, 1.45))
    ease(cam)
    sc.camera = cam


def s02_road(sc: bpy.types.Scene, frames: int) -> None:
    """The road: you walk toward us through the rain; behind you the sodium lamps die one by one.
    A stray dog falls into step beside you."""
    col = shot_col(sc, "Road")
    night_world(sc, (0.09, 0.055, 0.035), 0.55, 0.012)
    walk_s = frames / FPS
    start_y, end_y = 37.5, 37.5 - WALK_MPS * walk_s
    # lamps at y = -6, 8, 22, 36 …: those you've passed die ~1.5 m after you pass under them
    offs = []
    for ly in range(-6, 80, 10):
        if end_y < ly - 1.5 < start_y:
            fr = int((start_y - (ly - 1.5)) / WALK_MPS * FPS)
            offs.append((float(ly), max(2, fr)))
        elif ly - 1.5 >= start_y:
            offs.append((float(ly), 2))  # already dark behind you when we join
    street_set(col, 110.0, offs)
    # Low cloud lit orange by the city: a faint fill so you never vanish between lamps
    area(col, "SkyGlow", (0.0, 30.0, 14.0), (0.0, 30.0, 0.0), 1800.0, (1.0, 0.62, 0.36), 14.0, 40.0)
    rain(col, (0, 18, 0), (16, 40), 6000, frames, top=10.0)
    you = character("chr_passenger_standing", col)
    walk_path(you, [(1, (0.6, start_y, 0.0), 180.0), (frames, (0.6, end_y, 0.0), 180.0)])
    clips(you, [("walk", 1, frames)])
    dog = character("chr_dog", col)
    walk_path(dog, [(1, (-0.35, start_y + 0.4, 0.0), 180.0), (frames, (-0.35, end_y + 0.4, 0.0), 180.0)])
    clips(dog, [("walk", 1, frames)])
    cam = camera(col, "Cam_s02", 40.0, 2.4)
    key_cam(cam, 1, (0.2, start_y - 4.2, 1.25), (0.4, start_y + 1.0, 1.3), 4.3)
    key_cam(cam, frames, (0.2, end_y - 3.6, 1.2), (0.4, end_y + 1.0, 1.35), 3.7)
    ease(cam, "LINEAR")
    sc.camera = cam


def s03_gate(sc: bpy.types.Scene, frames: int) -> None:
    """The station gate: the dog stops at the threshold and will not come in."""
    col = shot_col(sc, "Gate")
    M = MATS
    night_world(sc, (0.09, 0.055, 0.035), 0.55, 0.014)
    street_set(col, 60.0, gap_left=(2.0, 22.0))
    # Station building across the road (−X side): concrete portal, lit booking hall beyond
    box(col, "StationFront", (1.2, 22.0, 9.0), (-8.6, 12.0, 4.5), M["concrete"])
    box(col, "Portal", (1.4, 4.2, 3.4), (-8.6, 12.0, 1.7), M["dark"])
    box(col, "Canopy", (3.2, 7.0, 0.3), (-7.0, 12.0, 3.8), M["concrete"])
    box(col, "Hall", (8.0, 10.0, 4.0), (-13.0, 12.0, 2.0), M["office_wall"])
    area(col, "HallLight", (-11.5, 12.0, 3.6), (-11.5, 12.0, 0.0), 900.0, TUBE, 3.0, 2.0)
    box(col, "SignBoard", (0.15, 6.0, 1.1), (-7.9, 12.0, 5.2), M["sign_bg"])
    text(col, "SignText", "RAILWAY STATION", (-7.8, 12.0, 5.2), 0.62, M["sign_text"], rot=(math.pi / 2, 0.0, math.pi / 2))
    spot(col, "GateSodium", (-6.2, 12.0, 4.4), (-4.0, 12.0, 0.0), 1600.0, SODIUM, 110.0, 0.2)
    area(col, "CanopyTube", (-6.4, 12.0, 3.6), (-6.4, 12.0, 0.0), 220.0, TUBE, 1.2, 0.12)
    area(col, "SignWash", (-6.6, 12.0, 6.4), (-7.9, 12.0, 5.2), 120.0, (0.9, 0.95, 1.0), 4.0, 0.3)
    rain(col, (-3, 12, 0), (18, 30), 5000, frames, top=10.0)
    you = character("chr_passenger_standing", col)
    walk_path(you, [(1, (-2.0, 8.5, 0.0), 300.0), (70, (-5.0, 11.3, 0.0), 280.0), (frames, (-9.4, 12.2, 0.0), 270.0)])
    clips(you, [("walk", 1, frames)])
    dog = character("chr_dog", col)
    walk_path(dog, [(1, (-1.6, 9.4, 0.0), 300.0), (60, (-4.0, 11.7, 0.0), 285.0), (75, (-5.6, 12.6, 0.0), 270.0),
                    (frames, (-5.6, 12.6, 0.0), 270.0)])
    clips(dog, [("walk", 1, 75), ("idle", 75, frames)])
    cam = camera(col, "Cam_s03", 30.0, 2.8)
    key_cam(cam, 1, (4.2, 3.0, 1.7), (-5.0, 12.0, 1.6))
    key_cam(cam, frames, (3.4, 5.0, 1.6), (-6.5, 12.4, 1.4))
    ease(cam)
    sc.camera = cam


def s04_booking(sc: bpy.types.Scene, frames: int) -> None:
    """Booking office: WINDOW CLOSED. The vending machine still works."""
    col = shot_col(sc, "Booking")
    M = MATS
    night_world(sc, (0.02, 0.02, 0.025), 0.3, 0.006, (0.7, 0.7, 0.75))
    box(col, "Floor", (10, 10, 0.1), (0, 0, -0.05), M["concrete"])
    box(col, "WallCounter", (10, 0.3, 3.6), (0, 2.0, 1.8), M["plaster_blue"])
    box(col, "Ceiling", (10, 10, 0.1), (0, 0, 3.6), M["concrete"])
    for i, x in enumerate((-2.4, -0.6, 1.2)):
        box(col, f"Window_{i}", (1.1, 0.35, 0.9), (x, 2.0, 1.45), M["dark"])
        box(col, f"WinShutter_{i}", (1.05, 0.05, 0.85), (x, 1.83, 1.45), M["shutter"])
        box(col, f"WinCounter_{i}", (1.3, 0.5, 0.06), (x, 1.7, 0.98), M["metal"])
    box(col, "ClosedCard", (0.62, 0.02, 0.24), (-0.6, 1.79, 1.5), M["paper"])
    text(col, "ClosedText", "WINDOW CLOSED", (-0.6, 1.775, 1.5), 0.075, M["ink"])
    place("env/env_atvm.glb", col, (2.8, 1.4, 0.0), -math.pi / 2)
    point(col, "ATVMGlow", (2.8, 0.9, 1.3), 25.0, (0.55, 0.85, 1.0), 0.2)
    tl = area(col, "Tube", (0.0, 0.5, 3.5), (0.0, 0.5, 0.0), 260.0, TUBE, 1.2, 0.12)
    for f, e in ((1, 260), (60, 260), (62, 30), (66, 260)):
        tl.data.energy = e
        tl.data.keyframe_insert("energy", frame=f)
    ease(tl.data, "CONSTANT")
    you = character("chr_passenger_standing", col)
    walk_path(you, [(1, (1.4, -1.2, 0.0), -30.0), (40, (2.7, 0.65, 0.0), 0.0), (frames, (2.7, 0.65, 0.0), 0.0)])
    clips(you, [("walk", 1, 40), ("act", 40, frames)])
    cam = camera(col, "Cam_s04", 28.0, 2.2)
    key_cam(cam, 1, (-2.8, -3.2, 1.6), (-0.6, 1.8, 1.4))
    key_cam(cam, frames, (-1.2, -2.6, 1.55), (2.2, 1.2, 1.3))
    ease(cam)
    sc.camera = cam


def _platform_common(sc: bpy.types.Scene, col: bpy.types.Collection, sign: str = "3", haze: float = 0.016) -> dict:
    night_world(sc, (0.1, 0.06, 0.035), 0.6, haze)
    return station_set(col, 7, sign)


def s05_platform(sc: bpy.types.Scene, frames: int) -> None:
    """The platform: 00:34 on the board. The chaiwala is closing up: 'Aakhri gaadi nikal gayi, beta.'"""
    col = shot_col(sc, "Platform")
    _platform_common(sc, col)
    rain(col, (6.0, 0, 0), (8, 70), 5000, frames, top=8.0)
    chai = character("chr_chaiwala", col)
    chai.location = (-1.25, 6.4, 0.9)
    chai.rotation_euler.z = math.radians(-90.0)
    clips(chai, [("act", 1, 110), ("turn_head", 110, frames)])
    point(col, "StoveGlow", (-0.9, 6.0, 1.9), 40.0, (1.0, 0.5, 0.15), 0.1)
    you = character("chr_passenger_standing", col)
    walk_path(you, [(1, (-0.3, -6.0, 0.9), 0.0), (130, (0.2, 2.4, 0.9), 0.0), (frames, (0.2, 2.4, 0.9), -20.0)])
    clips(you, [("walk", 1, 130), ("idle", 130, frames)])
    cam = camera(col, "Cam_s05", 30.0, 2.4)
    key_cam(cam, 1, (1.6, 14.0, 2.4), (-0.2, 0.0, 1.6))
    key_cam(cam, frames, (1.4, 11.5, 2.1), (0.0, 3.0, 1.7))
    ease(cam)
    sc.camera = cam


def s06_rain_stops(sc: bpy.types.Scene, frames: int) -> None:
    """Close on the LED board. The rain stops all at once; the board flickers to 00:00 S ??? 13."""
    col = shot_col(sc, "RainStops")
    st = _platform_common(sc, col)
    stop = 52
    rain(col, (5.0, -2, 0), (8, 30), 4000, frames, stop_frame=stop, top=8.0)
    led_a, led_b = st["led"][0], st["led"][1]
    for t in (led_a, led_b):
        t2 = t.copy()
        t2.data = t.data.copy()
        t2.data.body = "00:00  S  ???  13"
        col.objects.link(t2)
        flick = [(1, False), (stop + 18, False), (stop + 20, True), (stop + 23, False), (stop + 26, True), (stop + 30, False), (stop + 36, True)]
        for fr, show_new in flick:
            t.hide_render = show_new
            t2.hide_render = not show_new
            t.keyframe_insert("hide_render", frame=fr)
            t2.keyframe_insert("hide_render", frame=fr)
        ease(t, "CONSTANT")
        ease(t2, "CONSTANT")
    # The platform number goes from 3 to 0 with the board
    for pf in st["pf"]:
        pf0 = pf.copy()
        pf0.data = pf.data.copy()
        pf0.data.body = "0"
        col.objects.link(pf0)
        for fr, z in ((1, False), (stop + 36, True)):
            pf.hide_render = z
            pf0.hide_render = not z
            pf.keyframe_insert("hide_render", frame=fr)
            pf0.keyframe_insert("hide_render", frame=fr)
        ease(pf, "CONSTANT")
        ease(pf0, "CONSTANT")
    cam = camera(col, "Cam_s06", 40.0, 2.8)
    key_cam(cam, 1, (-1.5, 1.4, 3.0), (0.85, -2.0, 4.0))
    key_cam(cam, frames, (-1.3, 0.7, 3.1), (0.85, -2.0, 4.0))
    ease(cam)
    sc.camera = cam


def s07_train(sc: bpy.types.Scene, frames: int) -> None:
    """No horn. A headlight in the haze, from the wrong end; the train glides in to platform zero,
    tubelights on, doors open, and stops in front of you."""
    col = shot_col(sc, "Train")
    _platform_common(sc, col, sign="0", haze=0.022)
    you = character("chr_passenger_standing", col)
    you.location = (1.25, 6.0, 0.9)
    you.rotation_euler.z = math.radians(-35.0)
    clips(you, [("idle", 1, 150), ("turn_head", 150, 200), ("idle", 200, frames)])
    # Lead coach stops with its middle door (local y 0) level with you (y = 6.0)
    rake = train_rake(col, 4, 4.25, 6.0, 0.9)
    stop_frame = 230
    rake.location = (4.25, -170.0, 0.9)
    rake.keyframe_insert("location", frame=1)
    rake.location = (4.25, 6.0, 0.9)
    rake.keyframe_insert("location", frame=stop_frame)
    # Coasting in, then a long service-brake ease-out to a dead stop (no jerk at the end).
    for fc in _fcurves(rake.animation_data.action):
        kps = fc.keyframe_points
        kps[0].interpolation = "BEZIER"
        kps[0].handle_right_type = "VECTOR"
        kps[1].handle_left_type = "AUTO_CLAMPED"
        fc.update()
    cam = camera(col, "Cam_s07", 26.0, 3.2)
    key_cam(cam, 1, (-0.6, 18.0, 1.8), (2.5, -40.0, 1.6))
    key_cam(cam, stop_frame, (-0.9, 14.5, 1.75), (2.8, 2.0, 1.8))
    key_cam(cam, frames, (-1.0, 13.8, 1.75), (2.4, 5.0, 1.7))
    ease(cam)
    sc.camera = cam


def s08_stove(sc: bpy.types.Scene, frames: int) -> None:
    """The chaiwala is gone. His stove is still lit."""
    col = shot_col(sc, "Stove")
    _platform_common(sc, col)
    flame = box(col, "Flame", (0.045, 0.045, 0.07), (-0.85, 6.3, 1.96), MATS["flame"])
    fl = point(col, "FlameLight", (-0.85, 6.3, 2.12), 22.0, (1.0, 0.42, 0.1), 0.05)
    rnd = random.Random(3)
    for f in range(1, frames + 1, 3):
        fl.data.energy = 22.0 * rnd.uniform(0.6, 1.2)
        fl.data.keyframe_insert("energy", frame=f)
        flame.scale.z = rnd.uniform(0.7, 1.4)
        flame.keyframe_insert("scale", frame=f)
    place("props/prop_chai_kettle.glb", col, (-0.95, 6.1, 2.02))
    place("props/prop_chai_glass.glb", col, (-0.75, 6.8, 2.0))
    cam = camera(col, "Cam_s08", 45.0, 1.8)
    key_cam(cam, 1, (0.6, 5.0, 2.0), (-0.85, 6.3, 2.0))
    key_cam(cam, frames, (0.45, 5.3, 1.95), (-0.85, 6.3, 2.0))
    ease(cam)
    sc.camera = cam


def s09_door(sc: bpy.types.Scene, frames: int) -> None:
    """Over your shoulder: the open door, the tubelit coach, a few passengers who don't look up."""
    col = shot_col(sc, "Door")
    _platform_common(sc, col, sign="0", haze=0.018)
    dy = -15.0  # an empty stretch of platform (clear of the chai stall and pillars)
    rake = train_rake(col, 2, 4.25, dy, 0.9)
    sleeper = character("chr_passenger_sleeper", col)
    sleeper.parent = rake
    sleeper.location = (1.36, 2.9, 0.0)
    sleeper.rotation_euler.z = math.radians(90.0)
    clips(sleeper, [("doze", 1, frames)])
    you = character("chr_passenger_standing", col)
    walk_path(you, [(1, (0.4, dy, 0.9), -90.0), (60, (1.3, dy, 0.9), -90.0), (frames, (1.3, dy, 0.9), -90.0)])
    clips(you, [("walk", 1, 60), ("idle", 60, frames)])
    cam = camera(col, "Cam_s09", 35.0, 2.0)
    key_cam(cam, 1, (-1.2, dy + 1.0, 1.8), (3.5, dy - 0.3, 1.6))
    key_cam(cam, frames, (0.15, dy + 0.55, 1.75), (3.8, dy - 0.1, 1.55))
    ease(cam)
    sc.camera = cam


BUILDERS = {
    "s01_office": s01_office, "s02_road": s02_road, "s03_gate": s03_gate, "s04_booking": s04_booking,
    "s05_platform": s05_platform, "s06_rain_stops": s06_rain_stops, "s07_train": s07_train,
    "s08_stove": s08_stove, "s09_door": s09_door,
}
MATS: dict[str, bpy.types.Material] = {}


# --------------------------------------------------------------------------- main
def _args() -> dict:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    a = {"shots": [s for s, _ in SHOTS], "quality": "final", "frames": DEFAULT_FRAMES, "stills": False, "render": True}
    i = 0
    while i < len(argv):
        if argv[i] == "--shots":
            a["shots"] = argv[i + 1].split(",")
            i += 2
        elif argv[i] == "--quality":
            a["quality"] = argv[i + 1]
            i += 2
        elif argv[i] == "--frames":
            a["frames"] = Path(argv[i + 1]).resolve()
            i += 2
        elif argv[i] == "--stills":
            a["stills"] = True
            i += 1
        elif argv[i] == "--no-render":
            a["render"] = False
            i += 1
        else:
            i += 1
    return a


def main() -> None:
    args = _args()
    # Start from the default file minus its cube/camera/light (factory-empty breaks the glTF importer).
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    MATS.update(mats())
    lengths = dict(SHOTS)
    built = []
    for name in args["shots"]:
        sc = new_shot_scene(name, lengths[name])
        BUILDERS[name](sc, lengths[name])
        built.append(sc)
    BLEND_DIR.mkdir(parents=True, exist_ok=True)
    if len(args["shots"]) == len(SHOTS):
        bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_DIR / "intro_cinematic.blend"))
    if not args["render"]:
        return
    samples = 8 if args["quality"] == "preview" else 16
    for sc in built:
        sc.eevee.taa_render_samples = samples
        out_dir = Path(args["frames"]) / sc.name
        out_dir.mkdir(parents=True, exist_ok=True)
        # Headless Blender only evaluates the context scene, so make each shot the context scene.
        with bpy.context.temp_override(scene=sc):
            if args["stills"]:
                for fr in sorted({sc.frame_start, (sc.frame_start + sc.frame_end) // 2, sc.frame_end}):
                    sc.frame_set(fr)
                    sc.render.filepath = str(out_dir / f"still_{fr:04d}.png")
                    bpy.ops.render.render(write_still=True)
            else:
                sc.render.filepath = str(out_dir) + "/"
                bpy.ops.render.render(animation=True)
        print(f"[intro] rendered {sc.name}")


if __name__ == "__main__":
    # Kept for reference: it would write over the assets that tools/blender/build_film.py make now.
    if "--force" not in sys.argv:
        raise SystemExit("Superseded by tools/blender/build_film.py. Add --force to run it anyway.")
    sys.argv.remove("--force")
    main()
