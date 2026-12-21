## In-run 2D layer (specs §12.3): no permanent bars. Key-cap prompts, boxed subtitles, the
## Pudhil Station phone, the paper ticket, station banners, notifications, title card, pause.
class_name Hud
extends CanvasLayer

signal resume_requested
signal menu_requested

const PHONE_SIZE: Vector2 = Vector2(300.0, 540.0)
const PHONE_MARGIN: float = 34.0
const SLIDE_S: float = 0.32
const SPEAKER_COLORS: Dictionary = {
	"ANNOUNCEMENT": Color(1.0, 0.62, 0.25),
	"AAI": Color(0.55, 0.85, 0.65),
	"CHAIWALA": Color(0.95, 0.85, 0.55),
	"TC": Color(0.9, 0.45, 0.4),
}

var _prompt_row: HBoxContainer = null
var _prompt_text: String = ""
var _sub_panel: PanelContainer = null
var _sub_label: RichTextLabel = null
var _sub_timer: float = 0.0
var _caption: Label = null
var _caption_timer: float = 0.0
var _phone: PanelContainer = null
var _phone_open: bool = false
var _phone_time: Label = null
var _phone_batt: Label = null
var _phone_next_en: Label = null
var _phone_next_mr: Label = null
var _phone_progress: Label = null
var _phone_upcoming: Label = null
var _phone_msgs: VBoxContainer = null
var _phone_footer: Label = null
var _phone_meters: Label = null
var _ticket: PanelContainer = null
var _ticket_open: bool = false
var _ticket_body: Label = null
var _ticket_stamp: Label = null
var _banner: PanelContainer = null
var _banner_bar: ColorRect = null
var _banner_kicker: Label = null
var _banner_en: Label = null
var _banner_mr: Label = null
var _toast: PanelContainer = null
var _toast_title: Label = null
var _toast_body: Label = null
var _title_card: Control = null
var _pause: Control = null
var _settings: SettingsPanel = null
var _controls: PanelContainer = null
var _controls_timer: float = 12.0
var _debug: Label = null
var _fade: ColorRect = null
var _objective: Label = null
var _halt_chip: PanelContainer = null
var _halt_label: Label = null
var _halt_style: StyleBoxFlat = null
var _halt_urgent: bool = false
var _t: float = 0.0
var _phone_tw: Tween = null
var _ticket_tw: Tween = null


func _ready() -> void:
	layer = 10
	var dot: ColorRect = ColorRect.new()
	dot.color = Color(0.92, 0.95, 0.96, 0.45)
	dot.set_anchors_preset(Control.PRESET_CENTER)
	dot.offset_left = -2.0
	dot.offset_top = -2.0
	dot.offset_right = 2.0
	dot.offset_bottom = 2.0
	dot.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(dot)

	_prompt_row = HBoxContainer.new()
	_prompt_row.alignment = BoxContainer.ALIGNMENT_CENTER
	_prompt_row.set_anchors_preset(Control.PRESET_CENTER)
	_prompt_row.offset_left = -300.0
	_prompt_row.offset_right = 300.0
	_prompt_row.offset_top = 46.0
	_prompt_row.offset_bottom = 80.0
	add_child(_prompt_row)

	_objective = UiTheme.label("", 17, UiTheme.TEXT, UiTheme.FONT_MEDIUM)
	_objective.position = Vector2(30.0, 26.0)
	_objective.add_theme_constant_override("outline_size", 6)
	_objective.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.7))
	add_child(_objective)

	_build_halt_chip()
	_build_subtitles()
	_build_phone()
	_build_ticket()
	_build_banner()
	_build_toast()
	_build_title_card()
	_build_controls_chip()
	_build_pause()

	_debug = UiTheme.label("", 13, Color(0.58, 0.96, 0.65), UiTheme.FONT_MONO)
	_debug.position = Vector2(14.0, 12.0)
	_debug.visible = false
	add_child(_debug)

	_fade = ColorRect.new()
	_fade.color = UiTheme.INK
	_fade.set_anchors_preset(Control.PRESET_FULL_RECT)
	_fade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_fade.modulate.a = 0.0
	add_child(_fade)


