## Object-pooled scrolling exterior Mumbai night world + station halt slot (specs §8.3).
class_name WorldScroller
extends Node3D

const SEGMENT_LEN_M: float = 18.0
const SEGMENT_COUNT: int = 12
const TOTAL_LEN_M: float = SEGMENT_LEN_M * SEGMENT_COUNT

var _segments: Array[Node3D] = []
var _beacon_mats: Array[StandardMaterial3D] = []
var _station_slot: Node3D = null
var _station_active: bool = false
var _station_name_label: Label3D = null
var _station_indicator_label: Label3D = null
var _water_plane: MeshInstance3D = null
var _water_target_y: float = -1.65
var _time: float = 0.0

var _halo_tex: Texture2D = null
var _cone_tex: Texture2D = null
var _platform_mat: StandardMaterial3D = null
var _roof_mat: StandardMaterial3D = null
var _concrete_mat: StandardMaterial3D = null
var _metal_mat: StandardMaterial3D = null
var _facade_mat: StandardMaterial3D = null
var _sodium_mat: StandardMaterial3D = null


func _ready() -> void:
	_prepare_materials()
	_build_water()
	_build_segment_pool()
	_build_station_slot()


## Scrolls recycled segments past the static coach at train speed.
func tick(delta: float, speed_mps: float) -> void:
	_time += delta
	var move_z: float = speed_mps * delta
	for seg: Node3D in _segments:
		seg.position.z += move_z
		if seg.position.z > 90.0:
			seg.position.z -= TOTAL_LEN_M

	var blink: float = 1.0 if sin(_time * 3.4) > 0.25 else 0.08
	for bm: StandardMaterial3D in _beacon_mats:
		bm.emission_energy_multiplier = 3.2 * blink

	if _station_active and _station_slot != null:
		if _station_slot.position.z < 0.0:
			_station_slot.position.z = minf(0.0, _station_slot.position.z + move_z)
		elif speed_mps > 0.2:
			_station_slot.position.z += move_z
			if _station_slot.position.z > 75.0:
				_station_slot.visible = false
				_station_active = false

	if _water_plane != null:
		_water_plane.position.y = lerpf(_water_plane.position.y, _water_target_y, delta * 1.4)


## Spawns the approaching station platform aligned beside the open doors.
func spawn_station(station_code: String, door_side: StringName, clock_min: int) -> void:
	if _station_slot == null:
		return
	var st: Dictionary = Network.get_station(station_code)
	var names: Dictionary = st.get("name", {})
	var mr: String = str(names.get("mr", station_code))
	var hi: String = str(names.get("hi", station_code))
	var en: String = str(names.get("en", station_code))
	if _station_name_label != null:
		_station_name_label.text = "%s\n%s\n%s" % [mr, hi, en.to_upper()]
	if _station_indicator_label != null:
		var hh: int = (clock_min / 60) % 24
		var mm: int = clock_min % 60
		_station_indicator_label.text = "%02d:%02d  S  %s  13" % [hh, mm, station_code]

	_station_slot.position.x = -3.85 if door_side != &"right" else 3.85
	_station_slot.scale.x = 1.0 if door_side != &"right" else -1.0
	_station_slot.position.z = -56.0
	_station_slot.visible = true
	_station_active = true


## Adjusts rising creek water anomaly height outside the open doors.
func set_water_rise(active: bool) -> void:
	_water_target_y = -0.35 if active else -1.65


## Updates exterior biome mood tinting.
func set_biome(biome_id: String) -> void:
	if _facade_mat == null:
		return
	match biome_id:
		"harbour_docks":
			_facade_mat.albedo_color = Color(0.85, 0.90, 0.98)
		"creek_bridge", "sea_front":
			_facade_mat.albedo_color = Color(0.55, 0.72, 0.88)
		"ghats_forest", "far_north_fields":
			_facade_mat.albedo_color = Color(0.28, 0.36, 0.34)
		_:
			_facade_mat.albedo_color = Color(0.95, 0.92, 0.88)


