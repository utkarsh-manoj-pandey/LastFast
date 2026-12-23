"""Tools for the intro film (build_film.py): the game's own models with their baked light, in EEVEE.

Stations, coaches and land arrive as the shipped GLBs. Their light was already path-traced for the
game (lightmap in UV2, or vertex colours for the land), so the film shows the same light instead of
relighting everything: diffuse light is emitted from the bake, only shine and reflections are live.
Space: the station's own (build_station.py): platform edge x = 2.28, track centre x = 4.25, train runs to +Y.
"""
from __future__ import annotations

import json
import math
import random

import bpy
from mathutils import Matrix, Vector

import lf_mats
from lf_common import MODELS_DIR, ROOT
from lf_mats import LM_DIR, SPECS

FPS = 24
RES = (1920, 816)                       # 2.35:1, no black bars in the file
SODIUM, TUBE, BULB = (1.0, 0.56, 0.20), (0.86, 1.0, 0.92), (1.0, 0.66, 0.34)
SCENERY: dict = json.loads((ROOT / "data/scenery.json").read_text())
GLOWING = ("m_tube", "m_sodium", "m_bulb", "m_warmpane", "m_screen", "m_led", "m_headlight", "m_taillight")
_glb: dict[str, bpy.types.Collection] = {}


# --- scene -------------------------------------------------------------------------------------

def scene(name: str, frames: int, sky=(0.030, 0.026, 0.025), exposure: float = 0.0) -> bpy.types.Scene:
    """A fresh scene set up for EEVEE at film size; it becomes the active one."""
    sc = bpy.data.scenes.new(name)
    bpy.context.window.scene = sc
    sc.frame_start, sc.frame_end = 1, frames
    r = sc.render
    r.engine, r.fps = "BLENDER_EEVEE", FPS
    r.resolution_x, r.resolution_y, r.resolution_percentage = *RES, 100
    r.use_motion_blur, r.motion_blur_shutter = True, 0.5
    r.image_settings.file_format, r.image_settings.color_depth = "PNG", "8"
    r.use_persistent_data = True
    ev = sc.eevee
    ev.taa_render_samples = 24
    ev.use_raytracing = True
    ev.ray_tracing_options.resolution_scale = "2"
    ev.use_fast_gi = False
    ev.volumetric_tile_size, ev.volumetric_samples, ev.volumetric_end = "8", 48, 80.0
    ev.use_volumetric_shadows = True
    ev.shadow_ray_count, ev.shadow_step_count = 1, 6
    ev.shadow_resolution_scale = 0.4                              # fits the shadow pool of a 4 GB card at full size
    sc.view_settings.view_transform, sc.view_settings.look = "AgX", "AgX - Medium High Contrast"
    sc.view_settings.exposure = exposure
    w = bpy.data.worlds.new(name)
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (*sky, 1.0)
    sc.world = w
    return sc


def fog(density: float, lo=(-40.0, -90.0, -2.0), hi=(40.0, 90.0, 9.0), colour=(0.9, 0.95, 1.0), aniso: float = 0.45) -> None:
    """Wet air: a box of scattering that makes every lamp grow a halo."""
    m = bpy.data.materials.new("fog")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out, vol = nt.nodes.new("ShaderNodeOutputMaterial"), nt.nodes.new("ShaderNodeVolumeScatter")
    vol.inputs["Color"].default_value = (*colour, 1.0)
    vol.inputs["Density"].default_value, vol.inputs["Anisotropy"].default_value = density, aniso
    nt.links.new(vol.outputs[0], out.inputs["Volume"])
    c, d = [(a + b) / 2 for a, b in zip(lo, hi)], [(b - a) for a, b in zip(lo, hi)]
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=c)
    bpy.context.object.scale = d
    bpy.context.object.data.materials.append(m)


def link(o: bpy.types.Object) -> bpy.types.Object:
    bpy.context.scene.collection.objects.link(o)
    return o


