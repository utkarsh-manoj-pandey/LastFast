## Everything outside the coach that moves: the land (SceneryBelt), the platform (StationSlot), the
## flood of the creek anomaly and the old trackwalker with his lantern.
class_name WorldScroller
extends Node3D

const TRACK_BED_Y: float = -1.36
const TRACKWALKER_X: float = 3.05
const WATER_LOW_Y: float = -2.6
const WATER_HIGH_Y: float = -0.35

## The platform kit; `station.side` tells which side it is on.
var station: StationSlot = StationSlot.new()
var platform_side: float:
	get:
		return station.side

var _belt: SceneryBelt = null
var _biome: String = "harbour_docks"
var _water_plane: MeshInstance3D = null
var _water_target_y: float = WATER_LOW_Y
var _trackwalker_node: Node3D = null
var _trackwalker_ca: CharacterAnimator = null
var _trackwalker_timer: float = 12.0
var _trackwalker_active: bool = false
var _trackwalker_signal_left: float = 0.0
var _trackwalker_signalled: bool = false


func _ready() -> void:
	_belt = SceneryBelt.new()
	add_child(_belt)
	_build_water()
	add_child(station)
	_build_trackwalker()


## Loads the land of every biome the route crosses.
func prepare(biomes: PackedStringArray) -> void:
	_belt.prepare(biomes)


## Moves the world `speed_mps * delta` past the train, which itself never leaves the origin.
func tick(delta: float, speed_mps: float) -> void:
	var move_z: float = speed_mps * delta
	_belt.tick(delta, move_z)
	station.tick(delta, move_z)
	_water_plane.position.y = lerpf(_water_plane.position.y, _water_target_y, minf(1.0, delta * 1.4))
	_water_plane.visible = _water_plane.position.y > WATER_LOW_Y + 0.05
	_tick_trackwalker(delta, speed_mps)


## Brings the next station in on the platform side, `distance_m` ahead (the train's stopping mark).
## `avoid`: commuters who sit in the coach and so cannot wait on a bench.
func spawn_station(station_code: String, door_side: StringName, clock_min: int, distance_m: float = 56.0, avoid: PackedStringArray = PackedStringArray()) -> void:
	station.arrive(station_code, door_side, clock_min, distance_m, avoid)


## The train has left: the platform scrolls away behind the coach.
func release_station() -> void:
	station.release()


## Returns −1 (left) or +1 (right) when a roofed station platform is near enough
## to overlap the rain volume on that side, else 0. Rain must never fall under the roof.
func get_shelter_side(range_m: float) -> float:
	return station.side if station.active and absf(station.position.z) <= range_m else 0.0


## Adjusts rising creek water anomaly height outside the open doors.
func set_water_rise(active: bool) -> void:
	_water_target_y = WATER_HIGH_Y if active else WATER_LOW_Y


## Changes the land. `at_once` replaces everything in view; otherwise it arrives from the front.
func set_biome(biome_id: String, at_once: bool = false) -> void:
	_biome = biome_id
	_belt.set_biome(biome_id, at_once)


## Returns the currently active biome identifier.
func get_current_biome() -> String:
	return _biome


## 1 = the coach is lit and throws its windows on the ground outside, 0 = blackout.
func set_train_light(gain: float) -> void:
	_belt.set_train_light(gain)


func _build_water() -> void:
	_water_plane = MeshInstance3D.new()
	var pm: PlaneMesh = PlaneMesh.new()
	pm.size = Vector2(96.0, 210.0)
	_water_plane.mesh = pm
	_water_plane.position = Vector3(0.0, WATER_LOW_Y, -20.0)
	_water_plane.visible = false
	_water_plane.material_override = MaterialLibrary.scenery_material("m_water")
	add_child(_water_plane)


func _build_trackwalker() -> void:
	_trackwalker_node = _instantiate_glb("res://assets/models/chr/chr_trackwalker.glb", "Trackwalker")
	if _trackwalker_node != null:
		_trackwalker_node.position = Vector3(TRACKWALKER_X, TRACK_BED_Y, -62.0)
		_trackwalker_node.visible = false
		add_child(_trackwalker_node)
		Glow.halo(_trackwalker_node, Vector3(0.24, 0.72, -0.18), Color(1.0, 0.58, 0.18, 0.58), 0.036)
		# He walks along the cess toward +Z (the way the ground scrolls), so he faces +Z.
		_trackwalker_node.rotation.y = PI
		_trackwalker_ca = CharacterAnimator.attach(_trackwalker_node)
		if _trackwalker_ca != null:
			_trackwalker_ca.play(&"walk", 0.0, 0.0)


func _tick_trackwalker(delta: float, speed_mps: float) -> void:
	if _trackwalker_node == null:
		return
	if station.active:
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
			_trackwalker_node.position = Vector3(TRACKWALKER_X, TRACK_BED_Y, -58.0)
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
	if not is_node_ready():
		ready.connect(setup_animation.bind(rng), CONNECT_ONE_SHOT)
		return
	station.setup(rng)
	if _trackwalker_ca != null:
		_trackwalker_ca.randomize_tempo(rng)


func _bal(key: String, fallback: float) -> float:
	if GameData != null and GameData.is_loaded:
		return GameData.get_balance("animation", key, fallback)
	return fallback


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
