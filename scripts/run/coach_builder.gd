## Builds a detailed, atmospheric low-poly Mumbai local coach (specs §10.2).
class_name CoachBuilder
extends Node3D

const LENGTH_M: float = 20.6
const WIDTH_M: float = 3.66
const HEIGHT_M: float = 2.52
const HALF_L: float = LENGTH_M * 0.5
const HALF_W: float = WIDTH_M * 0.5

const DOOR_Z: Array[float] = [-6.4, 0.0, 6.4]
const DOOR_WIDTH: float = 1.85

var fan_pivots: Array[Node3D] = []
var fan_spin_dir: float = 1.0
var tubelight_mats: Array[StandardMaterial3D] = []
var tubelight_halos: Array[Sprite3D] = []
var tubelight_cones: Array[MeshInstance3D] = []
var coach_omni: OmniLight3D = null
var coach_omni_front: OmniLight3D = null
var coach_number_labels: Array[Label3D] = []
var route_sticker_label: Label3D = null
var ad_poster_label: Label3D = null
var rules_wall_label: Label3D = null
var coach13_door_mat: StandardMaterial3D = null
var passengers: Array[Node3D] = []
var extra_passenger: Node3D = null
var strap_pivots: Array[Node3D] = []

var _flicker_rate: float = 0.35
var _lights_enabled: bool = true
var _coach13_mode: bool = false
var _time: float = 0.0
var _halo_tex: Texture2D = null
var _cone_tex: Texture2D = null
var _wall_mat: StandardMaterial3D = null
var _floor_mat: StandardMaterial3D = null
var _bench_mat: StandardMaterial3D = null
var _metal_mat: StandardMaterial3D = null
var _dark_mat: StandardMaterial3D = null
var _red_mat: StandardMaterial3D = null
var _glass_mat: StandardMaterial3D = null


func _ready() -> void:
	_prepare_materials()
	_build_shell()
	_build_floor_and_ceiling()
	_build_benches_racks_and_poles()
	_build_fans_and_lights()
	_build_emergency_chain()
	_build_signage()
	_build_passengers()


## Updates animated fans, hanging straps, and flickering tubelights.
func tick(delta: float, speed_mps: float, reduce_flicker: bool, player_pos: Vector3, passengers_stare: bool) -> void:
	_time += delta
	var spin_speed: float = 8.5 * fan_spin_dir
	for fan: Node3D in fan_pivots:
		fan.rotate_y(spin_speed * delta)

	var sway_amp: float = clampf(speed_mps / 22.0, 0.05, 1.0) * 0.09
	for i: int in range(strap_pivots.size()):
		strap_pivots[i].rotation.z = sin(_time * 2.8 + float(i) * 0.85) * sway_amp

	var flick: float = 1.0
	if _lights_enabled and not reduce_flicker:
		var wave: float = sin(_time * (14.0 * _flicker_rate)) * sin(_time * (29.0 * _flicker_rate + 1.2))
		if wave > 0.72:
			flick = 0.38
		elif wave < -0.84:
			flick = 0.62

	var light_col: Color = Color(0.92, 0.14, 0.12) if _coach13_mode else Color(0.72, 0.94, 0.98)
	var base_energy: float = 1.85 if _coach13_mode else 2.65
	if coach_omni != null:
		coach_omni.light_color = light_col
		coach_omni.light_energy = 0.0 if not _lights_enabled else base_energy * flick
	if coach_omni_front != null:
		coach_omni_front.light_color = Color(0.95, 0.56, 0.24) if not _coach13_mode else light_col
		coach_omni_front.light_energy = 0.0 if not _lights_enabled else (1.15 if not _coach13_mode else 1.45 * flick)

	var em_col: Color = Color(0.98, 0.14, 0.12) if _coach13_mode else Color(0.78, 0.98, 1.0)
	for m: StandardMaterial3D in tubelight_mats:
		m.emission_energy_multiplier = 0.0 if not _lights_enabled else (3.1 * flick)
		m.emission = em_col
	for h: Sprite3D in tubelight_halos:
		h.visible = _lights_enabled
		h.modulate = Color(em_col.r, em_col.g, em_col.b, 0.36 * flick)
	for c: MeshInstance3D in tubelight_cones:
		c.visible = _lights_enabled
		var cm: StandardMaterial3D = c.material_override as StandardMaterial3D
		if cm != null:
			cm.albedo_color = Color(em_col.r, em_col.g, em_col.b, 0.095 * flick)

	if passengers_stare:
		for p: Node3D in passengers:
			var head: Node3D = p.get_node_or_null("Head") as Node3D
			if head != null:
				head.look_at(Vector3(player_pos.x, head.global_position.y, player_pos.z), Vector3.UP)


