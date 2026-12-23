## People who are not ordinary commuters: the night constable on his round, the ticket checker,
## the Sleeper who was not there before, and the Darwaza Wala. All of them are solid.
class_name CoachNpcs
extends Node3D

## The checker has reached the player and holds out a hand.
signal ticket_demanded(faceless: bool)
## He has turned away and gone.
signal checker_left()
signal constable_spoke()

enum Check { NONE, COMING, WAITING, LEAVING }

const CHR: String = "res://assets/models/chr/"
const CONSTABLE_ID: String = "ent_constable"
const TC_ID: String = "ent_tc"

class Walker:
	extends RefCounted
	var root: Node3D = null
	var ca: CharacterAnimator = null
	var body: StaticBody3D = null
	var walk: AisleWalker = AisleWalker.new()

	func show(v: bool) -> void:
		if root == null:
			return
		root.visible = v
		if body != null:
			body.process_mode = Node.PROCESS_MODE_INHERIT if v else Node.PROCESS_MODE_DISABLED

	func active() -> bool:
		return root != null and root.visible

var check: Check = Check.NONE
var checker_faceless: bool = false

var _constable: Walker = Walker.new()
var _tc: Walker = Walker.new()
var _tc_blank: Walker = Walker.new()
var _darwaza: Node3D = null
var _darwaza_ca: CharacterAnimator = null
var _extra: Node3D = null
var _extra_ca: CharacterAnimator = null
var _look_target: Node3D = null
var _coach13: bool = false
var _leave_s: float = 0.0


func setup(rng: RandomNumberGenerator, look_target: Node3D) -> void:
	_look_target = look_target
	_load_walker(_constable, "chr_constable.glb", CONSTABLE_ID, rng)
	_load_walker(_tc, "chr_tc.glb", TC_ID, rng)
	_load_walker(_tc_blank, "chr_tc_faceless.glb", TC_ID, rng)
	_darwaza = _load("chr_darwaza_wala.glb")
	if _darwaza != null:
		_darwaza.add_child(CoachCrowd.make_body())
		_darwaza_ca = CharacterAnimator.attach(_darwaza)
		show_darwaza(false)
	_extra = _load("chr_sleeper.glb")
	if _extra != null:
		_extra_ca = CharacterAnimator.attach(_extra)
		_extra.visible = false


## Decides who is on duty in coach `n` (same answer whenever you come back to it).
func dress(n: int, run_seed: int) -> void:
	var r: RandomNumberGenerator = RandomNumberGenerator.new()
	r.seed = ("%d:duty:%d" % [run_seed, n]).hash()
	_constable.show(not _coach13 and r.randf() < _b("constable_chance", 0.35))
	_constable.walk.reset(r.randf_range(-6.0, 6.0), 1.0 if r.randf() < 0.5 else -1.0)
	_tc.show(false)
	_tc_blank.show(false)
	check = Check.NONE
	if _extra != null:
		_extra.visible = false


func set_coach13(on: bool) -> void:
	_coach13 = on
	_constable.show(false)
	_tc.show(false)
	check = Check.NONE
	_tc_blank.show(on)
	if on:
		_tc_blank.walk.reset(-5.5, 1.0)
	show_darwaza(on)


func show_darwaza(on: bool) -> void:
	if _darwaza == null:
		return
	_darwaza.visible = on
	_darwaza.process_mode = Node.PROCESS_MODE_INHERIT if on else Node.PROCESS_MODE_DISABLED
	_darwaza.position = Vector3(-1.38, 0.0, -6.75)
	_darwaza.rotation.y = -PI * 0.5
	if on and _darwaza_ca != null:
		_darwaza_ca.rebase()
		_darwaza_ca.play(&"act")


## One passenger too many, in a seat nobody has.
func show_extra(on: bool, taken: Dictionary) -> void:
	if _extra == null:
		return
	_extra.visible = on
	if not on:
		return
	var seats: Array = CoachLayout.seats()
	for i: int in range(seats.size()):
		var s: Dictionary = seats[(i * 37 + 11) % seats.size()] as Dictionary
		if int(s["slot"]) == 2 and not taken.has((i * 37 + 11) % seats.size()):
			_extra.position = CoachLayout.vec(s["p"])
			_extra.rotation.y = float(s["yaw"])
			break
	if _extra_ca != null:
		_extra_ca.rebase()
		_extra_ca.play(&"doze", 0.5, 0.0)


## Sends the ticket checker in from the end further from the player.
func start_check(player_z: float, faceless: bool) -> bool:
	var w: Walker = _tc_blank if faceless and _tc_blank.root != null else _tc
	if w.root == null or check != Check.NONE or _coach13:
		return false
	checker_faceless = faceless
	check = Check.COMING
	_constable.show(false)
	var from: float = 9.4 if player_z < 0.0 else -9.4
	w.walk.reset(from, -signf(from))
	w.show(true)
	_pose(w)
	return true


## The ticket was shown, refused, or the player left: he moves on.
func end_check() -> void:
	if check == Check.WAITING or check == Check.COMING:
		check = Check.LEAVING
		_leave_s = 0.0