func _process(delta: float) -> void:
	_t += delta
	if _sub_timer > 0.0:
		_sub_timer -= delta
		if _sub_timer <= 0.0:
			create_tween().tween_property(_sub_panel, "modulate:a", 0.0, 0.35)
	if _caption_timer > 0.0:
		_caption_timer -= delta
		if _caption_timer <= 0.0:
			create_tween().tween_property(_caption, "modulate:a", 0.0, 0.35)
	if _controls_timer > 0.0:
		_controls_timer -= delta
		if _controls_timer <= 0.0:
			create_tween().tween_property(_controls, "modulate:a", 0.0, 0.8)
	if _halt_urgent and _halt_chip.visible:
		_halt_chip.modulate.a = 0.72 + 0.28 * sin(_t * 9.0)
	if _phone_open and Config.camera_sway_enabled and (_phone_tw == null or not _phone_tw.is_running()):
		# held in a hand: tiny breathing drift
		_phone.rotation = -0.035 + sin(_t * 1.3) * 0.006


# --- prompt / subtitles / captions -----------------------------------------------------------

## "[E] Sit on bench" → key-cap "E" + "Sit on bench".
func set_prompt(text: String) -> void:
	if text == _prompt_text:
		return
	_prompt_text = text
	for c: Node in _prompt_row.get_children():
		c.queue_free()
	if text == "":
		return
	var key: String = ""
	var action: String = text
	if text.begins_with("[") and text.find("]") > 0:
		key = text.substr(1, text.find("]") - 1)
		action = text.substr(text.find("]") + 1).strip_edges()
	var row: HBoxContainer = UiTheme.key_hint(key, action, 17) if key != "" else HBoxContainer.new()
	if key == "":
		row.add_child(UiTheme.label(action, 17))
	_prompt_row.add_child(row)
	row.modulate.a = 0.0
	create_tween().tween_property(row, "modulate:a", 1.0, 0.18)


func _build_subtitles() -> void:
	_sub_panel = PanelContainer.new()
	var sb: StyleBoxFlat = UiTheme.flat(Color(0.0, 0.0, 0.0, 0.62), Color(0, 0, 0, 0), 0, 8, 18.0)
	_sub_panel.add_theme_stylebox_override("panel", sb)
	_sub_panel.set_anchors_preset(Control.PRESET_CENTER_BOTTOM)
	_sub_panel.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_sub_panel.grow_vertical = Control.GROW_DIRECTION_BEGIN
	_sub_panel.offset_bottom = -54.0
	_sub_panel.modulate.a = 0.0
	_sub_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_sub_panel)
	_sub_label = RichTextLabel.new()
	_sub_label.bbcode_enabled = true
	_sub_label.fit_content = true
	_sub_label.scroll_active = false
	_sub_label.autowrap_mode = TextServer.AUTOWRAP_OFF
	_sub_label.add_theme_font_override("normal_font", UiTheme.font(UiTheme.FONT_MEDIUM))
	_sub_label.add_theme_font_override("bold_font", UiTheme.font(UiTheme.FONT_BOLD))
	_sub_label.add_theme_font_size_override("normal_font_size", 19)
	_sub_label.add_theme_font_size_override("bold_font_size", 15)
	_sub_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_sub_panel.add_child(_sub_label)

	_caption = UiTheme.label("", 15, Color(0.78, 0.84, 0.9), UiTheme.FONT_MEDIUM)
	_caption.set_anchors_preset(Control.PRESET_CENTER_BOTTOM)
	_caption.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_caption.offset_top = -150.0
	_caption.offset_bottom = -126.0
	_caption.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_caption.add_theme_constant_override("outline_size", 6)
	_caption.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.8))
	add_child(_caption)