## Sets the Rules text scratched onto the coach interior wall.
func set_rules_text(rules: Array[Dictionary]) -> void:
	if rules_wall_label == null:
		return
	var lines: PackedStringArray = PackedStringArray()
	lines.append("RULES OF THE LAST FAST")
	lines.append("----------------------")
	for i: int in range(mini(rules.size(), 6)):
		var r: Dictionary = rules[i]
		lines.append("%d. %s" % [i + 1, tr(str(r.get("text_key", "")))])
	rules_wall_label.text = "\n".join(lines)


## Applies visual anomaly changes using cheap swaps (specs §9.2).
func apply_anomaly(anom_def: Dictionary, active: bool) -> void:
	var aid: String = str(anom_def.get("id", ""))
	match aid:
		"anom_fan_reverse":
			fan_spin_dir = -1.0 if active else 1.0
		"anom_fan_stop_all":
			fan_spin_dir = 0.0 if active else 1.0
		"anom_coach_number_13":
			for lbl: Label3D in coach_number_labels:
				lbl.text = "13" if active else "07"
		"anom_lights_flicker_heavy":
			_flicker_rate = 3.4 if active else 0.35
		"anom_lights_blackout":
			_lights_enabled = not active
		"anom_lights_red":
			_coach13_mode = active
		"anom_passenger_extra":
			if extra_passenger != null:
				extra_passenger.visible = active
		"anom_passenger_missing":
			if passengers.size() > 1:
				passengers[0].visible = not active
		"anom_poster_name":
			if ad_poster_label != null:
				ad_poster_label.text = "MISSING: YOU\nLAST SEEN 00:34" if active else "KADAK CHAI\n₹10 • 24 HRS"
		"anom_route_sticker_wrong":
			if route_sticker_label != null:
				route_sticker_label.text = "00:00  •  SHUNYA ROAD  •  13" if active else "CSMT — VADALA — KURLA — PANVEL"


## Toggles Coach 13 red emergency visual state.
func set_coach13_mode(enabled: bool) -> void:
	_coach13_mode = enabled
	fan_spin_dir = 0.0 if enabled else 1.0
	for lbl: Label3D in coach_number_labels:
		lbl.text = "13" if enabled else "07"
	if coach13_door_mat != null:
		coach13_door_mat.emission_enabled = enabled
		coach13_door_mat.emission = Color(0.9, 0.08, 0.08)
		coach13_door_mat.emission_energy_multiplier = 2.2 if enabled else 0.0


