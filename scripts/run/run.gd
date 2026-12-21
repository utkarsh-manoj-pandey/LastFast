## Main Run scene: wires SubViewport low-res pipeline, post FX, simulation, and UI.
extends Node

var _sub_container: SubViewportContainer = null
var _sub_viewport: SubViewport = null
var _post_mat: ShaderMaterial = null
var _world_env: WorldEnvironment = null
var _rain_left: GPUParticles3D = null
var _rain_right: GPUParticles3D = null
var _rain_speed_bucket: int = -1
var _rain_shelter_side: float = 2.0

var _coach: CoachBuilder = null
var _scroller: WorldScroller = null
var _player: PlayerController = null
var _train: TrainController = null
var _player_state: PlayerState = null
var _journey: JourneyDirector = null
var _anomaly_dir: AnomalyDirector = null
var _rules_sys: RulesSystem = null
var _announce_sys: AnnouncementSystem = null
var _audio_dir: AudioDirector = null

var _hud: Hud = null
var _debug_visible: bool = false

var _blink_visual: float = 0.0
var _blink_target: float = 0.0
var _post_time: float = 0.0
var _passengers_stare: bool = false
var _paused: bool = false
var _current_lut_biome: String = ""
var _story: StoryTriggers = StoryTriggers.new()
var _first_anomaly_seen: bool = false
var _changing_coach: bool = false
var _departure_warned: bool = false
var _halt_station_name: String = ""
var _dest_name: String = ""


func _ready() -> void:
	if not GameData.is_loaded:
		GameData.load_all()
		Network.build_graph()
	_build_world_pipeline()
	_build_directors()
	_build_ui()
	_connect_signals()
	_apply_graphics_preset()

	var route: Route = SceneRouter.pending_route
	var seed_text: String = SceneRouter.pending_seed_text
	if route == null:
		route = Network.find_route("CSMT", "CLA", &"slow", "HB")
		seed_text = RngStreams.make_seed_text("CSMT", "CLA", &"slow", 48213)

	_journey.start(route, seed_text, _train, _player_state, _anomaly_dir, _rules_sys, _announce_sys, _audio_dir)
	_journey.coach_number = int(GameData.get_balance("train", "start_coach", 7.0))
	_player.coach_number = _journey.coach_number
	_player.rake_coaches = int(GameData.get_balance("train", "rake_coaches", 12.0))
	_coach.set_coach_number(_journey.coach_number)
	# The origin platform is alongside as the run begins, and slides away as the train pulls out.
	_scroller.spawn_station(route.origin, _journey.get_door_side_for_stop(route.origin), int(_journey.clock_minutes), 0.0)
	_scroller.release_station()
	_dest_name = _station_en(route.destination)
	_hud.set_objective(tr("OBJ_REACH") % _dest_name)
	_coach.set_rules_text(_rules_sys.active_rules)
	var entity_rng: RandomNumberGenerator = _journey.rng_streams.stream("entities")
	_coach.setup_animation(entity_rng, _player.get_look_target())
	_scroller.setup_animation(entity_rng)
	_swap_lut_for_biome(_journey.get_current_biome())
	_scroller.set_biome(_journey.get_current_biome())
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
	_start_story()


## Aai's earlier messages are already on the phone; after the prologue, her warning arrives as
## you board and the title card follows (README §2, scene 6).
func _start_story() -> void:
	_story.setup(GameData.messages)
	for m: Dictionary in _story.fire("run_start"):
		_hud.add_message(str(m.get("sender", "")), tr(str(m.get("text_key", ""))), str(m.get("time_text", "")))
	if not SceneRouter.play_run_intro:
		return
	SceneRouter.play_run_intro = false
	get_tree().create_timer(GameData.get_balance("story", "intro_message_delay_s", 3.0)).timeout.connect(func() -> void:
		_deliver(_story.fire("neend_40"))
		_hud.show_title_card(GameData.get_balance("story", "intro_title_delay_s", 4.0)))


