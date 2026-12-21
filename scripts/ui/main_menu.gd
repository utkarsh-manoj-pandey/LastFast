## Title screen (README §2 Scene 0): a live rainy coach behind a glowing LED indicator board
## whose rows are the menu. Board text glitches between "???" and real destinations.
extends Control

const BOARD_GLITCH_EVERY_S: float = 3.2
const BOARD_GLITCH_HOLD_S: float = 0.22
const GLITCH_WORDS: PackedStringArray = ["KURLA", "PANVEL", "???", "THANE", "CARSHED", "???", "GHAR"]

var _led_mat: ShaderMaterial = null
var _post_mat: ShaderMaterial = null
var _coach: CoachBuilder = null
var _scroller: WorldScroller = null
var _camera: Camera3D = null
var _time: float = 0.0
var _board_label: Label = null
var _glitch_t: float = 0.0
var _glitch_i: int = 0
var _rows: Array[Button] = []
var _overlay: Control = null
var _menu_rng: RandomNumberGenerator = RandomNumberGenerator.new()


func _ready() -> void:
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	_menu_rng.seed = 1300
	_build_live_3d_backdrop()
	_build_ui()
	_animate_in()


func _process(delta: float) -> void:
	_time += delta
	if _led_mat != null:
		_led_mat.set_shader_parameter("time_sec", _time)
	if _post_mat != null:
		_post_mat.set_shader_parameter("time_sec", _time)
	if _coach != null:
		_coach.tick(delta, 16.0, Config.reduce_flicker, Vector3.ZERO, false)
	if _scroller != null:
		_scroller.tick(delta, 16.0)
	if _camera != null and Config.camera_sway_enabled:
		_camera.rotation.z = sin(_time * 0.9) * 0.010
		_camera.position.x = 0.42 + sin(_time * 0.45) * 0.06
		_camera.position.y = 1.44 + sin(_time * 1.7) * 0.006
	_tick_board(delta)


func _tick_board(delta: float) -> void:
	if _board_label == null:
		return
	_glitch_t += delta
	if _glitch_t > BOARD_GLITCH_EVERY_S and not Config.reduce_flicker:
		_glitch_t = -BOARD_GLITCH_HOLD_S
		_glitch_i = _menu_rng.randi_range(0, GLITCH_WORDS.size() - 1)
		_board_label.text = "00:00   S   %s   13" % GLITCH_WORDS[_glitch_i]
		_board_label.modulate = Color(1.4, 1.2, 1.1)
	elif _glitch_t >= 0.0 and _glitch_t < delta * 1.5:
		_board_label.text = "00:00   S   ???   13"
		_board_label.modulate = Color.WHITE


func _build_live_3d_backdrop() -> void:
	var svc: SubViewportContainer = SubViewportContainer.new()
	svc.set_anchors_preset(Control.PRESET_FULL_RECT)
	svc.stretch = true
	svc.stretch_shrink = 2 if Config.graphics_preset == &"potato" else 1
	svc.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	svc.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(svc)

	if ResourceLoader.exists("res://assets/shaders/shd_post_process.gdshader"):
		_post_mat = ShaderMaterial.new()
		_post_mat.shader = load("res://assets/shaders/shd_post_process.gdshader") as Shader
		_post_mat.set_shader_parameter("bloom_strength", 0.7)
		_post_mat.set_shader_parameter("vignette_strength", 0.55)
		_post_mat.set_shader_parameter("lens_rain", 0.0)
		if ResourceLoader.exists("res://assets/textures/lut/lut_harbour_docks.png"):
			_post_mat.set_shader_parameter("lut_tex", load("res://assets/textures/lut/lut_harbour_docks.png"))
		svc.material = _post_mat

	var sv: SubViewport = SubViewport.new()
	sv.size = Vector2i(1280, 720)
	sv.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	svc.add_child(sv)

	var we: WorldEnvironment = WorldEnvironment.new()
	var env: Environment = NightLook.make_environment()
	we.environment = env
	sv.add_child(we)

	_coach = CoachBuilder.new()
	sv.add_child(_coach)
	_scroller = WorldScroller.new()
	sv.add_child(_scroller)

	# Low, slightly off-axis shot down the aisle toward the open doorway on the right.
	_camera = Camera3D.new()
	_camera.position = Vector3(0.42, 1.44, 6.2)
	_camera.look_at_from_position(Vector3(0.42, 1.44, 6.2), Vector3(-0.1, 1.3, -5.8), Vector3.UP)
	_camera.fov = 62.0
	sv.add_child(_camera)

	for offset_x: float in [-4.35, 4.35]:
		var rain: GPUParticles3D = GPUParticles3D.new()
		rain.position = Vector3(offset_x, 3.6, 0.0)
		rain.amount = 380
		rain.lifetime = 0.72
		var pm: ParticleProcessMaterial = ParticleProcessMaterial.new()
		pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
		pm.emission_box_extents = Vector3(2.05, 0.35, 12.0)
		pm.direction = Vector3(0.0, -1.0, 0.42)
		pm.spread = 4.0
		pm.initial_velocity_min = 11.0
		pm.initial_velocity_max = 15.0
		pm.particle_flag_align_y = true
		rain.process_material = pm
		var rm: BoxMesh = NightLook.make_rain_mesh()
		rain.draw_pass_1 = rm
		sv.add_child(rain)


