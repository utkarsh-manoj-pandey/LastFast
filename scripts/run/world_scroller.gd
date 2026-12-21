## Object-pooled Blender biome scroll segments + modular station kit halt slot + animated NPCs.
class_name WorldScroller
extends Node3D

const SEGMENT_LEN_M: float = 18.0
const SEGMENT_COUNT: int = 12
const TOTAL_LEN_M: float = SEGMENT_LEN_M * SEGMENT_COUNT

const BIOME_GLBS: Dictionary = {
	"harbour_docks": "res://assets/models/env/env_seg_harbour_docks.glb",
	"city_dense": "res://assets/models/env/env_seg_city_dense.glb",
	"sea_front": "res://assets/models/env/env_seg_sea_front.glb",
	"creek_bridge": "res://assets/models/env/env_seg_creek_bridge.glb",
	"ghats_forest": "res://assets/models/env/env_seg_ghats_forest.glb",
	"tunnel_hills": "res://assets/models/env/env_seg_tunnel_portal.glb",
	"midc_industrial": "res://assets/models/env/env_seg_midc_industrial.glb",
	"freight_corridor": "res://assets/models/env/env_seg_freight_corridor.glb",
	"half_built": "res://assets/models/env/env_seg_half_built.glb",
	"rural_karjat": "res://assets/models/env/env_seg_rural_karjat.glb",
	"metro_elevated": "res://assets/models/env/env_seg_metro_elevated.glb",
	"mono_elevated": "res://assets/models/env/env_seg_mono_elevated.glb",
}

var _segments: Array[Node3D] = []
var _segment_biome_nodes: Array[Dictionary] = []
var _current_biome: String = "harbour_docks"
var _beacon_mats: Array[StandardMaterial3D] = []
var _station_slot: Node3D = null
var _station_active: bool = false
## True from spawn until departure: the platform glides in and rests exactly at z = 0.
var _station_docking: bool = false
## −1 platform on the left (−X), +1 on the right, 0 when no station is alongside.
var platform_side: float = 0.0
var _station_name_label: Label3D = null
var _station_indicator_label: Label3D = null
var _water_plane: MeshInstance3D = null
var _water_target_y: float = -1.75
var _dog_node: Node3D = null
var _dog_ca: CharacterAnimator = null
var _chaiwala_ca: CharacterAnimator = null
var _trackwalker_node: Node3D = null
var _trackwalker_ca: CharacterAnimator = null
var _trackwalker_timer: float = 12.0
var _trackwalker_active: bool = false
var _trackwalker_signal_left: float = 0.0
var _trackwalker_signalled: bool = false
var _anim_rng: RandomNumberGenerator = null
var _chai_timer: float = 4.0
var _dog_timer: float = 3.0
var _time: float = 0.0

var _halo_tex: Texture2D = null
var _cone_tex: Texture2D = null
var _biome_scenes: Dictionary = {}


func _ready() -> void:
	_load_resources()
	_build_water()
	_build_segment_pool()
	_build_station_slot()
	_build_trackwalker()
	set_biome("harbour_docks")


## Scrolls recycled biome segments, passing Trackwalker, and active station halt slot.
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
		# The train brakes onto the mark (TrainController.begin_braking), so the platform
		# reaches z = 0 just as the coach stops; after departure it scrolls away behind.
		if _station_docking:
			_station_slot.position.z = minf(0.0, _station_slot.position.z + move_z)
		else:
			_station_slot.position.z += move_z
			if _station_slot.position.z > 75.0:
				_station_slot.visible = false
				_station_active = false
				platform_side = 0.0

	if _water_plane != null:
		_water_plane.position.y = lerpf(_water_plane.position.y, _water_target_y, delta * 1.4)

	_tick_trackwalker(delta, speed_mps)
	if _station_active:
		_tick_station_npcs(delta)