func _prepare_materials() -> void:
	_platform_mat = _tex_mat("res://assets/textures/env/tex_platform_alb.png", "res://assets/textures/env/tex_platform_nrm.png", Vector3(1.0, 12.0, 1.0), Color(0.95, 0.92, 0.88), 0.42)
	_roof_mat = _tex_mat("res://assets/textures/env/tex_roof_corrugated_alb.png", "res://assets/textures/env/tex_roof_corrugated_nrm.png", Vector3(2.0, 8.0, 1.0), Color(0.9, 0.92, 0.95), 0.68)
	_concrete_mat = _tex_mat("res://assets/textures/env/tex_concrete_wall_alb.png", "", Vector3(6.0, 1.0, 1.0), Color(0.85, 0.84, 0.82), 0.86)

	_metal_mat = StandardMaterial3D.new()
	_metal_mat.albedo_color = Color(0.18, 0.21, 0.25)
	_metal_mat.metallic = 0.55
	_metal_mat.roughness = 0.55

	_facade_mat = StandardMaterial3D.new()
	_facade_mat.albedo_color = Color(0.85, 0.90, 0.98)
	_facade_mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST_WITH_MIPMAPS
	_facade_mat.emission_enabled = true
	_facade_mat.emission_energy_multiplier = 1.65
	if ResourceLoader.exists("res://assets/textures/env/tex_mumbai_facade_emi.png"):
		var ftex: Texture2D = load("res://assets/textures/env/tex_mumbai_facade_emi.png") as Texture2D
		_facade_mat.albedo_texture = ftex
		_facade_mat.emission_texture = ftex

	_sodium_mat = StandardMaterial3D.new()
	_sodium_mat.albedo_color = Color(1.0, 0.74, 0.30)
	_sodium_mat.emission_enabled = true
	_sodium_mat.emission = Color(1.0, 0.62, 0.16)
	_sodium_mat.emission_energy_multiplier = 3.2

	if ResourceLoader.exists("res://assets/textures/env/tex_light_halo.png"):
		_halo_tex = load("res://assets/textures/env/tex_light_halo.png") as Texture2D
	if ResourceLoader.exists("res://assets/textures/env/tex_light_cone.png"):
		_cone_tex = load("res://assets/textures/env/tex_light_cone.png") as Texture2D


func _tex_mat(path: String, nrm_path: String, uv: Vector3, tint: Color, rough: float) -> StandardMaterial3D:
	var m: StandardMaterial3D = StandardMaterial3D.new()
	m.albedo_color = tint
	m.uv1_scale = uv
	m.roughness = rough
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	if ResourceLoader.exists(path):
		m.albedo_texture = load(path) as Texture2D
	if nrm_path != "" and ResourceLoader.exists(nrm_path):
		m.normal_enabled = true
		m.normal_scale = 1.15
		m.normal_texture = load(nrm_path) as Texture2D
	return m


func _build_water() -> void:
	_water_plane = MeshInstance3D.new()
	var pm: PlaneMesh = PlaneMesh.new()
	pm.size = Vector2(96.0, 230.0)
	_water_plane.mesh = pm
	_water_plane.position = Vector3(0.0, -1.65, -20.0)
	var wm: StandardMaterial3D = StandardMaterial3D.new()
	wm.albedo_color = Color(0.025, 0.065, 0.095)
	wm.roughness = 0.16
	wm.metallic = 0.55
	_water_plane.material_override = wm
	add_child(_water_plane)


