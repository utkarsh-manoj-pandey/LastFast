## Main Run scene: wires SubViewport low-res pipeline, post FX, simulation, and UI.
extends Node

var _sub_container: SubViewportContainer = null
var _sub_viewport: SubViewport = null
var _post_mat: ShaderMaterial = null
var _world_env: WorldEnvironment = null
var _rain_left: GPUParticles3D = null
var _rain_right: GPUParticles3D = null
var _controls_panel: PanelContainer = null
var _controls_timer: float = 12.0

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

# UI nodes (crisp native resolution)
var _prompt_label: Label = null
var _subtitle_label: Label = null
var _caption_label: Label = null
var _phone_panel: PanelContainer = null
var _phone_body: Label = null
var _ticket_panel: PanelContainer = null
var _ticket_body: Label = null
var _pause_panel: PanelContainer = null
var _debug_label: Label = null

var _blink_visual: float = 0.0
var _blink_target: float = 0.0
var _subtitle_timer: float = 0.0
var _caption_timer: float = 0.0
var _post_time: float = 0.0
var _passengers_stare: bool = false
var _debug_visible: bool = false
var _paused: bool = false
var _current_lut_biome: String = ""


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
	_coach.set_rules_text(_rules_sys.active_rules)
	_swap_lut_for_biome(_journey.get_current_biome())
	_scroller.set_biome(_journey.get_current_biome())
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("pause"):
		_toggle_pause()
	elif event.is_action_pressed("phone_toggle") and not _paused:
		_player_state.phone_open = not _player_state.phone_open
		_phone_panel.visible = _player_state.phone_open
		if _player_state.phone_open:
			_anomaly_dir.try_resolve_with_action("check_phone")
	elif event.is_action_pressed("check_ticket") and not _paused:
		_ticket_panel.visible = not _ticket_panel.visible
		if _ticket_panel.visible:
			_anomaly_dir.try_resolve_with_action("check_ticket")
	elif event is InputEventKey and event.pressed and not event.echo and (event as InputEventKey).physical_keycode == KEY_H:
		if _controls_panel != null:
			_controls_panel.visible = not _controls_panel.visible
			_controls_timer = 0.0
	elif event.is_action_pressed("debug_overlay"):
		_debug_visible = not _debug_visible
		_debug_label.visible = _debug_visible
	elif event.is_action_pressed("item_1") and not _paused:
		_player_state.use_item_slot(0)
	elif event.is_action_pressed("item_2") and not _paused:
		_player_state.use_item_slot(1)
	elif event.is_action_pressed("item_3") and not _paused:
		_player_state.use_item_slot(2)
	elif event.is_action_pressed("item_4") and not _paused:
		_player_state.use_item_slot(3)


func _physics_process(delta: float) -> void:
	if _paused:
		return

	_journey.tick(delta)
	var spd: float = _train.current_speed_mps
	_player.train_speed_mps = spd
	_player.set_context(_journey.in_coach13, _journey.state == JourneyDirector.State.HALTED)
	_scroller.tick(delta, spd)
	_coach.tick(delta, spd, Config.reduce_flicker, _player.global_position, _passengers_stare)
	_audio_dir.update_mix(delta, spd, _player_state.neend, _player_state.dhadkan, _player.get_door_proximity(), _journey.in_coach13)
	_journey.player_on_platform = _journey.state == JourneyDirector.State.HALTED and _player.position.x < -1.8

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
	var env: Environment = Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color(0.016, 0.024, 0.046)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.08, 0.12, 0.18)
	env.ambient_light_energy = 0.52
	env.fog_enabled = true
	env.fog_light_color = Color(0.035, 0.052, 0.086)
	env.fog_density = 0.045
	_world_env.environment = env
	_sub_viewport.add_child(_world_env)

	_coach = CoachBuilder.new()
	_sub_viewport.add_child(_coach)

	_scroller = WorldScroller.new()
	_sub_viewport.add_child(_scroller)

	_player = PlayerController.new()
	_player.position = Vector3(0.0, 0.1, 1.5)
	_sub_viewport.add_child(_player)

	# Two STRICTLY EXTERIOR rain emitters (|x| in [2.25, 6.45]) so zero drops enter the coach roof!
	_rain_left = _make_exterior_rain(-4.35)
	_sub_viewport.add_child(_rain_left)
	_rain_right = _make_exterior_rain(4.35)
	_sub_viewport.add_child(_rain_right)


