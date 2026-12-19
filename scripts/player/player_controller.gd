## First-person player controller with sit/stand/strap/door interactions and torch.
class_name PlayerController
extends CharacterBody3D

signal interaction_requested(action: StringName)

var look_pitch: float = 0.0
var is_locked_in_seat: bool = false
var current_interact_action: StringName = &""
var train_speed_mps: float = 0.0

var _head: Node3D = null
var _camera: Camera3D = null
var _torch: SpotLight3D = null
var _sway_time: float = 0.0
var _target_eye_y: float = 1.62
var _player_state: PlayerState = null
var _in_coach13: bool = false
var _is_halted: bool = false


func _ready() -> void:
	_build_rig()


## Binds the PlayerState reference for posture, torch, and breathing.
func bind_state(p_state: PlayerState) -> void:
	_player_state = p_state


## Sets whether Coach 13 exit interaction or station halt exit is available.
func set_context(in_coach13: bool, is_halted: bool) -> void:
	_in_coach13 = in_coach13
	_is_halted = is_halted


func _unhandled_input(event: InputEvent) -> void:
	if Input.mouse_mode != Input.MOUSE_MODE_CAPTURED:
		return
	if event is InputEventMouseMotion:
		var mm: InputEventMouseMotion = event as InputEventMouseMotion
		rotate_y(-mm.relative.x * Config.mouse_sensitivity)
		look_pitch = clampf(look_pitch - mm.relative.y * Config.mouse_sensitivity, -1.25, 1.25)
		if _head != null:
			_head.rotation.x = look_pitch
	elif event.is_action_pressed("interact") and current_interact_action != &"":
		interaction_requested.emit(current_interact_action)
	elif event.is_action_pressed("torch_toggle") and _player_state != null:
		if _player_state.battery > 0.0:
			_player_state.torch_on = not _player_state.torch_on


func _physics_process(delta: float) -> void:
	if _player_state == null:
		return

	_player_state.breathing = Input.is_action_pressed("breathe")

	if _torch != null:
		_torch.visible = _player_state.torch_on and _player_state.battery > 0.0

	var input_vec: Vector2 = Input.get_vector("move_left", "move_right", "move_forward", "move_back")
	if is_locked_in_seat:
		velocity.x = 0.0
		velocity.z = 0.0
	else:
		var spd: float = GameData.get_balance("player", "walk_speed", 2.4)
		if Input.is_action_pressed("run"):
			spd = GameData.get_balance("player", "run_speed", 3.8)
		elif Input.is_action_pressed("crouch"):
			spd = GameData.get_balance("player", "crouch_speed", 1.3)
		var dir: Vector3 = (transform.basis * Vector3(input_vec.x, 0.0, input_vec.y)).normalized()
		velocity.x = dir.x * spd
		velocity.z = dir.z * spd

	if not is_on_floor():
		velocity.y -= 18.0 * delta
	else:
		velocity.y = 0.0

	move_and_slide()

	# Keep player inside coach/platform envelope during rides
	if not _is_halted:
		position.x = clampf(position.x, -1.55, 1.55)
		position.z = clampf(position.z, -9.5, 9.5)
	else:
		position.x = clampf(position.x, -4.8, 1.55)
		position.z = clampf(position.z, -12.0, 12.0)

	# Smooth eye height & subtle rail sway
	if _player_state.posture == &"sit":
		_target_eye_y = GameData.get_balance("player", "eye_height_sit", 1.08)
	elif Input.is_action_pressed("crouch"):
		_target_eye_y = GameData.get_balance("player", "eye_height_crouch", 0.96)
	else:
		_target_eye_y = GameData.get_balance("player", "eye_height_stand", 1.62)

	if _head != null:
		_head.position.y = lerpf(_head.position.y, _target_eye_y, delta * 9.0)
		if Config.camera_sway_enabled and train_speed_mps > 0.5:
			_sway_time += delta * lerpf(1.0, 3.6, clampf(train_speed_mps / 22.0, 0.0, 1.0))
			_head.rotation.z = sin(_sway_time * 1.3) * 0.014 * clampf(train_speed_mps / 18.0, 0.0, 1.0)
		else:
			_head.rotation.z = lerpf(_head.rotation.z, 0.0, delta * 6.0)

	_update_context_prompt()


## Returns 0..1 proximity to the nearest open doorway.
func get_door_proximity() -> float:
	if absf(position.x) < 0.75:
		return 0.0
	var min_d: float = 99.0
	for dz: float in CoachBuilder.DOOR_Z:
		var d: float = Vector2(position.x - signf(position.x) * 1.6, position.z - dz).length()
		min_d = minf(min_d, d)
	return clampf(1.0 - min_d / 2.6, 0.0, 1.0)


func _update_context_prompt() -> void:
	var action: StringName = &""
	var prompt: String = ""

	if _in_coach13 and position.z > 7.8:
		action = &"escape_coach13"
		prompt = tr("UI_PROMPT_COACH13")
	elif is_locked_in_seat:
		action = &"stand"
		prompt = tr("UI_PROMPT_STAND")
	elif _is_halted and position.x < -1.8:
		action = &"board"
		prompt = tr("UI_PROMPT_BOARD")
	elif _is_halted and get_door_proximity() > 0.55 and position.x < 0.0:
		action = &"alight"
		prompt = tr("UI_PROMPT_ALIGHT")
	elif get_door_proximity() > 0.58 and not _is_halted:
		action = &"toggle_door"
		prompt = tr("UI_PROMPT_DOOR") if _player_state.posture != &"door" else tr("UI_PROMPT_STAND")
	elif absf(position.x) > 0.95 and absf(position.z) > 1.8:
		action = &"sit"
		prompt = tr("UI_PROMPT_SIT")
	elif absf(position.x) > 0.45 and absf(position.z) < 7.8:
		action = &"toggle_strap"
		prompt = tr("UI_PROMPT_STRAP") if _player_state.posture != &"strap" else tr("UI_PROMPT_STAND")

	if action != current_interact_action:
		current_interact_action = action
		Events.interact_prompt_changed.emit(prompt)


func _build_rig() -> void:
	var col: CollisionShape3D = CollisionShape3D.new()
	var cap: CapsuleShape3D = CapsuleShape3D.new()
	cap.radius = 0.28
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
	_camera.fov = 72.0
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