func _build_segment_pool() -> void:
	var rail_mat: StandardMaterial3D = StandardMaterial3D.new()
	rail_mat.albedo_color = Color(0.38, 0.42, 0.46)
	rail_mat.metallic = 0.72
	var ballast_mat: StandardMaterial3D = StandardMaterial3D.new()
	ballast_mat.albedo_color = Color(0.10, 0.095, 0.09)
	var sleeper_mat: StandardMaterial3D = StandardMaterial3D.new()
	sleeper_mat.albedo_color = Color(0.18, 0.16, 0.14)

	for i: int in range(SEGMENT_COUNT):
		var seg: Node3D = Node3D.new()
		seg.position.z = 72.0 - float(i) * SEGMENT_LEN_M
		add_child(seg)

		_add_box_to(seg, Vector3(9.8, 0.22, SEGMENT_LEN_M), Vector3(1.8, -1.25, 0.0), ballast_mat)
		for track_x: float in [0.0, 4.4]:
			_add_box_to(seg, Vector3(0.09, 0.12, SEGMENT_LEN_M), Vector3(track_x - 0.838, -1.09, 0.0), rail_mat)
			_add_box_to(seg, Vector3(0.09, 0.12, SEGMENT_LEN_M), Vector3(track_x + 0.838, -1.09, 0.0), rail_mat)
			for sz: float in [-6.0, -2.0, 2.0, 6.0]:
				_add_box_to(seg, Vector3(2.35, 0.06, 0.24), Vector3(track_x, -1.14, sz), sleeper_mat)

		var side: float = -1.0 if i % 2 == 0 else 1.0
		_add_box_to(seg, Vector3(0.24, 6.6, 0.24), Vector3(side * 3.15, 2.1, 0.0), _metal_mat)
		_add_box_to(seg, Vector3(3.8, 0.13, 0.13), Vector3(side * 1.4, 4.85, 0.0), _metal_mat)
		_add_box_to(seg, Vector3(0.03, 0.03, SEGMENT_LEN_M), Vector3(0.0, 4.45, 0.0), rail_mat)
		_add_box_to(seg, Vector3(0.025, 0.025, SEGMENT_LEN_M), Vector3(0.0, 5.10, 0.0), rail_mat)

		if i % 2 == 0:
			var hl: float = 12.0 + float(i % 3) * 5.0
			var hr: float = 10.0 + float((i + 1) % 3) * 6.0
			_add_box_to(seg, Vector3(6.5, hl, 12.5), Vector3(-16.5, hl * 0.5 - 1.5, 0.0), _facade_mat)
			_add_box_to(seg, Vector3(7.0, hr, 13.5), Vector3(19.5, hr * 0.5 - 1.5, 0.0), _facade_mat)
			_add_lamp_post(seg, Vector3(-5.1, 0.0, 2.0), Color(1.0, 0.62, 0.20))
		else:
			_add_box_to(seg, Vector3(1.1, 17.0, 1.1), Vector3(15.0, 7.0, -2.0), _metal_mat)
			_add_box_to(seg, Vector3(15.0, 0.72, 0.72), Vector3(10.0, 14.5, -2.0), _metal_mat)
			var bm: StandardMaterial3D = StandardMaterial3D.new()
			bm.albedo_color = Color(1.0, 0.14, 0.12)
			bm.emission_enabled = true
			bm.emission = Color(1.0, 0.10, 0.08)
			bm.emission_energy_multiplier = 3.2
			_beacon_mats.append(bm)
			_add_box_to(seg, Vector3(0.45, 0.45, 0.45), Vector3(15.0, 15.8, -2.0), bm)
			_add_halo_to(seg, Vector3(15.0, 15.8, -2.0), Color(1.0, 0.12, 0.10, 0.55), 0.055)
			_add_lamp_post(seg, Vector3(6.2, 0.0, -2.0), Color(1.0, 0.60, 0.18))

		_segments.append(seg)


func _add_lamp_post(parent: Node3D, base_pos: Vector3, col: Color) -> void:
	_add_box_to(parent, Vector3(0.14, 4.2, 0.14), base_pos + Vector3(0.0, 1.6, 0.0), _metal_mat)
	var lamp_pos: Vector3 = base_pos + Vector3(0.0, 3.68, 0.0)
	_add_box_to(parent, Vector3(0.28, 0.14, 0.56), lamp_pos, _sodium_mat)
	_add_halo_to(parent, lamp_pos, Color(col.r, col.g, col.b, 0.55), 0.052)
	if _cone_tex != null:
		var cone: MeshInstance3D = MeshInstance3D.new()
		var q: QuadMesh = QuadMesh.new()
		q.size = Vector2(3.8, 4.8)
		cone.mesh = q
		cone.position = lamp_pos + Vector3(0.0, -2.35, 0.0)
		var cm: StandardMaterial3D = StandardMaterial3D.new()
		cm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		cm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		cm.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
		cm.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
		cm.cull_mode = BaseMaterial3D.CULL_DISABLED
		cm.albedo_texture = _cone_tex
		cm.albedo_color = Color(col.r, col.g, col.b, 0.14)
		cone.material_override = cm
		parent.add_child(cone)


