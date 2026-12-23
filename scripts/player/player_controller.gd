## First-person player controller with sit/stand/strap/door interactions and torch.
class_name PlayerController
extends CharacterBody3D

signal interaction_requested(action: StringName)
## A foot landed (head-bob cycle); `running` steps are louder.
signal footstep(running: bool)
## Breathe action pressed (true) or released (false).
signal breath(breathing_in: bool)

var look_pitch: float = 0.0
var is_locked_in_seat: bool = false
var current_interact_action: StringName = &""
var train_speed_mps: float = 0.0

var _head: Node3D = null
var _camera: Camera3D = null
var _torch: SpotLight3D = null
var _sway_time: float = 0.0
var _jolt_offset: float = 0.0
var _target_eye_y: float = 1.62
var _player_state: PlayerState = null
var _in_coach13: bool = false
var _is_halted: bool = false
var _move_vel: Vector2 = Vector2.ZERO
var _bob_phase: float = 0.0
var _bob_amount: float = 0.0
var _idle_time: float = 0.0
var _prev_train_speed: float = 0.0
var _inertia_pitch: float = 0.0
var _jolt_roll: float = 0.0
var _was_breathing: bool = false
var _base_fov: float = 72.0
var _cam: Dictionary = {} # balance.json → camera
## −1 / +1 while halted at a platform on that side, else 0 (set by Run every physics frame).
var _platform_side: float = 0.0
var _station_name: String = ""
## Coach of the 12-car rake the player is riding in, and the rake length (balance → train).
var coach_number: int = 7
var rake_coaches: int = 12
var _stepping: bool = false
var _last_prompt: String = ""
var _step_dip: float = 0.0
var _step_tween: Tween = null

## Half-width of the coach body; beyond it the player is out on the platform.
const COACH_HALF_W: float = 1.83
## The connecting-door prompt shows from this |z| onwards, near the aisle.
const END_DOOR_REACH_Z: float = 7.9
const END_DOOR_REACH_X: float = 0.6
const SEAT_REACH_M: float = 1.15
const SEAT_LOOK_COS: float = 0.72

## Connecting doors: says how far along Z the player may walk (set by Run).
var gangway: GangwayLogic = null
## seat index → true for seats someone else is in (shared with CoachCrowd).
var seats_taken: Dictionary = {}
## The seat the prompt offers, or the one the player is in.
var seat_index: int = -1
## Off at the right station: the train is no longer yours to board.
var is_home: bool = false
## Something close by that can be talked to or picked up: {action, prompt}; empty when nothing is.
var nearby: Dictionary = {}


func _ready() -> void:
	var c: Variant = GameData.balance.get("camera", {})
	_cam = c if c is Dictionary else {}
	_base_fov = _c("fov")
	_build_rig()


## Binds the PlayerState reference for posture, torch, and breathing.
func bind_state(p_state: PlayerState) -> void:
	_player_state = p_state


## Applies a subtle physical vertical camera jolt synced to rail-joint clacks.
func add_jolt(intensity: float) -> void:
	if not Config.camera_sway_enabled:
		return
	_jolt_offset = minf(_c("jolt_max_m"), _jolt_offset + intensity * _c("jolt_per_hit_m"))
	_jolt_roll += sin(_idle_time * 37.0) * intensity * _c("jolt_roll_rad")


## Sets whether Coach 13 exit interaction or station halt exit is available, and which side
## (−1 left / +1 right / 0 none) the platform is on, with the station's display name.
func set_context(in_coach13: bool, is_halted: bool, platform_side: float = 0.0, station_name: String = "") -> void:
	_in_coach13 = in_coach13
	_is_halted = is_halted
	_platform_side = platform_side if is_halted else 0.0
	_station_name = station_name


## True when standing out on the platform rather than inside the coach.
func is_outside() -> bool:
	return absf(position.x) > COACH_HALF_W + 0.05


## Smoothly carries the player to `target` (stepping off / on the train, walking through a
## connecting door) with a little head dip for the step. Movement input is ignored meanwhile.
func step_to(target: Vector3, seconds: float) -> void:
	if _stepping:
		return
	_stepping = true
	_move_vel = Vector2.ZERO
	velocity = Vector3.ZERO
	_step_tween = create_tween()
	_step_tween.tween_property(self, "position", target, seconds).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	_step_tween.parallel().tween_method(func(t: float) -> void: _step_dip = sin(t * PI) * _c("step_dip_m"), 0.0, 1.0, seconds)
	_step_tween.tween_callback(func() -> void:
		_stepping = false
		_step_dip = 0.0
		footstep.emit(false))


