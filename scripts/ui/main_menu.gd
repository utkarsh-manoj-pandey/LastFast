## Live 3D rainy-night indicator-board main menu (README §2 Scene 0).
extends Control

var _board_label: Label = null
var _led_mat: ShaderMaterial = null
var _post_mat: ShaderMaterial = null
var _coach: CoachBuilder = null
var _scroller: WorldScroller = null
var _camera: Camera3D = null
var _time: float = 0.0


func _ready() -> void:
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	_build_live_3d_backdrop()
	_build_ui()


func _process(delta: float) -> void:
	_time += delta
	if _led_mat != null:
		_led_mat.set_shader_parameter("time_sec", _time)
	if _post_mat != null:
		_post_mat.set_shader_parameter("time_sec", _time)
	if _board_label != null and not Config.reduce_flicker:
		var pulse: float = 0.90 + 0.10 * sin(_time * 4.2)
		_board_label.modulate = Color(1.0, 0.42 * pulse + 0.08, 0.12)
	if _coach != null:
		_coach.tick(delta, 16.0, Config.reduce_flicker, Vector3.ZERO, false)
	if _scroller != null:
		_scroller.tick(delta, 16.0)
	if _camera != null and Config.camera_sway_enabled:
		_camera.rotation.z = sin(_time * 0.9) * 0.012
		_camera.position.x = 0.42 + sin(_time * 0.45) * 0.08


func _build_live_3d_backdrop() -> void:
	var svc: SubViewportContainer = SubViewportContainer.new()
	svc.set_anchors_preset(Control.PRESET_FULL_RECT)
	svc.stretch = true
	svc.stretch_shrink = 2 if Config.graphics_preset == &"potato" else 1
	svc.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	add_child(svc)

	if ResourceLoader.exists("res://assets/shaders/shd_post_process.gdshader"):
		_post_mat = ShaderMaterial.new()
		_post_mat.shader = load("res://assets/shaders/shd_post_process.gdshader") as Shader
		_post_mat.set_shader_parameter("bloom_strength", 0.65)
		_post_mat.set_shader_parameter("vignette_strength", 0.52)
		_post_mat.set_shader_parameter("lens_rain", 0.35)
		if ResourceLoader.exists("res://assets/textures/lut/lut_harbour_docks.png"):
			_post_mat.set_shader_parameter("lut_tex", load("res://assets/textures/lut/lut_harbour_docks.png"))
		svc.material = _post_mat

	var sv: SubViewport = SubViewport.new()
	sv.size = Vector2i(1280, 720)
	sv.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	svc.add_child(sv)

	var we: WorldEnvironment = WorldEnvironment.new()
	var env: Environment = Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color(0.015, 0.022, 0.044)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.09, 0.14, 0.22)
	env.ambient_light_energy = 0.58
	env.fog_enabled = true
	env.fog_light_color = Color(0.032, 0.052, 0.088)
	env.fog_density = 0.042
	we.environment = env
	sv.add_child(we)

	_coach = CoachBuilder.new()
	sv.add_child(_coach)

	_scroller = WorldScroller.new()
	sv.add_child(_scroller)

	# Cinematic diagonal shot down the glowing Mumbai local aisle toward the open rain doorway
	_camera = Camera3D.new()
	_camera.position = Vector3(0.42, 1.44, 6.2)
	_camera.look_at_from_position(Vector3(0.42, 1.44, 6.2), Vector3(-0.65, 1.25, -5.8), Vector3.UP)
	_camera.fov = 66.0
	sv.add_child(_camera)

	# Strictly exterior rain emitters (left + right of coach hull) — zero drops inside!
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
		rain.process_material = pm
		var rm: BoxMesh = BoxMesh.new()
		rm.size = Vector3(0.012, 0.48, 0.012)
		var rmat: StandardMaterial3D = StandardMaterial3D.new()
		rmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		rmat.albedo_color = Color(0.62, 0.78, 0.92, 0.34)
		rmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		rm.material = rmat
		rain.draw_pass_1 = rm
		sv.add_child(rain)