func _build_station_slot() -> void:
	_station_slot = Node3D.new()
	_station_slot.visible = false
	_station_slot.position = Vector3(-3.85, 0.0, -56.0)
	add_child(_station_slot)

	var deck: MeshInstance3D = _add_box_to(_station_slot, Vector3(4.4, 0.9, 36.0), Vector3(0.0, -0.45, 0.0), _platform_mat)
	var body: StaticBody3D = StaticBody3D.new()
	body.position = deck.position
	var col: CollisionShape3D = CollisionShape3D.new()
	var sh: BoxShape3D = BoxShape3D.new()
	sh.size = Vector3(4.4, 0.9, 36.0)
	col.shape = sh
	body.add_child(col)
	_station_slot.add_child(body)

	_add_box_to(_station_slot, Vector3(0.24, 3.6, 36.0), Vector3(-2.15, 1.8, 0.0), _concrete_mat)
	_add_box_to(_station_slot, Vector3(4.4, 0.18, 30.0), Vector3(-0.1, 3.55, 0.0), _roof_mat)

	_add_box_to(_station_slot, Vector3(1.1, 2.2, 3.2), Vector3(-1.55, 1.1, 6.2), _metal_mat)
	var warm_mat: StandardMaterial3D = StandardMaterial3D.new()
	warm_mat.albedo_color = Color(1.0, 0.68, 0.22)
	warm_mat.emission_enabled = true
	warm_mat.emission = Color(1.0, 0.62, 0.16)
	warm_mat.emission_energy_multiplier = 2.6
	_add_box_to(_station_slot, Vector3(0.08, 0.22, 2.7), Vector3(-0.98, 0.16, 6.2), warm_mat)
	_add_halo_to(_station_slot, Vector3(-0.9, 0.4, 6.2), Color(1.0, 0.62, 0.18, 0.4), 0.036)

	for pz: float in [-11.5, -4.0, 3.5, 11.0]:
		_add_box_to(_station_slot, Vector3(0.22, 3.5, 0.22), Vector3(-1.45, 1.75, pz), _metal_mat)
		_add_box_to(_station_slot, Vector3(0.32, 0.12, 0.9), Vector3(0.85, 3.38, pz), _sodium_mat)
		_add_halo_to(_station_slot, Vector3(0.85, 3.25, pz), Color(1.0, 0.68, 0.24, 0.55), 0.048)

	var board_mat: StandardMaterial3D = StandardMaterial3D.new()
	board_mat.albedo_color = Color(0.96, 0.78, 0.12)
	board_mat.roughness = 0.55
	_add_box_to(_station_slot, Vector3(0.14, 1.08, 3.2), Vector3(-1.25, 2.38, 0.0), board_mat)
	_station_name_label = Label3D.new()
	_station_name_label.text = "कुर्ला\nकुर्ला\nKURLA"
	_station_name_label.font_size = 44
	_station_name_label.modulate = Color(0.06, 0.06, 0.06)
	_station_name_label.position = Vector3(-1.12, 2.38, 0.0)
	_station_name_label.rotation.y = PI * 0.5
	_station_slot.add_child(_station_name_label)

	var led_box: StandardMaterial3D = StandardMaterial3D.new()
	led_box.albedo_color = Color(0.03, 0.03, 0.04)
	_add_box_to(_station_slot, Vector3(0.16, 0.54, 2.6), Vector3(0.4, 2.85, -4.5), led_box)
	_station_indicator_label = Label3D.new()
	_station_indicator_label.text = "00:34  S  CLA  13"
	_station_indicator_label.font_size = 38
	_station_indicator_label.modulate = Color(1.0, 0.34, 0.14)
	_station_indicator_label.outline_size = 4
	_station_indicator_label.outline_modulate = Color(0.55, 0.05, 0.02)
	_station_indicator_label.position = Vector3(0.52, 2.85, -4.5)
	_station_indicator_label.rotation.y = PI * 0.5
	_station_slot.add_child(_station_indicator_label)


func _add_box_to(parent: Node3D, size: Vector3, pos: Vector3, mat: Material) -> MeshInstance3D:
	var m: MeshInstance3D = MeshInstance3D.new()
	var b: BoxMesh = BoxMesh.new()
	b.size = size
	m.mesh = b
	m.position = pos
	m.material_override = mat
	parent.add_child(m)
	return m


func _add_halo_to(parent: Node3D, pos: Vector3, col: Color, pixel_size: float) -> void:
	if _halo_tex == null:
		return
	var s: Sprite3D = Sprite3D.new()
	s.texture = _halo_tex
	s.position = pos
	s.pixel_size = pixel_size
	s.modulate = col
	var hm: StandardMaterial3D = StandardMaterial3D.new()
	hm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	hm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	hm.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	hm.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
	hm.albedo_texture = _halo_tex
	hm.vertex_color_use_as_albedo = true
	hm.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	s.material_override = hm
	parent.add_child(s)