func _build_ui() -> void:
	# Soft scrims instead of a hard-edged panel: left for the menu, bottom for the footer.
	var scrim_l: TextureRect = TextureRect.new()
	scrim_l.texture = UiTheme.gradient_tex(PackedFloat32Array([0.0, 0.42, 0.75]),
		PackedColorArray([Color(0.008, 0.012, 0.024, 0.94), Color(0.008, 0.012, 0.024, 0.72), Color(0.008, 0.012, 0.024, 0.0)]), true)
	scrim_l.set_anchors_preset(Control.PRESET_FULL_RECT)
	scrim_l.stretch_mode = TextureRect.STRETCH_SCALE
	scrim_l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(scrim_l)
	var scrim_b: TextureRect = TextureRect.new()
	scrim_b.texture = UiTheme.gradient_tex(PackedFloat32Array([0.0, 0.7, 1.0]),
		PackedColorArray([Color(0, 0, 0, 0), Color(0, 0, 0, 0.15), Color(0.005, 0.008, 0.016, 0.85)]))
	scrim_b.set_anchors_preset(Control.PRESET_FULL_RECT)
	scrim_b.stretch_mode = TextureRect.STRETCH_SCALE
	scrim_b.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(scrim_b)

	if ResourceLoader.exists("res://assets/shaders/shd_led_board.gdshader"):
		_led_mat = ShaderMaterial.new()
		_led_mat.shader = load("res://assets/shaders/shd_led_board.gdshader") as Shader

	var margin: MarginContainer = MarginContainer.new()
	margin.set_anchors_preset(Control.PRESET_FULL_RECT)
	margin.add_theme_constant_override("margin_left", 72)
	margin.add_theme_constant_override("margin_top", 56)
	margin.add_theme_constant_override("margin_bottom", 40)
	margin.add_theme_constant_override("margin_right", 48)
	add_child(margin)

	var col: VBoxContainer = VBoxContainer.new()
	col.add_theme_constant_override("separation", 0)
	margin.add_child(col)

	col.add_child(UiTheme.label("MUMBAI SUBURBAN  ·  LAST SERVICE", 13, UiTheme.TEXT_FAINT, UiTheme.FONT_BOLD))
	var title_font: FontVariation = FontVariation.new()
	title_font.base_font = UiTheme.font(UiTheme.FONT_BOLD)
	title_font.spacing_glyph = 6
	var title: Label = UiTheme.label("LAST FAST", 92, Color(0.96, 0.97, 0.98))
	title.add_theme_font_override("font", title_font)
	title.add_theme_constant_override("shadow_offset_y", 4)
	title.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.6))
	col.add_child(title)
	var sub: Label = UiTheme.label("आखरी लोकल  ·  Aakhri Local", 22, UiTheme.AMBER, UiTheme.FONT_MEDIUM)
	col.add_child(sub)

	var gap: Control = Control.new()
	gap.custom_minimum_size = Vector2(0.0, 34.0)
	col.add_child(gap)

	# The indicator board: a dark housing, a marquee row, then LED menu rows.
	var board: PanelContainer = PanelContainer.new()
	var housing: StyleBoxFlat = UiTheme.flat(Color(0.018, 0.012, 0.010, 0.96), Color(0.26, 0.11, 0.06), 2, 6, 22.0)
	housing.shadow_color = Color(1.0, 0.3, 0.08, 0.10)
	housing.shadow_size = 26
	board.add_theme_stylebox_override("panel", housing)
	board.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	board.custom_minimum_size = Vector2(520.0, 0.0)
	col.add_child(board)
	var bcol: VBoxContainer = VBoxContainer.new()
	bcol.add_theme_constant_override("separation", 2)
	board.add_child(bcol)

	_board_label = UiTheme.label("00:00   S   ???   13", 30, UiTheme.LED, UiTheme.FONT_MONO_BOLD)
	_board_label.material = _led_mat
	bcol.add_child(_board_label)
	var rule: ColorRect = ColorRect.new()
	rule.color = Color(0.35, 0.10, 0.04, 0.8)
	rule.custom_minimum_size = Vector2(0.0, 2.0)
	bcol.add_child(rule)
	var gap2: Control = Control.new()
	gap2.custom_minimum_size = Vector2(0.0, 8.0)
	bcol.add_child(gap2)

	var runs: int = int(SeasonPass.data.get("runs_completed", 0))
	_add_row(bcol, "NEW JOURNEY", "route map", func() -> void: SceneRouter.change_to("res://scenes/route_map/route_map.tscn"))
	_add_row(bcol, "CONTINUE", "00:34 harbour · csmt → kurla", _on_quick_harbour)
	_add_row(bcol, "PROLOGUE", "replay the night you missed it", _on_prologue)
	_add_row(bcol, "SEASON PASS", "%d run%s" % [runs, "" if runs == 1 else "s"], _open_season_pass)
	_add_row(bcol, "SETTINGS", "", _open_settings)
	_add_row(bcol, "GET OFF", "", func() -> void: get_tree().quit())

	var spacer: Control = Control.new()
	spacer.size_flags_vertical = Control.SIZE_EXPAND_FILL
	col.add_child(spacer)

	var foot: HBoxContainer = HBoxContainer.new()
	col.add_child(foot)
	var quote: Label = UiTheme.label("“Ghar pahunch ke message karna.”  — Aai, 23:48", 15, UiTheme.TEXT_DIM)
	quote.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	foot.add_child(quote)
	var ver: Label = UiTheme.label("v%s  ·  headphones recommended  ·  %s" % [
		str(ProjectSettings.get_setting("application/config/version", "0.1")), String(Config.graphics_preset).to_upper()], 13, UiTheme.TEXT_FAINT)
	foot.add_child(ver)

	_rows[0].grab_focus.call_deferred()


