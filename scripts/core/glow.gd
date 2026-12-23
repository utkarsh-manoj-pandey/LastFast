## Cheap additive glows for lamps seen in humid night air.
class_name Glow
extends RefCounted

const HALO_PATH: String = "res://assets/textures/env/tex_light_halo.png"


## A soft round halo that always faces the camera. Returns null when the texture is missing.
static func halo(parent: Node3D, pos: Vector3, col: Color, pixel_size: float) -> Sprite3D:
	if not ResourceLoader.exists(HALO_PATH):
		return null
	var tex: Texture2D = load(HALO_PATH) as Texture2D
	var s: Sprite3D = Sprite3D.new()
	s.texture = tex
	s.position = pos
	s.pixel_size = pixel_size
	s.modulate = col
	var m: StandardMaterial3D = billboard_material()
	s.material_override = m
	parent.add_child(s)
	return s


## Additive glow that faces the camera and takes its colour from the vertex or instance colour.
static func billboard_material() -> StandardMaterial3D:
	var m: StandardMaterial3D = StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	m.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
	if ResourceLoader.exists(HALO_PATH):
		m.albedo_texture = load(HALO_PATH) as Texture2D
	m.vertex_color_use_as_albedo = true
	m.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	m.billboard_keep_scale = true
	m.disable_fog = true
	return m