func _prepare_materials() -> void:
	_wall_mat = _make_pbr_mat(
		"res://assets/textures/train/tex_coach_wall_alb.png",
		"res://assets/textures/train/tex_coach_wall_nrm.png",
		"",
		Vector3(1.0, 1.0, 1.0), Color(0.92, 0.96, 0.94), 0.68, 0.12
	)
	_floor_mat = _make_pbr_mat(
		"res://assets/textures/train/tex_coach_floor_alb.png",
		"res://assets/textures/train/tex_coach_floor_nrm.png",
		"res://assets/textures/train/tex_coach_floor_orm.png",
		Vector3(3.0, 14.0, 1.0), Color(0.88, 0.92, 0.96), 0.55, 0.45
	)
	_bench_mat = _make_pbr_mat(
		"res://assets/textures/train/tex_coach_bench_alb.png",
		"res://assets/textures/train/tex_coach_bench_nrm.png",
		"",
		Vector3(2.0, 1.0, 1.0), Color(0.98, 0.9, 0.82), 0.52, 0.0
	)
	_metal_mat = StandardMaterial3D.new()
	_metal_mat.albedo_color = Color(0.76, 0.82, 0.86)
	_metal_mat.metallic = 0.88
	_metal_mat.roughness = 0.22
	_dark_mat = StandardMaterial3D.new()
	_dark_mat.albedo_color = Color(0.08, 0.1, 0.12)
	_dark_mat.roughness = 0.78
	_red_mat = StandardMaterial3D.new()
	_red_mat.albedo_color = Color(0.78, 0.12, 0.10)
	_red_mat.roughness = 0.42
	_glass_mat = StandardMaterial3D.new()
	_glass_mat.albedo_color = Color(0.18, 0.30, 0.36, 0.20)
	_glass_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_glass_mat.metallic = 0.65
	_glass_mat.roughness = 0.10
	if ResourceLoader.exists("res://assets/textures/env/tex_light_halo.png"):
		_halo_tex = load("res://assets/textures/env/tex_light_halo.png") as Texture2D
	if ResourceLoader.exists("res://assets/textures/env/tex_light_cone.png"):
		_cone_tex = load("res://assets/textures/env/tex_light_cone.png") as Texture2D


func _make_pbr_mat(alb_path: String, nrm_path: String, rough_path: String, uv_scale: Vector3, tint: Color, rough: float, metal: float) -> StandardMaterial3D:
	var m: StandardMaterial3D = StandardMaterial3D.new()
	m.albedo_color = tint
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	m.uv1_scale = uv_scale
	m.roughness = rough
	m.metallic = metal
	if ResourceLoader.exists(alb_path):
		m.albedo_texture = load(alb_path) as Texture2D
	if nrm_path != "" and ResourceLoader.exists(nrm_path):
		m.normal_enabled = true
		m.normal_scale = 1.1
		m.normal_texture = load(nrm_path) as Texture2D
	if rough_path != "" and ResourceLoader.exists(rough_path):
		m.roughness_texture = load(rough_path) as Texture2D
	return m