def light(kind: str, at, watts: float, colour=(1.0, 1.0, 1.0), size: float = 0.1, to=None, angle: float = 70.0, reach: float = 0.0, volume: float = 1.0) -> bpy.types.Object:
    data = bpy.data.lights.new("L", kind)
    data.energy, data.color, data.volume_factor = watts, colour, volume
    if kind == "AREA":
        data.size = size
    else:
        data.shadow_soft_size = size
    if kind == "SPOT":
        data.spot_size, data.spot_blend = math.radians(angle), 0.6
    if reach > 0.0:
        data.use_custom_distance, data.cutoff_distance = True, reach
    o = link(bpy.data.objects.new("L", data))
    o.location = at
    if to is not None:
        o.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    return o


# --- keys --------------------------------------------------------------------------------------

def curves(id_data) -> list:
    act = id_data.animation_data.action if id_data.animation_data else None
    if act is None:
        return []
    if hasattr(act, "fcurves") and len(act.fcurves):
        return list(act.fcurves)
    return [fc for layer in act.layers for s in layer.strips for bag in s.channelbags for fc in bag.fcurves]


def key(target, path: str, keys: list[tuple], interp: str = "BEZIER") -> None:
    """keys: (frame, value) for one property; vectors as tuples."""
    for f, v in keys:
        setattr(target, path, v)
        target.keyframe_insert(path, frame=f)
    owner = target.id_data if hasattr(target, "id_data") else target
    for fc in curves(owner):
        if fc.data_path.endswith(path):
            for p in fc.keyframe_points:
                p.interpolation = interp


def camera(keys: list[tuple], lens: float = 28.0, fstop: float = 2.8, focus: list[tuple] | None = None, shake: float = 0.35, step: float = 0.0, interp: str = "BEZIER") -> bpy.types.Object:
    """keys: (frame, position, look-at). shake: hand-held sway in degrees; step: walking bob in metres."""
    sc = bpy.context.scene
    data = bpy.data.cameras.new("Cam")
    data.lens, data.sensor_width, data.clip_start, data.clip_end = lens, 36.0, 0.03, 600.0
    data.dof.use_dof, data.dof.aperture_fstop = True, fstop
    rig, cam, aim = (link(bpy.data.objects.new(n, d)) for n, d in (("CamRig", None), ("Cam", data), ("Aim", None)))
    cam.parent = rig
    key(rig, "location", [(f, at) for f, at, _ in keys], interp)
    key(aim, "location", [(f, to) for f, _, to in keys], interp)
    t = cam.constraints.new("TRACK_TO")
    t.target, t.track_axis, t.up_axis = aim, "TRACK_NEGATIVE_Z", "UP_Y"
    if focus is None:
        data.dof.focus_object = aim
    else:
        key(data.dof, "focus_distance", focus)
    # Hand-held: slow drift, plus the double bob of two steps when walking.
    n = random.Random(len(sc.name) * 7 + sc.frame_end)
    ph = [n.uniform(0.0, 6.28) for _ in range(6)]
    for f in range(1, sc.frame_end + 2, 2):
        s = f / FPS
        sway = [math.sin(s * w + p) * 0.6 + math.sin(s * w * 2.3 + p * 2) * 0.4 for w, p in zip((1.1, 0.8, 1.4), ph)]
        w = math.sin(s * math.pi * 2 * 1.9)
        cam.location = (sway[0] * 0.018 * shake + math.sin(s * math.pi * 1.9) * step * 0.6, sway[1] * 0.012 * shake, sway[2] * 0.014 * shake + w * step)
        cam.keyframe_insert("location", frame=f)
    sc.camera = cam
    return cam


# --- materials with baked light -----------------------------------------------------------------

def _socket(nt, bsdf, name: str):
    """What feeds an input: the linked socket, or a colour node holding its value."""
    inp = bsdf.inputs[name]
    if inp.is_linked:
        return inp.links[0].from_socket
    rgb = nt.nodes.new("ShaderNodeRGB")
    rgb.outputs[0].default_value = inp.default_value
    return rgb.outputs[0]