## Spawns the approaching modular Blender station `distance_m` ahead (the train's stopping mark),
## on the platform side. 0 m docks it alongside at once (the origin station at run start).
func spawn_station(station_code: String, door_side: StringName, clock_min: int, distance_m: float = 56.0) -> void:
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

	# Right-hand platforms are the same kit turned 180° (never mirrored: a negative scale flips the
	# deck's trimesh collider inside out, so the player fell through it, and mirrors the board text).
	platform_side = 1.0 if door_side == &"right" else -1.0
	_station_slot.position.x = platform_side * 4.25
	_station_slot.rotation.y = PI if platform_side > 0.0 else 0.0
	_station_slot.position.z = -maxf(distance_m, 0.0)
	_station_slot.visible = true
	_station_active = true
	_station_docking = true
	# The dog greets the train; the chaiwala is mid-pour as the doors line up.
	if _dog_ca != null:
		_dog_ca.play(&"act")
		_dog_timer = _dog_ca.clip_seconds(&"act") * 2.0
	if _chaiwala_ca != null:
		_chaiwala_ca.play(&"act")
		_chai_timer = _chaiwala_ca.clip_seconds(&"act")


## The train has left: the platform stops holding at z = 0 and scrolls away behind the coach.
func release_station() -> void:
	_station_docking = false


## Returns −1 (left) or +1 (right) when a roofed station platform is near enough
## to overlap the rain volume on that side, else 0. Rain must never fall under the roof.
func get_shelter_side(range_m: float) -> float:
	if not _station_active or _station_slot == null:
		return 0.0
	if absf(_station_slot.position.z) > range_m:
		return 0.0
	return signf(_station_slot.position.x)


## Adjusts rising creek water anomaly height outside the open doors.
func set_water_rise(active: bool) -> void:
	_water_target_y = -0.35 if active else -1.75


## Switches active Blender biome scroll segments with zero runtime allocations.
func set_biome(biome_id: String) -> void:
	var target: String = biome_id if BIOME_GLBS.has(biome_id) else "harbour_docks"
	_current_biome = target
	for entry: Dictionary in _segment_biome_nodes:
		for bid_var: Variant in entry.keys():
			var bid: String = str(bid_var)
			var node: Node3D = entry[bid] as Node3D
			if node != null:
				node.visible = (bid == target)


## Returns the currently active biome identifier.
func get_current_biome() -> String:
	return _current_biome


func _load_resources() -> void:
	if ResourceLoader.exists("res://assets/textures/env/tex_light_halo.png"):
		_halo_tex = load("res://assets/textures/env/tex_light_halo.png") as Texture2D
	if ResourceLoader.exists("res://assets/textures/env/tex_light_cone.png"):
		_cone_tex = load("res://assets/textures/env/tex_light_cone.png") as Texture2D
	for bid_var: Variant in BIOME_GLBS.keys():
		var bid: String = str(bid_var)
		var path: String = str(BIOME_GLBS[bid])
		if ResourceLoader.exists(path):
			_biome_scenes[bid] = load(path) as PackedScene


func _build_water() -> void:
	_water_plane = MeshInstance3D.new()
	var pm: PlaneMesh = PlaneMesh.new()
	pm.size = Vector2(96.0, 230.0)
	_water_plane.mesh = pm
	_water_plane.position = Vector3(0.0, -1.75, -20.0)
	var wm: StandardMaterial3D = StandardMaterial3D.new()
	wm.albedo_color = Color(0.02, 0.055, 0.088)
	wm.roughness = 0.14
	wm.metallic = 0.58
	_water_plane.material_override = wm
	add_child(_water_plane)


func _build_segment_pool() -> void:
	# Pre-instantiate lightweight biome variants per pooled slot so biome swaps are O(1) visibility flips
	var core_biomes: Array[String] = [
		"harbour_docks",
		"city_dense",
		"sea_front",
		"creek_bridge",
		"ghats_forest",
		"tunnel_hills",
		"midc_industrial",
		"freight_corridor",
		"half_built",
		"rural_karjat",
	]
	for i: int in range(SEGMENT_COUNT):
		var seg: Node3D = Node3D.new()
		seg.position.z = 72.0 - float(i) * SEGMENT_LEN_M
		add_child(seg)

		var map: Dictionary = {}
		for bid: String in core_biomes:
			if _biome_scenes.has(bid):
				var packed: PackedScene = _biome_scenes[bid] as PackedScene
				var inst: Node3D = packed.instantiate() as Node3D
				if inst != null:
					inst.visible = (bid == "harbour_docks")
					seg.add_child(inst)
					map[bid] = inst
		_segment_biome_nodes.append(map)

		# Cheap glowing atmospheric halo accent on alternating segments
		if i % 2 == 0:
			_add_halo_to(seg, Vector3(-5.1, 3.6, 2.0), Color(1.0, 0.62, 0.20, 0.45), 0.048)
		else:
			_add_halo_to(seg, Vector3(15.5, 16.9, 0.0), Color(1.0, 0.12, 0.10, 0.52), 0.065)

		_segments.append(seg)