func _build_shell() -> void:
	_add_box("CabWall", Vector3(WIDTH_M, HEIGHT_M, 0.16), Vector3(0.0, HEIGHT_M * 0.5, -HALF_L), _wall_mat, true)
	_add_box("CabDoorFrame", Vector3(1.12, 2.12, 0.22), Vector3(0.0, 1.06, -HALF_L + 0.03), _dark_mat, false)
	_add_box("CabDoor", Vector3(0.94, 2.02, 0.24), Vector3(0.0, 1.01, -HALF_L + 0.05), _metal_mat, false)
	_add_box("CabGlass", Vector3(0.56, 0.48, 0.26), Vector3(0.0, 1.48, -HALF_L + 0.06), _dark_mat, false)

	_add_box("RearWall", Vector3(WIDTH_M, HEIGHT_M, 0.16), Vector3(0.0, HEIGHT_M * 0.5, HALF_L), _wall_mat, true)
	_add_box("Coach13Frame", Vector3(1.22, 2.14, 0.22), Vector3(0.0, 1.07, HALF_L - 0.03), _dark_mat, false)
	coach13_door_mat = StandardMaterial3D.new()
	coach13_door_mat.albedo_color = Color(0.18, 0.08, 0.08)
	coach13_door_mat.roughness = 0.62
	_add_box("Coach13Door", Vector3(1.04, 2.04, 0.24), Vector3(0.0, 1.02, HALF_L - 0.05), coach13_door_mat, false)

	var bays: Array = [
		[-HALF_L, -6.4 - DOOR_WIDTH * 0.5],
		[-6.4 + DOOR_WIDTH * 0.5, 0.0 - DOOR_WIDTH * 0.5],
		[0.0 + DOOR_WIDTH * 0.5, 6.4 - DOOR_WIDTH * 0.5],
		[6.4 + DOOR_WIDTH * 0.5, HALF_L],
	]
	for side: float in [-1.0, 1.0]:
		var x: float = side * HALF_W
		_add_box("SideHeader", Vector3(0.16, 0.44, LENGTH_M), Vector3(x, HEIGHT_M - 0.22, 0.0), _wall_mat, false)
		for bay_var: Variant in bays:
			var bay: Array = bay_var as Array
			var z0: float = float(bay[0])
			var z1: float = float(bay[1])
			var len_z: float = z1 - z0
			var cz: float = (z0 + z1) * 0.5
			_add_box("KickStrip", Vector3(0.18, 0.16, len_z), Vector3(x - side * 0.02, 0.08, cz), _dark_mat, false)
			_add_box("SideLow", Vector3(0.14, 0.96, len_z), Vector3(x, 0.56, cz), _wall_mat, true)
			_add_box("SideTop", Vector3(0.14, 0.34, len_z), Vector3(x, 1.98, cz), _wall_mat, false)
			for gy: float in [1.18, 1.38, 1.58]:
				_add_box("WinBar", Vector3(0.03, 0.025, len_z - 0.08), Vector3(x - side * 0.03, gy, cz), _metal_mat, false)
			_add_box("WinGlass", Vector3(0.015, 0.78, len_z - 0.1), Vector3(x + side * 0.02, 1.43, cz), _glass_mat, false)
			for p_off: float in [-len_z * 0.48, 0.0, len_z * 0.48]:
				_add_box("Mullion", Vector3(0.18, 0.86, 0.1), Vector3(x, 1.44, cz + p_off), _dark_mat, false)

		for dz: float in DOOR_Z:
			for side_d: float in [-1.0, 1.0]:
				_add_box("DoorJamb", Vector3(0.24, HEIGHT_M - 0.3, 0.11), Vector3(x - side * 0.04, 1.1, dz + side_d * (DOOR_WIDTH * 0.5)), _dark_mat, false)
			_add_cylinder("DoorCenterPole", 0.028, HEIGHT_M, Vector3(side * (HALF_W - 0.52), HEIGHT_M * 0.5, dz), Vector3.ZERO, _metal_mat)
			_add_box("DoorThreshold", Vector3(0.32, 0.065, DOOR_WIDTH), Vector3(side * (HALF_W - 0.14), 0.032, dz), _metal_mat, false)


func _build_floor_and_ceiling() -> void:
	_add_box("Floor", Vector3(WIDTH_M + 0.1, 0.18, LENGTH_M + 0.2), Vector3(0.0, -0.09, 0.0), _floor_mat, true)
	var ceil_mat: StandardMaterial3D = StandardMaterial3D.new()
	ceil_mat.albedo_color = Color(0.60, 0.68, 0.70)
	ceil_mat.roughness = 0.78
	_add_box("Ceiling", Vector3(WIDTH_M - 0.5, 0.14, LENGTH_M + 0.2), Vector3(0.0, HEIGHT_M + 0.07, 0.0), ceil_mat, false)
	for side: float in [-1.0, 1.0]:
		var cove: MeshInstance3D = _add_box("RoofCove", Vector3(0.62, 0.1, LENGTH_M), Vector3(side * (HALF_W - 0.22), HEIGHT_M - 0.12, 0.0), ceil_mat, false)
		cove.rotation.z = side * -0.45
	for i: int in range(-4, 5):
		_add_box("RoofRib", Vector3(WIDTH_M - 0.2, 0.07, 0.12), Vector3(0.0, HEIGHT_M - 0.01, float(i) * 2.2), _dark_mat, false)