func constable_near(pos: Vector3, reach: float) -> bool:
	return _constable.active() and absf(_constable.root.position.z - pos.z) < reach and absf(pos.x) < 1.2


func tick(delta: float, player: Vector3) -> void:
	var in_aisle: bool = absf(player.x) < 0.62 and absf(player.z) < 10.2
	var stride: float = _b("walk_anim_stride_mps", 1.1)
	if _constable.active():
		if _constable.walk.tick(delta, player.z, absf(player.x) < 1.2, in_aisle) and _constable.walk.state in [AisleWalker.State.ENGAGE, AisleWalker.State.WAIT]:
			constable_spoke.emit()
			Events.entity_state_changed.emit(CONSTABLE_ID, &"speak")
		_pose(_constable)
		_clip(_constable, stride)
	if _coach13 and _tc_blank.active():
		if _tc_blank.walk.tick(delta, player.z, true, in_aisle):
			Events.entity_state_changed.emit(TC_ID, &"check" if _tc_blank.walk.state == AisleWalker.State.ENGAGE else &"patrol")
		_pose(_tc_blank)
		_clip(_tc_blank, stride)
	elif check != Check.NONE:
		_tick_check(delta, player, stride)


func _tick_check(delta: float, player: Vector3, stride: float) -> void:
	var w: Walker = _tc_blank if _tc_blank.active() else _tc
	var a: AisleWalker = w.walk
	var gap: float = player.z - a.z
	match check:
		Check.COMING:
			a.dir = signf(gap)
			a.z += a.dir * a.speed_mps * delta
			a.yaw = rotate_toward(a.yaw, PI if a.dir > 0.0 else 0.0, a.turn_rate_rad_s * delta)
			w.ca.play(&"walk")
			w.ca.set_speed(a.speed_mps / stride)
			if absf(gap) < _b("tc_stop_gap_m", 1.15):
				check = Check.WAITING
				ticket_demanded.emit(checker_faceless)
		Check.WAITING:
			# Turns to face the player's seat, hand out.
			var want: float = atan2(-(player.x - w.root.position.x), -(player.z - a.z))
			a.yaw = rotate_toward(a.yaw, want, a.turn_rate_rad_s * delta)
			w.ca.play(&"act")
			w.ca.set_speed(1.0)
		Check.LEAVING:
			var away: float = -1.0 if gap > 0.0 else 1.0
			_leave_s += delta
			a.z = clampf(a.z + away * a.speed_mps * delta, -9.5, 9.5)
			a.yaw = rotate_toward(a.yaw, PI if away > 0.0 else 0.0, a.turn_rate_rad_s * delta)
			w.ca.play(&"walk")
			if absf(a.z) >= 9.45 or _leave_s > 14.0:
				w.show(false)
				check = Check.NONE
				checker_left.emit()
	_pose(w)


func _pose(w: Walker) -> void:
	w.root.position.z = w.walk.z
	w.root.rotation.y = w.walk.yaw


func _clip(w: Walker, stride: float) -> void:
	match w.walk.state:
		AisleWalker.State.WALK:
			w.ca.play(&"walk")
			w.ca.set_speed(w.walk.speed_mps / maxf(stride, 0.1))
		AisleWalker.State.ENGAGE:
			w.ca.play(&"act")
			w.ca.set_speed(1.0)
		_:
			w.ca.play(&"idle")
			w.ca.set_speed(1.0)


func _load_walker(w: Walker, file: String, entity_id: String, rng: RandomNumberGenerator) -> void:
	w.root = _load(file)
	if w.root == null:
		return
	w.body = CoachCrowd.make_body()
	w.root.add_child(w.body)
	w.ca = CharacterAnimator.attach(w.root)
	w.ca.randomize_tempo(rng)
	w.walk.setup(rng, _speed(entity_id), -_b("walker_range_z", 8.8), _b("walker_range_z", 8.8), 0.0, 1.0)
	w.walk.pause_every_m = _b("tc_pause_every_m", 6.0)
	w.walk.pause_min_s = _b("tc_pause_min_s", 1.5)
	w.walk.pause_max_s = _b("tc_pause_max_s", 3.5)
	w.walk.engage_range_m = _b("walker_engage_range_m", 1.5)
	w.walk.engage_s = _b("walker_engage_s", 3.0)
	w.walk.engage_cooldown_s = _b("walker_engage_cooldown_s", 40.0)
	w.walk.turn_rate_rad_s = _b("npc_turn_rate_rad_s", 3.2)
	w.show(false)


func _load(file: String) -> Node3D:
	if not ResourceLoader.exists(CHR + file):
		return null
	var n: Node3D = (load(CHR + file) as PackedScene).instantiate() as Node3D
	add_child(n)
	CoachCrowd.set_layers(n)
	return n


static func _speed(entity_id: String) -> float:
	for e_var: Variant in GameData.entities:
		var e: Dictionary = e_var as Dictionary
		if str(e.get("id", "")) == entity_id:
			return float((e.get("speed_mps", {}) as Dictionary).get("walk", 1.0))
	return 1.0


static func _b(key: String, fallback: float) -> float:
	return GameData.get_balance("animation", key, fallback) if GameData.is_loaded else fallback