## Shows one subtitle line: coloured [SPEAKER], dim (language), text (specs §12.4).
func show_subtitle(speaker: String, language: String, text: String, duration_s: float) -> void:
	if not Config.subtitles_enabled:
		return
	var col: Color = SPEAKER_COLORS.get(speaker.to_upper(), UiTheme.AMBER)
	var lang: String = "" if language == "" else "  [color=#8a96a3](%s)[/color]" % language
	_sub_label.text = "[b][color=#%s]%s[/color][/b]%s   %s" % [col.to_html(false), speaker.to_upper(), lang, text]
	# keep within 2 lines of ~42 chars by wrapping long lines
	_sub_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART if text.length() > 70 else TextServer.AUTOWRAP_OFF
	_sub_label.custom_minimum_size = Vector2(760.0 if text.length() > 70 else 0.0, 0.0)
	_sub_timer = maxf(duration_s, 1.5)
	create_tween().tween_property(_sub_panel, "modulate:a", 1.0, 0.2)


func show_caption(text: String, duration_s: float) -> void:
	if not Config.subtitles_enabled:
		return
	_caption.text = text
	_caption_timer = duration_s
	create_tween().tween_property(_caption, "modulate:a", 1.0, 0.2)


func set_objective(text: String) -> void:
	_objective.text = ("◆  " + text) if text != "" else ""
	_objective.modulate.a = 0.0
	create_tween().tween_property(_objective, "modulate:a", 1.0, 0.6)


## Top-right departure chip during a halt ("KURLA  ·  Departs in 12 s"); urgent = pulsing red.
## Empty text hides it.
func set_halt_status(text: String, urgent: bool) -> void:
	if text == "":
		if _halt_chip.visible:
			_halt_chip.visible = false
		return
	if not _halt_chip.visible:
		_halt_chip.visible = true
		_halt_chip.modulate.a = 0.0
		create_tween().tween_property(_halt_chip, "modulate:a", 1.0, 0.3)
	_halt_label.text = text
	if urgent != _halt_urgent:
		_halt_urgent = urgent
		_halt_style.border_color = UiTheme.DANGER if urgent else UiTheme.AMBER_DEEP
		_halt_label.add_theme_color_override("font_color", Color(1.0, 0.78, 0.74) if urgent else UiTheme.AMBER)
		if not urgent:
			_halt_chip.modulate.a = 1.0


func _build_halt_chip() -> void:
	_halt_style = UiTheme.flat(Color(0.02, 0.025, 0.04, 0.82), UiTheme.AMBER_DEEP, 2, 8, 14.0)
	_halt_chip = PanelContainer.new()
	_halt_chip.add_theme_stylebox_override("panel", _halt_style)
	_halt_chip.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	_halt_chip.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	_halt_chip.offset_top = 24.0
	_halt_chip.offset_right = -28.0
	_halt_chip.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_halt_chip.visible = false
	add_child(_halt_chip)
	_halt_label = UiTheme.label("", 18, UiTheme.AMBER, UiTheme.FONT_BOLD)
	_halt_chip.add_child(_halt_label)


# --- phone ------------------------------------------------------------------------------------