func _build_benches_racks_and_poles() -> void:
	var bench_z: Array[float] = [-8.6, -3.2, 3.2, 8.6]
	var bench_len: Array[float] = [2.4, 3.8, 3.8, 2.4]
	for side: float in [-1.0, 1.0]:
		var bx: float = side * (HALF_W - 0.46)
		for i: int in range(bench_z.size()):
			var bz: float = bench_z[i]
			var bl: float = bench_len[i]
			_add_box("BenchSeat", Vector3(0.56, 0.075, bl), Vector3(bx, 0.46, bz), _bench_mat, true)
			_add_box("BenchBack", Vector3(0.07, 0.48, bl), Vector3(side * (HALF_W - 0.16), 0.74, bz), _bench_mat, false)
			_add_box("BenchLegF", Vector3(0.48, 0.44, 0.07), Vector3(bx, 0.22, bz - bl * 0.4), _dark_mat, false)
			_add_box("BenchLegB", Vector3(0.48, 0.44, 0.07), Vector3(bx, 0.22, bz + bl * 0.4), _dark_mat, false)
			_add_box("RackFront", Vector3(0.035, 0.035, bl), Vector3(side * (HALF_W - 0.56), 1.88, bz), _metal_mat, false)
			_add_box("RackMid", Vector3(0.025, 0.025, bl), Vector3(side * (HALF_W - 0.36), 1.88, bz), _metal_mat, false)
			_add_box("RackBrk1", Vector3(0.5, 0.03, 0.03), Vector3(side * (HALF_W - 0.34), 1.88, bz - bl * 0.42), _dark_mat, false)
			_add_box("RackBrk2", Vector3(0.5, 0.03, 0.03), Vector3(side * (HALF_W - 0.34), 1.88, bz + bl * 0.42), _dark_mat, false)

		_add_cylinder("GrabRail", 0.020, LENGTH_M - 1.2, Vector3(side * 0.72, 2.04, 0.0), Vector3(PI * 0.5, 0.0, 0.0), _metal_mat)
		for s_idx: int in range(-7, 8):
			var pivot: Node3D = Node3D.new()
			pivot.position = Vector3(side * 0.72, 2.02, float(s_idx) * 1.15)
			add_child(pivot)
			_add_child_box(pivot, Vector3(0.022, 0.20, 0.038), Vector3(0.0, -0.10, 0.0), _dark_mat)
			var handle_mat: StandardMaterial3D = StandardMaterial3D.new()
			handle_mat.albedo_color = Color(0.84, 0.80, 0.70)
			var ring: MeshInstance3D = MeshInstance3D.new()
			var torus: TorusMesh = TorusMesh.new()
			torus.inner_radius = 0.032
			torus.outer_radius = 0.046
			torus.rings = 10
			torus.ring_segments = 8
			ring.mesh = torus
			ring.rotation.z = PI * 0.5
			ring.position = Vector3(0.0, -0.24, 0.0)
			ring.material_override = handle_mat
			pivot.add_child(ring)
			strap_pivots.append(pivot)


