## Builds the Mumbai local coach from Blender GLB assets with real skeletal & physics animations.
class_name CoachBuilder
extends Node3D

const LENGTH_M: float = 20.6
const WIDTH_M: float = 3.66
const HEIGHT_M: float = 2.52
const HALF_L: float = LENGTH_M * 0.5
const HALF_W: float = WIDTH_M * 0.5

const DOOR_Z: Array[float] = [-6.4, 0.0, 6.4]
const DOOR_WIDTH: float = 1.85
const FAN_Z: Array[float] = [-7.2, -2.4, 2.4, 7.2]
const LIGHT_Z: Array[float] = [-8.0, -4.0, 0.0, 4.0, 8.0]

const PATH_INTERIOR: String = "res://assets/models/train/trn_coach_interior.glb"
const PATH_EXTERIOR: String = "res://assets/models/train/trn_coach_exterior.glb"
const PATH_COACH13: String = "res://assets/models/train/trn_coach_13_overlay.glb"
const PATH_FAN: String = "res://assets/models/train/trn_ceiling_fan.glb"
const PATH_STRAP: String = "res://assets/models/train/trn_grab_strap.glb"
const PATH_END_DOOR: String = "res://assets/models/train/trn_door_end.glb"
## Connecting-door opening width (twin of tools/blender/build_coach.py END_DOOR_W).
const END_DOOR_W: float = 0.92

var fan_pivots: Array[Node3D] = []
var fan_spin_dir: float = 1.0
var tubelight_mats: Array[StandardMaterial3D] = []
var tubelight_halos: Array[Sprite3D] = []
var tubelight_cones: Array[MeshInstance3D] = []
## One OmniLight per lit bay; count follows the preset's max_lights (specs §9.2).
var coach_lights: Array[OmniLight3D] = []
var door_light: OmniLight3D = null
var coach_number_labels: Array[Label3D] = []
var route_sticker_label: Label3D = null
var ad_poster_label: Label3D = null
var rules_wall_label: Label3D = null
var coach13_door_mat: StandardMaterial3D = null
var coach13_overlay: Node3D = null
var passengers: Array[Node3D] = []
var extra_passenger: Node3D = null
var tc_entity: Node3D = null
var darwaza_entity: Node3D = null
var hawker_entity: Node3D = null
var strap_pivots: Array[Node3D] = []
## Connecting doors: index 0 = front (−Z), 1 = rear (+Z). Each plays the Blender `open` clip.
var end_door_players: Array[AnimationPlayer] = [null, null]
var _end_door_open: Array[bool] = [false, false]
var _coach_number: int = 7

## Background commuters: [glb, position, yaw, resting clip, variations]. The resting clip is
## what they mostly do; IdleVariety occasionally swaps in a variation (tools/blender/lf_anim.py).
## Characters face −Z at yaw 0. The standing commuter's right hand is under the x = 0.72 rail.
const SEATS: Array = [
	["res://assets/models/chr/chr_passenger_a.glb", Vector3(-1.36, 0.0, -3.2), -PI * 0.5, &"sit_phone",
		[&"sit_call", &"sit_look_window", &"sit_yawn"]],
	["res://assets/models/chr/chr_passenger_b.glb", Vector3(1.36, 0.0, 2.9), PI * 0.5, &"sit",
		[&"sit_read", &"sit_look_window", &"sit_yawn", &"sit_call"]],
	["res://assets/models/chr/chr_passenger_sleeper.glb", Vector3(-1.36, 0.0, 8.2), -PI * 0.5, &"doze",
		[&"sit_yawn"]],
	["res://assets/models/chr/chr_passenger_standing.glb", Vector3(0.5, 0.0, -0.9), 0.0, &"stand_strap",
		[&"stand_phone", &"idle"]],
]
const HAWKER_ID: String = "ent_hawker"
const TC_ID: String = "ent_tc"

var _passenger_cas: Array[CharacterAnimator] = []
var _passenger_clips: Array[StringName] = []
var _passenger_variety: Array[IdleVariety] = []
var _extra_ca: CharacterAnimator = null
var _tc_ca: CharacterAnimator = null
var _darwaza_ca: CharacterAnimator = null
var _hawker_ca: CharacterAnimator = null
var _tc_walker: AisleWalker = AisleWalker.new()
var _hawker_walker: AisleWalker = AisleWalker.new()
var _lurch: float = 0.0
var _anim_rng: RandomNumberGenerator = null
var _look_target: Node3D = null
var _anim_setup_pending: bool = false