func _build_phone() -> void:
	_phone = PanelContainer.new()
	var bezel: StyleBoxFlat = UiTheme.flat(Color(0.035, 0.038, 0.045), Color(0.16, 0.17, 0.19), 2, 34, 10.0)
	bezel.shadow_color = Color(0, 0, 0, 0.6)
	bezel.shadow_size = 24
	_phone.add_theme_stylebox_override("panel", bezel)
	_phone.custom_minimum_size = PHONE_SIZE
	_phone.size = PHONE_SIZE
	_phone.pivot_offset = PHONE_SIZE * Vector2(0.5, 1.0)
	_phone.visible = false
	add_child(_phone)
	var screen: PanelContainer = PanelContainer.new()
	var scr_sb: StyleBoxFlat = UiTheme.flat(Color(0.05, 0.062, 0.085), Color(0, 0, 0, 0), 0, 26, 16.0)
	screen.add_theme_stylebox_override("panel", scr_sb)
	_phone.add_child(screen)
	var col: VBoxContainer = VBoxContainer.new()
	col.add_theme_constant_override("separation", 10)
	screen.add_child(col)

	var status: HBoxContainer = HBoxContainer.new()
	_phone_time = UiTheme.label("00:00", 14, UiTheme.TEXT, UiTheme.FONT_BOLD)
	_phone_time.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	status.add_child(_phone_time)
	_phone_batt = UiTheme.label("9%", 13, UiTheme.TEXT, UiTheme.FONT_MEDIUM)
	status.add_child(_phone_batt)
	col.add_child(status)

	var app: HBoxContainer = HBoxContainer.new()
	var dot: ColorRect = ColorRect.new()
	dot.color = UiTheme.AMBER
	dot.custom_minimum_size = Vector2(8.0, 8.0)
	dot.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	app.add_child(dot)
	app.add_child(UiTheme.label("  PUDHIL STATION", 13, UiTheme.AMBER, UiTheme.FONT_BOLD))
	col.add_child(app)

	var next_card: PanelContainer = PanelContainer.new()
	next_card.add_theme_stylebox_override("panel", UiTheme.flat(Color(0.09, 0.07, 0.05), Color(0.45, 0.25, 0.08), 1, 12, 14.0))
	col.add_child(next_card)
	var nc: VBoxContainer = VBoxContainer.new()
	nc.add_theme_constant_override("separation", 0)
	next_card.add_child(nc)
	nc.add_child(UiTheme.label("NEXT STATION", 11, UiTheme.TEXT_FAINT, UiTheme.FONT_BOLD))
	_phone_next_en = UiTheme.label("—", 26, UiTheme.TEXT, UiTheme.FONT_BOLD)
	_phone_next_en.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	nc.add_child(_phone_next_en)
	_phone_next_mr = UiTheme.label("", 15, UiTheme.AMBER, UiTheme.FONT_MEDIUM)
	nc.add_child(_phone_next_mr)
	_phone_progress = UiTheme.label("", 12, UiTheme.TEXT_DIM)
	nc.add_child(_phone_progress)

	_phone_upcoming = UiTheme.label("", 13, UiTheme.TEXT_DIM, UiTheme.FONT_REGULAR)
	col.add_child(_phone_upcoming)

	col.add_child(UiTheme.label("MESSAGES", 11, UiTheme.TEXT_FAINT, UiTheme.FONT_BOLD))
	_phone_msgs = VBoxContainer.new()
	_phone_msgs.add_theme_constant_override("separation", 6)
	_phone_msgs.size_flags_vertical = Control.SIZE_EXPAND_FILL
	col.add_child(_phone_msgs)
	add_message("Aai", "Ghar pahunch ke message karna.", "23:48")

	_phone_meters = UiTheme.label("", 12, UiTheme.TEXT_DIM, UiTheme.FONT_MONO)
	col.add_child(_phone_meters)
	_phone_footer = UiTheme.label("", 12, UiTheme.TEXT_FAINT, UiTheme.FONT_MEDIUM)
	_phone_footer.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	col.add_child(_phone_footer)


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
	_phone_msgs.add_child(bubble)
	while _phone_msgs.get_child_count() > 3:
		_phone_msgs.get_child(0).free()


func is_phone_open() -> bool:
	return _phone_open