func _deliver(msgs: Array[Dictionary]) -> void:
	for m: Dictionary in msgs:
		var sender: String = str(m.get("sender", ""))
		var text: String = tr(str(m.get("text_key", "")))
		_hud.add_message(sender, text, str(m.get("time_text", "")))
		_hud.notify(sender, text, GameData.get_balance("story", "message_toast_s", 6.0))
		_audio_dir.play_phone_buzz()
		Events.sound_caption_shown.emit("[phone buzzing]", 2.0)


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("pause"):
		_toggle_pause()
	elif _paused:
		return
	elif event.is_action_pressed("phone_toggle"):
		_player_state.phone_open = not _player_state.phone_open
		_hud.set_phone_open(_player_state.phone_open)
		if _player_state.phone_open:
			_anomaly_dir.try_resolve_with_action("check_phone")
	elif event.is_action_pressed("check_ticket"):
		var t: Ticket = _player_state.ticket
		var valid: bool = t.is_valid_for(_journey.route.destination)
		_hud.set_ticket_open(not _hud.is_ticket_open(), _ticket_text(t), valid)
		if _hud.is_ticket_open():
			_anomaly_dir.try_resolve_with_action("check_ticket")
	elif event is InputEventKey and event.pressed and not event.echo and (event as InputEventKey).physical_keycode == KEY_H:
		_hud.toggle_controls_chip()
	elif event.is_action_pressed("debug_overlay"):
		_debug_visible = not _debug_visible
	elif event.is_action_pressed("item_1"):
		_player_state.use_item_slot(0)
	elif event.is_action_pressed("item_2"):
		_player_state.use_item_slot(1)
	elif event.is_action_pressed("item_3"):
		_player_state.use_item_slot(2)
	elif event.is_action_pressed("item_4"):
		_player_state.use_item_slot(3)


func _physics_process(delta: float) -> void:
	if _paused:
		return

	_journey.tick(delta)
	var spd: float = _train.current_speed_mps
	_player.train_speed_mps = spd
	var halted: bool = _journey.state == JourneyDirector.State.HALTED
	_player.set_context(_journey.in_coach13, halted, _scroller.platform_side if halted else 0.0, _halt_station_name)
	_scroller.tick(delta, spd)
	_update_rain(spd)
	_coach.tick(delta, spd, Config.reduce_flicker, _player.global_position, _passengers_stare)
	_audio_dir.set_halted(_journey.state == JourneyDirector.State.HALTED)
	_audio_dir.update_mix(delta, spd, _player_state.neend, _player_state.dhadkan, _player.get_door_proximity(), _journey.in_coach13)
	_journey.player_on_platform = halted and _player.is_outside()
	_update_halt_ui(halted)

	if _player_state.neend >= _story.next_neend:
		_deliver(_story.check_neend(_player_state.neend))
	_update_post_fx(delta)
	_update_ui(delta)


func _build_world_pipeline() -> void:
	_sub_container = SubViewportContainer.new()
	_sub_container.set_anchors_preset(Control.PRESET_FULL_RECT)
	_sub_container.stretch = true
	_sub_container.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	add_child(_sub_container)

	if ResourceLoader.exists("res://assets/shaders/shd_post_process.gdshader"):
		_post_mat = ShaderMaterial.new()
		_post_mat.shader = load("res://assets/shaders/shd_post_process.gdshader") as Shader
		_sub_container.material = _post_mat

	_sub_viewport = SubViewport.new()
	_sub_viewport.size = Vector2i(960, 540)
	_sub_viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	_sub_viewport.audio_listener_enable_3d = true
	_sub_container.add_child(_sub_viewport)

	# Monsoon night environment with exponential depth fog
	_world_env = WorldEnvironment.new()
	_world_env.environment = NightLook.make_environment()
	_sub_viewport.add_child(_world_env)

	_coach = CoachBuilder.new()
	_sub_viewport.add_child(_coach)

	_scroller = WorldScroller.new()
	_sub_viewport.add_child(_scroller)

	_player = PlayerController.new()
	_player.position = Vector3(0.0, 0.1, 1.5)
	_sub_viewport.add_child(_player)

	# Two exterior rain volumes, one per side of the coach (specs §9.8). They never overlap
	# the coach, and they step outward past the platform roof while a station is alongside.
	_rain_left = _make_exterior_rain()
	_sub_viewport.add_child(_rain_left)
	_rain_right = _make_exterior_rain()
	_sub_viewport.add_child(_rain_right)
	_update_rain(0.0)