## True when there is a coach to board here, not a cab or the end of the train.
func _coach_alongside() -> bool:
	var n: int = coach_number + int(CoachLayout.doorway_at(position.z).x)
	return n >= 1 and n <= rake_coaches


## Turns the body to `yaw` over `seconds` (taking a seat, being stopped by someone).
func turn_to(yaw: float, seconds: float) -> void:
	var from: float = rotation.y
	create_tween().tween_method(func(t: float) -> void: rotation.y = lerp_angle(from, yaw, t), 0.0, 1.0, seconds).set_trans(Tween.TRANS_SINE)


## True while a scripted step (alight / board / coach change) is carrying the player.
func is_stepping() -> bool:
	return _stepping


func _unhandled_input(event: InputEvent) -> void:
	# Keys always work. Only mouse-look needs the pointer, and a click in the window takes it back
	# (after Alt-Tab the pointer was free, and E silently did nothing).
	var captured: bool = Input.mouse_mode == Input.MOUSE_MODE_CAPTURED
	if event is InputEventMouseButton and event.pressed and not captured:
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
		return
	if event is InputEventMouseMotion:
		if not captured:
			return
		var mm: InputEventMouseMotion = event as InputEventMouseMotion
		rotate_y(-mm.relative.x * Config.mouse_sensitivity)
		look_pitch = clampf(look_pitch - mm.relative.y * Config.mouse_sensitivity, -1.25, 1.25)
	elif event.is_action_pressed("interact") and current_interact_action != &"":
		interaction_requested.emit(current_interact_action)
	elif event.is_action_pressed("torch_toggle") and _player_state != null:
		if _player_state.battery > 0.0:
			_player_state.torch_on = not _player_state.torch_on


func _physics_process(delta: float) -> void:
	if _player_state == null:
		return

	var breathing: bool = Input.is_action_pressed("breathe")
	_player_state.breathing = breathing
	if breathing != _was_breathing:
		_was_breathing = breathing
		breath.emit(breathing)

	if _torch != null:
		_torch.visible = _player_state.torch_on and _player_state.battery > 0.0

	var look: Vector2 = Input.get_vector("look_left", "look_right", "look_up", "look_down")
	if look != Vector2.ZERO:
		var turn: float = GameData.get_balance("player", "stick_look_rad_s", 2.6) * delta
		rotate_y(-look.x * turn)
		look_pitch = clampf(look_pitch - look.y * turn, -1.25, 1.25)

	if _stepping:
		_update_camera_motion(delta, false)
		return

	var input_vec: Vector2 = Input.get_vector("move_left", "move_right", "move_forward", "move_back")
	if Config.arrow_keys_turn:
		# Optional one-hand laptop scheme: ← → turn the view, ↑ ↓ walk.
		var arrows: float = Input.get_axis("ui_left", "ui_right")
		if arrows != 0.0:
			rotate_y(-arrows * GameData.get_balance("player", "key_turn_rad_s", 1.9) * delta)
			input_vec.x = 0.0
	var running: bool = Input.is_action_pressed("run") and not is_locked_in_seat
	var target_spd: float = 0.0
	if not is_locked_in_seat:
		target_spd = GameData.get_balance("player", "walk_speed", 2.4)
		if running:
			target_spd = GameData.get_balance("player", "run_speed", 3.8)
		elif Input.is_action_pressed("crouch"):
			target_spd = GameData.get_balance("player", "crouch_speed", 1.3)
	var wish: Vector3 = (transform.basis * Vector3(input_vec.x, 0.0, input_vec.y)).normalized() * target_spd
	# Ease into and out of steps instead of snapping to full speed (weight on a moving floor).
	var rate: float = _c("accel_mps2") if wish.length_squared() > 0.01 else _c("decel_mps2")
	_move_vel = _move_vel.move_toward(Vector2(wish.x, wish.z), rate * delta)
	velocity.x = _move_vel.x
	velocity.z = _move_vel.y

	if is_locked_in_seat:
		# The body is on the bench; sliding it against the bench's own collider would lift it.
		velocity = Vector3.ZERO
	else:
		velocity.y = 0.0 if is_on_floor() else velocity.y - _c("gravity_mps2") * delta
		move_and_slide()

	# Keep the player inside the coach while riding; at a halt the platform side opens up
	# (the coach walls are colliders, so the doorways are the only way out).
	var x_lo: float = -1.55
	var x_hi: float = 1.55
	if _platform_side < 0.0:
		x_lo = -_c("platform_reach_x")
	elif _platform_side > 0.0:
		x_hi = _c("platform_reach_x")
	position.x = clampf(position.x, x_lo, x_hi)
	if gangway != null and not is_outside():
		position.z = clampf(position.z, -gangway.z_limit(-1, position.z), gangway.z_limit(1, position.z))
	else:
		position.z = clampf(position.z, -_c("platform_reach_z"), _c("platform_reach_z"))

	# Smooth eye height
	if _player_state.posture == &"sit":
		_target_eye_y = GameData.get_balance("player", "eye_height_sit", 1.08)
	elif Input.is_action_pressed("crouch"):
		_target_eye_y = GameData.get_balance("player", "eye_height_crouch", 0.96)
	else:
		_target_eye_y = GameData.get_balance("player", "eye_height_stand", 1.62)

	_update_camera_motion(delta, running)
	_update_context_prompt()


