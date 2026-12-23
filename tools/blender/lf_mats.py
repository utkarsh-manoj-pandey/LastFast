"""Blender side of data/materials.json, plus the UV2 lightmap bake and the slim glTF export.

GLBs carry only material *names*; Godot's MaterialLibrary builds the real materials from the same
JSON, so textures exist once on disk and once in VRAM however many models use them.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import bmesh
import bpy
import numpy as np

from lf_common import MODELS_DIR, ROOT, _enable_gpu_cycles, count_collection_tris

SURF = ROOT / "assets/textures/surf"
LM_DIR = ROOT / "assets/textures/lightmaps"
UNWRITTEN = -1.0                 # marks lightmap texels no object covers
SPECS: dict = json.loads((ROOT / "data/materials.json").read_text())["materials"]


def _tex(nt, path: Path, non_color: bool):
    node = nt.nodes.new("ShaderNodeTexImage")
    node.image = bpy.data.images.load(str(path), check_existing=True)
    node.image.colorspace_settings.name = "Non-Color" if non_color else "sRGB"
    return node


def mat(name: str) -> bpy.types.Material:
    """The Blender material for a materials.json entry (built once per file)."""
    found = bpy.data.materials.get(name)
    if found is not None:
        return found
    spec = SPECS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    base = SURF / f"surf_{spec['tex']}" if "tex" in spec else (ROOT / spec["tex_path"] if "tex_path" in spec else None)
    if base is not None:
        uv = nt.nodes.new("ShaderNodeUVMap")
        uv.uv_map = "UVMap"
        alb = _tex(nt, base.with_name(base.name + "_alb.png"), False)
        nt.links.new(uv.outputs["UV"], alb.inputs["Vector"])
        mul = nt.nodes.new("ShaderNodeMix")
        mul.data_type, mul.blend_type = "RGBA", "MULTIPLY"
        mul.inputs["Factor"].default_value = 1.0
        mul.inputs[7].default_value = (*spec.get("tint", (1.0, 1.0, 1.0)), 1.0)
        nt.links.new(alb.outputs["Color"], mul.inputs[6])
        nt.links.new(mul.outputs[2], bsdf.inputs["Base Color"])
        if "cut" in spec:
            nt.links.new(alb.outputs["Alpha"], bsdf.inputs["Alpha"])
        orm_p = base.with_name(base.name + "_orm.png")
        if orm_p.exists():
            orm = _tex(nt, orm_p, True)
            nt.links.new(uv.outputs["UV"], orm.inputs["Vector"])
            sep = nt.nodes.new("ShaderNodeSeparateColor")
            nt.links.new(orm.outputs["Color"], sep.inputs["Color"])
            nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
            nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
        else:
            bsdf.inputs["Roughness"].default_value = spec.get("rough", 0.5)
        nrm_p = base.with_name(base.name + "_nrm.png")
        if nrm_p.exists() and spec.get("nrm", 1.0) > 0.0:
            nrm = _tex(nt, nrm_p, True)
            nt.links.new(uv.outputs["UV"], nrm.inputs["Vector"])
            nm = nt.nodes.new("ShaderNodeNormalMap")
            nm.uv_map = "UVMap"
            nm.inputs["Strength"].default_value = spec.get("nrm", 1.0)
            nt.links.new(nrm.outputs["Color"], nm.inputs["Color"])
            nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    else:
        bsdf.inputs["Base Color"].default_value = (*spec["color"], 1.0)
        bsdf.inputs["Roughness"].default_value = spec.get("rough", 0.5)
        bsdf.inputs["Metallic"].default_value = spec.get("metal", 0.0)
    if "emission" in spec:
        bsdf.inputs["Emission Color"].default_value = (*spec["emission"], 1.0)
        if spec.get("emission_tex") and base is not None:
            nt.links.new(alb.outputs["Color"], bsdf.inputs["Emission Color"])
        if spec.get("emission_map") and base is not None:
            emi = _tex(nt, base.with_name(base.name + "_emi.png"), False)
            nt.links.new(uv.outputs["UV"], emi.inputs["Vector"])
            nt.links.new(emi.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = spec.get("emission_energy", 1.0)
    if spec.get("alpha", 1.0) < 1.0:
        bsdf.inputs["Alpha"].default_value = spec["alpha"]
        m.surface_render_method = "BLENDED"
    return m


class Kit:
    """Collects geometry per material, then writes one joined mesh per material (one draw call each)."""

    def __init__(self, prefix: str, col: bpy.types.Collection, sheets_face: str = "in", eye_z: float = 1.25) -> None:
        """sheets_face: one-sided strips are turned towards ("in") or away from ("out") the axis x=0, z=eye_z."""
        self.prefix = prefix
        self.sheets_face = sheets_face
        self.eye_z = eye_z
        self.col = col
        self.bms: dict[str, bmesh.types.BMesh] = {}
        self.smooth: dict[str, bool] = {}
        self.manual_uv: set[str] = set()

    def bm(self, material: str, smooth: bool = True) -> bmesh.types.BMesh:
        if material not in self.bms:
            self.bms[material] = bmesh.new()
            self.smooth[material] = smooth
        return self.bms[material]

    def build(self, names: dict[str, str] | None = None, grain: dict[str, str] | None = None) -> dict[str, bpy.types.Object]:
        """names: material → object name (e.g. '-col' suffix for trimesh colliders); grain: material → UV major axis."""
        out: dict[str, bpy.types.Object] = {}
        for material, bm in self.bms.items():
            orient_faces(bm, self.eye_z, self.sheets_face == "in")
            scale = float(SPECS[material].get("uv", 1.0))
            if material not in self.manual_uv:
                box_uv(bm, scale, (grain or {}).get(material, ""))
            mesh = bpy.data.meshes.new(f"{self.prefix}_{material}")
            bm.to_mesh(mesh)
            bm.free()
            mesh.uv_layers[0].name = "UVMap"
            mesh.materials.append(mat(material))
            obj = bpy.data.objects.new((names or {}).get(material, f"{self.prefix}_{material}"), mesh)
            self.col.objects.link(obj)
            if self.smooth[material]:
                smooth_by_angle(obj, 38.0)
            out[material] = obj
        self.bms.clear()
        return out


def orient_faces(bm: bmesh.types.BMesh, eye_z: float, inward: bool) -> None:
    """Closed shells face outwards; one-sided strips face the room (or away from it). Inverted faces
    are culled in the game and bake the light of the wrong side."""
    sheet = bm.faces.layers.int.get("sheet")
    seen: set[int] = set()
    bm.faces.index_update()
    bm.normal_update()
    for f0 in bm.faces:
        if f0.index in seen:
            continue
        island, stack, closed = [], [f0], True
        seen.add(f0.index)
        while stack:
            f = stack.pop()
            island.append(f)
            for e in f.edges:
                closed = closed and len(e.link_faces) == 2
                for g in e.link_faces:
                    if g.index not in seen:
                        seen.add(g.index)
                        stack.append(g)
        if closed:
            vol = sum(f.calc_center_median().dot(f.normal) * f.calc_area() for f in island)
            if vol < 0.0:
                bmesh.ops.reverse_faces(bm, faces=island)
        elif sheet is not None and f0[sheet]:
            vote = 0.0
            for f in island:
                c = f.calc_center_median()
                vote += (-c.x * f.normal.x + (eye_z - c.z) * f.normal.z) * f.calc_area()
            if (vote < 0.0) == inward:
                bmesh.ops.reverse_faces(bm, faces=island)
    bm.normal_update()


def smooth_by_angle(obj: bpy.types.Object, degrees: float) -> None:
    """Smooth shading with sharp edges above `degrees` (written as real split normals on export)."""
    mesh = obj.data
    mesh.shade_smooth()
    bm = bmesh.new()
    bm.from_mesh(mesh)
    lim = math.radians(degrees)
    for e in bm.edges:
        e.smooth = len(e.link_faces) == 2 and e.calc_face_angle(0.0) < lim
    bm.to_mesh(mesh)
    bm.free()


def box_uv(bm: bmesh.types.BMesh, scale: float, major: str = "") -> None:
    """World-space box projection in metres × scale; major='X'/'Y' keeps U (the grain) along that axis."""
    bm.normal_update()
    uvl = bm.loops.layers.uv.verify()
    uvl_name = uvl.name
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for lp in f.loops:
            c = lp.vert.co
            if major == "X":
                u, v = (c.x, c.y) if az >= ay and az >= ax else ((c.x, c.z) if ay >= ax else (c.y, c.z))
            elif major == "Y":
                u, v = (c.y, c.x) if az >= ay and az >= ax else ((c.y, c.z) if ax >= ay else (c.x, c.z))
            else:
                u, v = (c.x, c.y) if az >= ax and az >= ay else ((c.y, c.z) if ax >= ay else (c.x, c.z))
            lp[bm.loops.layers.uv[uvl_name]].uv = (u * scale, v * scale)


def add_lightmap_uv(objs: list[bpy.types.Object], margin: float = 0.0012, shrink: dict[str, float] | None = None) -> None:
    """Unwraps all objects together into one shared, non-overlapping 'UV2' atlas.
    shrink: material → texel-density factor (thin tubes need far fewer texels than walls)."""
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        uvs = o.data.uv_layers
        if uvs:
            uvs[0].name = "UVMap"
        lm = uvs.get("UV2") or uvs.new(name="UV2")
        uvs.active = lm
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=margin, area_weight=0.0, correct_aspect=False, scale_to_bounds=False)
    if shrink:
        bpy.ops.object.mode_set(mode="OBJECT")
        for o in objs:
            f = shrink.get(o.data.materials[0].name, 1.0)
            if f != 1.0:
                layer = o.data.uv_layers["UV2"]
                buf = np.empty(len(layer.data) * 2, dtype=np.float32)
                layer.data.foreach_get("uv", buf)
                layer.data.foreach_set("uv", buf * f)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.select_all(action="SELECT")
        bpy.ops.uv.pack_islands(rotate=False, scale=True, margin_method="FRACTION", margin=margin, shape_method="AABB")
    bpy.ops.object.mode_set(mode="OBJECT")
    for o in objs:
        o.data.uv_layers.active = o.data.uv_layers["UVMap"]
        o.data.uv_layers["UVMap"].active_render = True


def bake_lightmap(objs: list[bpy.types.Object], name: str, size: int, samples: int) -> Path:
    """Bakes direct + indirect diffuse light (no albedo) into assets/textures/lightmaps/lm_<name>.exr."""
    scene = bpy.context.scene
    _enable_gpu_cycles(scene)
    scene.cycles.samples = samples
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 5
    scene.cycles.sample_clamp_indirect = 6.0
    scene.cycles.use_denoising = False
    img = bpy.data.images.new(f"lm_{name}", size, size, float_buffer=True, alpha=False)
    img.colorspace_settings.name = "Linear Rec.709"
    mats = {s.material for o in objs for s in o.material_slots if s.material is not None}
    nodes = []
    for m in mats:
        nt = m.node_tree
        uv = nt.nodes.new("ShaderNodeUVMap")
        uv.uv_map = "UV2"
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        nt.links.new(uv.outputs["UV"], tex.inputs["Vector"])
        nt.nodes.active = tex
        # Metal has no diffuse light to bake; it is baked as if painted (the game mirrors the room in it).
        bsdf = nt.nodes.get("Principled BSDF")
        inp = bsdf.inputs["Metallic"] if bsdf is not None else None
        src = inp.links[0].from_socket if inp is not None and inp.is_linked else None
        was = inp.default_value if inp is not None else 0.0
        if inp is not None:
            if src is not None:
                nt.links.remove(inp.links[0])
            inp.default_value = 0.0
        nodes.append((nt, uv, tex, inp, src, was))
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.data.uv_layers.active = o.data.uv_layers["UV2"]
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bk = scene.render.bake
    bk.use_pass_direct, bk.use_pass_indirect, bk.use_pass_color = True, True, False
    # Every object's margin would be painted over its neighbours in the shared atlas, so there is none:
    # texels nobody wrote keep the marker, and _grow() fills only those.
    bk.margin = 0
    bk.target = "IMAGE_TEXTURES"
    img.pixels.foreach_set(np.full(size * size * 4, UNWRITTEN, dtype=np.float32))
    img.update()
    bpy.ops.object.bake(type="DIFFUSE", use_clear=False)
    _grow(img, size, 8)
    for nt, uv, tex, inp, src, was in nodes:
        nt.nodes.remove(tex)
        nt.nodes.remove(uv)
        if inp is not None:
            inp.default_value = was
            if src is not None:
                nt.links.new(src, inp)
    for o in objs:
        o.data.uv_layers.active = o.data.uv_layers["UVMap"]
    LM_DIR.mkdir(parents=True, exist_ok=True)
    _denoise(img, size)
    out = LM_DIR / f"lm_{name}.exr"
    scene.render.image_settings.file_format = "OPEN_EXR"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "16"
    scene.render.image_settings.exr_codec = "ZIP"
    view = scene.view_settings.view_transform
    scene.view_settings.view_transform = "Raw"  # linear light, not clamped to the display
    img.save_render(str(out), scene=scene)
    scene.view_settings.view_transform = view
    print(f"[lf_mats] lightmap {out.name}: {size}px, mean {float(np.mean(_pixels(img, size)[..., :3])):.3f}")
    return out


def _grow(img: bpy.types.Image, size: int, steps: int) -> None:
    """Extends the islands into the empty texels around them, so filtering never picks up black."""
    a = _pixels(img, size)
    rgb, have = a[..., :3].copy(), a[..., 0] > UNWRITTEN * 0.5
    print(f"[lf_mats] atlas filled {have.mean():.0%}")
    rgb[~have] = 0.0
    for _ in range(steps):
        acc, n = np.zeros_like(rgb), np.zeros(have.shape, dtype=np.float32)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                h = np.roll(have, (dy, dx), (0, 1))
                acc += np.roll(rgb, (dy, dx), (0, 1)) * h[..., None]
                n += h
        new = ~have & (n > 0)
        rgb[new] = acc[new] / n[new][:, None]
        have |= new
    a[..., :3], a[..., 3] = rgb, 1.0
    img.pixels.foreach_set(a.ravel())
    img.update()


def _pixels(img: bpy.types.Image, size: int) -> np.ndarray:
    a = np.empty(size * size * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(size, size, 4)


def _denoise(img: bpy.types.Image, size: int) -> None:
    """Open Image Denoise over the baked map, run through a throw-away compositor scene."""
    sc = bpy.data.scenes.new("_denoise")
    sc.render.resolution_x = sc.render.resolution_y = size
    sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = "Raw"
    ng = bpy.data.node_groups.new("_denoise", "CompositorNodeTree")
    ng.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    sc.compositing_node_group = ng
    src = ng.nodes.new("CompositorNodeImage")
    src.image = img
    dn = ng.nodes.new("CompositorNodeDenoise")
    for key, val in (("HDR", True), ("Prefilter", "Accurate"), ("Quality", "High")):
        if key in dn.inputs:
            try:
                dn.inputs[key].default_value = val
            except TypeError:
                pass
    out = ng.nodes.new("NodeGroupOutput")
    ng.links.new(src.outputs["Image"], dn.inputs["Image"])
    ng.links.new(dn.outputs["Image"], out.inputs["Image"])
    r = sc.render
    r.use_compositing = True
    r.image_settings.file_format, r.image_settings.color_mode, r.image_settings.color_depth = "OPEN_EXR", "RGB", "32"
    tmp = LM_DIR / "_dn.exr"
    r.filepath = str(tmp)
    cam = bpy.data.objects.new("_dn_cam", bpy.data.cameras.new("_dn_cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    bpy.ops.render.render(write_still=True, scene=sc.name)
    clean = bpy.data.images.load(str(tmp))
    a, b = _pixels(img, size), _pixels(clean, size)
    # The denoiser does not know about UV islands and smears a bright one over a thin neighbour;
    # wherever it strays far from an edge-aware local mean, the local mean wins.
    safe = _local_mean(a[..., :3])
    want, got = safe.mean(axis=2) + 0.02, np.maximum(b[..., :3], 0.0).mean(axis=2) + 0.02
    strayed = np.abs(np.log(got / want)) > 0.35
    a[..., :3] = np.where(strayed[..., None], safe, np.maximum(b[..., :3], 0.0))
    img.pixels.foreach_set(a.ravel())
    img.update()
    bpy.data.images.remove(clean)
    bpy.data.scenes.remove(sc)
    bpy.data.node_groups.remove(ng)
    tmp.unlink()


def _local_mean(rgb: np.ndarray) -> np.ndarray:
    """5×5 mean that ignores neighbours much brighter or darker than the pixel (other islands)."""
    lum = np.log(rgb.mean(axis=2) + 0.02)
    acc, wsum = np.zeros_like(rgb), np.zeros(lum.shape, dtype=np.float32)
    for dy in range(-2, 3):
        for dx in range(-2, 3):
            w = np.exp(-(dx * dx + dy * dy) / 6.0 - ((np.roll(lum, (dy, dx), (0, 1)) - lum) / 0.55) ** 2).astype(np.float32)
            acc += np.roll(rgb, (dy, dx), (0, 1)) * w[..., None]
            wsum += w
    return acc / wsum[..., None]


def render_env_pano(name: str, loc: tuple[float, float, float], width: int = 1024, samples: int = 96) -> Path:
    """Renders an equirectangular HDR of the finished set; the game samples it for reflections."""
    scene = bpy.context.scene
    _enable_gpu_cycles(scene)
    cd = bpy.data.cameras.new("_pano")
    cd.type = "PANO"
    cd.panorama_type = "EQUIRECTANGULAR"
    cam = bpy.data.objects.new("_pano", cd)
    cam.location = loc
    cam.rotation_euler = (math.pi / 2, 0.0, 0.0)
    scene.collection.objects.link(cam)
    prev = scene.camera
    scene.camera = cam
    scene.cycles.samples, scene.cycles.use_denoising = samples, True
    r = scene.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = width, width // 2, 100
    r.image_settings.file_format, r.image_settings.color_mode, r.image_settings.color_depth = "OPEN_EXR", "RGB", "16"
    out = LM_DIR / f"env_{name}.exr"
    LM_DIR.mkdir(parents=True, exist_ok=True)
    r.filepath = str(out)
    bpy.ops.render.render(write_still=True)
    scene.camera = prev
    bpy.data.objects.remove(cam, do_unlink=True)
    return out


def export_slim(col: bpy.types.Collection, rel_out: str, animations: bool = False, colours: bool = False) -> dict:
    """Exports a collection with name-only materials (textures come from data/materials.json in Godot)."""
    out = MODELS_DIR / rel_out
    out.parent.mkdir(parents=True, exist_ok=True)
    stubs: dict[str, bpy.types.Material] = {}
    swapped = []
    for o in col.all_objects:
        if o.type != "MESH":
            continue
        for s in o.material_slots:
            m = s.material
            if m is None:
                continue
            if m.name not in stubs:
                real_name = m.name
                m.name = real_name + "__full"
                stub = bpy.data.materials.new(real_name)
                stub.use_nodes = True
                stubs[m.name] = stub
            swapped.append((s, m))
            s.material = stubs[m.name]
    bpy.ops.object.select_all(action="DESELECT")
    objs = [o for o in col.all_objects if o.type in ("MESH", "ARMATURE", "EMPTY")]
    for o in objs:
        o.hide_set(False)
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    stats = count_collection_tris(col)
    bpy.ops.export_scene.gltf(
        filepath=str(out), export_format="GLB", use_selection=True, export_yup=True, export_apply=not animations,
        export_texcoords=True, export_normals=True, export_tangents=False, export_materials="EXPORT",
        export_vertex_color="ACTIVE" if colours else "NONE", export_animations=animations,
        **({"export_animation_mode": "NLA_TRACKS"} if animations else {}))
    for s, m in swapped:
        s.material = m
    for full, stub in stubs.items():
        bpy.data.materials.remove(stub)
        bpy.data.materials[full].name = full.removesuffix("__full")
    return {"file": rel_out, "tris": stats["triangles"], "objects": stats["objects"], "kb": round(out.stat().st_size / 1024)}