func _make_exterior_rain() -> GPUParticles3D:
	var rp: GPUParticles3D = GPUParticles3D.new()
	rp.amount = 420
	rp.lifetime = GameData.get_balance("weather", "rain_lifetime_s", 0.75)
	var half_len: float = GameData.get_balance("weather", "rain_half_length_z", 14.0)
	var outer: float = GameData.get_balance("weather", "rain_sheltered_outer_x", 11.0)
	var top_y: float = GameData.get_balance("weather", "rain_top_y", 3.9)
	# Generous cull box: drops fall ~10 m and drift up to ~20 m backwards at full speed.
	rp.visibility_aabb = AABB(Vector3(-outer, -top_y - 8.0, -half_len - 24.0), Vector3(outer * 2.0, top_y + 10.0, half_len * 2.0 + 48.0))
	var pm: ParticleProcessMaterial = ParticleProcessMaterial.new()
	pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	pm.spread = 3.0
	# Streaks tilt along their velocity, so rain slants past the windows as the train moves.
	pm.particle_flag_align_y = true
	rp.process_material = pm
	var rm: BoxMesh = NightLook.make_rain_mesh()
	rp.draw_pass_1 = rm
	return rp


## Re-aims both rain volumes for the current train speed and station shelter.
## Only touches the particle materials when the 1 m/s speed bucket or shelter side changes.
func _update_rain(speed_mps: float) -> void:
	if _rain_left == null or _rain_right == null:
		return
	var shelter: float = _scroller.get_shelter_side(GameData.get_balance("weather", "shelter_range_m", 45.0)) if _scroller != null else 0.0
	var bucket: int = int(speed_mps)
	if bucket == _rain_speed_bucket and shelter == _rain_shelter_side:
		return
	_rain_speed_bucket = bucket
	_rain_shelter_side = shelter
	var spd: float = float(bucket)
	var fall: float = GameData.get_balance("weather", "rain_fall_mps", 13.0)
	var top_y: float = GameData.get_balance("weather", "rain_top_y", 3.9)
	var half_len: float = GameData.get_balance("weather", "rain_half_length_z", 14.0)
	var lifetime: float = GameData.get_balance("weather", "rain_lifetime_s", 0.75)
	# In the coach's frame the air (and the rain in it) rushes backwards (+Z) at train speed.
	var vel: Vector3 = Vector3(0.0, -fall, spd)
	for i: int in range(2):
		var rp: GPUParticles3D = _rain_left if i == 0 else _rain_right
		var side: float = -1.0 if i == 0 else 1.0
		var sheltered: bool = shelter == side
		var inner: float = GameData.get_balance("weather", "rain_sheltered_inner_x" if sheltered else "rain_inner_x", 6.7 if sheltered else 2.45)
		var outer: float = GameData.get_balance("weather", "rain_sheltered_outer_x" if sheltered else "rain_outer_x", 11.0 if sheltered else 6.4)
		# Spawn further forward at speed so the drift keeps rain alongside the coach.
		rp.position = Vector3(side * (inner + outer) * 0.5, top_y, -spd * lifetime * 0.5)
		var pm: ParticleProcessMaterial = rp.process_material as ParticleProcessMaterial
		pm.emission_box_extents = Vector3((outer - inner) * 0.5, 0.35, half_len)
		pm.direction = vel.normalized()
		pm.initial_velocity_min = vel.length() * 0.9
		pm.initial_velocity_max = vel.length() * 1.1


func _build_directors() -> void:
	_train = TrainController.new()
	add_child(_train)
	_player_state = PlayerState.new()
	add_child(_player_state)
	_player.bind_state(_player_state)
	_anomaly_dir = AnomalyDirector.new()
	add_child(_anomaly_dir)
	_rules_sys = RulesSystem.new()
	add_child(_rules_sys)
	_announce_sys = AnnouncementSystem.new()
	add_child(_announce_sys)
	_audio_dir = AudioDirector.new()
	add_child(_audio_dir)
	_journey = JourneyDirector.new()
	add_child(_journey)


func _build_ui() -> void:
	_hud = Hud.new()
	add_child(_hud)
	_hud.resume_requested.connect(_toggle_pause)
	_hud.menu_requested.connect(func() -> void:
		get_tree().paused = false
		SceneRouter.change_to("res://scenes/menu/main_menu.tscn"))