## Head-bob, footsteps, train inertia, idle breathing, door buffeting and FOV (balance.json → camera).
func _update_camera_motion(delta: float, running: bool) -> void:
	if _head == null:
		return
	_idle_time += delta
	var sway_on: bool = Config.camera_sway_enabled
	var ground_spd: float = Vector2(velocity.x, velocity.z).length()

	# Head-bob: phase advances with distance walked, so steps match ground speed.
	var stride: float = _c("stride_run_m") if running else _c("stride_walk_m")
	var moving: bool = ground_spd > 0.25 and is_on_floor()
	_bob_amount = move_toward(_bob_amount, 1.0 if moving else 0.0, delta * 4.0)
	if moving:
		var prev: float = _bob_phase
		_bob_phase += ground_spd / stride * PI * delta
		if floorf(prev / PI) != floorf(_bob_phase / PI):
			footstep.emit(running)
	var bob_k: float = (_c("bob_run_m") if running else _c("bob_walk_m")) * _bob_amount if sway_on else 0.0
	var bob_y: float = -absf(sin(_bob_phase)) * bob_k
	var bob_x: float = sin(_bob_phase) * bob_k * 0.6

	# Idle breathing (slower and deeper while holding breath is released, faster with Dhadkan).
	var calm: float = 1.0 - clampf(_player_state.dhadkan / 100.0, 0.0, 1.0)
	var breath_rate: float = lerpf(_c("breath_hz_scared"), _c("breath_hz_calm"), calm)
	var breath_y: float = sin(_idle_time * TAU * breath_rate) * _c("breath_m") * (1.0 - _bob_amount) if sway_on else 0.0

	# Train inertia: braking pitches the view forward, pulling away pitches it back.
	var accel: float = (train_speed_mps - _prev_train_speed) / maxf(delta, 0.0001)
	_prev_train_speed = train_speed_mps
	var inertia_target: float = clampf(-accel * _c("inertia_pitch_per_mps2"), -_c("inertia_pitch_max_rad"), _c("inertia_pitch_max_rad"))
	_inertia_pitch = lerpf(_inertia_pitch, inertia_target if sway_on else 0.0, minf(1.0, delta * 3.0))

	_jolt_offset = move_toward(_jolt_offset, 0.0, minf(1.0, delta * 0.16))
	_jolt_roll = lerpf(_jolt_roll, 0.0, minf(1.0, delta * 10.0))
	_head.position.y = lerpf(_head.position.y, _target_eye_y, minf(1.0, delta * 9.0)) - _jolt_offset - _step_dip
	if _camera != null:
		_camera.position = Vector3(bob_x, bob_y + breath_y, 0.0)

	# Rail sway (stronger hanging at the open door, where the wind buffets the body).
	var roll: float = 0.0
	if sway_on and train_speed_mps > 0.5:
		var spd_n: float = clampf(train_speed_mps / 22.0, 0.0, 1.0)
		var door_k: float = 1.0 + get_door_proximity() * _c("door_sway_mult")
		_sway_time += delta * lerpf(1.0, 3.6, spd_n)
		roll = (sin(_sway_time * 1.3) * _c("sway_roll_rad") + sin(_sway_time * 5.7) * _c("sway_roll_rad") * 0.25 * get_door_proximity()) * spd_n * door_k
	_head.rotation.z = lerpf(_head.rotation.z, roll + _jolt_roll, minf(1.0, delta * 8.0))
	_head.rotation.x = look_pitch + _inertia_pitch

	if _camera != null:
		var fov_target: float = _base_fov + (_c("fov_run_kick") if running and ground_spd > 1.0 else 0.0)
		_camera.fov = lerpf(_camera.fov, fov_target, minf(1.0, delta * 5.0))


