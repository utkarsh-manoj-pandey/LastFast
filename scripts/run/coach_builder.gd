## The coach the player rides in: lightmapped Blender interior, moving parts, people and signs.
## Every coach of the rake is the same model re-dressed (number, passengers, belongings).
class_name CoachBuilder
extends Node3D

const HALF_L: float = 10.3
const HALF_W: float = 1.83
const DOOR_Z: Array[float] = [-6.4, 0.0, 6.4]
const TRAIN: String = "res://assets/models/train/"
const PROPS: String = "res://assets/models/props/"
const LIGHTMAP: String = "coach"
const TUBE_SHADER: String = "res://assets/shaders/shd_tube.gdshader"

var lighting: CoachLighting = CoachLighting.new()
var crowd: CoachCrowd = CoachCrowd.new()
var ends: CoachEnds = null
var npcs: CoachNpcs = CoachNpcs.new()
var signage: CoachSignage = CoachSignage.new()
var fan_pivots: Array[Node3D] = []
var fan_spin_dir: float = 1.0
var coach13_overlay: Node3D = null
var rest: RestOfTrain = RestOfTrain.new()

var _grip_mats: Array[ShaderMaterial] = []
var _grip_meshes: Array[MultiMesh] = []
var _held_nodes: Array[Node3D] = []
var _alarm: Node3D = null
var _belongings: Array[Node3D] = []
var _coach_number: int = 7
var _fullness: float = 0.8
var _coach13: bool = false
var _jolt: float = 0.0
var _fan_vel: float = 0.0
var _prev_speed: float = 0.0
var _tilt: float = 0.0
var _time: float = 0.0
var _run_seed: int = 0
var _look_target: Node3D = null


func _ready() -> void:
	var interior: Node3D = _glb(TRAIN + "trn_coach_interior.glb")
	var tube: ShaderMaterial = null
	var mats: Array[ShaderMaterial] = []
	if interior != null:
		interior.name = "Interior"
		add_child(interior)
		mats = MaterialLibrary.apply(interior, LIGHTMAP)
		var tubes: MeshInstance3D = interior.find_child("TubelightTubes", true, false) as MeshInstance3D
		if tubes != null:
			tube = ShaderMaterial.new()
			tube.shader = load(TUBE_SHADER) as Shader
			tubes.material_override = tube
	var exterior: Node3D = _glb(TRAIN + "trn_coach_exterior.glb")
	if exterior != null:
		add_child(exterior)
		MaterialLibrary.apply(exterior)
		CoachCrowd.set_layers(exterior)   # no baked light: the platform's lamps light it like they light people
	add_child(CoachColliders.build())
	_build_grips(mats)
	_build_fans()
	add_child(lighting)
	lighting.setup(mats, tube)
	ends = CoachEnds.new()
	add_child(ends)
	add_child(rest)
	rest.setup(LIGHTMAP, tube)
	add_child(signage)
	coach13_overlay = _glb(TRAIN + "trn_coach_13_overlay.glb")
	if coach13_overlay != null:
		coach13_overlay.visible = false
		add_child(coach13_overlay)
		MaterialLibrary.apply(coach13_overlay)
	_alarm = _glb(TRAIN + "trn_alarm_handle.glb")
	if _alarm != null:
		_alarm.position = Vector3(1.40, 2.16, -1.15)
		add_child(_alarm)
		MaterialLibrary.apply(_alarm)
	_build_belongings()
	add_child(crowd)
	add_child(npcs)
	_fan_vel = _b("fan_max_speed_rad_s", 9.2)


## Gives the coach its run: who rides (seeded by the run), and what stares look at.
func setup_animation(rng: RandomNumberGenerator, look_target: Node3D) -> void:
	_run_seed = rng.randi()
	_look_target = look_target
	lighting.set_rng(rng)
	crowd.setup(_run_seed, look_target)
	npcs.setup(rng, look_target)
	set_coach_number(_coach_number)


## Re-dresses this model as coach `n` of the rake. `fullness` 0..1: how busy the train still is.
func set_coach_number(n: int, fullness: float = 0.8) -> void:
	_coach_number = n
	crowd.dress(n, fullness)
	_hide_held_grips()
	_dress_belongings(n)
	npcs.dress(n, _run_seed)
	lighting.dress(n, _run_seed)
	signage.set_number(13 if _coach13 else n)
	_fullness = fullness
	rest.dress(n, int(_t("rake_coaches", 12.0)), _coach13)
	if _coach13:
		crowd.set_all_visible(false)


func coach_number() -> int:
	return _coach_number


