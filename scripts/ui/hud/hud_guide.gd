## Cards that tell the player what is going on: the first ride's lesson on the left, and on the
## right one card for each thing that is wrong, with the time left and, after a moment, what to do.
class_name HudGuide
extends Control

const CARD_W: float = 350.0
const PRIMER_Y: float = 236.0 # under the journey strip
const STACK_Y: float = 132.0
const PHONE_ROOM: float = 330.0

class Clue:
	extends RefCounted
	var id: String = ""
	var root: PanelContainer = null
	var bar: ColorRect = null
	var bar_bg: ColorRect = null
	var action: Label = null
	var kicker: Label = null
	var text: Label = null
	var total: float = 60.0
	var hint_in: float = 9.0
	var closing: float = -1.0

var hint_delay_s: float = 9.0
var result_s: float = 4.5
var hints_on: bool = true

var _primer: PanelContainer = null
var _primer_kicker: Label = null
var _primer_title: Label = null
var _primer_body: Label = null
var _primer_keys: HBoxContainer = null
var _primer_tw: Tween = null
var _stack: VBoxContainer = null
var _clues: Array[Clue] = []


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	_build_primer()
	_stack = VBoxContainer.new()
	_stack.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	_stack.offset_left = -CARD_W - 28.0
	_stack.offset_right = -28.0
	_stack.offset_top = STACK_Y
	_stack.add_theme_constant_override("separation", 10)
	_stack.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_stack)


func _process(delta: float) -> void:
	for i: int in range(_clues.size() - 1, -1, -1):
		var c: Clue = _clues[i]
		if c.closing >= 0.0:
			c.closing -= delta
			c.root.modulate.a = clampf(c.closing / 0.6, 0.0, 1.0)
			if c.closing <= 0.0:
				c.root.queue_free()
				_clues.remove_at(i)
		elif c.hint_in > 0.0 and hints_on:
			c.hint_in -= delta
			if c.hint_in <= 0.0:
				c.action.visible = true


# --- first ride ------------------------------------------------------------------------------

func show_step(kicker: String, title: String, body: String, keys: Array) -> void:
	_primer_kicker.text = kicker
	_primer_title.text = title
	_primer_body.text = body
	for k: Node in _primer_keys.get_children():
		_primer_keys.remove_child(k)
		k.queue_free()
	for k: Variant in keys:
		_primer_keys.add_child(UiTheme.key_hint(str(k), "", 16))
	_primer_keys.visible = not keys.is_empty()
	if _primer_tw != null:
		_primer_tw.kill()
	_primer.modulate.a = 0.0
	_primer.visible = true
	_primer.reset_size.call_deferred()
	_primer_tw = create_tween().set_parallel(true).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	_primer_tw.tween_property(_primer, "modulate:a", 1.0, 0.35)
	_primer_tw.tween_property(_primer, "position:x", 28.0, 0.35).from(4.0)


func hide_primer() -> void:
	if not _primer.visible:
		return
	if _primer_tw != null:
		_primer_tw.kill()
	_primer_tw = create_tween()
	_primer_tw.tween_property(_primer, "modulate:a", 0.0, 0.4)
	_primer_tw.tween_callback(func() -> void: _primer.visible = false)


func _build_primer() -> void:
	_primer = PanelContainer.new()
	var sb: StyleBoxFlat = UiTheme.flat(Color(0.02, 0.028, 0.045, 0.86), UiTheme.AMBER, 0, 6, 18.0)
	sb.border_width_left = 4
	_primer.add_theme_stylebox_override("panel", sb)
	_primer.position = Vector2(28.0, PRIMER_Y)
	_primer.custom_minimum_size = Vector2(CARD_W, 0.0)
	_primer.visible = false
	_primer.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_primer)
	var v: VBoxContainer = VBoxContainer.new()
	v.add_theme_constant_override("separation", 7)
	_primer.add_child(v)
	_primer_kicker = UiTheme.label("", 12, UiTheme.AMBER, UiTheme.FONT_BOLD)
	v.add_child(_primer_kicker)
	_primer_title = UiTheme.label("", 22, UiTheme.TEXT, UiTheme.FONT_BOLD)
	v.add_child(_primer_title)
	_primer_body = UiTheme.label("", 15, Color(0.80, 0.84, 0.87))
	_primer_body.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_primer_body.custom_minimum_size = Vector2(CARD_W - 40.0, 0.0)
	v.add_child(_primer_body)
	_primer_keys = HBoxContainer.new()
	_primer_keys.add_theme_constant_override("separation", 4)
	v.add_child(_primer_keys)
	v.add_child(UiTheme.key_hint("H", tr("GUIDE_SKIP"), 12))