func _build_fans_and_lights() -> void:
	for z_pos: float in [-7.2, -2.4, 2.4, 7.2]:
		var pivot: Node3D = Node3D.new()
		pivot.position = Vector3(0.0, HEIGHT_M - 0.14, z_pos)
		add_child(pivot)
		_add_child_box(pivot, Vector3(0.22, 0.09, 0.22), Vector3.ZERO, _dark_mat)
		for g_i: int in range(8):
			var ang_g: float = float(g_i) * TAU / 8.0
			var rim: MeshInstance3D = MeshInstance3D.new()
			var rm: BoxMesh = BoxMesh.new()
			rm.size = Vector3(0.025, 0.03, 0.48)
			rim.mesh = rm
			rim.material_override = _dark_mat
			rim.rotation.y = ang_g + PI * 0.5
			rim.position = Vector3(sin(ang_g) * 0.56, -0.05, cos(ang_g) * 0.56)
			pivot.add_child(rim)
		for b: int in range(3):
			var blade: MeshInstance3D = MeshInstance3D.new()
			var bm: BoxMesh = BoxMesh.new()
			bm.size = Vector3(0.11, 0.015, 0.50)
			blade.mesh = bm
			blade.material_override = _metal_mat
			var ang: float = float(b) * TAU / 3.0
			blade.rotation.y = ang
			blade.position = Vector3(sin(ang) * 0.25, -0.04, cos(ang) * 0.25)
			pivot.add_child(blade)
		fan_pivots.append(pivot)

	for z_pos: float in [-8.0, -4.0, 0.0, 4.0, 8.0]:
		_add_box("TubeHousing", Vector3(0.24, 0.05, 1.48), Vector3(0.0, HEIGHT_M - 0.02, z_pos), _dark_mat, false)
		var tm: StandardMaterial3D = StandardMaterial3D.new()
		tm.albedo_color = Color(0.88, 0.99, 1.0)
		tm.emission_enabled = true
		tm.emission = Color(0.78, 0.98, 1.0)
		tm.emission_energy_multiplier = 3.1
		_add_box("TubelightL", Vector3(0.048, 0.045, 1.38), Vector3(-0.055, HEIGHT_M - 0.06, z_pos), tm, false)
		_add_box("TubelightR", Vector3(0.048, 0.045, 1.38), Vector3(0.055, HEIGHT_M - 0.06, z_pos), tm, false)
		tubelight_mats.append(tm)
		if _halo_tex != null:
			var halo: Sprite3D = Sprite3D.new()
			halo.texture = _halo_tex
			halo.position = Vector3(0.0, HEIGHT_M - 0.16, z_pos)
			halo.pixel_size = 0.022
			halo.modulate = Color(0.78, 0.98, 1.0, 0.36)
			var hmat: StandardMaterial3D = StandardMaterial3D.new()
			hmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
			hmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
			hmat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
			hmat.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
			hmat.albedo_texture = _halo_tex
			hmat.vertex_color_use_as_albedo = true
			hmat.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
			halo.material_override = hmat
			add_child(halo)
			tubelight_halos.append(halo)
		if _cone_tex != null:
			var cone: MeshInstance3D = MeshInstance3D.new()
			var q: QuadMesh = QuadMesh.new()
			q.size = Vector2(2.8, 2.35)
			cone.mesh = q
			cone.position = Vector3(0.0, 1.32, z_pos)
			var cm: StandardMaterial3D = StandardMaterial3D.new()
			cm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
			cm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
			cm.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
			cm.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
			cm.cull_mode = BaseMaterial3D.CULL_DISABLED
			cm.albedo_texture = _cone_tex
			cm.albedo_color = Color(0.72, 0.95, 1.0, 0.095)
			cone.material_override = cm
			add_child(cone)
			tubelight_cones.append(cone)

	coach_omni = OmniLight3D.new()
	coach_omni.position = Vector3(0.0, HEIGHT_M - 0.35, 0.0)
	coach_omni.omni_range = 14.5
	coach_omni.omni_attenuation = 0.72
	coach_omni.light_color = Color(0.72, 0.94, 0.98)
	coach_omni.light_energy = 2.65
	coach_omni.shadow_enabled = false
	add_child(coach_omni)

	coach_omni_front = OmniLight3D.new()
	coach_omni_front.position = Vector3(-1.45, 1.5, -6.4)
	coach_omni_front.omni_range = 8.5
	coach_omni_front.omni_attenuation = 0.9
	coach_omni_front.light_color = Color(0.95, 0.56, 0.24)
	coach_omni_front.light_energy = 1.15
	coach_omni_front.shadow_enabled = false
	add_child(coach_omni_front)


func _build_emergency_chain() -> void:
	_add_box("ChainWire", Vector3(0.015, 0.42, 0.015), Vector3(0.95, 2.26, -3.2), _metal_mat, false)
	_add_box("ChainHandle", Vector3(0.08, 0.05, 0.14), Vector3(0.95, 2.02, -3.2), _red_mat, false)