## Slides the phone up from below the screen (or back down).
func set_phone_open(open: bool) -> void:
	if open == _phone_open:
		return
	_phone_open = open
	var vp: Vector2 = get_viewport().get_visible_rect().size
	var shown: Vector2 = Vector2(vp.x - PHONE_SIZE.x - PHONE_MARGIN, vp.y - PHONE_SIZE.y - PHONE_MARGIN * 0.6)
	var hidden: Vector2 = Vector2(shown.x + 40.0, vp.y + 30.0)
	if _phone_tw != null:
		_phone_tw.kill()
	_phone_tw = create_tween().set_parallel(true).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	if open:
		_phone.visible = true
		_phone.position = hidden
		_phone.rotation = 0.12
		_phone_tw.tween_property(_phone, "position", shown, SLIDE_S)
		_phone_tw.tween_property(_phone, "rotation", -0.035, SLIDE_S)
	else:
		_phone_tw.set_ease(Tween.EASE_IN)
		_phone_tw.tween_property(_phone, "position", hidden, SLIDE_S * 0.8)
		_phone_tw.tween_property(_phone, "rotation", 0.12, SLIDE_S * 0.8)
		_phone_tw.chain().tween_callback(func() -> void: _phone.visible = _phone_open)


## Refreshes the phone screen; `d` keys: time, battery, next_en, next_mr, progress, upcoming,
## torch, neend, dhadkan, items.
func update_phone(d: Dictionary) -> void:
	if not _phone_open:
		return
	_phone_time.text = str(d.get("time", "00:00"))
	var batt: float = float(d.get("battery", 0.0))
	_phone_batt.text = "▮ %d%%" % int(batt)
	_phone_batt.add_theme_color_override("font_color", UiTheme.DANGER if batt < 15.0 else UiTheme.TEXT)
	_phone_next_en.text = str(d.get("next_en", "—"))
	_phone_next_mr.text = str(d.get("next_mr", ""))
	_phone_progress.text = str(d.get("progress", ""))
	_phone_upcoming.text = str(d.get("upcoming", ""))
	_phone_meters.text = "neend   %s\ndhadkan %s" % [_bar(float(d.get("neend", 0.0))), _bar(float(d.get("dhadkan", 0.0)))]
	_phone_footer.text = "Torch %s [F]   ·   %s" % ["ON" if bool(d.get("torch", false)) else "off", str(d.get("items", "[1] Chai  [2] Water"))]


func _bar(v: float) -> String:
	var n: int = clampi(int(round(v / 10.0)), 0, 10)
	return "▮".repeat(n) + "▯".repeat(10 - n)


# --- ticket ----------------------------------------------------------------------------------

func _build_ticket() -> void:
	_ticket = PanelContainer.new()
	var paper: StyleBoxFlat = UiTheme.flat(UiTheme.PAPER, Color(0.75, 0.70, 0.58), 1, 3, 20.0)
	paper.shadow_color = Color(0, 0, 0, 0.55)
	paper.shadow_size = 16
	paper.shadow_offset = Vector2(4, 8)
	_ticket.add_theme_stylebox_override("panel", paper)
	_ticket.custom_minimum_size = Vector2(400.0, 0.0)
	_ticket.visible = false
	add_child(_ticket)
	var v: VBoxContainer = VBoxContainer.new()
	v.add_theme_constant_override("separation", 4)
	_ticket.add_child(v)
	var head: Label = UiTheme.label("MUMBAI SUBURBAN  ·  UNRESERVED", 13, Color(0.45, 0.12, 0.10), UiTheme.FONT_MONO_BOLD)
	v.add_child(head)
	v.add_child(UiTheme.label("- - - - - - - - - - - - - - - - - - -", 12, Color(0.4, 0.36, 0.3), UiTheme.FONT_MONO))
	_ticket_body = UiTheme.label("", 16, UiTheme.PAPER_INK, UiTheme.FONT_MONO)
	v.add_child(_ticket_body)
	v.add_child(UiTheme.label("[T] put it away", 12, Color(0.42, 0.38, 0.32), UiTheme.FONT_MONO))
	_ticket_stamp = UiTheme.label("", 26, Color(0.15, 0.45, 0.2, 0.8), UiTheme.FONT_BOLD)
	_ticket_stamp.position = Vector2(230.0, 70.0)
	_ticket_stamp.rotation = -0.3
	_ticket.add_child(_ticket_stamp)


