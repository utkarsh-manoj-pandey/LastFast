## Builds every world material from data/materials.json (the table Blender also reads), so GLBs
## only carry material names and each texture exists once on disk and once in VRAM.
class_name MaterialLibrary
extends RefCounted

const TABLE_PATH: String = "res://data/materials.json"
const SURF: String = "res://assets/textures/surf/surf_%s_%s.png"
const LIGHTMAP: String = "res://assets/textures/lightmaps/lm_%s.exr"
const ENV_PANO: String = "res://assets/textures/lightmaps/env_%s.exr"
const WET_MASK: String = "res://assets/textures/surf/surf_wet_mask.png"
const LM_SHADER: String = "res://assets/shaders/shd_lm_surface.gdshader"
const SCN_SHADER: String = "res://assets/shaders/shd_scenery.gdshader"
const LEAF_SHADER: String = "res://assets/shaders/shd_scenery_leaf.gdshader"
## Joined parts of a scenery segment: paint × light, and lamps that glow by themselves.
const SCN_PLAIN: String = "m_scn_plain"
const SCN_GLOW: String = "m_scn_glow"

static var _table: Dictionary = {}
static var _cache: Dictionary = {}
static var _scenery: Dictionary = {}


## Replaces the name-only materials of an instantiated GLB. With `lightmap` set (e.g. "coach"),
## surfaces that have a UV2 are lit by assets/textures/lightmaps/lm_<lightmap>.exr.
## Returns the lightmapped ShaderMaterials so the caller can dim or tint them.
static func apply(root: Node, lightmap: String = "") -> Array[ShaderMaterial]:
	var lit: Array[ShaderMaterial] = []
	var meshes: Array[Node] = root.find_children("*", "MeshInstance3D", true, false)
	if root is MeshInstance3D:
		meshes.append(root)
	for n: Node in meshes:
		var mi: MeshInstance3D = n as MeshInstance3D
		if mi.mesh == null:
			continue
		for i: int in range(mi.mesh.get_surface_count()):
			var src: Material = mi.mesh.surface_get_material(i)
			if src == null or not table().has(src.resource_name):
				continue
			var m: Material = get_material(StringName(src.resource_name), lightmap)
			mi.set_surface_override_material(i, m)
			if m is ShaderMaterial and not lit.has(m):
				lit.append(m as ShaderMaterial)
	return lit


## The material `id`, shared between all users of the same lightmap set.
static func get_material(id: StringName, lightmap: String = "") -> Material:
	var key: String = "%s|%s" % [id, lightmap]
	if _cache.has(key):
		return _cache[key] as Material
	var spec: Dictionary = table().get(String(id), {}) as Dictionary
	var see_through: bool = float(spec.get("alpha", 1.0)) < 1.0
	var m: Material = _standard(spec) if lightmap == "" or see_through or spec.has("emission") else _lightmapped(spec, lightmap)
	m.resource_name = String(id)
	_cache[key] = m
	return m


## Gives a scenery GLB its materials: light in the vertex colours, haze, light of the passing train.
static func apply_scenery(root: Node) -> void:
	for n: Node in root.find_children("*", "MeshInstance3D", true, false):
		var mi: MeshInstance3D = n as MeshInstance3D
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		for i: int in range(mi.mesh.get_surface_count()):
			var src: Material = mi.mesh.surface_get_material(i)
			if src != null:
				mi.set_surface_override_material(i, scenery_material(src.resource_name))


static func scenery_material(id: String) -> ShaderMaterial:
	if _scenery.has(id):
		return _scenery[id] as ShaderMaterial
	var spec: Dictionary = table().get(id, {}) as Dictionary
	var m: ShaderMaterial = ShaderMaterial.new()
	m.shader = load(LEAF_SHADER if spec.has("cut") else SCN_SHADER) as Shader
	m.resource_name = id
	if spec.has("tex") or spec.has("tex_path"):
		m.set_shader_parameter("tex_alb", _tex(spec, "alb"))
		var nrm: Texture2D = _tex(spec, "nrm")
		if nrm != null and not spec.has("cut"):
			m.set_shader_parameter("tex_nrm", nrm)
			m.set_shader_parameter("nrm_depth", float(spec.get("nrm", 1.0)))
	var tint: Color = _color(spec.get("tint", spec.get("color", [1.0, 1.0, 1.0])))
	m.set_shader_parameter("tint", Vector3(tint.r, tint.g, tint.b))
	m.set_shader_parameter("rough", float(spec.get("rough", 0.8)))
	if bool(spec.get("emission_map", false)):
		m.set_shader_parameter("tex_emi", _tex(spec, "emi"))
		m.set_shader_parameter("emi_gain", float(GameData.scenery.get("emission_gain", 1.0)))
	if spec.has("cut"):
		m.set_shader_parameter("cut", float(spec["cut"]))
		m.set_shader_parameter("wind", float(GameData.scenery.get("wind", 0.05)))
	else:
		m.set_shader_parameter("glow", 1.0 if id == SCN_GLOW else 0.0)
		m.set_shader_parameter("paint_scale", 0.25 if id == SCN_PLAIN else 1.0)
		if spec.has("water"):
			m.set_shader_parameter("water", 1.0)
		if spec.has("wet"):
			m.set_shader_parameter("wet", float(spec["wet"]))
		if (spec.has("wet") or spec.has("water")) and ResourceLoader.exists(WET_MASK):
			m.set_shader_parameter("tex_wet", load(WET_MASK))
	m.set_shader_parameter("light_gain", float(GameData.scenery.get("light_gain", 1.0)))
	m.set_shader_parameter("sodium_colour", 1.0 if id == SCN_GLOW else float(GameData.scenery.get("sodium_colour", 1.0)))
	m.set_shader_parameter("tex_openings", CoachLighting.openings_texture())
	m.set_shader_parameter("coach_len", CoachLighting.OPENINGS_LEN_M)
	_scenery[id] = m
	return m