func _build_signage() -> void:
	for z_end: float in [-HALF_L + 0.13, HALF_L - 0.13]:
		var lbl: Label3D = Label3D.new()
		lbl.text = "07"
		lbl.font_size = 76
		lbl.modulate = Color(0.98, 0.78, 0.18)
		lbl.outline_size = 8
		lbl.outline_modulate = Color(0.06, 0.04, 0.01)
		lbl.position = Vector3(-0.98, 2.05, z_end)
		lbl.rotation.y = 0.0 if z_end < 0.0 else PI
		add_child(lbl)
		coach_number_labels.append(lbl)

	route_sticker_label = Label3D.new()
	route_sticker_label.text = "CSMT — VADALA — KURLA — PANVEL"
	route_sticker_label.font_size = 22
	route_sticker_label.modulate = Color(0.10, 0.12, 0.10)
	route_sticker_label.outline_size = 4
	route_sticker_label.outline_modulate = Color(0.95, 0.86, 0.30)
	route_sticker_label.position = Vector3(-HALF_W + 0.12, 2.16, 0.0)
	route_sticker_label.rotation.y = PI * 0.5
	add_child(route_sticker_label)

	ad_poster_label = Label3D.new()
	ad_poster_label.text = "KADAK CHAI\n₹10 • 24 HRS"
	ad_poster_label.font_size = 26
	ad_poster_label.modulate = Color(0.98, 0.82, 0.42)
	ad_poster_label.outline_size = 6
	ad_poster_label.outline_modulate = Color(0.18, 0.05, 0.04)
	ad_poster_label.position = Vector3(HALF_W - 0.12, 2.05, -3.2)
	ad_poster_label.rotation.y = -PI * 0.5
	add_child(ad_poster_label)

	rules_wall_label = Label3D.new()
	rules_wall_label.text = "RULES OF THE LAST FAST"
	rules_wall_label.font_size = 18
	rules_wall_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
	rules_wall_label.modulate = Color(0.86, 0.88, 0.82)
	rules_wall_label.outline_size = 3
	rules_wall_label.outline_modulate = Color(0.05, 0.05, 0.05)
	rules_wall_label.position = Vector3(-1.42, 1.56, -HALF_L + 0.12)
	rules_wall_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	rules_wall_label.width = 360.0
	add_child(rules_wall_label)


func _build_passengers() -> void:
	var seats: Array = [
		[Vector3(-1.26, 0.49, -3.5), PI * 0.5, Color(0.16, 0.22, 0.30)],
		[Vector3(1.26, 0.49, 2.8), -PI * 0.5, Color(0.28, 0.18, 0.18)],
		[Vector3(-1.26, 0.49, 8.2), PI * 0.5, Color(0.18, 0.26, 0.22)],
	]
	for i: int in range(seats.size()):
		var cfg: Array = seats[i] as Array
		var p: Node3D = _make_silhouette_passenger(cfg[0] as Vector3, float(cfg[1]), cfg[2] as Color)
		add_child(p)
		passengers.append(p)

	extra_passenger = _make_silhouette_passenger(Vector3(1.26, 0.49, -8.3), -PI * 0.5, Color(0.10, 0.10, 0.12))
	extra_passenger.visible = false
	add_child(extra_passenger)