# --- something is wrong ------------------------------------------------------------------------

func add_clue(id: String, clue: String, action: String, total_s: float) -> void:
	var c: Clue = Clue.new()
	c.id = id
	c.total = maxf(total_s, 1.0)
	c.hint_in = hint_delay_s
	c.root = PanelContainer.new()
	var sb: StyleBoxFlat = UiTheme.flat(Color(0.055, 0.018, 0.022, 0.88), UiTheme.DANGER, 0, 6, 16.0)
	sb.border_width_right = 4
	c.root.add_theme_stylebox_override("panel", sb)
	c.root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var v: VBoxContainer = VBoxContainer.new()
	v.add_theme_constant_override("separation", 5)
	c.root.add_child(v)
	c.kicker = UiTheme.label(tr("CLUE_KICKER"), 12, Color(1.0, 0.46, 0.40), UiTheme.FONT_BOLD)
	v.add_child(c.kicker)
	c.text = _wrapped(clue, 18, UiTheme.TEXT, UiTheme.FONT_MEDIUM)
	v.add_child(c.text)
	c.action = _wrapped("→  " + action, 15, UiTheme.AMBER, UiTheme.FONT_MEDIUM)
	c.action.visible = false
	v.add_child(c.action)
	c.bar_bg = ColorRect.new()
	c.bar_bg.color = Color(1, 1, 1, 0.12)
	c.bar_bg.custom_minimum_size = Vector2(0.0, 3.0)
	v.add_child(c.bar_bg)
	c.bar = ColorRect.new()
	c.bar.color = UiTheme.DANGER
	c.bar_bg.add_child(c.bar)
	_stack.add_child(c.root)
	_clues.append(c)
	c.root.modulate.a = 0.0
	create_tween().tween_property(c.root, "modulate:a", 1.0, 0.5)


## Time left on a clue's bar; while the answer is being kept up the bar shows that instead.
func update_clue(id: String, remaining_s: float, doing: float) -> void:
	for c: Clue in _clues:
		if c.id == id and c.closing < 0.0:
			var k: float = doing if doing > 0.02 else clampf(remaining_s / c.total, 0.0, 1.0)
			c.bar.color = Color(0.45, 0.85, 0.55) if doing > 0.02 else UiTheme.DANGER
			c.bar.size = Vector2(c.bar_bg.size.x * k, 3.0)


func close_clue(id: String, good: bool) -> void:
	for c: Clue in _clues:
		if c.id != id or c.closing >= 0.0:
			continue
		c.closing = result_s
		c.action.visible = false
		c.bar_bg.visible = false
		c.kicker.text = ""
		c.kicker.visible = false
		c.text.text = tr("CLUE_FIXED" if good else "CLUE_LATE")
		c.text.add_theme_color_override("font_color", Color(0.62, 0.92, 0.68) if good else Color(1.0, 0.62, 0.56))


## Slides the cards down while a message sits above them (`bottom` = its lower edge, 0 = gone).
func make_room(bottom: float) -> void:
	create_tween().set_trans(Tween.TRANS_CUBIC).tween_property(_stack, "offset_top", maxf(STACK_Y, bottom + 12.0), 0.25)


## The phone comes up in the same corner; the cards move over to its left.
func step_aside(phone_open: bool) -> void:
	var right: float = -28.0 - (PHONE_ROOM if phone_open else 0.0)
	var tw: Tween = create_tween().set_parallel(true).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	tw.tween_property(_stack, "offset_right", right, 0.3)
	tw.tween_property(_stack, "offset_left", right - CARD_W, 0.3)


func clear_clues() -> void:
	for c: Clue in _clues:
		c.root.queue_free()
	_clues.clear()


func _wrapped(text: String, px: int, col: Color, font_path: String) -> Label:
	var l: Label = UiTheme.label(text, px, col, font_path)
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.custom_minimum_size = Vector2(CARD_W - 40.0, 0.0)
	return l