func _build_station_slot() -> void:
	_station_slot = Node3D.new()
	_station_slot.visible = false
	_station_slot.position = Vector3(-4.25, 0.0, -56.0)
	add_child(_station_slot)

	# 40 m modular Blender platform: deck top flush at local y = 0.0 (coach floor level)
	for pz: float in [-15.0, -5.0, 5.0, 15.0]:
		_place_kit("res://assets/models/env/env_platform_straight_10m.glb", Vector3(0.0, -0.90, pz))
		_place_kit("res://assets/models/env/env_wall_back_10m.glb", Vector3(-2.15, 0.0, pz))
		_place_kit("res://assets/models/env/env_roof_10m.glb", Vector3(0.35, 0.0, pz))

	for pz_p: float in [-12.0, -4.0, 4.0, 12.0]:
		_place_kit("res://assets/models/env/env_pillar.glb", Vector3(-1.35, 0.0, pz_p))

	_place_kit("res://assets/models/env/env_bench.glb", Vector3(-1.15, 0.0, -6.0))
	_place_kit("res://assets/models/env/env_bench.glb", Vector3(-1.15, 0.0, 11.0))
	_place_kit("res://assets/models/env/env_stall_chai.glb", Vector3(-1.25, 0.0, 5.5))
	_place_kit("res://assets/models/env/env_stall_closed.glb", Vector3(-1.25, 0.0, -11.5))
	_place_kit("res://assets/models/env/env_atvm.glb", Vector3(-1.55, 0.0, -1.8))
	_place_kit("res://assets/models/env/env_dustbin.glb", Vector3(-1.55, 0.0, 9.2))
	_place_kit("res://assets/models/env/env_lamp_sodium.glb", Vector3(1.15, 0.0, -9.0))
	_place_kit("res://assets/models/env/env_lamp_sodium.glb", Vector3(1.15, 0.0, 9.0))

	# Real light on the platform: sodium lamps on the track side, cool tubes under the roof.
	# They live in the station slot, so they cost nothing while it is hidden (balance → render).
	for lz: float in [-9.0, 9.0]:
		_add_light_to(_station_slot, Vector3(1.6, 4.1, lz), "station_sodium")
	for lz: float in [-3.0, 13.0]:
		_add_light_to(_station_slot, Vector3(-0.6, 3.2, lz), "station_tube")

	# Add soft warm halos & fake cones under platform sodium lamps & chai stall
	_add_halo_to(_station_slot, Vector3(-0.3, 1.9, 5.5), Color(1.0, 0.62, 0.18, 0.42), 0.042)
	for lz: float in [-9.0, 9.0]:
		_add_halo_to(_station_slot, Vector3(1.95, 4.45, lz), Color(1.0, 0.68, 0.24, 0.56), 0.056)
		_add_cone_to(_station_slot, Vector3(1.95, 2.25, lz), Color(1.0, 0.64, 0.20, 0.14))

	# Iconic yellow station name board with dynamic trilingual Label3D
	_place_kit("res://assets/models/env/env_board_name.glb", Vector3(0.45, 0.0, 0.0))
	_station_name_label = Label3D.new()
	_station_name_label.text = "कुर्ला\nकुर्ला\nKURLA"
	_station_name_label.font_size = 44
	_station_name_label.modulate = Color(0.06, 0.06, 0.06)
	_station_name_label.position = Vector3(0.56, 2.26, 0.0)
	_station_name_label.shaded = true
	_station_name_label.rotation.y = PI * 0.5
	_station_slot.add_child(_station_name_label)

	# Overhead hanging LED indicator housing with dynamic dot-matrix text
	_place_kit("res://assets/models/env/env_board_indicator.glb", Vector3(0.85, 2.85, -4.5))
	_station_indicator_label = Label3D.new()
	_station_indicator_label.text = "00:34  S  CLA  13"
	_station_indicator_label.font_size = 38
	_station_indicator_label.modulate = Color(1.0, 0.34, 0.14)
	_station_indicator_label.outline_size = 4
	_station_indicator_label.outline_modulate = Color(0.55, 0.05, 0.02)
	_station_indicator_label.position = Vector3(1.02, 2.85, -4.5)
	_station_indicator_label.rotation.y = PI * 0.5
	_station_slot.add_child(_station_indicator_label)

	# Animated Chaiwala behind stall counter
	var chaiwala: Node3D = _place_kit("res://assets/models/chr/chr_chaiwala.glb", Vector3(-1.35, 0.0, 5.5))
	if chaiwala != null:
		chaiwala.rotation.y = -PI * 0.5
		_chaiwala_ca = CharacterAnimator.attach(chaiwala)
		if _chaiwala_ca != null:
			_chaiwala_ca.play(&"idle", 0.0, 0.0)

	# Animated Guardian Stray Dog waiting right beside the open doorway!
	_dog_node = _place_kit("res://assets/models/chr/chr_dog.glb", Vector3(1.05, 0.0, -6.2))
	if _dog_node != null:
		_dog_node.rotation.y = -PI * 0.35
		_dog_ca = CharacterAnimator.attach(_dog_node)
		if _dog_ca != null:
			_dog_ca.play(&"idle", 0.0, 0.0)