func _make_exterior_rain(offset_x: float) -> GPUParticles3D:
	var rp: GPUParticles3D = GPUParticles3D.new()
	rp.position = Vector3(offset_x, 3.6, 0.0)
	rp.amount = 420
	rp.lifetime = 0.72
	var pm: ParticleProcessMaterial = ParticleProcessMaterial.new()
	pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	pm.emission_box_extents = Vector3(2.05, 0.35, 12.0)
	pm.direction = Vector3(0.0, -1.0, 0.42)
	pm.spread = 4.0
	pm.initial_velocity_min = 11.0
	pm.initial_velocity_max = 15.0
	rp.process_material = pm
	var rm: BoxMesh = BoxMesh.new()
	rm.size = Vector3(0.012, 0.48, 0.012)
	var rmat: StandardMaterial3D = StandardMaterial3D.new()
	rmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	rmat.albedo_color = Color(0.62, 0.78, 0.92, 0.34)
	rmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	rm.material = rmat
	rp.draw_pass_1 = rm
	return rp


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
	var ui: CanvasLayer = CanvasLayer.new()
	add_child(ui)

	# Tiny subtle centre dot
	var dot: ColorRect = ColorRect.new()
	dot.color = Color(0.9, 0.94, 0.95, 0.42)
	dot.custom_minimum_size = Vector2(4.0, 4.0)
	dot.set_anchors_preset(Control.PRESET_CENTER)
	dot.offset_left = -2.0
	dot.offset_top = -2.0
	dot.offset_right = 2.0
	dot.offset_bottom = 2.0
	ui.add_child(dot)

	_prompt_label = Label.new()
	_prompt_label.set_anchors_preset(Control.PRESET_CENTER)
	_prompt_label.offset_left = -240.0
	_prompt_label.offset_top = 36.0
	_prompt_label.offset_right = 240.0
	_prompt_label.offset_bottom = 72.0
	_prompt_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_prompt_label.add_theme_font_size_override("font_size", 18)
	_prompt_label.add_theme_color_override("font_color", Color(0.98, 0.88, 0.56))
	ui.add_child(_prompt_label)

	# Subtitle bar
	_subtitle_label = Label.new()
	_subtitle_label.set_anchors_preset(Control.PRESET_BOTTOM_WIDE)
	_subtitle_label.offset_left = 120.0
	_subtitle_label.offset_right = -120.0
	_subtitle_label.offset_top = -92.0
	_subtitle_label.offset_bottom = -28.0
	_subtitle_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_subtitle_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_subtitle_label.add_theme_font_size_override("font_size", 17)
	_subtitle_label.add_theme_color_override("font_color", Color(0.95, 0.96, 0.92))
	ui.add_child(_subtitle_label)

	_caption_label = Label.new()
	_caption_label.set_anchors_preset(Control.PRESET_BOTTOM_WIDE)
	_caption_label.offset_top = -120.0
	_caption_label.offset_bottom = -94.0
	_caption_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_caption_label.add_theme_font_size_override("font_size", 14)
	_caption_label.add_theme_color_override("font_color", Color(0.75, 0.82, 0.9))
	ui.add_child(_caption_label)

	# Phone UI (Pudhil Station app)
	_phone_panel = _make_overlay_panel(ui, Vector2(290.0, 420.0), Color(0.03, 0.05, 0.07, 0.94))
	_phone_panel.set_anchors_preset(Control.PRESET_BOTTOM_RIGHT)
	_phone_panel.offset_left = -318.0
	_phone_panel.offset_top = -448.0
	_phone_panel.offset_right = -28.0
	_phone_panel.offset_bottom = -28.0
	_phone_panel.visible = false
	_phone_body = Label.new()
	_phone_body.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_phone_body.add_theme_font_size_override("font_size", 15)
	_phone_panel.add_child(_phone_body)

	# Ticket inspection panel
	_ticket_panel = _make_overlay_panel(ui, Vector2(360.0, 210.0), Color(0.86, 0.82, 0.68, 0.96))
	_ticket_panel.set_anchors_preset(Control.PRESET_CENTER)
	_ticket_panel.offset_left = -180.0
	_ticket_panel.offset_top = -105.0
	_ticket_panel.offset_right = 180.0
	_ticket_panel.offset_bottom = 105.0
	_ticket_panel.visible = false
	_ticket_body = Label.new()
	_ticket_body.add_theme_color_override("font_color", Color(0.12, 0.1, 0.08))
	_ticket_body.add_theme_font_size_override("font_size", 16)
	_ticket_panel.add_child(_ticket_body)

	# Pause overlay with full Controls card
	_pause_panel = _make_overlay_panel(ui, Vector2(440.0, 390.0), Color(0.03, 0.04, 0.07, 0.96))
	_pause_panel.set_anchors_preset(Control.PRESET_CENTER)
	_pause_panel.offset_left = -220.0
	_pause_panel.offset_top = -195.0
	_pause_panel.offset_right = 220.0
	_pause_panel.offset_bottom = 195.0
	_pause_panel.visible = false
	var pv: VBoxContainer = VBoxContainer.new()
	pv.add_theme_constant_override("separation", 10)
	_pause_panel.add_child(pv)
	var p_ctrl: Label = Label.new()
	p_ctrl.text = (
		"CONTROLS\n"
		+ "WASD: Walk   •   Mouse: Look   •   Shift: Run   •   C: Crouch\n"
		+ "E: Sit / Strap / Open Door / Alight / Escape Coach 13\n"
		+ "Tab: Phone   •   F: Torch   •   T: Ticket   •   Space: Breathe\n"
		+ "1 / 2: Chai / Water   •   H: Toggle Key Hint   •   F3: Perf Stats"
	)
	p_ctrl.add_theme_font_size_override("font_size", 13)
	p_ctrl.add_theme_color_override("font_color", Color(0.82, 0.88, 0.92))
	pv.add_child(p_ctrl)
	var p_res: Button = Button.new()
	p_res.text = tr("UI_PAUSE_RESUME")
	p_res.pressed.connect(_toggle_pause)
	pv.add_child(p_res)
	var p_sway: CheckButton = CheckButton.new()
	p_sway.text = tr("UI_SETTINGS_SWAY")
	p_sway.button_pressed = Config.camera_sway_enabled
	p_sway.toggled.connect(func(on: bool) -> void: Config.camera_sway_enabled = on; Config.save_settings())
	pv.add_child(p_sway)
	var p_flick: CheckButton = CheckButton.new()
	p_flick.text = tr("UI_SETTINGS_REDUCE_FLICKER")
	p_flick.button_pressed = Config.reduce_flicker
	p_flick.toggled.connect(func(on: bool) -> void: Config.reduce_flicker = on; Config.save_settings())
	pv.add_child(p_flick)
	var p_menu: Button = Button.new()
	p_menu.text = tr("UI_PAUSE_MENU")
	p_menu.pressed.connect(func() -> void: SceneRouter.change_to("res://scenes/menu/main_menu.tscn"))
	pv.add_child(p_menu)

	# Brief fade-away controls chip on bottom-left (toggle anytime with [H])
	_controls_panel = _make_overlay_panel(ui, Vector2(350.0, 82.0), Color(0.02, 0.03, 0.05, 0.72))
	_controls_panel.set_anchors_preset(Control.PRESET_BOTTOM_LEFT)
	_controls_panel.offset_left = 18.0
	_controls_panel.offset_top = -100.0
	_controls_panel.offset_right = 368.0
	_controls_panel.offset_bottom = -18.0
	var c_lbl: Label = Label.new()
	c_lbl.text = "WASD Move  •  Mouse Look  •  E Interact  •  Tab Phone\nF Torch  •  T Ticket  •  Space Breathe  •  Esc Pause  •  H Hide"
	c_lbl.add_theme_font_size_override("font_size", 12)
	c_lbl.add_theme_color_override("font_color", Color(0.84, 0.90, 0.94, 0.9))
	_controls_panel.add_child(c_lbl)

	# Debug / Perf overlay (F3)
	_debug_label = Label.new()
	_debug_label.position = Vector2(14.0, 12.0)
	_debug_label.add_theme_font_size_override("font_size", 13)
	_debug_label.add_theme_color_override("font_color", Color(0.58, 0.96, 0.65))
	_debug_label.visible = false
	ui.add_child(_debug_label)


