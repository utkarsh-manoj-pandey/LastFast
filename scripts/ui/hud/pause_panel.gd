## Pause: resume, how to play, settings, leave.
class_name PausePanel
extends Control

signal resume_requested
signal help_requested
signal menu_requested

var _settings: SettingsPanel = null
var _resume: Button = null
var _stale: bool = false


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	visible = false
	_build()


func _build() -> void:
	var dim: ColorRect = ColorRect.new()
	dim.color = Color(0.0, 0.0, 0.0, 0.66)
	dim.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(dim)
	var center: CenterContainer = _center()
	var card: PanelContainer = PanelContainer.new()
	card.add_theme_stylebox_override("panel", UiTheme.card(UiTheme.LINE, 12))
	card.custom_minimum_size = Vector2(460.0, 0.0)
	center.add_child(card)
	var v: VBoxContainer = VBoxContainer.new()
	v.add_theme_constant_override("separation", 12)
	card.add_child(v)
	v.add_child(UiTheme.label(tr("PAUSE_TITLE"), 30, UiTheme.AMBER, UiTheme.FONT_BOLD))
	v.add_child(UiTheme.label(tr("PAUSE_LINE"), 14, UiTheme.TEXT_DIM))
	_resume = _button(v, "UI_PAUSE_RESUME", func() -> void: resume_requested.emit(), true)
	_button(v, "HELP_TITLE", func() -> void: help_requested.emit())
	_button(v, "SET_TITLE", _open_settings)
	_button(v, "UI_PAUSE_MENU", func() -> void: menu_requested.emit())


func set_open(on: bool) -> void:
	visible = on
	if on:
		modulate.a = 0.0
		create_tween().tween_property(self, "modulate:a", 1.0, 0.18)
		_resume.grab_focus()
	elif _settings != null:
		_settings.closed.emit()


func _button(parent: VBoxContainer, key: String, cb: Callable, primary: bool = false) -> Button:
	var b: Button = UiTheme.menu_button(tr(key), primary)
	b.pressed.connect(cb)
	parent.add_child(b)
	return b


func _center() -> CenterContainer:
	var c: CenterContainer = CenterContainer.new()
	c.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(c)
	return c


func _open_settings() -> void:
	if _settings != null:
		return
	_settings = SettingsPanel.new()
	var center: CenterContainer = _center()
	center.add_child(_settings)
	_settings.language_changed.connect(func() -> void: _stale = true)
	_settings.closed.connect(func() -> void:
		center.queue_free()
		_settings = null
		if _stale:
			_rebuild())


## The same menu again, in the language just chosen.
func _rebuild() -> void:
	_stale = false
	for c: Node in get_children():
		remove_child(c)
		c.queue_free()
	_build()
	if visible:
		_resume.grab_focus()