func is_ticket_open() -> bool:
	return _ticket_open


func set_ticket_open(open: bool, body: String = "", valid: bool = true) -> void:
	_ticket_open = open
	var vp: Vector2 = get_viewport().get_visible_rect().size
	if _ticket_tw != null:
		_ticket_tw.kill()
	_ticket_tw = create_tween().set_parallel(true).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	var shown: Vector2 = Vector2(vp.x * 0.5 - 200.0, vp.y * 0.5 - 110.0)
	if open:
		_ticket_body.text = body
		_ticket_stamp.text = "VALID" if valid else "DATE?"
		_ticket_stamp.add_theme_color_override("font_color", Color(0.15, 0.45, 0.2, 0.75) if valid else Color(0.7, 0.1, 0.08, 0.8))
		_ticket.visible = true
		_ticket.pivot_offset = Vector2(200.0, 110.0)
		_ticket.position = Vector2(shown.x, vp.y + 40.0)
		_ticket.rotation = 0.2
		_ticket_tw.tween_property(_ticket, "position", shown, 0.38)
		_ticket_tw.tween_property(_ticket, "rotation", -0.03, 0.38)
	else:
		_ticket_tw.set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_IN)
		_ticket_tw.tween_property(_ticket, "position", Vector2(shown.x, vp.y + 40.0), 0.25)
		_ticket_tw.chain().tween_callback(func() -> void: _ticket.visible = _ticket_open)


# --- station banner / notifications / title card --------------------------------------------

func _build_banner() -> void:
	_banner = PanelContainer.new()
	_banner.add_theme_stylebox_override("panel", UiTheme.flat(Color(0.02, 0.025, 0.04, 0.78), Color(0, 0, 0, 0), 0, 10, 22.0))
	_banner.set_anchors_preset(Control.PRESET_CENTER_TOP)
	_banner.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_banner.offset_top = 30.0
	_banner.modulate.a = 0.0
	_banner.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_banner)
	var h: HBoxContainer = HBoxContainer.new()
	h.add_theme_constant_override("separation", 16)
	_banner.add_child(h)
	_banner_bar = ColorRect.new()
	_banner_bar.custom_minimum_size = Vector2(5.0, 0.0)
	h.add_child(_banner_bar)
	var v: VBoxContainer = VBoxContainer.new()
	v.add_theme_constant_override("separation", 0)
	h.add_child(v)
	_banner_kicker = UiTheme.label("PUDHIL STATION", 12, UiTheme.TEXT_DIM, UiTheme.FONT_BOLD)
	v.add_child(_banner_kicker)
	_banner_en = UiTheme.label("", 32, UiTheme.TEXT, UiTheme.FONT_BOLD)
	v.add_child(_banner_en)
	_banner_mr = UiTheme.label("", 18, UiTheme.AMBER, UiTheme.FONT_MEDIUM)
	v.add_child(_banner_mr)


## Big "next station" banner at the top; fades in, holds, fades out.
func show_station_banner(kicker: String, en: String, mr: String, line_color: Color, hold_s: float = 3.5) -> void:
	_banner_kicker.text = kicker
	_banner_en.text = en
	_banner_mr.text = mr
	_banner_bar.color = line_color
	var tw: Tween = create_tween()
	_banner.position.y = 10.0
	tw.set_parallel(true)
	tw.tween_property(_banner, "modulate:a", 1.0, 0.45)
	tw.tween_property(_banner, "offset_top", 30.0, 0.45).from(14.0).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	tw.chain().tween_interval(hold_s)
	tw.chain().tween_property(_banner, "modulate:a", 0.0, 0.8)