## Sets one uniform on every scenery material in use (haze, light of the train).
static func set_scenery_param(key: StringName, value: Variant) -> void:
	for m: Variant in _scenery.values():
		(m as ShaderMaterial).set_shader_parameter(key, value)


## Drops the cache (tests, or after editing the table).
static func clear() -> void:
	_cache.clear()
	_scenery.clear()
	_table = {}


static func table() -> Dictionary:
	if _table.is_empty():
		var doc: Variant = JSON.parse_string(FileAccess.get_file_as_string(TABLE_PATH))
		_table = (doc as Dictionary).get("materials", {}) as Dictionary if doc is Dictionary else {}
	return _table


static func _standard(spec: Dictionary) -> StandardMaterial3D:
	var m: StandardMaterial3D = StandardMaterial3D.new()
	var tint: Color = _color(spec.get("tint", [1.0, 1.0, 1.0]))
	if spec.has("tex") or spec.has("tex_path"):
		m.albedo_texture = _tex(spec, "alb")
		m.albedo_color = tint.linear_to_srgb()
		var orm: Texture2D = _tex(spec, "orm")
		if orm != null:
			m.ao_enabled = true
			m.ao_texture = orm
			m.ao_texture_channel = BaseMaterial3D.TEXTURE_CHANNEL_RED
			m.roughness_texture = orm
			m.roughness_texture_channel = BaseMaterial3D.TEXTURE_CHANNEL_GREEN
			m.roughness = 1.0
			m.metallic_texture = orm
			m.metallic_texture_channel = BaseMaterial3D.TEXTURE_CHANNEL_BLUE
			m.metallic = 1.0
		else:
			m.roughness = float(spec.get("rough", 0.5))
		var nrm: Texture2D = _tex(spec, "nrm")
		if nrm != null and float(spec.get("nrm", 1.0)) > 0.0:
			m.normal_enabled = true
			m.normal_texture = nrm
			m.normal_scale = float(spec.get("nrm", 1.0))
		m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	else:
		m.albedo_color = _color(spec.get("color", [1.0, 1.0, 1.0])).linear_to_srgb()
		m.roughness = float(spec.get("rough", 0.5))
		m.metallic = float(spec.get("metal", 0.0))
	if spec.has("emission"):
		m.emission_enabled = true
		m.emission = _color(spec["emission"]).linear_to_srgb()
		m.emission_energy_multiplier = float(spec.get("emission_energy", 1.0))
		if bool(spec.get("emission_tex", false)):   # a lit screen or a back-lit sign
			m.emission_texture = m.albedo_texture
			m.emission_operator = BaseMaterial3D.EMISSION_OP_MULTIPLY
	var alpha: float = float(spec.get("alpha", 1.0))
	if alpha < 1.0:
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		m.albedo_color.a = alpha
		m.cull_mode = BaseMaterial3D.CULL_DISABLED
		m.metallic_specular = 0.8
	return m


static func _lightmapped(spec: Dictionary, lightmap: String) -> ShaderMaterial:
	var m: ShaderMaterial = ShaderMaterial.new()
	m.shader = load(LM_SHADER) as Shader
	var tint: Color = _color(spec.get("tint", [1.0, 1.0, 1.0]))
	if spec.has("tex") or spec.has("tex_path"):
		m.set_shader_parameter("tex_alb", _tex(spec, "alb"))
		var orm: Texture2D = _tex(spec, "orm")
		if orm != null:
			m.set_shader_parameter("tex_orm", orm)
		else:
			m.set_shader_parameter("rough_const", float(spec.get("rough", 0.5)))
		var nrm: Texture2D = _tex(spec, "nrm")
		if nrm != null:
			m.set_shader_parameter("tex_nrm", nrm)
		m.set_shader_parameter("nrm_depth", float(spec.get("nrm", 1.0)))
	else:
		tint = _color(spec.get("color", [1.0, 1.0, 1.0]))
		m.set_shader_parameter("rough_const", float(spec.get("rough", 0.5)))
		m.set_shader_parameter("metal_const", float(spec.get("metal", 0.0)))
	m.set_shader_parameter("tint", Vector3(tint.r, tint.g, tint.b))
	if spec.has("wet") and ResourceLoader.exists(WET_MASK):
		m.set_shader_parameter("tex_wet", load(WET_MASK))
		m.set_shader_parameter("wet", float(spec["wet"]))
	if ResourceLoader.exists(LIGHTMAP % lightmap):
		m.set_shader_parameter("tex_light", load(LIGHTMAP % lightmap))
	if ResourceLoader.exists(ENV_PANO % lightmap):
		m.set_shader_parameter("tex_env", load(ENV_PANO % lightmap))
	return m


static func _tex(spec: Dictionary, kind: String) -> Texture2D:
	var path: String = SURF % [str(spec["tex"]), kind] if spec.has("tex") else "res://%s_%s.png" % [str(spec["tex_path"]), kind]
	return load(path) as Texture2D if ResourceLoader.exists(path) else null


static func _color(v: Variant) -> Color:
	var a: Array = v as Array
	return Color(float(a[0]), float(a[1]), float(a[2]))