var _flicker_rate: float = 0.35
var _lights_enabled: bool = true
var _coach13_mode: bool = false
var _stare_active: bool = false
var _time: float = 0.0
var _fan_vel: float = 0.0
var _prev_speed_mps: float = 0.0
var _accel_tilt: float = 0.0
var _jolt_energy: float = 0.0
var _halo_tex: Texture2D = null
var _cone_tex: Texture2D = null
var _tube_mesh_mat: StandardMaterial3D = null
var _dark_mat: StandardMaterial3D = null
var _chain_handle: Node3D = null
var _r: Dictionary = {} # balance.json → render


func _ready() -> void:
	var r: Variant = GameData.balance.get("render", {})
	_r = r if r is Dictionary else {}
	_load_fx_textures()
	_build_coach_models()
	_build_lights_and_halos()
	_build_signage()
	_build_story_props()
	_build_animated_passengers_and_entities()
	_fan_vel = _get_anim_bal("fan_max_speed_rad_s", 9.2)
	_apply_animation_setup()


## Triggers a physical rail-joint jolt impulse driving strap and chain sway.
func add_rail_jolt(strength: float = 1.0) -> void:
	_jolt_energy = minf(1.8, _jolt_energy + strength)


## Updates spinning fans, swaying straps, flickering tubelights, and rigged character animations.
func tick(delta: float, speed_mps: float, reduce_flicker: bool, player_pos: Vector3, passengers_stare: bool) -> void:
	_time += delta
	var safe_dt: float = maxf(delta, 0.0001)
	var accel_mps2: float = clampf((speed_mps - _prev_speed_mps) / safe_dt, -4.0, 4.0)
	_prev_speed_mps = speed_mps

	# Smooth coast-down / spin-reversal inertia for caged ceiling fans
	var max_fan: float = _get_anim_bal("fan_max_speed_rad_s", 9.2)
	var fan_acc: float = _get_anim_bal("fan_accel_rad_s2", 3.2)
	var target_fan_vel: float = max_fan * fan_spin_dir
	_fan_vel = move_toward(_fan_vel, target_fan_vel, fan_acc * delta)
	for fan: Node3D in fan_pivots:
		fan.rotate_y(_fan_vel * delta)

	# Physical hanging grab-strap pendulum sway (speed + accel/brake pitch + rail jolts)
	var jolt_decay: float = _get_anim_bal("jolt_decay_per_s", 4.8)
	_jolt_energy = maxf(0.0, _jolt_energy - jolt_decay * delta)
	var sway_max: float = _get_anim_bal("strap_sway_max_rad", 0.14)
	var sway_freq: float = _get_anim_bal("strap_sway_freq", 2.9)
	var tilt_gain: float = _get_anim_bal("strap_accel_tilt_gain", 0.055)
	_accel_tilt = lerpf(_accel_tilt, clampf(-accel_mps2 * tilt_gain, -0.26, 0.26), delta * 6.0)
	var speed_n: float = clampf(speed_mps / 22.0, 0.08, 1.0)
	var sway_amp: float = sway_max * speed_n + _jolt_energy * 0.08
	for i: int in range(strap_pivots.size()):
		var p: Node3D = strap_pivots[i]
		p.rotation.z = sin(_time * sway_freq + float(i) * 0.85) * sway_amp
		p.rotation.x = _accel_tilt + cos(_time * (sway_freq * 0.63) + float(i) * 0.45) * (_jolt_energy * 0.04)

	if _chain_handle != null:
		_chain_handle.rotation.z = sin(_time * 2.1) * (0.02 + sway_amp * 0.45)

	# Flickering fluorescent tubelights & Coach 13 crimson emergency mode
	var flick: float = 1.0
	if _lights_enabled and not reduce_flicker:
		var wave: float = sin(_time * (14.0 * _flicker_rate)) * sin(_time * (29.0 * _flicker_rate + 1.2))
		if wave > 0.72:
			flick = 0.34
		elif wave < -0.84:
			flick = 0.60

	var light_col: Color = _rc("coach13_light_color") if _coach13_mode else _rc("coach_light_color")
	var base_energy: float = _rf("coach13_light_energy") if _coach13_mode else _rf("coach_light_energy")
	var per_light: float = base_energy * sqrt(float(LIGHT_Z.size()) / float(maxi(1, coach_lights.size())))
	for i: int in range(coach_lights.size()):
		var l: OmniLight3D = coach_lights[i]
		l.light_color = light_col
		# Each tube flickers on its own phase, so the coach never pulses as one block.
		var own: float = flick if i % 2 == 0 else lerpf(1.0, flick, 0.35)
		l.light_energy = 0.0 if not _lights_enabled else per_light * own
	if door_light != null:
		door_light.light_color = light_col if _coach13_mode else _rc("door_light_color")
		door_light.light_energy = 0.0 if not _lights_enabled else _rf("door_light_energy") * (flick if _coach13_mode else 1.0)

	var em_col: Color = _rc("coach13_light_color") if _coach13_mode else _rc("tube_emission_color")
	var tube_e: float = _rf("tube_emission_energy")
	if _tube_mesh_mat != null:
		_tube_mesh_mat.emission_enabled = _lights_enabled
		_tube_mesh_mat.emission = em_col
		_tube_mesh_mat.emission_energy_multiplier = 0.0 if not _lights_enabled else (tube_e * flick)
	for m: StandardMaterial3D in tubelight_mats:
		m.emission_energy_multiplier = 0.0 if not _lights_enabled else (tube_e * 0.75 * flick)
		m.emission = em_col
	var halo_a: float = _rf("halo_alpha")
	for h: Sprite3D in tubelight_halos:
		h.visible = _lights_enabled
		h.modulate = Color(em_col.r, em_col.g, em_col.b, halo_a * flick)
	var cone_a: float = _rf("cone_alpha")
	for c: MeshInstance3D in tubelight_cones:
		c.visible = _lights_enabled and cone_a > 0.0
		var cm: StandardMaterial3D = c.material_override as StandardMaterial3D
		if cm != null:
			cm.albedo_color = Color(em_col.r, em_col.g, em_col.b, cone_a * flick)

	_tick_passengers(delta, accel_mps2, passengers_stare)
	_tick_aisle_npcs(delta, player_pos)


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


