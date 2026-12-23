## The phone: the real next station, what follows, messages from home. Slides up from the pocket.
class_name HudPhone
extends PanelContainer

const PHONE_SIZE: Vector2 = Vector2(300.0, 540.0)
const PHONE_MARGIN: float = 34.0
const SLIDE_S: float = 0.32

var _open: bool = false
var _t: float = 0.0
var _tw: Tween = null
var _time: Label = null
var _batt: Label = null
var _next_en: Label = null
var _next_mr: Label = null
var _progress: Label = null
var _upcoming: Label = null
var _msgs: VBoxContainer = null
var _footer: Label = null


func _process(delta: float) -> void:
	if _open and Config.camera_sway_enabled and (_tw == null or not _tw.is_running()):
		_t += delta
		rotation = -0.035 + sin(_t * 1.3) * 0.006 # held in a hand: a tiny breathing drift


func _ready() -> void:
	var bezel: StyleBoxFlat = UiTheme.flat(Color(0.035, 0.038, 0.045), Color(0.16, 0.17, 0.19), 2, 34, 10.0)
	bezel.shadow_color = Color(0, 0, 0, 0.6)
	bezel.shadow_size = 24
	add_theme_stylebox_override("panel", bezel)
	custom_minimum_size = PHONE_SIZE
	size = PHONE_SIZE
	pivot_offset = PHONE_SIZE * Vector2(0.5, 1.0)
	visible = false
	var screen: PanelContainer = PanelContainer.new()
	var scr_sb: StyleBoxFlat = UiTheme.flat(Color(0.05, 0.062, 0.085), Color(0, 0, 0, 0), 0, 26, 16.0)
	screen.add_theme_stylebox_override("panel", scr_sb)
	add_child(screen)
	var col: VBoxContainer = VBoxContainer.new()
	col.add_theme_constant_override("separation", 10)
	screen.add_child(col)

	var status: HBoxContainer = HBoxContainer.new()
	_time = UiTheme.label("00:00", 14, UiTheme.TEXT, UiTheme.FONT_BOLD)
	_time.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	status.add_child(_time)
	_batt = UiTheme.label("9%", 13, UiTheme.TEXT, UiTheme.FONT_MEDIUM)
	status.add_child(_batt)
	col.add_child(status)

	var app: HBoxContainer = HBoxContainer.new()
	var dot: ColorRect = ColorRect.new()
	dot.color = UiTheme.AMBER
	dot.custom_minimum_size = Vector2(8.0, 8.0)
	dot.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	app.add_child(dot)
	app.add_child(UiTheme.label("  " + tr("PHONE_APP"), 13, UiTheme.AMBER, UiTheme.FONT_BOLD))
	col.add_child(app)

	var next_card: PanelContainer = PanelContainer.new()
	next_card.add_theme_stylebox_override("panel", UiTheme.flat(Color(0.09, 0.07, 0.05), Color(0.45, 0.25, 0.08), 1, 12, 14.0))
	col.add_child(next_card)
	var nc: VBoxContainer = VBoxContainer.new()
	nc.add_theme_constant_override("separation", 0)
	next_card.add_child(nc)
	nc.add_child(UiTheme.label(tr("PHONE_NEXT"), 11, UiTheme.TEXT_FAINT, UiTheme.FONT_BOLD))
	_next_en = UiTheme.label("—", 26, UiTheme.TEXT, UiTheme.FONT_BOLD)
	_next_en.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	nc.add_child(_next_en)
	_next_mr = UiTheme.label("", 15, UiTheme.AMBER, UiTheme.FONT_MEDIUM)
	nc.add_child(_next_mr)
	_progress = UiTheme.label("", 12, UiTheme.TEXT_DIM)
	nc.add_child(_progress)

	_upcoming = UiTheme.label("", 13, UiTheme.TEXT_DIM, UiTheme.FONT_REGULAR)
	col.add_child(_upcoming)

	col.add_child(UiTheme.label(tr("PHONE_MESSAGES"), 11, UiTheme.TEXT_FAINT, UiTheme.FONT_BOLD))
	_msgs = VBoxContainer.new()
	_msgs.add_theme_constant_override("separation", 6)
	_msgs.size_flags_vertical = Control.SIZE_EXPAND_FILL
	col.add_child(_msgs)

	_footer = UiTheme.label("", 12, UiTheme.TEXT_FAINT, UiTheme.FONT_MEDIUM)
	_footer.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	col.add_child(_footer)


## Adds a chat bubble to the phone's message list (newest at the bottom, max 3 shown).
func add_message(sender: String, text: String, time_text: String) -> void:
	var bubble: PanelContainer = PanelContainer.new()
	bubble.add_theme_stylebox_override("panel", UiTheme.flat(Color(0.10, 0.16, 0.13), Color(0, 0, 0, 0), 0, 12, 11.0))
	var v: VBoxContainer = VBoxContainer.new()
	v.add_theme_constant_override("separation", 1)
	bubble.add_child(v)
	v.add_child(UiTheme.label(sender, 11, Color(0.55, 0.85, 0.65), UiTheme.FONT_BOLD))
	var body: Label = UiTheme.label(text, 14, UiTheme.TEXT)
	body.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	v.add_child(body)
	var t: Label = UiTheme.label(time_text, 10, UiTheme.TEXT_FAINT)
	t.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	v.add_child(t)
	_msgs.add_child(bubble)
	while _msgs.get_child_count() > 3:
		_msgs.get_child(0).free()


func is_open() -> bool:
	return _open


## Slides the phone up from below the screen (or back down).
func set_open(open: bool) -> void:
	if open == _open:
		return
	_open = open
	var vp: Vector2 = get_viewport().get_visible_rect().size
	var shown: Vector2 = Vector2(vp.x - PHONE_SIZE.x - PHONE_MARGIN, vp.y - PHONE_SIZE.y - PHONE_MARGIN * 0.6)
	var away: Vector2 = Vector2(shown.x + 40.0, vp.y + 30.0)
	if _tw != null:
		_tw.kill()
	_tw = create_tween().set_parallel(true).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	if open:
		visible = true
		position = away
		rotation = 0.12
		_tw.tween_property(self, "position", shown, SLIDE_S)
		_tw.tween_property(self, "rotation", -0.035, SLIDE_S)
	else:
		_tw.set_ease(Tween.EASE_IN)
		_tw.tween_property(self, "position", away, SLIDE_S * 0.8)
		_tw.tween_property(self, "rotation", 0.12, SLIDE_S * 0.8)
		_tw.chain().tween_callback(func() -> void: visible = _open)


## Refreshes the phone screen; `d` keys: time, battery, next_en, next_mr, progress, upcoming,
## torch, neend, dhadkan, items.
func refresh(d: Dictionary) -> void:
	if not _open:
		return
	_time.text = str(d.get("time", "00:00"))
	var batt: float = float(d.get("battery", 0.0))
	_batt.text = "▮ %d%%" % int(batt)
	_batt.add_theme_color_override("font_color", UiTheme.DANGER if batt < 15.0 else UiTheme.TEXT)
	_next_en.text = str(d.get("next_en", "—"))
	_next_mr.text = str(d.get("next_mr", ""))
	_progress.text = str(d.get("progress", ""))
	_upcoming.text = str(d.get("upcoming", ""))
	_footer.text = "%s   ·   %s" % [tr("PHONE_TORCH_ON" if bool(d.get("torch", false)) else "PHONE_TORCH_OFF"), str(d.get("items", ""))]
