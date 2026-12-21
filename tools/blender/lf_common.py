"""Shared Blender 5.x utilities, PBR material builder, geometry helpers, AO baker & glTF exporter for LAST FAST."""
from __future__ import annotations

import math
from pathlib import Path
from typing import Iterable, Optional

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

ROOT = Path(__file__).resolve().parent.parent.parent
TEX_TRAIN = ROOT / "assets/textures/train"
TEX_ENV = ROOT / "assets/textures/env"
TEX_CHR = ROOT / "assets/textures/chr"
TEX_PROPS = ROOT / "assets/textures/props"
MODELS_DIR = ROOT / "assets/models"
BLEND_DIR = ROOT / "source_assets/blender"

# Real-AO bake settings (vertex colours, specs §9.3). Distances in metres.
AO_EDGE_RES = 0.6          # densify faces so no edge on a large face exceeds this
AO_MIN_FACE_AREA = 0.35     # only faces bigger than this (m²) are densified
AO_DISTANCE = 0.9           # Cycles AO ray length: contact shadows, not whole-room darkening
AO_SAMPLES = 96
AO_STRENGTH = 0.85          # 1 = full baked AO, 0 = none (texture ORM.R still adds fine AO)


def reset_scene(scene_name: str = "Scene") -> bpy.types.Scene:
    """Clears all objects, collections, meshes, materials, lights, cameras & images without resetting user prefs."""
    scene = bpy.context.scene
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for col in list(bpy.data.collections):
        bpy.data.collections.remove(col, do_unlink=True)
    for block_store in (bpy.data.meshes, bpy.data.materials, bpy.data.lights, bpy.data.cameras, bpy.data.images, bpy.data.curves, bpy.data.armatures):
        for b in list(block_store):
            if b.users == 0:
                block_store.remove(b)
    scene.name = scene_name
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    if hasattr(scene.render, "engine"):
        scene.render.engine = "BLENDER_EEVEE"
    scene.view_settings.view_transform = "AgX" if "AgX" in [i.identifier for i in scene.view_settings.bl_rna.properties["view_transform"].enum_items] else "Filmic"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    scene.view_settings.exposure = 0.0
    return scene


def get_or_create_collection(name: str, parent: Optional[bpy.types.Collection] = None) -> bpy.types.Collection:
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        target = parent if parent is not None else bpy.context.scene.collection
        target.children.link(col)
    return col


def link_to_collection(obj: bpy.types.Object, col: bpy.types.Collection) -> bpy.types.Object:
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)
    return obj


def _load_image(path: Path, colorspace: str = "sRGB") -> Optional[bpy.types.Image]:
    if not path.exists():
        print(f"[lf_common] Missing texture: {path}")
        return None
    img = bpy.data.images.load(str(path), check_existing=True)
    try:
        img.colorspace_settings.name = colorspace
    except Exception:
        pass
    return img


def _gltf_output_group() -> bpy.types.NodeTree:
    """The 'glTF Material Output' node group the Blender glTF exporter reads occlusion from."""
    grp = bpy.data.node_groups.get("glTF Material Output")
    if grp is None:
        grp = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
        grp.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
        grp.interface.new_socket("Thickness", in_out="INPUT", socket_type="NodeSocketFloat")
        grp.nodes.new("NodeGroupInput")
    return grp