## Slides a connecting door open or shut (the Blender `open` clip, played backwards to close).
## Returns the clip length in seconds, or 0.0 when nothing had to move.
func set_end_door(front: bool, open: bool) -> float:
	var i: int = 0 if front else 1
	var ap: AnimationPlayer = end_door_players[i]
	if ap == null or not ap.has_animation(&"open") or _end_door_open[i] == open:
		return 0.0
	_end_door_open[i] = open
	if open:
		ap.play(&"open")
	else:
		ap.play_backwards(&"open")
	return ap.get_animation(&"open").length


## Snaps both connecting doors shut without animating (used when the player arrives in a new coach).
func reset_end_doors() -> void:
	snap_end_door(true, false)
	snap_end_door(false, false)


## Puts one connecting door fully open or shut at once, without playing the slide.
func snap_end_door(front: bool, open: bool) -> void:
	var i: int = 0 if front else 1
	var ap: AnimationPlayer = end_door_players[i]
	_end_door_open[i] = open
	if ap == null or not ap.has_animation(&"open"):
		return
	ap.play(&"open")
	ap.seek(ap.get_animation(&"open").length if open else 0.0, true)
	ap.pause()


## Re-dresses the coach as coach `n` of the rake: number plates, and the commuters sit
## mirrored in even coaches, so walking through a connecting door lands in a different-looking coach.
func set_coach_number(n: int) -> void:
	_coach_number = n
	if not _coach13_mode:
		for lbl: Label3D in coach_number_labels:
			lbl.text = "%02d" % n
	var mirrored: bool = n % 2 == 0
	for i: int in range(mini(passengers.size(), SEATS.size())):
		var cfg: Array = SEATS[i] as Array
		var base: Vector3 = cfg[1] as Vector3
		var yaw: float = float(cfg[2])
		passengers[i].position = Vector3(-base.x, base.y, -base.z) if mirrored else base
		passengers[i].rotation.y = yaw + PI if mirrored else yaw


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
				lbl.text = "13" if active else "%02d" % _coach_number
		"anom_lights_flicker_heavy":
			_flicker_rate = 3.4 if active else 0.35
		"anom_lights_blackout":
			_lights_enabled = not active
		"anom_lights_red":
			_coach13_mode = active
			if darwaza_entity != null:
				darwaza_entity.visible = active
				if _darwaza_ca != null:
					_darwaza_ca.play(&"act" if active else &"idle")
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


## Toggles Coach 13 red emergency visual state, chained overlay, and patrolling TC silhouette.
func set_coach13_mode(enabled: bool) -> void:
	_coach13_mode = enabled
	fan_spin_dir = 0.0 if enabled else 1.0
	if coach13_overlay != null:
		coach13_overlay.visible = enabled
	if tc_entity != null:
		tc_entity.visible = enabled
		_tc_walker.reset(-5.5, 1.0)
		tc_entity.position.z = _tc_walker.z
		tc_entity.rotation.y = _tc_walker.yaw
	if darwaza_entity != null:
		darwaza_entity.visible = enabled
		if _darwaza_ca != null:
			_darwaza_ca.play(&"act" if enabled else &"idle")
	# The everyday hawker belongs to the ordinary coach, not to Coach 13.
	if hawker_entity != null:
		hawker_entity.visible = not enabled
	for lbl: Label3D in coach_number_labels:
		lbl.text = "13" if enabled else "%02d" % _coach_number
	if coach13_door_mat != null:
		coach13_door_mat.emission_enabled = enabled
		coach13_door_mat.emission = Color(0.9, 0.08, 0.08)
		coach13_door_mat.emission_energy_multiplier = 2.2 if enabled else 0.0