func _connect_signals() -> void:
	_player.interaction_requested.connect(_on_player_interact)
	_audio_dir.rail_joint_crossed.connect(_on_rail_joint_crossed)
	_player.footstep.connect(_audio_dir.play_footstep)
	_player.breath.connect(_audio_dir.play_breath)
	_anomaly_dir.anomaly_effect_requested.connect(_on_anomaly_effect)
	Events.interact_prompt_changed.connect(func(t: String) -> void: _hud.set_prompt(t))
	Events.subtitle_shown.connect(_hud.show_subtitle)
	Events.sound_caption_shown.connect(_hud.show_caption)
	Events.station_approaching.connect(_on_station_approaching)
	Events.station_arrived.connect(_on_station_arrived)
	Events.station_departed.connect(_on_station_departed)
	Events.blink_started.connect(func(_d: float) -> void: _blink_target = 1.0)
	Events.blink_ended.connect(func() -> void: _blink_target = 0.0)
	Events.coach13_entered.connect(func() -> void:
		_coach.set_coach13_mode(true)
		_audio_dir.play_stinger(&"drop"))
	Events.coach13_escaped.connect(func() -> void: _coach.set_coach13_mode(false))
	Events.ending_triggered.connect(func(_id: String) -> void: SceneRouter.change_to("res://scenes/endings/ending_screen.tscn"))
	Events.graphics_preset_changed.connect(func(_p: StringName) -> void: _apply_graphics_preset())


func _on_rail_joint_crossed(intensity: float) -> void:
	if _coach != null:
		_coach.add_rail_jolt(intensity)
	if _player != null:
		_player.add_jolt(intensity)


func _on_player_interact(action: StringName) -> void:
	match action:
		&"sit":
			_player_state.set_posture(&"sit")
			_player.is_locked_in_seat = true
		&"stand":
			_player_state.set_posture(&"stand")
			_player.is_locked_in_seat = false
			_anomaly_dir.try_resolve_with_action("stand_up")
		&"toggle_strap":
			var next_p: StringName = &"stand" if _player_state.posture == &"strap" else &"strap"
			_player_state.set_posture(next_p)
			_anomaly_dir.try_resolve_with_action("hold_strap")
		&"toggle_door":
			var next_p: StringName = &"stand" if _player_state.posture == &"door" else &"door"
			_player_state.set_posture(next_p)
			_anomaly_dir.try_resolve_with_action("stand_at_door")
		&"alight":
			# Step across the gap onto the platform, square to the nearest doorway.
			var side: float = _scroller.platform_side
			_player_state.set_posture(&"stand")
			_player.step_to(Vector3(side * 2.7, _player.position.y, _nearest_door_z(_player.position.z)), GameData.get_balance("train", "step_off_s", 0.55))
			_audio_dir.play_footstep(false)
		&"board":
			var side_b: float = signf(_player.position.x)
			_player.step_to(Vector3(side_b * 1.1, _player.position.y, _nearest_door_z(_player.position.z)), GameData.get_balance("train", "step_off_s", 0.55))
			_audio_dir.play_footstep(false)
		&"coach_forward":
			_change_coach(true)
		&"coach_back":
			_change_coach(false)
		&"escape_coach13":
			_journey.escape_coach13()


func _on_anomaly_effect(anom_def: Dictionary, active: bool) -> void:
	var aid: String = str(anom_def.get("id", ""))
	_coach.apply_anomaly(anom_def, active)
	if aid == "anom_passenger_stare":
		_passengers_stare = active
	elif aid == "anom_water_rising":
		_scroller.set_water_rise(active)
	elif aid == "anom_rhythm_skip":
		_audio_dir.rhythm_anomaly_mode = "skip" if active else ""
	elif aid == "anom_rhythm_double":
		_audio_dir.rhythm_anomaly_mode = "double" if active else ""
	elif aid == "anom_fan_stop_all":
		_audio_dir.set_fans_on(not active)
	elif aid == "anom_horn_double" and active:
		_audio_dir.play_horn(2)
	elif aid == "anom_ticket_corrupt_date" and active:
		_player_state.ticket.corrupt("date", "19-12-2016")
	if active:
		_player_state.add_dhadkan(8.0)
		if not _first_anomaly_seen:
			_first_anomaly_seen = true
			_deliver(_story.fire("anomaly_first"))


