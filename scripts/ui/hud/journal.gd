## Your notes (J): the rules read off the wall, with the false one struck out once you know it,
## and the things found on this train.
class_name Journal
extends PanelContainer

var _tw: Tween = null
var _rules: VBoxContainer = null
var _found: VBoxContainer = null
var _broken: Label = null


func _ready() -> void:
	var paper: StyleBoxFlat = UiTheme.flat(Color(0.90, 0.87, 0.77), Color(0.70, 0.65, 0.53), 1, 4, 30.0)
	paper.shadow_color = Color(0, 0, 0, 0.6)
	paper.shadow_size = 22
	add_theme_stylebox_override("panel", paper)
	set_anchors_and_offsets_preset(Control.PRESET_CENTER)
	grow_horizontal = Control.GROW_DIRECTION_BOTH
	grow_vertical = Control.GROW_DIRECTION_BOTH
	custom_minimum_size = Vector2(620.0, 0.0)
	visible = false
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	var v: VBoxContainer = VBoxContainer.new()
	v.add_theme_constant_override("separation", 10)
	add_child(v)
	v.add_child(UiTheme.label(tr("NOTES_TITLE"), 26, Color(0.45, 0.12, 0.10), UiTheme.FONT_BOLD))
	v.add_child(_head("NOTES_RULES"))
	_rules = _list(v)
	v.add_child(_head("NOTES_FOUND"))
	_found = _list(v)
	_broken = UiTheme.label("", 14, Color(0.55, 0.14, 0.10), UiTheme.FONT_MEDIUM)
	v.add_child(_broken)
	v.add_child(UiTheme.label(tr("NOTES_CLOSE"), 13, Color(0.42, 0.38, 0.32), UiTheme.FONT_BOLD))


func is_open() -> bool:
	return visible


## `rules`: lines as written on the wall (empty until read); `struck`: indices known to be lies;
## `found`: [title, text] pairs.
func open(rules: PackedStringArray, struck: Array[int], found: Array, broken: int) -> void:
	_clear(_rules)
	_clear(_found)
	if rules.is_empty():
		_rules.add_child(_line(tr("NOTES_RULES_NONE"), 15, 0.6))
	for i: int in range(rules.size()):
		var row: RichTextLabel = RichTextLabel.new()
		row.bbcode_enabled = true
		row.fit_content = true
		row.scroll_active = false
		row.custom_minimum_size = Vector2(560.0, 0.0)
		row.add_theme_font_override("normal_font", UiTheme.font(UiTheme.FONT_MEDIUM))
		row.add_theme_font_size_override("normal_font_size", 16)
		row.add_theme_color_override("default_color", UiTheme.PAPER_INK)
		var t: String = "%d.  %s" % [i + 1, rules[i]]
		row.text = "[color=#a0281e][s]%s[/s][/color]" % t if struck.has(i) else t
		_rules.add_child(row)
	if found.is_empty():
		_found.add_child(_line(tr("NOTES_FOUND_NONE"), 15, 0.6))
	for f: Variant in found:
		var pair: Array = f as Array
		_found.add_child(_line(str(pair[0]), 16, 1.0, true))
		_found.add_child(_line(str(pair[1]), 14, 0.8))
	_broken.text = tr("NOTES_BROKEN") % broken if broken > 0 else ""
	_broken.visible = broken > 0
	visible = true
	_recentre.call_deferred()
	_fade(1.0)


## Shrinks to the new text and grows out from the middle of the screen.
func _recentre() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_CENTER, Control.PRESET_MODE_MINSIZE)


func close() -> void:
	if visible:
		_fade(0.0)
		_tw.tween_callback(func() -> void: visible = false)


func _fade(a: float) -> void:
	if _tw != null:
		_tw.kill()
	if a > 0.0:
		modulate.a = 0.0
	_tw = create_tween()
	_tw.tween_property(self, "modulate:a", a, 0.16)


func _head(key: String) -> Label:
	return UiTheme.label(tr(key), 13, Color(0.42, 0.36, 0.28), UiTheme.FONT_BOLD)


func _line(text: String, px: int, a: float, bold: bool = false) -> Label:
	var l: Label = UiTheme.label(text, px, Color(UiTheme.PAPER_INK, a), UiTheme.FONT_BOLD if bold else UiTheme.FONT_REGULAR)
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.custom_minimum_size = Vector2(560.0, 0.0)
	return l


func _list(parent: VBoxContainer) -> VBoxContainer:
	var v: VBoxContainer = VBoxContainer.new()
	v.add_theme_constant_override("separation", 5)
	parent.add_child(v)
	return v


func _clear(v: VBoxContainer) -> void:
	for c: Node in v.get_children():
		v.remove_child(c)
		c.queue_free()