func _load_fx_textures() -> void:
	_dark_mat = StandardMaterial3D.new()
	_dark_mat.albedo_color = Color(0.08, 0.10, 0.12)
	_dark_mat.roughness = 0.78
	coach13_door_mat = StandardMaterial3D.new()
	coach13_door_mat.albedo_color = Color(0.18, 0.08, 0.08)
	coach13_door_mat.roughness = 0.62
	if ResourceLoader.exists("res://assets/textures/env/tex_light_halo.png"):
		_halo_tex = load("res://assets/textures/env/tex_light_halo.png") as Texture2D
	if ResourceLoader.exists("res://assets/textures/env/tex_light_cone.png"):
		_cone_tex = load("res://assets/textures/env/tex_light_cone.png") as Texture2D


func _build_coach_models() -> void:
	var interior: Node3D = _instantiate_glb(PATH_INTERIOR, "CoachInteriorGLB")
	if interior != null:
		add_child(interior)
		# Hide static baked fan blades & grab straps so animated instances replace them cleanly
		_hide_named_mesh(interior, "CeilingFanBlades")
		_hide_named_mesh(interior, "GrabStrapWebbing")
		_hide_named_mesh(interior, "GrabStrapRings")
		_chain_handle = interior.find_child("AlarmChainHandle", true, false) as Node3D
		var tubes_node: MeshInstance3D = interior.find_child("TubelightTubes", true, false) as MeshInstance3D
		if tubes_node != null:
			var orig_m: Material = tubes_node.get_active_material(0)
			if orig_m is StandardMaterial3D:
				_tube_mesh_mat = (orig_m as StandardMaterial3D).duplicate() as StandardMaterial3D
				tubes_node.material_override = _tube_mesh_mat
	else:
		_build_fallback_shell()

	var exterior: Node3D = _instantiate_glb(PATH_EXTERIOR, "CoachExteriorGLB")
	if exterior != null:
		add_child(exterior)
		# We ride a middle coach of the rake: no cab nose or end walls (they would block the
		# connecting doors' gangways), no cab glass, wipers or head/marker lights.
		for part: String in ["CoachExteriorEnds", "CabWindscreens", "CabWipersHorns", "CabDestinationStrip", "Headlights", "MarkerLights"]:
			_hide_named_mesh(exterior, part)

	# Walk-through connecting doors at both bulkheads (front as built, rear turned around).
	for i: int in range(2):
		var door: Node3D = _instantiate_glb(PATH_END_DOOR, "EndDoorFront" if i == 0 else "EndDoorRear")
		if door == null:
			continue
		door.rotation.y = 0.0 if i == 0 else PI
		add_child(door)
		end_door_players[i] = door.find_child("AnimationPlayer", true, false) as AnimationPlayer

	coach13_overlay = _instantiate_glb(PATH_COACH13, "Coach13OverlayGLB")
	if coach13_overlay != null:
		coach13_overlay.visible = false
		add_child(coach13_overlay)

	# 4 individually spinning Blender ceiling fan rotors (matches Blender y = -7.2,-2.4,2.4,7.2, z=2.39)
	for fz: float in FAN_Z:
		var rotor: Node3D = _instantiate_glb(PATH_FAN, "FanRotor")
		if rotor == null:
			rotor = _make_fallback_fan()
		rotor.position = Vector3(0.0, 2.39, fz)
		add_child(rotor)
		fan_pivots.append(rotor)

	# 30 individually swaying Blender hanging grab straps along both stainless rails
	for sx: float in [-1.0, 1.0]:
		for s_idx: int in range(-7, 8):
			var strap: Node3D = _instantiate_glb(PATH_STRAP, "GrabStrap")
			if strap == null:
				strap = _make_fallback_strap()
			strap.position = Vector3(sx * 0.72, 2.08, -float(s_idx) * 1.18)
			add_child(strap)
			strap_pivots.append(strap)


func _build_lights_and_halos() -> void:
	for z_pos: float in LIGHT_Z:
		var tm: StandardMaterial3D = StandardMaterial3D.new()
		tm.albedo_color = Color(0.88, 0.99, 1.0)
		tm.emission_enabled = true
		tm.emission = Color(0.78, 0.98, 1.0)
		tm.emission_energy_multiplier = 3.1
		tubelight_mats.append(tm)
		if _halo_tex != null:
			var halo: Sprite3D = Sprite3D.new()
			halo.texture = _halo_tex
			halo.position = Vector3(0.0, HEIGHT_M - 0.16, z_pos)
			halo.pixel_size = 0.020
			halo.modulate = Color(0.78, 0.98, 1.0, 0.34)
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
			cm.albedo_color = Color(0.72, 0.95, 1.0, 0.085)
			cone.material_override = cm
			add_child(cone)
			tubelight_cones.append(cone)

	apply_light_budget(int(Config.get_preset_spec().get("max_lights", 2)))

	# Warm spill from the platform side door (sodium lamps outside); one extra light.
	door_light = OmniLight3D.new()
	door_light.position = Vector3(-1.45, 1.5, -6.4)
	door_light.omni_range = _rf("door_light_range")
	door_light.omni_attenuation = _rf("coach_light_attenuation")
	door_light.shadow_enabled = false
	add_child(door_light)