func _build_trackwalker() -> void:
	_trackwalker_node = _instantiate_glb("res://assets/models/chr/chr_trackwalker.glb", "Trackwalker")
	if _trackwalker_node != null:
		_trackwalker_node.position = Vector3(3.1, -1.15, -62.0)
		_trackwalker_node.visible = false
		add_child(_trackwalker_node)
		_add_halo_to(_trackwalker_node, Vector3(0.24, 0.72, -0.18), Color(1.0, 0.58, 0.18, 0.58), 0.036)
		# He walks along the cess toward +Z (the way the ground scrolls), so he faces +Z.
		_trackwalker_node.rotation.y = PI
		_trackwalker_ca = CharacterAnimator.attach(_trackwalker_node)
		if _trackwalker_ca != null:
			_trackwalker_ca.play(&"walk", 0.0, 0.0)


func _tick_trackwalker(delta: float, speed_mps: float) -> void:
	if _trackwalker_node == null:
		return
	if _station_active:
		_trackwalker_node.visible = false
		_trackwalker_active = false
		return
	if not _trackwalker_active:
		_trackwalker_timer -= delta
		if _trackwalker_timer <= 0.0 and speed_mps > 3.0:
			_trackwalker_active = true
			_trackwalker_signalled = false
			_trackwalker_signal_left = 0.0
			_trackwalker_node.visible = true
			_trackwalker_node.position = Vector3(3.05, -1.15, -58.0)
			if _trackwalker_ca != null:
				_trackwalker_ca.play(&"walk", 0.0, 0.0)
		return
	var tw_spd: float = _bal("trackwalker_speed_mps", 2.1)
	# As he comes level with the open door he stops dead and raises the lantern at you.
	if not _trackwalker_signalled and absf(_trackwalker_node.position.z) < _bal("trackwalker_signal_range_z", 9.0):
		_trackwalker_signalled = true
		if _trackwalker_ca != null:
			_trackwalker_signal_left = _trackwalker_ca.clip_seconds(&"act")
			_trackwalker_ca.play(&"act")
			_trackwalker_ca.set_speed(1.0)
	var walking: bool = _trackwalker_signal_left <= 0.0
	if not walking:
		_trackwalker_signal_left -= delta
		if _trackwalker_signal_left <= 0.0 and _trackwalker_ca != null:
			_trackwalker_ca.play(&"walk")
	elif _trackwalker_ca != null:
		_trackwalker_ca.set_speed(tw_spd / maxf(_bal("walk_anim_stride_mps", 1.1), 0.1))
	_trackwalker_node.position.z += (speed_mps + (tw_spd if walking else 0.0)) * delta
	if _trackwalker_node.position.z > 28.0:
		_trackwalker_active = false
		_trackwalker_node.visible = false
		_trackwalker_timer = _bal("trackwalker_pass_interval_s", 28.0)