func _make_silhouette_passenger(pos: Vector3, yaw: float, coat_col: Color) -> Node3D:
	var root: Node3D = Node3D.new()
	root.position = pos
	root.rotation.y = yaw
	var mat: StandardMaterial3D = StandardMaterial3D.new()
	mat.albedo_color = coat_col
	mat.roughness = 0.88
	var skin: StandardMaterial3D = StandardMaterial3D.new()
	skin.albedo_color = Color(0.32, 0.24, 0.20)
	skin.roughness = 0.82
	# Rounded torso capsule + slumped shoulders
	var torso: MeshInstance3D = MeshInstance3D.new()
	var tc: CapsuleMesh = CapsuleMesh.new()
	tc.radius = 0.16
	tc.height = 0.58
	torso.mesh = tc
	torso.position = Vector3(0.0, 0.30, 0.0)
	torso.scale = Vector3(1.18, 1.0, 0.78)
	torso.material_override = mat
	root.add_child(torso)
	for arm_s: float in [-1.0, 1.0]:
		var arm: MeshInstance3D = MeshInstance3D.new()
		var ac: CapsuleMesh = CapsuleMesh.new()
		ac.radius = 0.055
		ac.height = 0.42
		arm.mesh = ac
		arm.position = Vector3(arm_s * 0.22, 0.28, 0.07)
		arm.rotation.x = 0.38
		arm.material_override = mat
		root.add_child(arm)
	# Rounded sleeping head + hair cap
	var head: Node3D = Node3D.new()
	head.name = "Head"
	head.position = Vector3(0.0, 0.70, 0.07)
	head.rotation.x = 0.28
	root.add_child(head)
	var skull: MeshInstance3D = MeshInstance3D.new()
	var sm: SphereMesh = SphereMesh.new()
	sm.radius = 0.115
	sm.height = 0.24
	skull.mesh = sm
	skull.material_override = skin
	head.add_child(skull)
	var hair: MeshInstance3D = MeshInstance3D.new()
	var hm: SphereMesh = SphereMesh.new()
	hm.radius = 0.118
	hm.height = 0.14
	hair.mesh = hm
	hair.position = Vector3(0.0, 0.055, -0.012)
	hair.material_override = _dark_mat
	head.add_child(hair)
	# Rounded knees / legs
	for leg_s: float in [-1.0, 1.0]:
		var leg: MeshInstance3D = MeshInstance3D.new()
		var lc: CapsuleMesh = CapsuleMesh.new()
		lc.radius = 0.07
		lc.height = 0.44
		leg.mesh = lc
		leg.position = Vector3(leg_s * 0.10, -0.14, 0.18)
		leg.rotation.x = PI * 0.48
		leg.material_override = _dark_mat
		root.add_child(leg)
	return root


func _add_cylinder(node_name: String, radius: float, height: float, pos: Vector3, rot: Vector3, mat: Material) -> MeshInstance3D:
	var m: MeshInstance3D = MeshInstance3D.new()
	m.name = node_name
	var cyl: CylinderMesh = CylinderMesh.new()
	cyl.top_radius = radius
	cyl.bottom_radius = radius
	cyl.height = height
	cyl.radial_segments = 12
	m.mesh = cyl
	m.position = pos
	m.rotation = rot
	m.material_override = mat
	add_child(m)
	return m


func _add_box(node_name: String, size: Vector3, pos: Vector3, mat: Material, with_collider: bool) -> MeshInstance3D:
	var mesh_inst: MeshInstance3D = MeshInstance3D.new()
	mesh_inst.name = node_name
	var box: BoxMesh = BoxMesh.new()
	box.size = size
	mesh_inst.mesh = box
	mesh_inst.position = pos
	mesh_inst.material_override = mat
	add_child(mesh_inst)
	if with_collider:
		var body: StaticBody3D = StaticBody3D.new()
		body.position = pos
		var shape_node: CollisionShape3D = CollisionShape3D.new()
		var bshape: BoxShape3D = BoxShape3D.new()
		bshape.size = size
		shape_node.shape = bshape
		body.add_child(shape_node)
		add_child(body)
	return mesh_inst


func _add_child_box(parent: Node3D, size: Vector3, pos: Vector3, mat: Material) -> void:
	var mesh_inst: MeshInstance3D = MeshInstance3D.new()
	var box: BoxMesh = BoxMesh.new()
	box.size = size
	mesh_inst.mesh = box
	mesh_inst.position = pos
	mesh_inst.material_override = mat
	parent.add_child(mesh_inst)