def make_pbr_tex_mat(
    name: str,
    folder: Path,
    base_name: str,
    metallic_mult: float = 1.0,
    roughness_override: Optional[float] = None,
    normal_strength: float = 1.0,
    emission_strength: float = 0.0,
    tint: Optional[tuple[float, float, float]] = None,
    alpha: float = 1.0,
    coat_weight: float = 0.0,
) -> bpy.types.Material:
    """Builds a glTF-2.0-friendly Principled BSDF material from _alb/_nrm/_orm/_emi maps."""
    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (600, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (260, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # Albedo
    alb_img = _load_image(folder / f"{base_name}_alb.png", "sRGB")
    if alb_img is not None:
        tex_a = nt.nodes.new("ShaderNodeTexImage")
        tex_a.image = alb_img
        tex_a.location = (-360, 260)
        if tint is not None:
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.blend_type = "MULTIPLY"
            mix.inputs["Factor"].default_value = 1.0
            mix.inputs[7].default_value = (*tint, 1.0)
            mix.location = (-40, 260)
            nt.links.new(tex_a.outputs["Color"], mix.inputs[6])
            nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
        else:
            nt.links.new(tex_a.outputs["Color"], bsdf.inputs["Base Color"])
    elif tint is not None:
        bsdf.inputs["Base Color"].default_value = (*tint, 1.0)

    # ORM (R=AO, G=Roughness, B=Metallic) -> glTF-standard Separate Color
    orm_path = folder / f"{base_name}_orm.png"
    orm_img = _load_image(orm_path, "Non-Color") if orm_path.exists() else None
    if orm_img is not None:
        tex_o = nt.nodes.new("ShaderNodeTexImage")
        tex_o.image = orm_img
        tex_o.location = (-480, -20)
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        sep.mode = "RGB"
        sep.location = (-180, -20)
        nt.links.new(tex_o.outputs["Color"], sep.inputs["Color"])
        if roughness_override is not None:
            bsdf.inputs["Roughness"].default_value = roughness_override
        else:
            nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
        # glTF occlusion (ORM.R) → Godot ao_texture; the exporter only reads it from this node group
        gltf_out = nt.nodes.new("ShaderNodeGroup")
        gltf_out.node_tree = _gltf_output_group()
        gltf_out.location = (260, -360)
        nt.links.new(sep.outputs["Red"], gltf_out.inputs["Occlusion"])
        if metallic_mult >= 0.99:
            nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
        else:
            mul = nt.nodes.new("ShaderNodeMath")
            mul.operation = "MULTIPLY"
            mul.inputs[1].default_value = metallic_mult
            mul.location = (20, -100)
            nt.links.new(sep.outputs["Blue"], mul.inputs[0])
            nt.links.new(mul.outputs["Value"], bsdf.inputs["Metallic"])
    elif roughness_override is not None:
        bsdf.inputs["Roughness"].default_value = roughness_override

    # Normal map
    nrm_path = folder / f"{base_name}_nrm.png"
    nrm_img = _load_image(nrm_path, "Non-Color") if nrm_path.exists() else None
    if nrm_img is not None:
        tex_n = nt.nodes.new("ShaderNodeTexImage")
        tex_n.image = nrm_img
        tex_n.location = (-400, -320)
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = normal_strength
        nmap.location = (-80, -320)
        nt.links.new(tex_n.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    # Emission map
    emi_path = folder / f"{base_name}_emi.png"
    emi_img = _load_image(emi_path, "sRGB") if (emission_strength > 0.0 and emi_path.exists()) else None
    if emi_img is not None and emission_strength > 0.0:
        tex_e = nt.nodes.new("ShaderNodeTexImage")
        tex_e.image = emi_img
        tex_e.location = (-360, -560)
        nt.links.new(tex_e.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emission_strength

    if alpha < 0.999:
        bsdf.inputs["Alpha"].default_value = alpha
        if hasattr(mat, "surface_render_method"):
            mat.surface_render_method = "BLENDED"
    if coat_weight > 0.0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat_weight
        bsdf.inputs["Coat Roughness"].default_value = 0.14
    return mat


def make_solid_mat(
    name: str,
    color: tuple[float, float, float],
    roughness: float = 0.5,
    metallic: float = 0.0,
    emission: Optional[tuple[float, float, float]] = None,
    emission_strength: float = 0.0,
    alpha: float = 1.0,
    coat_weight: float = 0.0,
) -> bpy.types.Material:
    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if emission is not None and emission_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    if alpha < 0.999:
        bsdf.inputs["Alpha"].default_value = alpha
        if hasattr(mat, "surface_render_method"):
            mat.surface_render_method = "BLENDED"
    if coat_weight > 0.0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat_weight
        bsdf.inputs["Coat Roughness"].default_value = 0.12
    return mat


def finalize_mesh(
    bm: bmesh.types.BMesh,
    name: str,
    col: bpy.types.Collection,
    mat: Optional[bpy.types.Material] = None,
    smooth: bool = False,
    uv_scale: float = 1.0,
    bake_ao: bool = True,
    ao_min: float = 0.42,
    ao_height_span: float = 2.6,
    box_uv: bool = True,
    recalc_normals: bool = True,
    location: tuple[float, float, float] = (0.0, 0.0, 0.0),
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
    uv_major_axis: Optional[str] = None,
    ao_res: Optional[float] = None,
) -> bpy.types.Object:
    """Converts a BMesh into a UV-mapped, optionally AO-vertex-colored, smooth/flat Blender object.

    uv_major_axis="Y" keeps texture U running along world Y on every face (wood grain along slats).
    When bake_ao is set, large faces are densified to ~ao_res metres so the Cycles AO bake done at
    export time (see bake_collection_ao) has vertices to store contact shadows in."""
    if recalc_normals:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    res = AO_EDGE_RES if ao_res is None else ao_res  # module value read at call time so builders can override it
    if bake_ao and res > 0.0:
        densify_large_faces(bm, res)
    if box_uv and len(bm.faces) > 0:
        uv_layer = bm.loops.layers.uv.verify()
        for f in bm.faces:
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for loop in f.loops:
                co = loop.vert.co
                if uv_major_axis == "Y":
                    if az >= ax and az >= ay:
                        u, v = co.y, co.x
                    elif ax >= ay:
                        u, v = co.y, co.z
                    else:
                        u, v = co.x, co.z
                elif az >= ax and az >= ay:
                    u, v = co.x, co.y
                elif ax >= ay:
                    u, v = co.y, co.z
                else:
                    u, v = co.x, co.z
                loop[uv_layer].uv = (u * uv_scale, v * uv_scale)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    if smooth:
        for poly in mesh.polygons:
            poly.use_smooth = True

    if mat is not None:
        mesh.materials.append(mat)

    if bake_ao and len(mesh.loops) > 0:
        # Fallback gradient AO (kept if Cycles is unavailable); replaced by a real bake at export.
        ca = mesh.color_attributes.new(name="Color", type="BYTE_COLOR", domain="CORNER")
        mesh.color_attributes.active_color = ca
        verts = mesh.vertices
        for poly in mesh.polygons:
            nz = poly.normal.z
            up_boost = 0.88 + 0.12 * max(-1.0, min(1.0, nz))
            for li in poly.loop_indices:
                vco = verts[mesh.loops[li].vertex_index].co
                h_fac = max(0.0, min(1.0, (vco.z + 0.1) / max(ao_height_span, 0.5)))
                ao = ao_min + (1.0 - ao_min) * (h_fac ** 0.55) * up_boost
                ao = max(ao_min, min(1.0, ao))
                ca.data[li].color = (ao, ao, ao, 1.0)
        mesh["lf_ao_min"] = float(ao_min)

    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    obj.rotation_euler = rotation
    link_to_collection(obj, col)
    return obj


def bm_add_box(bm: bmesh.types.BMesh, size: tuple[float, float, float], center: tuple[float, float, float] = (0.0, 0.0, 0.0), rot: tuple[float, float, float] = (0.0, 0.0, 0.0), bevel: float = 0.0, segments: int = 1) -> list:
    sx, sy, sz = size
    mat = Matrix.Translation(center) @ Euler(rot, "XYZ").to_matrix().to_4x4() @ Matrix.Diagonal((sx, sy, sz, 1.0))
    res = bmesh.ops.create_cube(bm, size=1.0, matrix=mat)
    verts = res["verts"]
    if bevel > 0.0:
        edges = list({e for v in verts for e in v.link_edges})
        bmesh.ops.bevel(bm, geom=edges, offset=bevel, offset_type="OFFSET", segments=segments, profile=0.5, affect="EDGES", clamp_overlap=True)
    return verts


def bm_add_cyl(bm: bmesh.types.BMesh, radius: float, depth: float, center: tuple[float, float, float] = (0.0, 0.0, 0.0), rot: tuple[float, float, float] = (0.0, 0.0, 0.0), segs: int = 12, radius_top: Optional[float] = None, cap: bool = True) -> list:
    rt = radius if radius_top is None else radius_top
    mat = Matrix.Translation(center) @ Euler(rot, "XYZ").to_matrix().to_4x4()
    res = bmesh.ops.create_cone(bm, cap_ends=cap, cap_tris=False, segments=segs, radius1=radius, radius2=rt, depth=depth, matrix=mat)
    return res["verts"]


def bm_add_sphere(bm: bmesh.types.BMesh, radius: float, center: tuple[float, float, float] = (0.0, 0.0, 0.0), scale: tuple[float, float, float] = (1.0, 1.0, 1.0), segs: int = 12, rings: int = 8) -> list:
    mat = Matrix.Translation(center) @ Matrix.Diagonal((*scale, 1.0))
    res = bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=radius, matrix=mat)
    return res["verts"]


def bm_add_torus(bm: bmesh.types.BMesh, major_r: float, minor_r: float, center: tuple[float, float, float] = (0.0, 0.0, 0.0), rot: tuple[float, float, float] = (0.0, 0.0, 0.0), major_segs: int = 16, minor_segs: int = 8) -> list:
    xf = Matrix.Translation(center) @ Euler(rot, "XYZ").to_matrix().to_4x4()
    rings = []
    verts = []
    for i in range(major_segs):
        a = (i / major_segs) * math.tau
        ca, sa = math.cos(a), math.sin(a)
        ring = []
        for j in range(minor_segs):
            b = (j / minor_segs) * math.tau
            r = major_r + minor_r * math.cos(b)
            z = minor_r * math.sin(b)
            co = xf @ Vector((r * ca, r * sa, z))
            v = bm.verts.new(co)
            ring.append(v)
            verts.append(v)
        rings.append(ring)
    for i in range(major_segs):
        i2 = (i + 1) % major_segs
        for j in range(minor_segs):
            j2 = (j + 1) % minor_segs
            bm.faces.new((rings[i][j], rings[i2][j], rings[i2][j2], rings[i][j2]))
    return verts


def bm_add_quad_uv(bm: bmesh.types.BMesh, p0: tuple[float, float, float], p1: tuple[float, float, float], p2: tuple[float, float, float], p3: tuple[float, float, float], u0: float, v0: float, u1: float, v1: float) -> bmesh.types.BMFace:
    """Adds a single quad with explicit UV rectangle (bottom-left u0,v0 to top-right u1,v1)."""
    uv_layer = bm.loops.layers.uv.verify()
    vs = [bm.verts.new(p) for p in (p0, p1, p2, p3)]
    f = bm.faces.new(vs)
    uvs = ((u0, v0), (u1, v0), (u1, v1), (u0, v1))
    for loop, uv in zip(f.loops, uvs):
        loop[uv_layer].uv = uv
    return f


def bm_assign_tile_uv(bm: bmesh.types.BMesh, verts: Iterable[bmesh.types.BMVert], u0: float, v0: float, u1: float, v1: float) -> None:
    """Maps all faces touching verts into a single swatch tile (inset slightly to avoid bleeding)."""
    uv_layer = bm.loops.layers.uv.verify()
    pad_u = (u1 - u0) * 0.08
    pad_v = (v1 - v0) * 0.08
    um = (u0 + u1) * 0.5
    vm = (v0 + v1) * 0.5
    vset = set(verts)
    for f in bm.faces:
        if all(v in vset for v in f.verts):
            for idx, loop in enumerate(f.loops):
                du = -1.0 if idx in (0, 3) else 1.0
                dv = -1.0 if idx in (0, 1) else 1.0
                loop[uv_layer].uv = (um + du * pad_u, vm + dv * pad_v)


def swatch_uv(index: int, cols: int = 4, rows: int = 4) -> tuple[float, float, float, float]:
    """Converts a row-major top-down atlas index (matching Pillow image rows) to Blender bottom-up UVs."""
    r = index // cols
    c = index % cols
    du = 1.0 / cols
    dv = 1.0 / rows
    u0 = c * du
    u1 = u0 + du
    v1 = 1.0 - r * dv
    v0 = v1 - dv
    return (u0, v0, u1, v1)


def count_collection_tris(col: bpy.types.Collection) -> dict:
    tris = 0
    mats = set()
    objs = 0
    for obj in col.all_objects:
        if obj.type == "MESH" and obj.data is not None:
            objs += 1
            mesh = obj.data
            mesh.calc_loop_triangles()
            tris += len(mesh.loop_triangles)
            for m in mesh.materials:
                if m is not None:
                    mats.add(m.name)
    return {"collection": col.name, "objects": objs, "triangles": tris, "materials": len(mats), "material_names": sorted(mats)}


def select_collection_hierarchy(col: bpy.types.Collection) -> list[bpy.types.Object]:
    bpy.ops.object.select_all(action="DESELECT")
    selected = []
    for obj in col.all_objects:
        if obj.type in ("MESH", "ARMATURE"):
            obj.select_set(True)
            selected.append(obj)
    if selected:
        bpy.context.view_layer.objects.active = selected[0]
    return selected


def densify_large_faces(bm: bmesh.types.BMesh, max_edge: float, min_area: float = AO_MIN_FACE_AREA, passes: int = 6) -> None:
    """Splits long edges of big faces (grid-fill) so per-vertex AO can resolve gradients on walls/floors."""
    for _ in range(passes):
        bm.faces.ensure_lookup_table()
        edges = {e for f in bm.faces if f.calc_area() > min_area for e in f.edges if e.calc_length() > max_edge}
        if not edges:
            return
        bmesh.ops.subdivide_edges(bm, edges=list(edges), cuts=1, use_grid_fill=True, smooth=0.0)


def _enable_gpu_cycles(scene: bpy.types.Scene) -> None:
    scene.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for dev_type in ("OPTIX", "CUDA", "HIP", "ONEAPI"):
            try:
                prefs.compute_device_type = dev_type
                prefs.get_devices()
                gpus = [d for d in prefs.devices if d.type == dev_type]
                if gpus:
                    for d in prefs.devices:
                        d.use = d.type == dev_type
                    scene.cycles.device = "GPU"
                    return
            except TypeError:
                continue
    except Exception as exc:  # no Cycles prefs → CPU
        print(f"[lf_common] GPU setup failed, using CPU: {exc}")
    scene.cycles.device = "CPU"


def bake_collection_ao(col: bpy.types.Collection, ground: bool = True, distance: float = AO_DISTANCE) -> int:
    """Bakes Cycles ambient occlusion into the 'Color' corner attribute of every mesh in `col`.
    Other collections are hidden so kit pieces modelled at the origin do not shadow each other.
    A temporary ground plane just under z=0 adds contact shadows at the base of props.
    Returns the number of meshes baked."""
    scene = bpy.context.scene
    targets = [o for o in col.all_objects if o.type == "MESH" and o.data.color_attributes.get("Color") is not None]
    if not targets or col.get("lf_ao_baked"):
        return 0
    prev_engine = scene.render.engine
    prev_col_hide = col.hide_render
    col.hide_render = False
    hidden_self = [o for o in targets if o.hide_render]
    for o in hidden_self:
        o.hide_render = False
    hidden = []
    members = {o.name for o in col.all_objects}
    for o in scene.objects:
        if o.name not in members and not o.hide_render:
            o.hide_render = True
            hidden.append(o)
    ground_obj = None
    if ground:
        gm = bpy.data.meshes.new("_ao_ground")
        r = 60.0
        gm.from_pydata([(-r, -r, -0.003), (r, -r, -0.003), (r, r, -0.003), (-r, r, -0.003)], [], [(0, 1, 2, 3)])
        ground_obj = bpy.data.objects.new("_ao_ground", gm)
        scene.collection.objects.link(ground_obj)
    world = scene.world
    if world is not None:
        world.light_settings.distance = distance
    try:
        _enable_gpu_cycles(scene)
        scene.cycles.samples = AO_SAMPLES
        scene.render.bake.target = "VERTEX_COLORS"
        scene.render.bake.use_selected_to_active = False
        if bpy.context.view_layer.objects.active is not None and bpy.context.view_layer.objects.active.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")
        bpy.ops.object.select_all(action="DESELECT")
        for o in targets:
            o.select_set(True)
            o.data.color_attributes.active_color = o.data.color_attributes["Color"]
        bpy.context.view_layer.objects.active = targets[0]
        bpy.ops.object.bake(type="AO", target="VERTEX_COLORS")
        for o in targets:
            ca = o.data.color_attributes["Color"]
            floor_v = float(o.data.get("lf_ao_min", 0.4)) * 0.6
            for item in ca.data:
                a = item.color[0]
                v = 1.0 - (1.0 - a) * AO_STRENGTH
                v = max(floor_v, v)
                item.color = (v, v, v, 1.0)
        col["lf_ao_baked"] = True
        baked = len(targets)
    except Exception as exc:
        print(f"[lf_common] AO bake failed for {col.name}, keeping gradient AO: {exc}")
        baked = 0
    finally:
        for o in hidden:
            o.hide_render = False
        for o in hidden_self:
            o.hide_render = True
        col.hide_render = prev_col_hide
        if ground_obj is not None:
            bpy.data.objects.remove(ground_obj, do_unlink=True)
            bpy.data.meshes.remove(gm)
        scene.render.engine = prev_engine
    return baked


def export_collection_glb(col_name: str, rel_out_path: str) -> dict:
    """Exports a Blender collection to assets/models/<rel_out_path> with Godot 4.x +Y-up glTF settings."""
    col = bpy.data.collections.get(col_name)
    if col is None:
        raise ValueError(f"Collection not found: {col_name}")
    out_path = MODELS_DIR / rel_out_path
    out_path.parent.mkdir(parents=True, exist_ok=True)
    bake_collection_ao(col)
    stats = count_collection_tris(col)
    selected = select_collection_hierarchy(col)
    if not selected:
        return {**stats, "exported": False, "path": str(out_path)}

    bpy.ops.export_scene.gltf(
        filepath=str(out_path),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=True,
        export_texcoords=True,
        export_normals=True,
        export_attributes=True,
        export_vertex_color="ACTIVE",
        export_all_vertex_colors=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_animations=True,
    )
    size_kb = round(out_path.stat().st_size / 1024.0, 1)
    return {**stats, "exported": True, "path": str(out_path.relative_to(ROOT)), "size_kb": size_kb}


def add_area_light(name: str, col: bpy.types.Collection, loc: tuple[float, float, float], rot: tuple[float, float, float], energy: float, color: tuple[float, float, float], size_x: float = 1.0, size_y: float = 0.2) -> bpy.types.Object:
    ldata = bpy.data.lights.new(name=name, type="AREA")
    ldata.shape = "RECTANGLE"
    ldata.size = size_x
    ldata.size_y = size_y
    ldata.energy = energy
    ldata.color = color
    lobj = bpy.data.objects.new(name, ldata)
    lobj.location = loc
    lobj.rotation_euler = rot
    link_to_collection(lobj, col)
    return lobj


def add_point_light(name: str, col: bpy.types.Collection, loc: tuple[float, float, float], energy: float, color: tuple[float, float, float], radius: float = 0.18) -> bpy.types.Object:
    ldata = bpy.data.lights.new(name=name, type="POINT")
    ldata.energy = energy
    ldata.color = color
    ldata.shadow_soft_size = radius
    lobj = bpy.data.objects.new(name, ldata)
    lobj.location = loc
    link_to_collection(lobj, col)
    return lobj


def add_camera(name: str, col: bpy.types.Collection, loc: tuple[float, float, float], target: tuple[float, float, float], lens_mm: float = 28.0) -> bpy.types.Object:
    cdata = bpy.data.cameras.new(name)
    cdata.lens = lens_mm
    cdata.clip_start = 0.05
    cdata.clip_end = 500.0
    cobj = bpy.data.objects.new(name, cdata)
    cobj.location = loc
    direction = Vector(target) - Vector(loc)
    cobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    link_to_collection(cobj, col)
    return cobj


def set_world_night(scene: bpy.types.Scene, color: tuple[float, float, float] = (0.014, 0.024, 0.045), strength: float = 0.85) -> None:
    world = bpy.data.worlds.get("NightWorld") or bpy.data.worlds.new("NightWorld")
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (*color, 1.0)
    bg.inputs["Strength"].default_value = strength
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    scene.world = world


def render_preview(scene: bpy.types.Scene, cam_obj: bpy.types.Object, out_path: Path, width: int = 960, height: int = 540, samples: int = 24) -> str:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    scene.camera = cam_obj
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(out_path)
    if scene.render.engine == "BLENDER_EEVEE":
        if hasattr(scene.eevee, "taa_render_samples"):
            scene.eevee.taa_render_samples = samples
        if hasattr(scene.eevee, "use_raytracing"):
            scene.eevee.use_raytracing = True
    bpy.ops.render.render(write_still=True)
    return str(out_path)