func _add_row(parent: Control, text: String, caption: String, cb: Callable) -> void:
	var b: Button = Button.new()
	b.text = "  " + text
	b.alignment = HORIZONTAL_ALIGNMENT_LEFT
	b.flat = false
	b.focus_mode = Control.FOCUS_ALL
	b.custom_minimum_size = Vector2(0.0, 44.0)
	b.add_theme_font_override("font", UiTheme.font(UiTheme.FONT_MONO_BOLD))
	b.add_theme_font_size_override("font_size", 24)
	b.add_theme_color_override("font_color", Color(UiTheme.LED, 0.42))
	b.add_theme_color_override("font_hover_color", UiTheme.LED)
	b.add_theme_color_override("font_focus_color", UiTheme.LED)
	b.add_theme_color_override("font_pressed_color", Color(1.0, 0.75, 0.45))
	var none: StyleBoxEmpty = StyleBoxEmpty.new()
	var lit: StyleBoxFlat = UiTheme.flat(Color(0.35, 0.08, 0.02, 0.35), Color(0, 0, 0, 0), 0, 3, 8.0)
	lit.border_width_left = 3
	lit.border_color = UiTheme.LED
	b.add_theme_stylebox_override("normal", none)
	b.add_theme_stylebox_override("hover", lit)
	b.add_theme_stylebox_override("focus", lit)
	b.add_theme_stylebox_override("pressed", lit)
	b.material = _led_mat
	b.pressed.connect(cb)
	b.mouse_entered.connect(func() -> void: b.grab_focus())
	if caption != "":
		var cap: Label = UiTheme.label(caption.to_upper(), 12, Color(UiTheme.LED, 0.38), UiTheme.FONT_MONO)
		cap.set_anchors_preset(Control.PRESET_CENTER_RIGHT)
		cap.offset_left = -300.0
		cap.offset_right = -12.0
		cap.offset_top = -10.0
		cap.offset_bottom = 10.0
		cap.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		cap.mouse_filter = Control.MOUSE_FILTER_IGNORE
		b.add_child(cap)
	parent.add_child(b)
	_rows.append(b)


func _animate_in() -> void:
	for i: int in range(_rows.size()):
		var r: Button = _rows[i]
		r.modulate.a = 0.0
		var tw: Tween = create_tween()
		tw.tween_interval(0.35 + 0.07 * float(i))
		tw.tween_property(r, "modulate:a", 1.0, 0.35)