func _on_station_approaching(station_code: String, door_side: StringName) -> void:
	# The platform appears exactly at the train's stopping mark, so it glides in and stops alongside.
	_scroller.spawn_station(station_code, door_side, int(_journey.clock_minutes), _train.stop_remaining_m)
	var names: Dictionary = Network.get_station(station_code).get("name", {}) as Dictionary
	var stops_left: int = _journey.route.all_stops.size() - 1 - (_journey.current_stop_index + 1)
	var kicker: String = tr("HUD_NEXT_IS_YOURS") if station_code == _journey.route.destination else tr("HUD_NEXT_STATION") % [stops_left, _dest_name.to_upper()]
	_hud.show_station_banner(kicker, str(names.get("en", station_code)).to_upper(), str(names.get("mr", "")), _line_color(), GameData.get_balance("story", "banner_hold_s", 4.0))
	var biome: String = _journey.get_current_biome()
	_scroller.set_biome(biome)
	_swap_lut_for_biome(biome)


func _on_station_arrived(station_code: String) -> void:
	_halt_station_name = _station_en(station_code)
	_departure_warned = false
	var side_key: String = "SIDE_RIGHT" if _scroller.platform_side > 0.0 else "SIDE_LEFT"
	var names: Dictionary = Network.get_station(station_code).get("name", {}) as Dictionary
	_hud.show_station_banner(tr("HUD_ARRIVED") % tr(side_key), _halt_station_name.to_upper(), str(names.get("mr", "")), _line_color(), GameData.get_balance("story", "banner_hold_s", 4.0))
	_audio_dir.play_door(true)
	if station_code == _journey.route.destination:
		_hud.set_objective(tr("OBJ_YOUR_STOP") % tr(side_key))


func _on_station_departed(_station_code: String) -> void:
	_scroller.release_station()
	_halt_station_name = ""
	_hud.set_halt_status("", false)
	_hud.set_objective(tr("OBJ_REACH") % _dest_name)


## Halt countdown chip, the guard's whistle before departure, and a shout if you're still outside.
func _update_halt_ui(halted: bool) -> void:
	if not halted:
		return
	var left: float = _journey.get_halt_remaining()
	var warn_s: float = GameData.get_balance("train", "departure_warning_s", 7.0)
	var urgent: bool = left <= warn_s
	_hud.set_halt_status("%s  ·  %s" % [_halt_station_name.to_upper(), tr("HUD_DEPARTS_IN") % int(ceil(left))], urgent)
	if urgent and not _departure_warned:
		_departure_warned = true
		_audio_dir.play_whistle()
		if _player.is_outside() and not _journey.is_at_destination():
			_hud.set_objective(tr("OBJ_GET_BACK_ON"))


## Walks through a connecting door into the neighbouring coach of the rake (the cab and the
## last coach's doors are locked). The leaf slides open (Blender clip), the player steps into
## the gangway, and arrives through the far coach's door, which slides shut behind them.
func _change_coach(forward: bool) -> void:
	if _changing_coach or _player.is_stepping():
		return
	var target: int = _journey.coach_number + (-1 if forward else 1)
	if target < 1 or target > _player.rake_coaches:
		_audio_dir.play_door_locked()
		_hud.notify(tr("HUD_COACH") % _journey.coach_number, tr("MSG_CAB_LOCKED" if forward else "MSG_REAR_LOCKED"), 3.0)
		return
	_changing_coach = true
	_player_state.set_posture(&"stand")
	_player.is_locked_in_seat = false
	var open_s: float = _coach.set_end_door(forward, true)
	_audio_dir.play_door(true)
	await get_tree().create_timer(open_s * 0.7).timeout
	var end_z: float = (-1.0 if forward else 1.0) * (CoachBuilder.HALF_L + 0.6)
	var fade_s: float = GameData.get_balance("train", "coach_change_fade_s", 0.35)
	_player.step_to(Vector3(0.0, _player.position.y, end_z), 0.7)
	await get_tree().create_timer(0.7 - fade_s).timeout
	await _hud.fade_to(1.0, fade_s).finished
	_journey.coach_number = target
	_player.coach_number = target
	_coach.set_coach_number(target)
	_coach.reset_end_doors()
	# Enter the new coach through the opposite bulkhead, already a step inside.
	_player.position = Vector3(0.0, _player.position.y, (1.0 if forward else -1.0) * (CoachBuilder.HALF_L - 1.1))
	_hud.fade_to(0.0, fade_s)
	_hud.show_caption(tr("HUD_COACH") % target, 2.0)
	_coach.snap_end_door(not forward, true)
	await get_tree().create_timer(0.25).timeout
	_coach.set_end_door(not forward, false)
	_audio_dir.play_door(false)
	_changing_coach = false


