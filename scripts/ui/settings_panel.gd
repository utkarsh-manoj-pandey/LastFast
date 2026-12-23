## Settings card shared by the main menu and the pause menu (graphics, audio, controls, help).
class_name SettingsPanel
extends PanelContainer

signal closed
signal language_changed

const PRESETS: Array[StringName] = [&"potato", &"low", &"medium", &"high"]
## Each language is written in its own script, so it can be found by whoever needs it.
const LANGUAGES: Array[Array] = [["en", "English"], ["hi", "हिन्दी"], ["mr", "मराठी"]]


func _ready() -> void:
	add_theme_stylebox_override("panel", UiTheme.card(UiTheme.LINE, 12))
	custom_minimum_size = Vector2(880.0, 0.0)
	_build()


func _build() -> void:
	var col: VBoxContainer = VBoxContainer.new()
	col.add_theme_constant_override("separation", 16)
	add_child(col)
	col.add_child(UiTheme.label(tr("SET_TITLE"), 26, UiTheme.AMBER, UiTheme.FONT_BOLD))
	var two: HBoxContainer = HBoxContainer.new()
	two.add_theme_constant_override("separation", 40)
	col.add_child(two)
	_build_left(_column(two))
	_build_right(_column(two))
	var close: Button = UiTheme.menu_button(tr("SET_BACK"), false)
	close.custom_minimum_size = Vector2(0.0, 46.0)
	close.pressed.connect(func() -> void: closed.emit())
	col.add_child(close)
	close.grab_focus()


func _unhandled_input(event: InputEvent) -> void:
	if is_visible_in_tree() and event.is_action_pressed("ui_cancel"):
		get_viewport().set_input_as_handled()
		closed.emit()


func _set_language(code: String) -> void:
	if code == Config.locale_code:
		return
	Config.set_language(code)
	for c: Node in get_children():
		remove_child(c)
		c.queue_free()
	_build()
	language_changed.emit()


func _build_left(v: VBoxContainer) -> void:
	v.add_child(_section("SET_LANGUAGE"))
	var row: HBoxContainer = HBoxContainer.new()
	row.add_theme_constant_override("separation", 6)
	var lang_group: ButtonGroup = ButtonGroup.new()
	for l: Array in LANGUAGES:
		var code: String = str(l[0])
		var lb: Button = Button.new()
		lb.text = str(l[1])
		lb.toggle_mode = true
		lb.button_group = lang_group
		lb.button_pressed = Config.locale_code == code
		lb.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		lb.pressed.connect(func() -> void: _set_language.call_deferred(code))
		row.add_child(lb)
	v.add_child(row)
	v.add_child(_section("SET_GRAPHICS"))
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
	v.add_child(presets)
	var gpu: Label = UiTheme.label("GPU: " + RenderingServer.get_video_adapter_name(), 13, UiTheme.TEXT_FAINT)
	gpu.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	gpu.custom_minimum_size = Vector2(380.0, 0.0)
	v.add_child(gpu)
	v.add_child(_section("SET_AUDIO"))
	v.add_child(_slider("SET_VOLUME", 0.0, 1.0, Config.master_volume, func(x: float) -> void:
		Config.master_volume = x
		var idx: int = AudioServer.get_bus_index("Master")
		if idx >= 0:
			AudioServer.set_bus_volume_db(idx, linear_to_db(maxf(0.001, x)))
		Config.save_settings()))
	v.add_child(_slider("SET_MOUSE", 0.0008, 0.0045, Config.mouse_sensitivity, func(x: float) -> void:
		Config.mouse_sensitivity = x
		Config.save_settings()))
	v.add_child(_toggle("SET_ARROWS", Config.arrow_keys_turn, func(on: bool) -> void:
		Config.arrow_keys_turn = on
		Config.save_settings()))


func _build_right(v: VBoxContainer) -> void:
	v.add_child(_section("SET_ACCESS"))
	v.add_child(_toggle("SET_HINTS", Config.show_hints, func(on: bool) -> void:
		Config.show_hints = on
		Config.save_settings()))
	v.add_child(_toggle("SET_METERS", Config.show_meter_icons, func(on: bool) -> void:
		Config.show_meter_icons = on
		Config.save_settings()))
	v.add_child(_toggle("SET_GUIDE", RunGuide.wants_primer(), func(on: bool) -> void:
		SeasonPass.data["primer_done"] = not on
		SeasonPass.save_pass()))
	v.add_child(_toggle("SET_SUBS", Config.subtitles_enabled, func(on: bool) -> void:
		Config.subtitles_enabled = on
		Config.save_settings()))
	v.add_child(_toggle("SET_FLICKER", Config.reduce_flicker, func(on: bool) -> void:
		Config.reduce_flicker = on
		Config.save_settings()))
	v.add_child(_toggle("SET_SWAY", Config.camera_sway_enabled, func(on: bool) -> void:
		Config.camera_sway_enabled = on
		Config.save_settings()))


func _column(parent: HBoxContainer) -> VBoxContainer:
	var v: VBoxContainer = VBoxContainer.new()
	v.add_theme_constant_override("separation", 12)
	v.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	parent.add_child(v)
	return v


func _section(key: String) -> Label:
	return UiTheme.label(tr(key), 13, UiTheme.TEXT_DIM, UiTheme.FONT_BOLD)


func _toggle(key: String, on: bool, cb: Callable) -> CheckButton:
	var c: CheckButton = CheckButton.new()
	c.text = tr(key)
	c.button_pressed = on
	c.toggled.connect(cb)
	return c


func _slider(key: String, lo: float, hi: float, value: float, cb: Callable) -> HBoxContainer:
	var row: HBoxContainer = HBoxContainer.new()
	row.add_theme_constant_override("separation", 14)
	var l: Label = UiTheme.label(tr(key), 16)
	l.custom_minimum_size = Vector2(130.0, 0.0)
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