func _show_overlay(panel: Control) -> void:
	if _overlay != null:
		_overlay.queue_free()
	_overlay = Control.new()
	_overlay.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(_overlay)
	var dim: ColorRect = ColorRect.new()
	dim.color = Color(0.0, 0.0, 0.0, 0.62)
	dim.set_anchors_preset(Control.PRESET_FULL_RECT)
	_overlay.add_child(dim)
	var center: CenterContainer = CenterContainer.new()
	center.set_anchors_preset(Control.PRESET_FULL_RECT)
	_overlay.add_child(center)
	center.add_child(panel)
	_overlay.modulate.a = 0.0
	create_tween().tween_property(_overlay, "modulate:a", 1.0, 0.22)


func _close_overlay() -> void:
	if _overlay == null:
		return
	var o: Control = _overlay
	_overlay = null
	var tw: Tween = create_tween()
	tw.tween_property(o, "modulate:a", 0.0, 0.18)
	tw.tween_callback(o.queue_free)
	_rows[0].grab_focus()


func _open_settings() -> void:
	var s: SettingsPanel = SettingsPanel.new()
	s.closed.connect(_close_overlay)
	_show_overlay(s)


func _open_season_pass() -> void:
	var p: PanelContainer = PanelContainer.new()
	p.add_theme_stylebox_override("panel", UiTheme.card(UiTheme.AMBER_DEEP, 14))
	p.custom_minimum_size = Vector2(520.0, 0.0)
	var col: VBoxContainer = VBoxContainer.new()
	col.add_theme_constant_override("separation", 10)
	p.add_child(col)
	col.add_child(UiTheme.label("SEASON PASS", 26, UiTheme.AMBER, UiTheme.FONT_BOLD))
	col.add_child(UiTheme.label("मासिक पास  ·  valid until you wake up", 14, UiTheme.TEXT_DIM))
	var d: Dictionary = SeasonPass.data
	var found: Array = d.get("endings", [])
	var lines: PackedStringArray = [
		"Runs completed      %d" % int(d.get("runs_completed", 0)),
		"Coach 13 escapes    %d" % int(d.get("coach13_escapes", 0)),
		"Stamps collected    %d" % (d.get("stamps", []) as Array).size(),
		"Lore found          %d" % (d.get("lore_found", []) as Array).size(),
		"Rules learned       %d" % (d.get("rules_learned", []) as Array).size(),
	]
	var stats: Label = UiTheme.label("\n".join(lines), 17, UiTheme.TEXT, UiTheme.FONT_MONO)
	col.add_child(stats)
	col.add_child(UiTheme.label("ENDINGS", 13, UiTheme.TEXT_DIM, UiTheme.FONT_BOLD))
	for e_var: Variant in GameData.endings:
		var e: Dictionary = e_var as Dictionary
		var eid: String = str(e.get("id", ""))
		var got: bool = found.has(eid)
		var title_text: String = eid.trim_prefix("ending_").replace("_", " ").capitalize() if got else "? ? ?"
		col.add_child(UiTheme.label(("■  " if got else "□  ") + title_text, 17, UiTheme.AMBER if got else UiTheme.TEXT_FAINT, UiTheme.FONT_MEDIUM))
	var back: Button = UiTheme.menu_button("BACK")
	back.custom_minimum_size = Vector2(0.0, 46.0)
	back.pressed.connect(_close_overlay)
	col.add_child(back)
	_show_overlay(p)
	back.grab_focus()


func _unhandled_input(event: InputEvent) -> void:
	if _overlay != null and event.is_action_pressed("ui_cancel"):
		get_viewport().set_input_as_handled()
		_close_overlay()


func _on_quick_harbour() -> void:
	var route: Route = Network.find_route("CSMT", "CLA", &"slow", "HB")
	if route == null:
		return
	var seed_text: String = RngStreams.make_seed_text("CSMT", "CLA", &"slow", Time.get_ticks_msec() % 100000)
	SceneRouter.start_run(route, seed_text)


func _on_prologue() -> void:
	var route: Route = Network.find_route("CSMT", "CLA", &"slow", "HB")
	if route == null:
		return
	SceneRouter.pending_route = route
	SceneRouter.pending_seed_text = RngStreams.make_seed_text("CSMT", "CLA", &"slow", Time.get_ticks_msec() % 100000)
	SceneRouter.change_to("res://scenes/prologue/prologue.tscn")