func _connect_signals() -> void:
	_player.interaction_requested.connect(_on_player_interact)
	_anomaly_dir.anomaly_effect_requested.connect(_on_anomaly_effect)
	Events.interact_prompt_changed.connect(func(t: String) -> void: _prompt_label.text = t)
	Events.subtitle_shown.connect(_on_subtitle)
	Events.sound_caption_shown.connect(_on_caption)
	Events.station_approaching.connect(_on_station_approaching)
	Events.blink_started.connect(func(_d: float) -> void: _blink_target = 1.0)
	Events.blink_ended.connect(func() -> void: _blink_target = 0.0)
	Events.coach13_entered.connect(func() -> void: _coach.set_coach13_mode(true))
	Events.coach13_escaped.connect(func() -> void: _coach.set_coach13_mode(false))
	Events.ending_triggered.connect(func(_id: String) -> void: SceneRouter.change_to("res://scenes/endings/ending_screen.tscn"))
	Events.graphics_preset_changed.connect(func(_p: StringName) -> void: _apply_graphics_preset())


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
			_player.position.x = -3.1
		&"board":
			_player.position.x = -1.1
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
	elif aid == "anom_horn_double" and active:
		_audio_dir.play_horn(2)
	elif aid == "anom_ticket_corrupt_date" and active:
		_player_state.ticket.corrupt("date", "19-12-2016")
	if active:
		_player_state.add_dhadkan(8.0)