## Rebuilds the interior bay lights for a preset's light budget (only on preset change).
## Lights sit evenly along the lit length just under the tube diffusers, with short ranges so
## seats and floor get pools of light and the ceiling falls off between bays.
func apply_light_budget(max_lights: int) -> void:
	for l: OmniLight3D in coach_lights:
		l.queue_free()
	coach_lights.clear()
	var n: int = clampi(max_lights + int(_rf("coach_extra_lights")), 2, LIGHT_Z.size())
	var lit_len: float = LIGHT_Z[LIGHT_Z.size() - 1] - LIGHT_Z[0] + 4.0
	var spacing: float = lit_len / float(n)
	for i: int in range(n):
		var l: OmniLight3D = OmniLight3D.new()
		l.position = Vector3(0.0, HEIGHT_M - _rf("coach_light_drop_m"), -lit_len * 0.5 + spacing * (float(i) + 0.5))
		l.omni_range = maxf(_rf("coach_light_range"), spacing * 1.15)
		l.omni_attenuation = _rf("coach_light_attenuation")
		l.light_specular = _rf("coach_light_specular")
		l.shadow_enabled = false
		add_child(l)
		coach_lights.append(l)


func _rf(key: String) -> float:
	return float(_r.get(key, 0.0))


func _rc(key: String) -> Color:
	var a: Variant = _r.get(key, [1.0, 1.0, 1.0])
	var arr: Array = a as Array
	return Color(float(arr[0]), float(arr[1]), float(arr[2]))


func _build_signage() -> void:
	for z_end: float in [-HALF_L + 0.19, HALF_L - 0.19]:
		var lbl: Label3D = Label3D.new()
		lbl.text = "%02d" % _coach_number
		lbl.font_size = 56
		lbl.modulate = Color(0.98, 0.78, 0.18)
		lbl.outline_size = 8
		lbl.outline_modulate = Color(0.06, 0.04, 0.01)
		lbl.position = Vector3(0.0, 2.24, z_end)
		lbl.rotation.y = 0.0 if z_end < 0.0 else PI
		add_child(lbl)
		coach_number_labels.append(lbl)

	route_sticker_label = Label3D.new()
	route_sticker_label.text = "CSMT — VADALA — KURLA — PANVEL"
	route_sticker_label.font_size = 20
	route_sticker_label.modulate = Color(0.10, 0.12, 0.10)
	route_sticker_label.outline_size = 0
	route_sticker_label.position = Vector3(-HALF_W + 0.17, 2.18, 0.0)
	route_sticker_label.rotation.y = PI * 0.5
	add_child(route_sticker_label)

	ad_poster_label = Label3D.new()
	ad_poster_label.text = "KADAK CHAI\n₹10 • 24 HRS"
	ad_poster_label.font_size = 22
	ad_poster_label.modulate = Color(0.78, 0.30, 0.16)
	ad_poster_label.outline_size = 0
	ad_poster_label.position = Vector3(HALF_W - 0.17, 2.18, 0.0)
	ad_poster_label.rotation.y = -PI * 0.5
	add_child(ad_poster_label)

	rules_wall_label = Label3D.new()
	rules_wall_label.text = "RULES OF THE LAST FAST"
	rules_wall_label.font_size = 22
	rules_wall_label.pixel_size = 0.0015
	rules_wall_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
	rules_wall_label.modulate = Color(0.86, 0.88, 0.82)
	rules_wall_label.outline_size = 3
	rules_wall_label.outline_modulate = Color(0.05, 0.05, 0.05)
	# Fits the painted rules sheet on the front bulkhead (build_coach.py poster: x −1.26, 0.58 × 0.88 m),
	# on a dark scratched-paint plate so the printed texture underneath doesn't double up.
	rules_wall_label.position = Vector3(-1.53, 1.48, -HALF_L + 0.185)
	var plate: MeshInstance3D = MeshInstance3D.new()
	var pq: QuadMesh = QuadMesh.new()
	pq.size = Vector2(0.58, 0.88)
	plate.mesh = pq
	plate.position = Vector3(-1.26, 1.48, -HALF_L + 0.178)
	var pm: StandardMaterial3D = StandardMaterial3D.new()
	pm.albedo_color = Color(0.10, 0.11, 0.10)
	pm.roughness = 0.86
	plate.material_override = pm
	add_child(plate)
	rules_wall_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	rules_wall_label.width = 360.0
	rules_wall_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	add_child(rules_wall_label)
	# Printed / painted text takes the coach's light like any surface; unshaded text glows like a HUD.
	for l: Label3D in [route_sticker_label, ad_poster_label, rules_wall_label] + coach_number_labels:
		l.shaded = true
		l.double_sided = false