## Gives the platform NPCs their own tempo and timing from the run's "entities" RNG stream.
func setup_animation(rng: RandomNumberGenerator) -> void:
	_anim_rng = rng
	if not is_node_ready():
		ready.connect(setup_animation.bind(rng), CONNECT_ONE_SHOT)
		return
	for ca: CharacterAnimator in [_dog_ca, _chaiwala_ca, _trackwalker_ca]:
		if ca != null:
			ca.randomize_tempo(rng)


## Chaiwala pours a glass every few seconds; the dog alternates idling and tail-wagging bursts.
func _tick_station_npcs(delta: float) -> void:
	if _chaiwala_ca != null:
		_chai_timer -= delta
		if _chai_timer <= 0.0:
			if _chaiwala_ca.current == &"act":
				_chaiwala_ca.play(&"idle")
				_chai_timer = _rand(_bal("chaiwala_pour_gap_min_s", 4.0), _bal("chaiwala_pour_gap_max_s", 9.0))
			else:
				_chaiwala_ca.play(&"act")
				_chai_timer = _chaiwala_ca.clip_seconds(&"act")
	if _dog_ca != null:
		_dog_timer -= delta
		if _dog_timer <= 0.0:
			if _dog_ca.current == &"act":
				_dog_ca.play(&"idle")
				_dog_timer = _rand(_bal("dog_wag_gap_min_s", 3.0), _bal("dog_wag_gap_max_s", 8.0))
			else:
				_dog_ca.play(&"act")
				_dog_timer = _dog_ca.clip_seconds(&"act") * 2.0


func _rand(a: float, b: float) -> float:
	if _anim_rng == null:
		return (a + b) * 0.5
	return _anim_rng.randf_range(a, b)


func _bal(key: String, fallback: float) -> float:
	if GameData != null and GameData.is_loaded:
		return GameData.get_balance("animation", key, fallback)
	return fallback


func _place_kit(path: String, pos: Vector3) -> Node3D:
	var n: Node3D = _instantiate_glb(path, path.get_file().get_basename())
	if n != null:
		n.position = pos
		_station_slot.add_child(n)
	return n


func _instantiate_glb(path: String, node_name: String) -> Node3D:
	if not ResourceLoader.exists(path):
		return null
	var res: Resource = load(path)
	if res is PackedScene:
		var inst: Node = (res as PackedScene).instantiate()
		if inst is Node3D:
			inst.name = node_name
			return inst as Node3D
	return null


func _add_light_to(parent: Node3D, pos: Vector3, kind: String) -> void:
	var r: Dictionary = GameData.balance.get("render", {}) as Dictionary
	var c: Array = r.get(kind + "_color", [1.0, 0.6, 0.25]) as Array
	var l: OmniLight3D = OmniLight3D.new()
	l.position = pos
	l.light_color = Color(float(c[0]), float(c[1]), float(c[2]))
	l.light_energy = float(r.get(kind + "_energy", 1.5))
	l.omni_range = float(r.get(kind + "_range", 10.0))
	l.omni_attenuation = float(r.get("station_light_attenuation", 1.0))
	l.shadow_enabled = false
	parent.add_child(l)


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


func _add_cone_to(parent: Node3D, pos: Vector3, col: Color) -> void:
	if _cone_tex == null:
		return
	var cone: MeshInstance3D = MeshInstance3D.new()
	var q: QuadMesh = QuadMesh.new()
	q.size = Vector2(3.8, 4.8)
	cone.mesh = q
	cone.position = pos
	var cm: StandardMaterial3D = StandardMaterial3D.new()
	cm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	cm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	cm.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	cm.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
	cm.cull_mode = BaseMaterial3D.CULL_DISABLED
	cm.albedo_texture = _cone_tex
	cm.albedo_color = col
	cone.material_override = cm
	parent.add_child(cone)