## True when the alarm chain hangs right in front of the player and they look up at it.
func alarm_in_reach(pos: Vector3, pitch: float, reach: float) -> bool:
	if _alarm == null or pitch < 0.12:
		return false
	return Vector2(_alarm.position.x - pos.x, _alarm.position.z - pos.z).length() < reach


## A rail-joint knock: grips swing, bodies rock.
func add_rail_jolt(strength: float = 1.0) -> void:
	_jolt = minf(1.8, _jolt + strength)


func tick(delta: float, speed_mps: float, reduce_flicker: bool, player_pos: Vector3, stare: bool, outside: float = 1.0) -> void:
	_time += delta
	var accel: float = clampf((speed_mps - _prev_speed) / maxf(delta, 0.0001), -4.0, 4.0)
	_prev_speed = speed_mps
	_jolt = maxf(0.0, _jolt - _b("jolt_decay_per_s", 4.8) * delta)
	_fan_vel = move_toward(_fan_vel, _b("fan_max_speed_rad_s", 9.2) * fan_spin_dir * (1.0 if lighting.enabled else 0.25), _b("fan_accel_rad_s2", 3.2) * delta)
	for f: Node3D in fan_pivots:
		f.rotate_y(_fan_vel * delta)
	var gain: float = _b("strap_accel_tilt_gain", 0.055)
	_tilt = lerpf(_tilt, clampf(accel * gain, -0.26, 0.26), delta * 5.0)
	var amp: float = _b("strap_sway_max_rad", 0.14) * clampf(speed_mps / 22.0, 0.03, 1.0) + _jolt * 0.05
	for m: ShaderMaterial in _grip_mats:
		m.set_shader_parameter("sway", Vector2(amp, _tilt))
	if _alarm != null:
		_alarm.rotation = Vector3(_tilt * 0.7, 0.0, sin(_time * 2.1) * amp * 0.6)
	lighting.tick(delta, speed_mps, reduce_flicker, outside)
	crowd.tick(delta, accel, _jolt, stare)
	_tick_rest(player_pos)
	npcs.tick(delta, player_pos)


## Shows as much of the train as can be seen from `player`, and who sits in the coach beyond the
## nearer connecting door: the same people you meet when you walk through it.
func _tick_rest(player: Vector3) -> void:
	var outside: bool = absf(player.x) > CoachLayout.num("inner_x") - _t("rest_lean_m", 0.55)
	rest.tick(outside, player.z)
	var next: int = _coach_number + (-1 if player.z < 0.0 else 1)
	var near: bool = outside or absf(player.z) > _t("beyond_from_z", 3.0)
	if _coach13 or not near or next < 1 or next > int(_t("rake_coaches", 12.0)):
		crowd.clear_beyond()
	else:
		crowd.show_beyond(next, _fullness, float(next - _coach_number) * CoachLayout.pitch())


static func _t(key: String, fallback: float) -> float:
	return GameData.get_balance("train", key, fallback)


## Writes this run's rules on the sheet taped beside the No Smoking plate.
func set_rules_text(rules: Array[Dictionary]) -> void:
	signage.set_rules(rules)


## Visual side of an anomaly (cheap swaps only, specs §9.2).
func apply_anomaly(anom_def: Dictionary, active: bool) -> void:
	match str(anom_def.get("id", "")):
		"anom_fan_reverse":
			fan_spin_dir = -1.0 if active else 1.0
		"anom_fan_stop_all":
			fan_spin_dir = 0.0 if active else 1.0
		"anom_coach_number_13":
			signage.set_number(13 if active else _coach_number)
		"anom_lights_flicker_heavy":
			lighting.flicker = 0.85 if active else 0.0
		"anom_lights_blackout":
			lighting.enabled = not active
		"anom_lights_red":
			lighting.coach13 = active or _coach13
			npcs.show_darwaza(active or _coach13)
		"anom_passenger_extra":
			npcs.show_extra(active, crowd.taken)
		"anom_passenger_missing":
			crowd.set_one_missing(active)
		"anom_poster_name":
			signage.set_missing_poster_is_you(active)
		"anom_route_sticker_wrong":
			signage.set_route_wrong(active)


## Coach 13: red battens, chained rear door, nobody but the TC and whoever stands in the door.
func set_coach13_mode(on: bool) -> void:
	_coach13 = on
	fan_spin_dir = 0.0 if on else 1.0
	lighting.coach13 = on
	if coach13_overlay != null:
		coach13_overlay.visible = on
	crowd.set_all_visible(not on)
	npcs.set_coach13(on)
	signage.set_number(13 if on else _coach_number)
	rest.dress(_coach_number, int(_t("rake_coaches", 12.0)), on)