func _build_story_props() -> void:
	var placements: Array = [
		["res://assets/models/props/prop_tiffin_box.glb", Vector3(1.36, 0.475, 2.2), 0.3],
		["res://assets/models/props/prop_backpack.glb", Vector3(1.34, 0.475, -2.5), -0.4],
		["res://assets/models/props/prop_umbrella.glb", Vector3(-1.38, 0.475, -3.9), 0.7],
		["res://assets/models/props/prop_newspaper.glb", Vector3(-1.35, 0.475, 3.6), 0.18],
		["res://assets/models/props/prop_lost_handbag.glb", Vector3(1.36, 0.475, -8.8), -0.25],
	]
	for entry_var: Variant in placements:
		var entry: Array = entry_var as Array
		var p: Node3D = _instantiate_glb(str(entry[0]), "StoryProp")
		if p != null:
			p.position = entry[1] as Vector3
			p.rotation.y = float(entry[2])
			add_child(p)


func _build_animated_passengers_and_entities() -> void:
	# Rigged seated commuters (Blender hip rests at z=0.50 -> y=0.0 places feet on the floor)
	for i: int in range(SEATS.size()):
		var cfg: Array = SEATS[i] as Array
		var p: Node3D = _instantiate_glb(str(cfg[0]), "Passenger")
		if p == null:
			continue
		p.position = cfg[1] as Vector3
		p.rotation.y = float(cfg[2])
		add_child(p)
		passengers.append(p)
		var ca: CharacterAnimator = CharacterAnimator.attach(p)
		if ca != null:
			_passenger_cas.append(ca)
			_passenger_clips.append(cfg[3] as StringName)
			var iv: IdleVariety = IdleVariety.new()
			iv.gap_min_s = _get_anim_bal("variety_gap_min_s", 14.0)
			iv.gap_max_s = _get_anim_bal("variety_gap_max_s", 35.0)
			iv.hold_min_s = _get_anim_bal("variety_hold_min_s", 6.0)
			iv.hold_max_s = _get_anim_bal("variety_hold_max_s", 14.0)
			var vars: Array[StringName] = []
			for v: Variant in cfg[4] as Array:
				if ca.player.has_animation(v as StringName):
					vars.append(v as StringName)
			iv.setup(null, cfg[3] as StringName, vars)
			_passenger_variety.append(iv)
			ca.play(cfg[3] as StringName, float(i) / float(SEATS.size()), 0.0)

	# Extra anomalous Sleeper entity (toggled by anom_passenger_extra)
	extra_passenger = _instantiate_glb("res://assets/models/chr/chr_sleeper.glb", "ExtraSleeper")
	if extra_passenger != null:
		extra_passenger.position = Vector3(1.36, 0.0, -8.3)
		extra_passenger.rotation.y = PI * 0.5
		extra_passenger.visible = false
		add_child(extra_passenger)
		_extra_ca = CharacterAnimator.attach(extra_passenger)
		if _extra_ca != null:
			_extra_ca.play(&"doze", 0.5, 0.0)

	# Rigged TC (patrols the aisle checking tickets in Coach 13)
	tc_entity = _instantiate_glb("res://assets/models/chr/chr_tc.glb", "EntityTC")
	if tc_entity != null:
		tc_entity.position = Vector3(0.0, 0.0, -5.5)
		tc_entity.visible = false
		add_child(tc_entity)
		_tc_ca = CharacterAnimator.attach(tc_entity)
	_tc_walker.setup(null, _get_anim_bal("tc_patrol_speed_mps", _entity_walk_speed(TC_ID, 1.05)), -_get_anim_bal("tc_patrol_range_z", 7.6), _get_anim_bal("tc_patrol_range_z", 7.6), -5.5, 1.0)
	_tc_walker.pause_every_m = _get_anim_bal("tc_pause_every_m", 6.0)
	_tc_walker.pause_min_s = _get_anim_bal("tc_pause_min_s", 1.5)
	_tc_walker.pause_max_s = _get_anim_bal("tc_pause_max_s", 3.5)
	_tc_walker.engage_range_m = _get_anim_bal("tc_check_range_m", 2.2)
	_tc_walker.engage_s = _get_anim_bal("tc_check_s", 3.0)
	_tc_walker.engage_cooldown_s = _get_anim_bal("tc_check_cooldown_s", 6.0)
	_tc_walker.turn_rate_rad_s = _get_anim_bal("npc_turn_rate_rad_s", 3.2)

	# Rigged Darwaza Wala lurking at the front-left open doorway on red/Coach 13 states
	darwaza_entity = _instantiate_glb("res://assets/models/chr/chr_darwaza_wala.glb", "EntityDarwazaWala")
	if darwaza_entity != null:
		darwaza_entity.position = Vector3(-1.42, 0.0, -6.4)
		darwaza_entity.rotation.y = -PI * 0.5
		darwaza_entity.visible = false
		add_child(darwaza_entity)
		_darwaza_ca = CharacterAnimator.attach(darwaza_entity)
		if _darwaza_ca != null:
			_darwaza_ca.play(&"idle", 0.0, 0.0)

	# Hairclip hawker working the aisle of the ordinary coach ("a hawker selling hairclips at 1 AM")
	hawker_entity = _instantiate_glb("res://assets/models/chr/chr_hawker.glb", "EntityHawker")
	if hawker_entity != null:
		add_child(hawker_entity)
		_hawker_ca = CharacterAnimator.attach(hawker_entity)
	var hawker_range: float = _get_anim_bal("hawker_range_z", 8.4)
	_hawker_walker.setup(null, _entity_walk_speed(HAWKER_ID, 0.95) * _get_anim_bal("hawker_speed_mult", 0.8), -hawker_range, hawker_range, 6.0, -1.0)
	_hawker_walker.pause_every_m = _get_anim_bal("hawker_pause_every_m", 4.5)
	_hawker_walker.pause_min_s = _get_anim_bal("hawker_pause_min_s", 2.5)
	_hawker_walker.pause_max_s = _get_anim_bal("hawker_pause_max_s", 6.0)
	_hawker_walker.engage_range_m = _get_anim_bal("hawker_offer_range_m", 1.6)
	_hawker_walker.engage_s = _get_anim_bal("hawker_offer_s", 3.5)
	_hawker_walker.engage_cooldown_s = _get_anim_bal("hawker_offer_cooldown_s", 25.0)
	_hawker_walker.turn_rate_rad_s = _get_anim_bal("npc_turn_rate_rad_s", 3.2)
	if hawker_entity != null:
		hawker_entity.position = Vector3(0.0, 0.0, _hawker_walker.z)
		hawker_entity.rotation.y = _hawker_walker.yaw
		if _hawker_ca != null:
			_hawker_ca.play(&"walk", 0.0, 0.0)


