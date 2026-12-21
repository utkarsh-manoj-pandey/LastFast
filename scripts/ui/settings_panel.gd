## Settings card shared by the main menu and the pause menu (graphics, audio, accessibility).
class_name SettingsPanel
extends PanelContainer

signal closed

const PRESETS: Array[StringName] = [&"potato", &"low", &"medium", &"high"]


func _ready() -> void:
	add_theme_stylebox_override("panel", UiTheme.card(UiTheme.LINE, 14))
	custom_minimum_size = Vector2(520.0, 0.0)
	var col: VBoxContainer = VBoxContainer.new()
	col.add_theme_constant_override("separation", 14)
	add_child(col)

	col.add_child(UiTheme.label("SETTINGS", 26, UiTheme.AMBER, UiTheme.FONT_BOLD))
	col.add_child(_section("GRAPHICS"))
	var presets: HBoxContainer = HBoxContainer.new()
	presets.add_theme_constant_override("separation", 6)
	var group: ButtonGroup = ButtonGroup.new()
	for p: StringName in PRESETS:
		var b: Button = Button.new()
		b.text = String(p).to_upper()
		b.toggle_mode = true
		b.button_group = group
		b.button_pressed = Config.graphics_preset == p
		b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		b.pressed.connect(func() -> void: Config.set_graphics_preset(p))
		presets.add_child(b)
	col.add_child(presets)
	var gpu: Label = UiTheme.label("GPU: " + RenderingServer.get_video_adapter_name(), 13, UiTheme.TEXT_FAINT)
	gpu.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	col.add_child(gpu)

	col.add_child(_section("AUDIO & CONTROLS"))
	col.add_child(_slider("Master volume", 0.0, 1.0, Config.master_volume, func(v: float) -> void:
		Config.master_volume = v
		var idx: int = AudioServer.get_bus_index("Master")
		if idx >= 0:
			AudioServer.set_bus_volume_db(idx, linear_to_db(maxf(0.001, v)))
		Config.save_settings()))
	col.add_child(_slider("Mouse sensitivity", 0.0008, 0.0045, Config.mouse_sensitivity, func(v: float) -> void:
		Config.mouse_sensitivity = v
		Config.save_settings()))

	col.add_child(_section("ACCESSIBILITY"))
	col.add_child(_toggle("Subtitles & sound captions", Config.subtitles_enabled, func(on: bool) -> void:
		Config.subtitles_enabled = on
		Config.save_settings()))
	col.add_child(_toggle("Reduce flicker & flashing", Config.reduce_flicker, func(on: bool) -> void:
		Config.reduce_flicker = on
		Config.save_settings()))
	col.add_child(_toggle("Camera sway & head bob", Config.camera_sway_enabled, func(on: bool) -> void:
		Config.camera_sway_enabled = on
		Config.save_settings()))

	var close: Button = UiTheme.menu_button("BACK", false)
	close.custom_minimum_size = Vector2(0.0, 46.0)
	close.pressed.connect(func() -> void: closed.emit())
	col.add_child(close)


func _unhandled_input(event: InputEvent) -> void:
	if visible and event.is_action_pressed("ui_cancel"):
		get_viewport().set_input_as_handled()
		closed.emit()


func _section(text: String) -> Label:
	var l: Label = UiTheme.label(text, 13, UiTheme.TEXT_DIM, UiTheme.FONT_BOLD)
	l.add_theme_constant_override("line_spacing", 0)
	return l


func _toggle(text: String, on: bool, cb: Callable) -> CheckButton:
	var c: CheckButton = CheckButton.new()
	c.text = text
	c.button_pressed = on
	c.toggled.connect(cb)
	return c


func _slider(text: String, lo: float, hi: float, value: float, cb: Callable) -> HBoxContainer:
	var row: HBoxContainer = HBoxContainer.new()
	row.add_theme_constant_override("separation", 14)
	var l: Label = UiTheme.label(text, 16)
	l.custom_minimum_size = Vector2(180.0, 0.0)
	row.add_child(l)
	var s: HSlider = HSlider.new()
	s.min_value = lo
	s.max_value = hi
	s.step = (hi - lo) / 100.0
	s.value = value
	s.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	s.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	s.value_changed.connect(cb)
	row.add_child(s)
	return row