def _mul(nt, a, b, mode: str = "MULTIPLY"):
    n = nt.nodes.new("ShaderNodeMix")
    n.data_type, n.blend_type = "RGBA", mode
    n.inputs["Factor"].default_value = 1.0
    nt.links.new(a, n.inputs[6])
    if isinstance(b, (tuple, list)):
        n.inputs[7].default_value = (*b, 1.0)
    else:
        nt.links.new(b, n.inputs[7])
    return n.outputs[2]


def _copy(name: str, suffix: str) -> bpy.types.Material | None:
    done = bpy.data.materials.get(f"{name}.{suffix}")
    if done is not None:
        return done
    if name in SPECS:
        m = lf_mats.mat(name).copy()
        m.name = f"{name}.{suffix}"
    else:                                                         # m_scn_plain / m_scn_glow: colour is in the vertices
        m = bpy.data.materials.new(f"{name}.{suffix}")
        m.use_nodes = True
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    m["fresh"] = True
    return m


def baked(name: str, lightmap: str, gain: float = 1.0) -> bpy.types.Material:
    """Material of a lightmapped set: albedo × lightmap is emitted, the live part is only shine.
    "coach~dark" is a second copy of the coach set with its own gain."""
    m = _copy(name, lightmap)
    if not m.get("fresh") or SPECS[name].get("emission") or name in GLOWING:
        return m
    del m["fresh"]
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    uv, img = nt.nodes.new("ShaderNodeUVMap"), nt.nodes.new("ShaderNodeTexImage")
    uv.uv_map = "UVMap.001"
    img.image = bpy.data.images.load(str(LM_DIR / f"lm_{lightmap.split('~')[0]}.exr"), check_existing=True)
    img.image.colorspace_settings.name = "Non-Color"
    nt.links.new(uv.outputs[0], img.inputs[0])
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")            # grounds people who were not there for the bake
    ao.inputs["Distance"].default_value = 0.35
    alb = _socket(nt, bsdf, "Base Color")
    lit = _mul(nt, _mul(nt, alb, img.outputs[0]), ao.outputs["Color"])
    nt.links.new(lit, bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = gain
    metal = bsdf.inputs["Metallic"]
    if not metal.is_linked and metal.default_value < 0.5:
        for ln in list(bsdf.inputs["Base Color"].links):
            nt.links.remove(ln)
        bsdf.inputs["Base Color"].default_value = (0.0, 0.0, 0.0, 1.0)
    if SPECS[name].get("wet"):
        _puddles(nt, bsdf)
    return m


def _puddles(nt, bsdf) -> None:
    """The game's own puddle mask: where it is wet, the floor is a dark mirror."""
    uv, sc, img, ramp = (nt.nodes.new(t) for t in ("ShaderNodeUVMap", "ShaderNodeVectorMath", "ShaderNodeTexImage", "ShaderNodeMapRange"))
    uv.uv_map, sc.operation = "UVMap", "SCALE"
    sc.inputs["Scale"].default_value = 0.23
    img.image = bpy.data.images.load(str(ROOT / "assets/textures/surf/surf_wet_mask.png"), check_existing=True)
    img.image.colorspace_settings.name = "Non-Color"
    nt.links.new(uv.outputs[0], sc.inputs[0])
    nt.links.new(sc.outputs[0], img.inputs[0])
    nt.links.new(img.outputs[0], ramp.inputs[0])
    ramp.inputs[1].default_value, ramp.inputs[2].default_value = 0.44, 0.58
    ramp.inputs[3].default_value, ramp.inputs[4].default_value = 0.34, 0.03
    if bsdf.inputs["Roughness"].is_linked:
        nt.links.remove(bsdf.inputs["Roughness"].links[0])
    nt.links.new(ramp.outputs[0], bsdf.inputs["Roughness"])


def land(name: str, kit: str) -> bpy.types.Material:
    """Material of a scenery kit: vertex light, haze by distance, exactly as shd_scenery does it."""
    m = _copy(name, "land_" + kit)
    if not m.get("fresh"):
        return m
    del m["fresh"]
    k = SCENERY["kits"][kit]
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    col = nt.nodes.new("ShaderNodeVertexColor")
    col.layer_name = "Color"
    light_c = _mul(nt, _mul(nt, col.outputs[0], col.outputs[0]), (8.0 * SCENERY["light_gain"],) * 3)
    fill = [f + SCENERY["sky_from_haze"] * h for f, h in zip(SCENERY["sky_fill"], k["haze_col"])]
    if name == "m_scn_glow":
        total = _mul(nt, light_c, (1.0 / SCENERY["light_gain"],) * 3)
    elif name == "m_scn_plain":                                  # paint is already in the light, stored ×4
        total = _mul(nt, _mul(nt, light_c, (0.25,) * 3), [0.12 * f for f in fill], "ADD")
    else:
        total = _mul(nt, _socket(nt, bsdf, "Base Color"), _mul(nt, light_c, fill, "ADD"))
        if SPECS.get(name, {}).get("emission_map"):
            total = _mul(nt, total, _mul(nt, _socket(nt, bsdf, "Emission Color"), (SCENERY["emission_gain"],) * 3), "ADD")
    cam, ex, mix = nt.nodes.new("ShaderNodeCameraData"), nt.nodes.new("ShaderNodeMath"), nt.nodes.new("ShaderNodeMix")
    ex.operation = "MULTIPLY"
    ex.inputs[1].default_value = -k["haze"]
    p = nt.nodes.new("ShaderNodeMath")
    p.operation = "EXPONENT"
    nt.links.new(cam.outputs["View Distance"], ex.inputs[0])
    nt.links.new(ex.outputs[0], p.inputs[0])
    mix.data_type = "RGBA"
    nt.links.new(p.outputs[0], mix.inputs["Factor"])
    mix.inputs[6].default_value = (*k["haze_col"], 1.0)
    nt.links.new(total, mix.inputs[7])
    for ln in list(bsdf.inputs["Base Color"].links):
        nt.links.remove(ln)
    bsdf.inputs["Base Color"].default_value = (0.0, 0.0, 0.0, 1.0)
    nt.links.new(mix.outputs[2], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 1.0
    if name != "m_water":
        bsdf.inputs["Specular IOR Level"].default_value = 0.15
    return m


# --- models --------------------------------------------------------------------------------------

def _import(rel: str) -> list[bpy.types.Object]:
    before, mats = set(bpy.data.objects), set(bpy.data.materials)
    bpy.ops.import_scene.gltf(filepath=str(MODELS_DIR / rel))
    for m in set(bpy.data.materials) - mats:
        m.name = "glb:" + m.name                # the GLB's empty stand-ins must not shadow the real materials
    return [o for o in bpy.data.objects if o not in before]


def model(rel: str, light_name: str = "", drop: tuple[str, ...] = (), gain: float = 1.0) -> bpy.types.Collection:
    """A GLB as a reusable collection. light_name: '' = live light, a lightmap, or 'land:<kit>'."""
    tag = f"{rel}|{light_name}|{drop}"
    if tag in _glb:
        return _glb[tag]
    col = bpy.data.collections.new(rel.split("/")[-1])
    for o in _import(rel):
        for c in list(o.users_collection):
            c.objects.unlink(o)
        if any(o.name.startswith(d) for d in drop) or "-col" in o.name:
            bpy.data.objects.remove(o)
            continue
        col.objects.link(o)
        for s in o.material_slots:
            base = s.material.name.removeprefix("glb:").split(".")[0] if s.material else ""
            if base in SPECS or base in ("m_scn_plain", "m_scn_glow"):
                s.material = land(base, light_name[5:]) if light_name.startswith("land:") else (baked(base, light_name, gain) if light_name else lf_mats.mat(base))
    _glb[tag] = col
    return col


def place(col: bpy.types.Collection, at=(0.0, 0.0, 0.0), yaw: float = 0.0, parent: bpy.types.Object | None = None) -> bpy.types.Object:
    e = link(bpy.data.objects.new(col.name, None))
    e.instance_type, e.instance_collection = "COLLECTION", col
    e.location, e.rotation_euler, e.parent = at, (0.0, 0.0, math.radians(yaw)), parent
    return e


def station() -> bpy.types.Object:
    return place(model("env/env_station.glb", "station"))


def scenery(kit: str, y0: int, y1: int, x: float = 4.25) -> None:
    """Segments of land beside and behind the station, centred on the track."""
    names = SCENERY["kits"][kit]["variants"]
    for i in range(y0, y1):
        place(model(f"scn/scn_{kit}_{names[i % len(names)]}.glb", f"land:{kit}"), (x, i * 24.0, 0.0))


def person(name: str, clip: str, at, yaw: float, start: float = 0.0, speed: float = 1.0, then: tuple[str, int] | None = None) -> bpy.types.Object:
    """A rigged character of the game playing one clip; `then` blends to another clip at a frame."""
    objs = _import(f"chr/{name}.glb")
    rig = next(o for o in objs if o.type == "ARMATURE")
    for o in objs:
        if o.type == "MESH" and o.parent is None:
            o.parent = rig
        if "Icosphere" in o.name:
            o.hide_render = True
    root = link(bpy.data.objects.new(name, None))
    rig.parent = root
    root.location, root.rotation_euler = at, (0.0, 0.0, math.radians(yaw))
    acts: dict[str, bpy.types.Action] = {}
    for t in rig.animation_data.nla_tracks:
        for s in t.strips:
            acts[t.name.split(".")[0]] = s.action
    if rig.animation_data.action:
        acts.setdefault(rig.animation_data.action.name.split("_" + rig.name)[0].split(".")[0], rig.animation_data.action)
    slot_of = {k: (a.slots[0] if len(a.slots) else None) for k, a in acts.items()}
    rig.animation_data_clear()
    ad = rig.animation_data_create()
    end = bpy.context.scene.frame_end + 40
    for i, (c, f0) in enumerate([(clip, 1)] + ([then] if then else [])):
        if c not in acts:
            raise KeyError(f"{name} has no clip {c}: {sorted(acts)}")
        tr = ad.nla_tracks.new()
        st = tr.strips.new(c, max(1, f0), acts[c])
        if slot_of[c] is not None:
            st.action_slot = slot_of[c]
        a0, a1 = acts[c].frame_range
        st.action_frame_start, st.action_frame_end = a0, a1
        st.scale = 1.0 / speed
        st.repeat = max(1.0, (end - f0) / max(1.0, (a1 - a0) * st.scale) + 1.0) if i == 0 else 1.0
        if i == 0:
            st.frame_start -= start * (a1 - a0)
        else:
            st.blend_in = 14
        st.extrapolation = "HOLD_FORWARD" if i else "HOLD"
    return root


def frozen(name: str, clip: str, frame_part: float = 0.3) -> bpy.types.Collection:
    """The same person as a still mesh: hundreds can ride past for the price of one."""
    tag = f"still|{name}|{clip}|{frame_part}"
    if tag in _glb:
        return _glb[tag]
    root = person(name, clip, (0.0, 0.0, 0.0), 0.0, start=frame_part)
    bpy.context.scene.frame_set(1)
    dg = bpy.context.evaluated_depsgraph_get()
    col = bpy.data.collections.new(tag)
    for o in [c for c in root.children_recursive if c.type == "MESH" and not c.hide_render]:
        ev = o.evaluated_get(dg)
        me = bpy.data.meshes.new_from_object(ev, depsgraph=dg)
        me.transform(ev.matrix_world)
        col.objects.link(bpy.data.objects.new(tag, me))
    for o in [*root.children_recursive, root]:
        bpy.data.objects.remove(o)
    _glb[tag] = col
    return col


def stare(root: bpy.types.Object, target: bpy.types.Object, frame: int, amount: float = 0.85) -> None:
    """From `frame` on the head faces `target`, whatever the body is doing (never past the shoulder)."""
    rig = next(o for o in root.children_recursive if o.type == "ARMATURE")
    bpy.context.view_layer.update()
    to = (target.matrix_world.translation - root.matrix_world.translation).normalized()
    front = root.matrix_world.to_3x3() @ Vector((0.0, 1.0, 0.0))
    amount *= min(1.0, math.radians(95.0) / max(0.01, front.angle(to)))
    for bone, share in (("chest", 0.12), ("head", amount)):
        pb = next((b for b in rig.pose.bones if b.name.lower().split(".")[0].endswith(bone)), None)
        if pb is None:
            continue
        # Which way the face looks in this bone's own axes: the models face +Y at rest.
        local = pb.bone.matrix_local.to_3x3().inverted() @ Vector((0.0, 1.0, 0.0))
        i = max(range(3), key=lambda a: abs(local[a]))
        c = pb.constraints.new("DAMPED_TRACK")
        c.target, c.track_axis = target, ("TRACK_" if local[i] > 0 else "TRACK_NEGATIVE_") + "XYZ"[i]
        for f, v in ((1, 0.0), (frame - 1, 0.0), (frame, share)):
            c.influence = v
            c.keyframe_insert("influence", frame=f)
    for fc in curves(rig):
        if fc.data_path.endswith("influence"):
            for p in fc.keyframe_points:
                p.interpolation = "CONSTANT"


def dim(suffix: str, keys: list[tuple[int, float]]) -> None:
    """Fades the baked light of one set (and its tubes) together: (frame, share of full light)."""
    for m in bpy.data.materials:
        if m.name.endswith("." + suffix) and m.use_nodes:
            es = m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
            full = es.default_value
            for f, v in keys:
                es.default_value = full * v
                es.keyframe_insert("default_value", frame=f)
            for fc in curves(m.node_tree):
                for p in fc.keyframe_points:
                    p.interpolation = "CONSTANT"


# --- weather --------------------------------------------------------------------------------------

def drops(area: tuple[float, float, float, float], z: tuple[float, float], n: int, fall: list[tuple[int, float]], keep_out=None, size: float = 1.0, seed: int = 5, sides: int = 5, veil: float = 0.0) -> bpy.types.Object:
    """Rain as real drops. fall: (frame, metres per second) — the speed may ease to zero, and then every
    streak shrinks to the drop it is, hanging in the air. The column is tall enough never to run out.
    veil: opacity of the falling streaks where they are seen close by (0 = the plain water everywhere)."""
    thin = 0.0008 * size if veil <= 0.0 else 0.00042
    fr = bpy.context.scene.frame_end + 2
    speed = [0.0] * (fr + 1)
    for f in range(fr + 1):
        a = [k for k in fall if k[0] <= f] or [fall[0]]
        b = [k for k in fall if k[0] > f] or [fall[-1]]
        t = 0.0 if b[0][0] == a[-1][0] else (f - a[-1][0]) / (b[0][0] - a[-1][0])
        speed[f] = a[-1][1] + (b[0][1] - a[-1][1]) * min(1.0, max(0.0, t))
    total = sum(speed) / FPS
    r = random.Random(seed)
    lo, hi = z[0], z[1] + total
    n = int(n * (hi - lo) / (z[1] - z[0]))
    verts, faces, long = [], [], []
    ring = [(math.cos(i * math.tau / sides), math.sin(i * math.tau / sides)) for i in range(sides)]
    lats = [math.pi * (i + 1) / (sides // 2 + 1) for i in range(sides // 2)]                  # rows between the poles
    for _ in range(n):
        x, y, zz = r.uniform(area[0], area[1]), r.uniform(area[2], area[3]), r.uniform(lo, hi)
        if keep_out is not None and keep_out(x, y):
            continue
        s, i0 = r.uniform(0.0016, 0.0034) * size, len(verts)
        verts.append((x, y, zz + s * 1.2)); long.append((x, y, zz + 0.30))
        for la in lats:
            cr, cz = math.sin(la), math.cos(la) * (1.2 if la < math.pi / 2 else 1.0)          # a little taller above
            for cx, cy in ring:
                verts.append((x + cx * s * cr, y + cy * s * cr, zz + cz * s))
                long.append((x + cx * thin, y + cy * thin, zz + math.cos(la) * 0.30))
        verts.append((x, y, zz - s)); long.append((x, y, zz - 0.30))
        last = i0 + 1 + sides * (len(lats) - 1)
        for i in range(sides):
            j = (i + 1) % sides
            faces += [(i0, i0 + 1 + i, i0 + 1 + j), (len(verts) - 1, last + j, last + i)]
            for q in range(len(lats) - 1):
                a0 = i0 + 1 + q * sides
                faces.append((a0 + i, a0 + sides + i, a0 + sides + j, a0 + j))
    me = bpy.data.meshes.new("Drops")
    me.from_pydata(verts, [], faces)
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    skin = water()
    if veil > 0.0:
        skin = skin.copy()
        alpha = skin.node_tree.nodes["Principled BSDF"].inputs["Alpha"]
        for f in range(1, fr + 1, 2):
            alpha.default_value = 0.72 + (veil - 0.72) * min(1.0, speed[f] / 1.5)
            alpha.keyframe_insert("default_value", frame=f)
    me.materials.append(skin)
    o = link(bpy.data.objects.new("Drops", me))
    o.shape_key_add(name="Drop")
    sk = o.shape_key_add(name="Streak")
    sk.data.foreach_set("co", [c for v in long for c in v])
    top = min(6.0, max(speed)) or 1.0                                    # full streaks from here on
    at = 0.0
    for f in range(fr + 1):
        o.location.z = -at
        o.keyframe_insert("location", index=2, frame=f)
        sk.value = min(1.0, speed[f] / top)
        sk.keyframe_insert("value", frame=f)
        at += speed[f] / FPS
    for fc in [*curves(o), *curves(me.shape_keys)]:
        for p in fc.keyframe_points:
            p.interpolation = "LINEAR"
    return o


def water() -> bpy.types.Material:
    """A drop shows the world upside down: lamps glow in its belly, its crown is dark, its rim is bright."""
    m = bpy.data.materials.get("film_water")
    if m is None:
        m = bpy.data.materials.new("film_water")
        m.use_nodes = True
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (0.02, 0.022, 0.024, 1.0)
        b.inputs["Roughness"].default_value, b.inputs["IOR"].default_value = 0.03, 1.33
        b.inputs["Specular IOR Level"].default_value = 1.0
        geo, sep, belly, rim, add = (nt.nodes.new(t) for t in ("ShaderNodeNewGeometry", "ShaderNodeSeparateXYZ", "ShaderNodeMapRange", "ShaderNodeLayerWeight", "ShaderNodeMath"))
        nt.links.new(geo.outputs["Normal"], sep.inputs[0])
        nt.links.new(sep.outputs["Z"], belly.inputs[0])
        belly.inputs[1].default_value, belly.inputs[2].default_value, belly.inputs[3].default_value, belly.inputs[4].default_value = 0.15, -0.85, 0.04, 0.95
        rim.inputs[0].default_value = 0.35
        add.operation = "MULTIPLY_ADD"
        nt.links.new(rim.outputs["Facing"], add.inputs[0])
        add.inputs[1].default_value = 0.30
        nt.links.new(belly.outputs[0], add.inputs[2])
        b.inputs["Emission Color"].default_value = (0.66, 0.76, 0.76, 1.0)
        nt.links.new(add.outputs[0], b.inputs["Emission Strength"])
        b.inputs["Alpha"].default_value = 0.72
        m.surface_render_method = "DITHERED"                      # blended surfaces get the focus of what is behind them
    return m


def steam(at, height: float = 0.55, width: float = 0.16, density: float = 5.0, body: float = 0.10) -> None:
    """Rising steam: a small volume whose noise drifts upwards."""
    m = bpy.data.materials.new("steam")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out, vol, noise, tc, mp, ramp, grad = (nt.nodes.new(t) for t in ("ShaderNodeOutputMaterial", "ShaderNodeVolumeScatter", "ShaderNodeTexNoise", "ShaderNodeTexCoord", "ShaderNodeMapping", "ShaderNodeMapRange", "ShaderNodeVectorMath"))
    noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value, noise.inputs["Distortion"].default_value = 1.6, 3.0, 1.4
    nt.links.new(tc.outputs["Object"], mp.inputs[0])
    mp.inputs["Scale"].default_value = (1.0, 1.0, 0.55)
    mp.inputs["Location"].default_value = (0.0, 0.0, 0.0)
    mp.inputs["Location"].keyframe_insert("default_value", frame=1)
    mp.inputs["Location"].default_value = (0.3, 0.0, -0.030 * bpy.context.scene.frame_end)
    mp.inputs["Location"].keyframe_insert("default_value", frame=bpy.context.scene.frame_end)
    for fc in curves(nt):
        for p in fc.keyframe_points:
            p.interpolation = "LINEAR"
    nt.links.new(mp.outputs[0], noise.inputs["Vector"])
    # Fades towards the sides and the top of the box (object space −1…1).
    grad.operation = "LENGTH"
    side = nt.nodes.new("ShaderNodeMapping")
    side.inputs["Location"].default_value, side.inputs["Scale"].default_value = (0.0, 0.0, 0.45), (1.0, 1.0, 0.62)
    nt.links.new(tc.outputs["Object"], side.inputs[0])
    nt.links.new(side.outputs[0], grad.inputs[0])
    edge, prod = nt.nodes.new("ShaderNodeMapRange"), nt.nodes.new("ShaderNodeMath")
    edge.inputs[1].default_value, edge.inputs[2].default_value, edge.inputs[3].default_value, edge.inputs[4].default_value = 0.15, 0.95, 1.0, 0.0
    nt.links.new(grad.outputs["Value"], edge.inputs[0])
    ramp.inputs[1].default_value, ramp.inputs[2].default_value = 0.48, 0.72
    nt.links.new(noise.outputs[0], ramp.inputs[0])
    prod.operation = "MULTIPLY"
    nt.links.new(ramp.outputs[0], prod.inputs[0])
    nt.links.new(edge.outputs[0], prod.inputs[1])
    dens = nt.nodes.new("ShaderNodeMath")
    dens.operation = "MULTIPLY"
    dens.inputs[1].default_value = density
    nt.links.new(prod.outputs[0], dens.inputs[0])
    nt.links.new(dens.outputs[0], vol.inputs["Density"])
    em, add, faint = nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeAddShader"), nt.nodes.new("ShaderNodeMath")
    em.inputs[0].default_value = (0.92, 0.95, 0.90, 1.0)        # light scattered many times inside the steam
    faint.operation, faint.inputs[1].default_value = "MULTIPLY", body
    nt.links.new(dens.outputs[0], faint.inputs[0])
    nt.links.new(faint.outputs[0], em.inputs[1])
    nt.links.new(vol.outputs[0], add.inputs[0])
    nt.links.new(em.outputs[0], add.inputs[1])
    nt.links.new(add.outputs[0], out.inputs["Volume"])
    bpy.ops.mesh.primitive_cube_add(size=2.0, location=(at[0], at[1], at[2] + height / 2))
    bpy.context.object.scale = (width, width, height / 2)
    bpy.context.object.data.materials.append(m)


def glow_mat(name: str, colour, strength: float) -> bpy.types.Material:
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.0, 0.0, 0.0, 1.0)
    b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = (*colour, 1.0), strength
    return m


def text(body: str, at, size: float, m: bpy.types.Material, face: str = "+x", font: str = "NotoSansMono-Bold.ttf") -> bpy.types.Object:
    cu = bpy.data.curves.new("Text", "FONT")
    cu.body, cu.size, cu.align_x, cu.align_y = body, size, "CENTER", "CENTER"
    cu.font = bpy.data.fonts.load(str(ROOT / "assets/fonts" / font), check_existing=True)
    cu.materials.append(m)
    o = link(bpy.data.objects.new("Text", cu))
    o.location = at
    o.matrix_world = Matrix.Translation(at) @ {"+x": Matrix.Rotation(math.pi / 2, 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "X"), "-y": Matrix.Rotation(math.pi / 2, 4, "X"), "+y": Matrix.Rotation(math.pi, 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "X"), "+z": Matrix.Identity(4)}[face]
    return o