## Gives every character its own tempo and loop phase from the run's "entities" RNG stream
## (specs §8.7), and aims the passengers' heads at `look_target` for the stare anomaly.
func setup_animation(rng: RandomNumberGenerator, look_target: Node3D) -> void:
	_anim_rng = rng
	_look_target = look_target
	_anim_setup_pending = true
	if is_node_ready():
		_apply_animation_setup()


func _apply_animation_setup() -> void:
	if not _anim_setup_pending:
		return
	_anim_setup_pending = false
	var rng: RandomNumberGenerator = _anim_rng
	var look_target: Node3D = _look_target
	var look_limit: float = _get_anim_bal("stare_look_limit_rad", 1.3)
	var look_smooth: float = _get_anim_bal("stare_look_smooth_s", 0.35)
	for i: int in range(_passenger_cas.size()):
		var ca: CharacterAnimator = _passenger_cas[i]
		ca.randomize_tempo(rng)
		if rng != null:
			ca.current = &""
			ca.play(_passenger_clips[i], rng.randf(), 0.0)
		var iv: IdleVariety = _passenger_variety[i]
		if ca.player.has_animation(&"sit_yawn"):
			iv.clip_seconds = {&"sit_yawn": ca.clip_seconds(&"sit_yawn")}
		iv.setup(rng, iv.resting, iv.variations)
		ca.enable_look_at(look_target, look_limit, look_smooth)
	if _extra_ca != null:
		_extra_ca.randomize_tempo(rng)
		_extra_ca.enable_look_at(look_target, look_limit, look_smooth)
	for ca: CharacterAnimator in [_tc_ca, _darwaza_ca, _hawker_ca]:
		if ca != null:
			ca.randomize_tempo(rng)
	_tc_walker.set_rng(rng)
	_hawker_walker.set_rng(rng)