func _nearest_door_z(z: float) -> float:
	var best: float = CoachBuilder.DOOR_Z[0]
	for dz: float in CoachBuilder.DOOR_Z:
		if absf(dz - z) < absf(best - z):
			best = dz
	return best


func _station_en(code: String) -> String:
	return str((Network.get_station(code).get("name", {}) as Dictionary).get("en", code))


func _line_color() -> Color:
	if _journey.route == null or _journey.route.legs.is_empty():
		return UiTheme.AMBER
	var leg: RouteLeg = _journey.route.legs[0]
	for l: RouteLeg in _journey.route.legs:
		if l.stops.has(_journey.get_next_stop_code()) or l.stops.has(_journey.get_current_stop_code()):
			leg = l
			break
	var line: Dictionary = Network.get_line(leg.line_id)
	var hex: String = str(line.get("color", ""))
	return Color.from_string(hex, UiTheme.AMBER) if hex != "" else UiTheme.AMBER


func _update_post_fx(delta: float) -> void:
	if _post_mat == null:
		return
	_post_time += delta
	_blink_visual = lerpf(_blink_visual, _blink_target, delta * 14.0)
	var neend_n: float = _player_state.neend / 100.0
	var dhadkan_n: float = _player_state.dhadkan / 100.0
	var door_p: float = _player.get_door_proximity()
	var spec: Dictionary = Config.get_preset_spec()

	_post_mat.set_shader_parameter("time_sec", _post_time)
	_post_mat.set_shader_parameter("blink_amount", 0.0 if Config.reduce_flicker else _blink_visual)
	_post_mat.set_shader_parameter("vignette_strength", 0.34 + dhadkan_n * 0.42)
	_post_mat.set_shader_parameter("chromatic_aberration", 0.0 if Config.reduce_flicker else (0.001 + neend_n * 0.0045))
	_post_mat.set_shader_parameter("neend_blur", maxf(0.0, (neend_n - 0.35) / 0.65) if bool(spec["neend_blur"]) else 0.0)
	# Water on the lens only when actually braced in the open doorway of a moving train,
	# not merely sitting near a door (that smeared "rain" across the coach interior).
	var lens_min_spd: float = GameData.get_balance("weather", "lens_rain_min_speed_mps", 1.0)
	var at_door: bool = _player_state.posture == &"door" and _train.current_speed_mps > lens_min_spd
	_post_mat.set_shader_parameter("lens_rain", door_p * 0.85 if at_door and not _journey.in_coach13 else 0.0)
	_post_mat.set_shader_parameter("coach13_tint", 1.0 if _journey.in_coach13 else 0.0)


func _update_ui(_delta: float) -> void:
	if _hud.is_phone_open():
		_hud.update_phone(_phone_data())
	if _debug_visible:
		var static_mb: float = float(Performance.get_monitor(Performance.MEMORY_STATIC)) / (1024.0 * 1024.0)
		var vram_mb: float = float(Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED)) / (1024.0 * 1024.0)
		var draws: int = int(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME))
		var prims: int = int(Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME))
		_hud.set_debug(true, (
			"FPS: %d  |  Static RAM: %.1f MB  |  VRAM: %.1f MB\n"
			+ "Draws: %d  |  Prims: %d  |  Preset: %s (%dx%d)\n"
			+ "Neend: %.1f  |  Dhadkan: %.1f  |  Speed: %.1f m/s  |  Active Anom: %d\n"
			+ "Seed: %s"
		) % [
			Engine.get_frames_per_second(), static_mb, vram_mb,
			draws, prims, String(Config.graphics_preset).to_upper(),
			_sub_viewport.size.x, _sub_viewport.size.y,
			_player_state.neend, _player_state.dhadkan,
			_train.current_speed_mps, _anomaly_dir.active_anomalies.size(),
			_journey.rng_streams.seed_text,
		])
	else:
		_hud.set_debug(false, "")