func _build_toast() -> void:
	_toast = PanelContainer.new()
	var sb: StyleBoxFlat = UiTheme.card(Color(0.2, 0.3, 0.25), 14)
	_toast.add_theme_stylebox_override("panel", sb)
	_toast.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	_toast.offset_left = -360.0
	_toast.offset_right = -24.0
	_toast.offset_top = 24.0
	_toast.modulate.a = 0.0
	_toast.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_toast)
	var v: VBoxContainer = VBoxContainer.new()
	v.add_theme_constant_override("separation", 2)
	_toast.add_child(v)
	_toast_title = UiTheme.label("", 12, Color(0.55, 0.85, 0.65), UiTheme.FONT_BOLD)
	v.add_child(_toast_title)
	_toast_body = UiTheme.label("", 15, UiTheme.TEXT)
	_toast_body.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	v.add_child(_toast_body)


## Phone notification card (top-right) with a small shake, like a buzz.
func notify(title: String, body: String, hold_s: float = 5.0) -> void:
	_toast_title.text = title
	_toast_body.text = body
	var tw: Tween = create_tween()
	tw.tween_property(_toast, "modulate:a", 1.0, 0.25)
	for i: int in range(4):
		tw.tween_property(_toast, "offset_left", -360.0 + (6.0 if i % 2 == 0 else -6.0), 0.04)
	tw.tween_property(_toast, "offset_left", -360.0, 0.04)
	tw.tween_interval(hold_s)
	tw.tween_property(_toast, "modulate:a", 0.0, 0.6)


func _build_title_card() -> void:
	_title_card = VBoxContainer.new()
	(_title_card as VBoxContainer).alignment = BoxContainer.ALIGNMENT_CENTER
	_title_card.set_anchors_preset(Control.PRESET_FULL_RECT)
	_title_card.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_title_card.modulate.a = 0.0
	add_child(_title_card)
	var f: FontVariation = FontVariation.new()
	f.base_font = UiTheme.font(UiTheme.FONT_BOLD)
	f.spacing_glyph = 14
	var t: Label = UiTheme.label("LAST FAST", 84, Color(0.96, 0.97, 0.98))
	t.add_theme_font_override("font", f)
	t.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	t.add_theme_constant_override("outline_size", 10)
	t.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.6))
	_title_card.add_child(t)
	var s: Label = UiTheme.label("आखरी लोकल", 26, UiTheme.AMBER, UiTheme.FONT_MEDIUM)
	s.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_title_card.add_child(s)


func show_title_card(delay_s: float = 1.0) -> void:
	var tw: Tween = create_tween()
	tw.tween_interval(delay_s)
	tw.tween_property(_title_card, "modulate:a", 1.0, 1.6)
	tw.tween_interval(2.8)
	tw.tween_property(_title_card, "modulate:a", 0.0, 2.0)


## Fades the whole screen to `alpha` (0 = clear) over `seconds`.
func fade_to(alpha: float, seconds: float) -> Tween:
	var tw: Tween = create_tween()
	tw.tween_property(_fade, "modulate:a", alpha, seconds)
	return tw


# --- controls chip / pause / debug -----------------------------------------------------------

func _build_controls_chip() -> void:
	_controls = PanelContainer.new()
	_controls.add_theme_stylebox_override("panel", UiTheme.flat(Color(0.02, 0.03, 0.05, 0.6), Color(0, 0, 0, 0), 0, 10, 14.0))
	_controls.set_anchors_preset(Control.PRESET_BOTTOM_LEFT)
	_controls.grow_vertical = Control.GROW_DIRECTION_BEGIN
	_controls.offset_left = 22.0
	_controls.offset_bottom = -22.0
	_controls.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_controls)
	var g: GridContainer = GridContainer.new()
	g.columns = 4
	g.add_theme_constant_override("h_separation", 18)
	g.add_theme_constant_override("v_separation", 6)
	_controls.add_child(g)
	for pair: Array in [["WASD", "Move"], ["E", "Interact"], ["Tab", "Phone"], ["T", "Ticket"],
			["F", "Torch"], ["Space", "Breathe"], ["Esc", "Pause"], ["H", "Hide"]]:
		g.add_child(UiTheme.key_hint(str(pair[0]), str(pair[1]), 13))