func _c(key: String) -> float:
	return float(_cam.get(key, 0.0))


## The node at the player's eyes (what staring passengers turn their heads to follow).
func get_look_target() -> Node3D:
	return _head


## Returns 0..1 proximity to the nearest open doorway.
func get_door_proximity() -> float:
	if absf(position.x) < 0.75:
		return 0.0
	var min_d: float = 99.0
	for dz: float in CoachBuilder.DOOR_Z:
		var d: float = Vector2(position.x - signf(position.x) * 1.6, position.z - dz).length()
		min_d = minf(min_d, d)
	return clampf(1.0 - min_d / 2.6, 0.0, 1.0)


## A free seat within reach that the player is looking towards, or −1.
func _find_seat() -> int:
	seat_index = CoachLayout.nearest_free_seat(position, seats_taken, SEAT_REACH_M, -transform.basis.z, SEAT_LOOK_COS)
	return seat_index


func _in_vestibule() -> bool:
	for dz: float in CoachBuilder.DOOR_Z:
		if absf(position.z - dz) < 0.95:
			return true
	return false


func _update_context_prompt() -> void:
	var action: StringName = &""
	var prompt: String = ""

	if _stepping:
		action = &""
	elif _in_coach13 and position.z < -7.9:
		action = &"escape_coach13"
		prompt = tr("UI_PROMPT_COACH13")
	elif is_locked_in_seat:
		action = &"stand"
		prompt = tr("UI_PROMPT_STAND")
	elif not nearby.is_empty():
		action = nearby["action"] as StringName
		prompt = str(nearby["prompt"])
	elif is_outside():
		if not is_home and absf(position.x) < _c("board_reach_x") and _coach_alongside():
			action = &"board"
			prompt = tr("UI_PROMPT_BOARD_TRAIN")
	elif _platform_side != 0.0 and signf(position.x) == _platform_side and get_door_proximity() > 0.45:
		action = &"alight"
		prompt = tr("UI_PROMPT_ALIGHT_AT") % _station_name if _station_name != "" else tr("UI_PROMPT_ALIGHT")
	elif not _in_coach13 and absf(position.z) > END_DOOR_REACH_Z and absf(position.x) < END_DOOR_REACH_X:
		if position.z < 0.0:
			action = &"coach_forward"
			prompt = tr("UI_PROMPT_COACH_FWD") % (coach_number - 1) if coach_number > 1 else tr("UI_PROMPT_CAB_LOCKED")
		else:
			action = &"coach_back"
			prompt = tr("UI_PROMPT_COACH_BACK") % (coach_number + 1) if coach_number < rake_coaches else tr("UI_PROMPT_REAR_LOCKED")
	elif get_door_proximity() > 0.58 and not _is_halted:
		action = &"toggle_door"
		prompt = tr("UI_PROMPT_DOOR") if _player_state.posture != &"door" else tr("UI_PROMPT_LET_GO")
	elif _find_seat() >= 0:
		action = &"sit"
		prompt = tr("UI_PROMPT_SIT")
	elif _in_vestibule():
		action = &"toggle_strap"
		prompt = tr("UI_PROMPT_STRAP") if _player_state.posture != &"strap" else tr("UI_PROMPT_LET_GO")

	if action != current_interact_action or prompt != _last_prompt:
		current_interact_action = action
		_last_prompt = prompt
		Events.interact_prompt_changed.emit(prompt)


func _build_rig() -> void:
	var col: CollisionShape3D = CollisionShape3D.new()
	var cap: CapsuleShape3D = CapsuleShape3D.new()
	cap.radius = 0.24
	cap.height = 1.68
	col.shape = cap
	col.position = Vector3(0.0, 0.84, 0.0)
	add_child(col)

	_head = Node3D.new()
	_head.name = "Head"
	_head.position = Vector3(0.0, 1.62, 0.0)
	add_child(_head)

	_camera = Camera3D.new()
	_camera.name = "Camera3D"
	_camera.fov = _base_fov
	_camera.near = 0.08
	_camera.far = 260.0
	_head.add_child(_camera)

	_torch = SpotLight3D.new()
	_torch.name = "PhoneTorch"
	_torch.position = Vector3(0.18, -0.14, -0.12)
	_torch.spot_range = 16.0
	_torch.spot_angle = 30.0
	_torch.light_color = Color(0.95, 0.96, 1.0)
	_torch.light_energy = 2.4
	_torch.shadow_enabled = false
	_torch.visible = false
	_head.add_child(_torch)