func _phone_data() -> Dictionary:
	var mins: int = int(_journey.clock_minutes)
	var next_code: String = _journey.get_next_stop_code()
	var names: Dictionary = (Network.get_station(next_code).get("name", {}) as Dictionary) if next_code != "" else {}
	var stops: PackedStringArray = _journey.route.all_stops
	var idx: int = stops.find(next_code)
	var upcoming: PackedStringArray = PackedStringArray()
	if idx >= 0:
		for i: int in range(idx + 1, mini(idx + 4, stops.size())):
			upcoming.append("·  " + str((Network.get_station(stops[i]).get("name", {}) as Dictionary).get("en", stops[i])))
	return {
		"time": "%02d:%02d" % [(mins / 60) % 24, mins % 60],
		"battery": _player_state.battery,
		"next_en": "TERMINUS" if next_code == "" else str(names.get("en", next_code)),
		"next_mr": str(names.get("mr", "")),
		"progress": "" if idx < 0 else "stop %d of %d  ·  to %s" % [idx, stops.size() - 1,
			str((Network.get_station(_journey.route.destination).get("name", {}) as Dictionary).get("en", ""))],
		"upcoming": "\n".join(upcoming),
		"torch": _player_state.torch_on,
		"neend": _player_state.neend,
		"dhadkan": _player_state.dhadkan,
	}


func _ticket_text(t: Ticket) -> String:
	var from_name: String = str((Network.get_station(t.from_code).get("name", {}) as Dictionary).get("en", t.from_code))
	var to_name: String = str((Network.get_station(t.to_code).get("name", {}) as Dictionary).get("en", t.to_code))
	return "SECOND CLASS   ADULT   ×1\n\nFROM  %s\nTO    %s\nVIA   ---\nDATE  %s\nFARE  ₹ 10.00" % [
		from_name.to_upper(), to_name.to_upper(), t.date_text]


func _apply_graphics_preset() -> void:
	var spec: Dictionary = Config.get_preset_spec()
	var win_h: int = get_viewport().get_visible_rect().size.y as int
	var target_h: int = int(spec["target_height"])
	if target_h <= 0:
		_sub_container.stretch_shrink = 1
	else:
		_sub_container.stretch_shrink = maxi(1, int(round(float(win_h) / float(target_h))))

	if _sub_viewport != null:
		var msaa: int = int(spec["msaa"])
		_sub_viewport.msaa_3d = msaa as Viewport.MSAA
	if _rain_left != null:
		_rain_left.amount = maxi(120, int(spec["rain_count"]) / 2)
	if _rain_right != null:
		_rain_right.amount = maxi(120, int(spec["rain_count"]) / 2)
	if _world_env != null and _world_env.environment != null:
		_world_env.environment.fog_density = float(spec["fog_density"]) * GameData.get_balance("render", "fog_density_scale", 1.0)
		_world_env.environment.glow_enabled = bool(spec.get("glow", false))
	if _coach != null:
		_coach.apply_light_budget(int(spec["max_lights"]))
	if _post_mat != null:
		_post_mat.set_shader_parameter("enable_full_fx", bool(spec["post_full"]))


func _swap_lut_for_biome(biome_id: String) -> void:
	if _post_mat == null or biome_id == _current_lut_biome:
		return
	var path: String = "res://assets/textures/lut/lut_%s.png" % biome_id
	if not ResourceLoader.exists(path):
		path = "res://assets/textures/lut/lut_harbour_docks.png"
	if ResourceLoader.exists(path):
		_post_mat.set_shader_parameter("lut_tex", load(path))
		_current_lut_biome = biome_id


func _toggle_pause() -> void:
	_paused = not _paused
	_hud.set_paused(_paused)
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE if _paused else Input.MOUSE_MODE_CAPTURED
