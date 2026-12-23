## The paper ticket held up in front of you (T).
class_name HudTicket
extends PanelContainer

const W: float = 400.0

var _open: bool = false
var _body: Label = null
var _stamp: Label = null
var _tw: Tween = null


func _ready() -> void:
	var paper: StyleBoxFlat = UiTheme.flat(UiTheme.PAPER, Color(0.75, 0.70, 0.58), 1, 3, 20.0)
	paper.shadow_color = Color(0, 0, 0, 0.55)
	paper.shadow_size = 16
	paper.shadow_offset = Vector2(4, 8)
	add_theme_stylebox_override("panel", paper)
	custom_minimum_size = Vector2(W, 0.0)
	visible = false
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	var v: VBoxContainer = VBoxContainer.new()
	v.add_theme_constant_override("separation", 4)
	add_child(v)
	v.add_child(UiTheme.label(tr("TICKET_HEAD"), 13, Color(0.45, 0.12, 0.10), UiTheme.FONT_MONO_BOLD))
	v.add_child(UiTheme.label("- - - - - - - - - - - - - - - - - - -", 12, Color(0.4, 0.36, 0.3), UiTheme.FONT_MONO))
	_body = UiTheme.label("", 16, UiTheme.PAPER_INK, UiTheme.FONT_MONO)
	v.add_child(_body)
	v.add_child(UiTheme.label(tr("TICKET_PUT_AWAY"), 12, Color(0.42, 0.38, 0.32), UiTheme.FONT_MONO))
	var over: Control = Control.new()
	over.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(over)
	_stamp = UiTheme.label("", 26, Color(0.15, 0.45, 0.2, 0.8), UiTheme.FONT_BOLD)
	_stamp.position = Vector2(230.0, 70.0)
	_stamp.rotation = -0.3
	over.add_child(_stamp)


func is_open() -> bool:
	return _open


func set_open(open: bool, body: String = "", valid: bool = true) -> void:
	if open == _open:
		return
	_open = open
	var vp: Vector2 = get_viewport().get_visible_rect().size
	if _tw != null:
		_tw.kill()
	_tw = create_tween().set_parallel(true).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	var shown: Vector2 = Vector2(vp.x * 0.5 - W * 0.5, vp.y * 0.5 - 110.0)
	if open:
		_body.text = body
		_stamp.text = tr("TICKET_VALID" if valid else "TICKET_DATE")
		_stamp.add_theme_color_override("font_color", Color(0.15, 0.45, 0.2, 0.75) if valid else Color(0.7, 0.1, 0.08, 0.8))
		visible = true
		pivot_offset = Vector2(W * 0.5, 110.0)
		position = Vector2(shown.x, vp.y + 40.0)
		rotation = 0.2
		_tw.tween_property(self, "position", shown, 0.38)
		_tw.tween_property(self, "rotation", -0.03, 0.38)
	else:
		_tw.set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_IN)
		_tw.tween_property(self, "position", Vector2(shown.x, vp.y + 40.0), 0.25)
		_tw.chain().tween_callback(func() -> void: visible = _open)