func toggle_controls_chip() -> void:
	_controls_timer = 0.0
	var show: bool = _controls.modulate.a < 0.5
	create_tween().tween_property(_controls, "modulate:a", 1.0 if show else 0.0, 0.25)


func _build_pause() -> void:
	_pause = Control.new()
	_pause.set_anchors_preset(Control.PRESET_FULL_RECT)
	_pause.visible = false
	add_child(_pause)
	var dim: ColorRect = ColorRect.new()
	dim.color = Color(0.0, 0.0, 0.0, 0.66)
	dim.set_anchors_preset(Control.PRESET_FULL_RECT)
	_pause.add_child(dim)
	var center: CenterContainer = CenterContainer.new()
	center.set_anchors_preset(Control.PRESET_FULL_RECT)
	_pause.add_child(center)
	var card: PanelContainer = PanelContainer.new()
	card.add_theme_stylebox_override("panel", UiTheme.card(UiTheme.LINE, 16))
	card.custom_minimum_size = Vector2(560.0, 0.0)
	center.add_child(card)
	var v: VBoxContainer = VBoxContainer.new()
	v.add_theme_constant_override("separation", 12)
	card.add_child(v)
	v.add_child(UiTheme.label("PAUSED", 30, UiTheme.AMBER, UiTheme.FONT_BOLD))
	v.add_child(UiTheme.label("The train doesn't wait. But this time, it will.", 14, UiTheme.TEXT_DIM))
	var resume: Button = UiTheme.menu_button(tr("UI_PAUSE_RESUME"), true)
	resume.pressed.connect(func() -> void: resume_requested.emit())
	v.add_child(resume)
	var settings: Button = UiTheme.menu_button("SETTINGS")
	settings.pressed.connect(_open_settings)
	v.add_child(settings)
	var menu: Button = UiTheme.menu_button(tr("UI_PAUSE_MENU"))
	menu.pressed.connect(func() -> void: menu_requested.emit())
	v.add_child(menu)
	v.add_child(UiTheme.label("CONTROLS", 12, UiTheme.TEXT_FAINT, UiTheme.FONT_BOLD))
	var g: GridContainer = GridContainer.new()
	g.columns = 3
	g.add_theme_constant_override("h_separation", 22)
	g.add_theme_constant_override("v_separation", 8)
	for pair: Array in [["WASD", "Walk"], ["Shift", "Run"], ["C", "Crouch"], ["E", "Sit / strap / door"],
			["Tab", "Phone"], ["T", "Ticket"], ["F", "Torch"], ["Space", "Breathe"], ["1 / 2", "Chai / water"]]:
		g.add_child(UiTheme.key_hint(str(pair[0]), str(pair[1]), 14))
	v.add_child(g)


func _open_settings() -> void:
	if _settings != null:
		return
	_settings = SettingsPanel.new()
	var center: CenterContainer = CenterContainer.new()
	center.set_anchors_preset(Control.PRESET_FULL_RECT)
	_pause.add_child(center)
	center.add_child(_settings)
	_settings.closed.connect(func() -> void:
		center.queue_free()
		_settings = null)


func set_paused(on: bool) -> void:
	_pause.visible = on
	if on:
		_pause.modulate.a = 0.0
		create_tween().tween_property(_pause, "modulate:a", 1.0, 0.18)
	elif _settings != null:
		_settings.closed.emit()


func set_debug(visible_on: bool, text: String) -> void:
	_debug.visible = visible_on
	if visible_on:
		_debug.text = text