func _build_grips(mats: Array[ShaderMaterial]) -> void:
	var src: Node3D = _glb(TRAIN + "trn_grab_strap.glb")
	if src == null:
		return
	var pts: Array = CoachLayout.doc().get("grips", []) as Array
	for n: Node in src.find_children("*", "MeshInstance3D", true, false):
		var mi: MeshInstance3D = n as MeshInstance3D
		var id: String = mi.mesh.surface_get_material(0).resource_name
		var mat: ShaderMaterial = MaterialLibrary.get_material(StringName(id), LIGHTMAP).duplicate() as ShaderMaterial
		mat.set_shader_parameter("use_lightmap", 0.0)
		var fc: Array = (GameData.balance.get("render", {}) as Dictionary).get("grip_fill", [0.3, 0.3, 0.3]) as Array
		mat.set_shader_parameter("fill", Vector3(float(fc[0]), float(fc[1]), float(fc[2])))
		var mm: MultiMesh = MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.mesh = mi.mesh
		mm.instance_count = pts.size()
		for i: int in range(pts.size()):
			mm.set_instance_transform(i, _grip_xf(i))
		var mmi: MultiMeshInstance3D = MultiMeshInstance3D.new()
		mmi.multimesh = mm
		mmi.material_override = mat
		add_child(mmi)
		mats.append(mat)
		_grip_mats.append(mat)
		_grip_meshes.append(mm)
	src.free()


func _grip_xf(i: int) -> Transform3D:
	var g: Array = (CoachLayout.doc()["grips"] as Array)[i] as Array
	return Transform3D(Basis.IDENTITY, Vector3(float(g[0]), CoachLayout.num("rail_y"), float(g[1])))


## A grip in someone's fist must not swing: the swinging copy is hidden and a still one stands in.
func _hide_held_grips() -> void:
	for n: Node3D in _held_nodes:
		n.queue_free()
	_held_nodes.clear()
	for mm: MultiMesh in _grip_meshes:
		for i: int in range(mm.instance_count):
			mm.set_instance_transform(i, _grip_xf(i))
	for i: int in crowd.held_grips():
		for mm: MultiMesh in _grip_meshes:
			mm.set_instance_transform(i, Transform3D(Basis.from_scale(Vector3.ONE * 0.0001), Vector3(0.0, -5.0, 0.0)))
		var still: Node3D = _glb(TRAIN + "trn_grab_strap.glb")
		if still != null:
			still.transform = _grip_xf(i)
			add_child(still)
			MaterialLibrary.apply(still)
			CoachCrowd.set_layers(still)
			_held_nodes.append(still)


func _build_fans() -> void:
	for f: Variant in CoachLayout.doc().get("fans", []) as Array:
		var rotor: Node3D = _glb(TRAIN + "trn_ceiling_fan.glb")
		if rotor == null:
			return
		rotor.position = CoachLayout.vec(f)
		rotor.rotation.y = float(fan_pivots.size()) * 0.7
		add_child(rotor)
		MaterialLibrary.apply(rotor)
		CoachCrowd.set_layers(rotor)
		fan_pivots.append(rotor)


## Things people leave on seats and racks; which ones, and where, depends on the coach.
func _build_belongings() -> void:
	for id: String in ["prop_backpack", "prop_umbrella", "prop_newspaper", "prop_tiffin_box"]:
		var n: Node3D = _glb(PROPS + id + ".glb")
		if n != null:
			add_child(n)
			CoachCrowd.set_layers(n)
			_belongings.append(n)


func _dress_belongings(n: int) -> void:
	var rng: RandomNumberGenerator = RandomNumberGenerator.new()
	rng.seed = ("%d:things:%d" % [_run_seed, n]).hash()
	var seats: Array = CoachLayout.seats()
	for node: Node3D in _belongings:
		var s: int = rng.randi_range(0, seats.size() - 1)
		node.visible = not crowd.taken.has(s) and rng.randf() < 0.7
		if node.visible:
			var p: Vector3 = CoachLayout.vec((seats[s] as Dictionary)["p"])
			node.position = Vector3(p.x, CoachLayout.num("seat_h") + 0.01, p.z)
			node.rotation.y = rng.randf_range(-0.6, 0.6)


static func _glb(path: String) -> Node3D:
	return (load(path) as PackedScene).instantiate() as Node3D if ResourceLoader.exists(path) else null


static func _b(key: String, fallback: float) -> float:
	return GameData.get_balance("animation", key, fallback) if GameData.is_loaded else fallback