func _on_station_approaching(station_code: String, door_side: StringName) -> void:
	_scroller.spawn_station(station_code, door_side, int(_journey.clock_minutes))
	var biome: String = _journey.get_current_biome()
	_scroller.set_biome(biome)
	_swap_lut_for_biome(biome)


func _on_subtitle(speaker: String, language: String, text: String, duration_s: float) -> void:
	if not Config.subtitles_enabled:
		return
	_subtitle_label.text = "[%s] (%s) %s" % [speaker, language, text]
	_subtitle_timer = duration_s


func _on_caption(text: String, duration_s: float) -> void:
	if not Config.subtitles_enabled:
		return
	_caption_label.text = text
	_caption_timer = duration_s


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
	_post_mat.set_shader_parameter("lens_rain", door_p * 0.85 if not _journey.in_coach13 else 0.0)
	_post_mat.set_shader_parameter("coach13_tint", 1.0 if _journey.in_coach13 else 0.0)


func _update_ui(delta: float) -> void:
	if _subtitle_timer > 0.0:
		_subtitle_timer -= delta
		if _subtitle_timer <= 0.0:
			_subtitle_label.text = ""
	if _caption_timer > 0.0:
		_caption_timer -= delta
		if _caption_timer <= 0.0:
			_caption_label.text = ""
	if _controls_timer > 0.0 and _controls_panel != null:
		_controls_timer -= delta
		if _controls_timer <= 0.0:
			_controls_panel.visible = false

	if _phone_panel.visible:
		var mins: int = int(_journey.clock_minutes)
		var next_code: String = _journey.get_next_stop_code()
		var next_name: String = "TERMINUS" if next_code == "" else str((Network.get_station(next_code)["name"] as Dictionary)["en"])
		_phone_body.text = (
			"PUDHIL STATION\n"
			+ "------------------------\n"
			+ "TIME:  %02d:%02d\n"
			+ "BATT:  %.0f%%\n"
			+ "NEXT:  %s\n"
			+ "TORCH: %s [F]\n\n"
			+ "Aai (23:48):\nGhar pahunch ke message karna.\n\n"
			+ "Neend: %.0f%% | Dhadkan: %.0f%%\n"
			+ "[1] Chai  [2] Water  [T] Ticket"
		) % [
			(mins / 60) % 24, mins % 60,
			_player_state.battery,
			next_name,
			"ON" if _player_state.torch_on else "OFF",
			_player_state.neend,
			_player_state.dhadkan,
		]

	if _ticket_panel.visible:
		var t: Ticket = _player_state.ticket
		_ticket_body.text = (
			"MUMBAI SUBURBAN RAIL\n"
			+ "SECOND CLASS  •  SINGLE\n"
			+ "-----------------------------\n"
			+ "FROM:  %s\n"
			+ "TO:    %s\n"
			+ "DATE:  %s\n"
			+ "STATUS: %s\n\n"
			+ "[T] Close Ticket"
		) % [t.from_code, t.to_code, t.date_text, "VALID" if t.is_valid_for(_journey.route.destination) else "DATE MISMATCH"]

	if _debug_visible:
		var static_mb: float = float(Performance.get_monitor(Performance.MEMORY_STATIC)) / (1024.0 * 1024.0)
		var vram_mb: float = float(Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED)) / (1024.0 * 1024.0)
		var draws: int = int(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME))
		var prims: int = int(Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME))
		_debug_label.text = (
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
		]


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
		_world_env.environment.fog_density = float(spec["fog_density"])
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
	_pause_panel.visible = _paused
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE if _paused else Input.MOUSE_MODE_CAPTURED


func _make_overlay_panel(parent: Node, min_size: Vector2, bg_col: Color) -> PanelContainer:
	var p: PanelContainer = PanelContainer.new()
	p.custom_minimum_size = min_size
	var sb: StyleBoxFlat = StyleBoxFlat.new()
	sb.bg_color = bg_col
	sb.border_color = Color(0.28, 0.36, 0.42)
	sb.set_border_width_all(2)
	sb.content_margin_left = 16
	sb.content_margin_right = 16
	sb.content_margin_top = 14
	sb.content_margin_bottom = 14
	p.add_theme_stylebox_override("panel", sb)
	parent.add_child(p)
	return p