func _tick_passengers(delta: float, accel_mps2: float, stare: bool) -> void:
	# Seated bodies lurch toward the front when the motorman brakes and rock on rail joints.
	var gain: float = _get_anim_bal("passenger_lean_gain", 0.02)
	var max_lean: float = _get_anim_bal("passenger_lean_max_rad", 0.06)
	var jolt_lean: float = _get_anim_bal("passenger_jolt_lean_rad", 0.025)
	_lurch = lerpf(_lurch, clampf(-accel_mps2 * gain, -max_lean, max_lean), minf(1.0, delta * 3.0))
	var look_rate: float = _get_anim_bal("stare_look_rate", 0.8)
	for i: int in range(_passenger_cas.size()):
		var ca: CharacterAnimator = _passenger_cas[i]
		var roll: float = sin(_time * 7.3 + float(i) * 1.9) * _jolt_energy * jolt_lean
		ca.apply_lean(_lurch * (1.0 + 0.2 * float(i % 2)), roll)
		# Stare: everyone stops what they were doing and turns to follow you with their head.
		var everyday: StringName = _passenger_variety[i].tick(delta)
		ca.play(&"turn_head" if stare else everyday, -1.0, _get_anim_bal("variety_blend_s", 0.6))
		ca.tick_look(delta, stare, look_rate)
	if _extra_ca != null and extra_passenger.visible:
		_extra_ca.play(&"turn_head" if stare else &"doze")
		_extra_ca.tick_look(delta, stare, look_rate)


func _tick_aisle_npcs(delta: float, player_pos: Vector3) -> void:
	var stride: float = _get_anim_bal("walk_anim_stride_mps", 1.1)
	if tc_entity != null and tc_entity.visible:
		if _tc_walker.tick(delta, player_pos.z, true):
			Events.entity_state_changed.emit(TC_ID, &"check" if _tc_walker.state == AisleWalker.State.ENGAGE else &"patrol")
		tc_entity.position.z = _tc_walker.z
		tc_entity.rotation.y = _tc_walker.yaw
		_drive_walker_clip(_tc_ca, _tc_walker, stride)
	if hawker_entity != null and hawker_entity.visible:
		# He only sells while the player is in the coach, not out on the platform.
		var player_inside: bool = absf(player_pos.x) < HALF_W
		if _hawker_walker.tick(delta, player_pos.z, player_inside):
			Events.entity_state_changed.emit(HAWKER_ID, &"offer" if _hawker_walker.state == AisleWalker.State.ENGAGE else &"patrol")
		hawker_entity.position.z = _hawker_walker.z
		hawker_entity.rotation.y = _hawker_walker.yaw
		_drive_walker_clip(_hawker_ca, _hawker_walker, stride)


func _drive_walker_clip(ca: CharacterAnimator, walker: AisleWalker, stride_mps: float) -> void:
	if ca == null:
		return
	match walker.state:
		AisleWalker.State.WALK:
			ca.play(&"walk")
			ca.set_speed(walker.speed_mps / maxf(stride_mps, 0.1))  # feet don't skate
		AisleWalker.State.PAUSE:
			ca.play(&"idle")
			ca.set_speed(1.0)
		AisleWalker.State.ENGAGE:
			ca.play(&"act")
			ca.set_speed(1.0)


func _entity_walk_speed(entity_id: String, fallback: float) -> float:
	if GameData == null or not GameData.is_loaded:
		return fallback
	for e_var: Variant in GameData.entities:
		var e: Dictionary = e_var as Dictionary
		if str(e.get("id", "")) == entity_id:
			var speeds: Dictionary = e.get("speed_mps", {})
			return float(speeds.get("walk", fallback))
	return fallback


func _hide_named_mesh(root: Node, target_name: String) -> void:
	var n: Node = root.find_child(target_name, true, false)
	if n is Node3D:
		(n as Node3D).visible = false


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


func _get_anim_bal(key: String, fallback: float) -> float:
	if GameData != null and GameData.is_loaded:
		return GameData.get_balance("animation", key, fallback)
	return fallback


func _build_fallback_shell() -> void:
	var floor_m: MeshInstance3D = MeshInstance3D.new()
	var b: BoxMesh = BoxMesh.new()
	b.size = Vector3(WIDTH_M, 0.16, LENGTH_M)
	floor_m.mesh = b
	floor_m.position = Vector3(0.0, -0.08, 0.0)
	floor_m.material_override = _dark_mat
	add_child(floor_m)


func _make_fallback_fan() -> Node3D:
	var p: Node3D = Node3D.new()
	var m: MeshInstance3D = MeshInstance3D.new()
	var bm: BoxMesh = BoxMesh.new()
	bm.size = Vector3(0.5, 0.02, 0.09)
	m.mesh = bm
	p.add_child(m)
	return p


func _make_fallback_strap() -> Node3D:
	var p: Node3D = Node3D.new()
	var m: MeshInstance3D = MeshInstance3D.new()
	var bm: BoxMesh = BoxMesh.new()
	bm.size = Vector3(0.02, 0.22, 0.03)
	m.mesh = bm
	m.position = Vector3(0.0, -0.11, 0.0)
	p.add_child(m)
	return p