func _build_ui() -> void:
	# Subtle dark gradient scrim on the left so typography stays razor-sharp
	var scrim: ColorRect = ColorRect.new()
	scrim.color = Color(0.01, 0.015, 0.028, 0.62)
	scrim.anchor_right = 0.48
	scrim.anchor_bottom = 1.0
	add_child(scrim)

	var margin: MarginContainer = MarginContainer.new()
	margin.set_anchors_preset(Control.PRESET_LEFT_WIDE)
	margin.custom_minimum_size = Vector2(520.0, 0.0)
	margin.add_theme_constant_override("margin_left", 52)
	margin.add_theme_constant_override("margin_top", 64)
	margin.add_theme_constant_override("margin_bottom", 48)
	add_child(margin)

	var col: VBoxContainer = VBoxContainer.new()
	col.add_theme_constant_override("separation", 18)
	margin.add_child(col)

	# Glowing amber/red LED indicator bezel
	var board_panel: PanelContainer = PanelContainer.new()
	var sb: StyleBoxFlat = StyleBoxFlat.new()
	sb.bg_color = Color(0.03, 0.02, 0.02, 0.92)
	sb.border_color = Color(0.55, 0.20, 0.08, 0.9)
	sb.set_border_width_all(2)
	sb.set_corner_radius_all(4)
	sb.content_margin_left = 20
	sb.content_margin_right = 20
	sb.content_margin_top = 12
	sb.content_margin_bottom = 12
	board_panel.add_theme_stylebox_override("panel", sb)
	col.add_child(board_panel)

	_board_label = Label.new()
	_board_label.text = "00:00   S   ???   13"
	_board_label.add_theme_font_size_override("font_size", 32)
	_board_label.add_theme_color_override("font_color", Color(1.0, 0.36, 0.12))
	if ResourceLoader.exists("res://assets/shaders/shd_led_board.gdshader"):
		_led_mat = ShaderMaterial.new()
		_led_mat.shader = load("res://assets/shaders/shd_led_board.gdshader") as Shader
		_board_label.material = _led_mat
	board_panel.add_child(_board_label)

	var title: Label = Label.new()
	title.text = "LAST FAST"
	title.add_theme_font_size_override("font_size", 58)
	title.add_theme_color_override("font_color", Color(0.95, 0.97, 0.98))
	col.add_child(title)

	var sub: Label = Label.new()
	sub.text = "Aakhri Local  •  Ghar pahunch ke message karna."
	sub.add_theme_font_size_override("font_size", 16)
	sub.add_theme_color_override("font_color", Color(0.76, 0.82, 0.86))
	col.add_child(sub)

	var spacer: Control = Control.new()
	spacer.custom_minimum_size = Vector2(0.0, 14.0)
	col.add_child(spacer)

	var btn_quick: Button = _make_styled_button("BOARD 00:34 HARBOUR  (CSMT → KURLA)", true)
	btn_quick.pressed.connect(_on_quick_harbour)
	col.add_child(btn_quick)

	var btn_map: Button = _make_styled_button("NEW JOURNEY  —  ROUTE MAP", false)
	btn_map.pressed.connect(func() -> void: SceneRouter.change_to("res://scenes/route_map/route_map.tscn"))
	col.add_child(btn_map)

	var btn_quit: Button = _make_styled_button("GET OFF", false)
	btn_quit.pressed.connect(func() -> void: get_tree().quit())
	col.add_child(btn_quit)

	var spacer2: Control = Control.new()
	spacer2.size_flags_vertical = Control.SIZE_EXPAND_FILL
	col.add_child(spacer2)

	var preset_row: HBoxContainer = HBoxContainer.new()
	preset_row.add_theme_constant_override("separation", 8)
	col.add_child(preset_row)

	var p_lbl: Label = Label.new()
	p_lbl.text = "QUALITY:"
	p_lbl.add_theme_font_size_override("font_size", 13)
	p_lbl.add_theme_color_override("font_color", Color(0.62, 0.70, 0.76))
	preset_row.add_child(p_lbl)

	for preset_name: StringName in [&"potato", &"low", &"medium", &"high"]:
		var pb: Button = Button.new()
		pb.text = String(preset_name).to_upper()
		pb.toggle_mode = true
		pb.button_pressed = Config.graphics_preset == preset_name
		pb.pressed.connect(func() -> void: Config.set_graphics_preset(preset_name))
		preset_row.add_child(pb)

	var foot: Label = Label.new()
	foot.text = "GPU: %s  •  Preset: %s" % [
		RenderingServer.get_video_adapter_name().substr(0, 34),
		String(Config.graphics_preset).to_upper(),
	]
	foot.add_theme_font_size_override("font_size", 12)
	foot.add_theme_color_override("font_color", Color(0.55, 0.62, 0.68))
	col.add_child(foot)


func _make_styled_button(text: String, primary: bool) -> Button:
	var b: Button = Button.new()
	b.text = "  " + text
	b.alignment = HORIZONTAL_ALIGNMENT_LEFT
	b.custom_minimum_size = Vector2(420.0, 50.0)
	b.add_theme_font_size_override("font_size", 17)

	var normal: StyleBoxFlat = StyleBoxFlat.new()
	normal.bg_color = Color(0.68, 0.22, 0.08, 0.85) if primary else Color(0.06, 0.08, 0.12, 0.76)
	normal.border_color = Color(1.0, 0.56, 0.22, 0.9) if primary else Color(0.28, 0.36, 0.42, 0.65)
	normal.border_width_left = 4
	normal.set_corner_radius_all(3)

	var hover: StyleBoxFlat = normal.duplicate() as StyleBoxFlat
	hover.bg_color = Color(0.86, 0.28, 0.09, 0.95) if primary else Color(0.14, 0.20, 0.26, 0.92)
	hover.border_color = Color(1.0, 0.76, 0.35, 1.0)

	b.add_theme_stylebox_override("normal", normal)
	b.add_theme_stylebox_override("hover", hover)
	b.add_theme_stylebox_override("pressed", hover)
	b.add_theme_color_override("font_color", Color(0.98, 0.97, 0.94))
	return b


func _on_quick_harbour() -> void:
	var route: Route = Network.find_route("CSMT", "CLA", &"slow", "HB")
	if route == null:
		return
	var seed_text: String = RngStreams.make_seed_text("CSMT", "CLA", &"slow", Time.get_ticks_msec() % 100000)
	SceneRouter.start_run(route, seed_text)
