## In-run 2D layer (specs §12.3). Puts the panels of scripts/ui/hud/ together and shows prompts,
## boxed subtitles, station banners, notifications and the title card itself.
class_name Hud
extends CanvasLayer

signal resume_requested
signal menu_requested
signal help_closed
signal skip_guide_requested

## Name of a speaker (key of strings.csv) → colour of the name in the subtitles.
const SPEAKER_COLORS: Dictionary = {
	"SPEAKER_ANNOUNCEMENT": Color(1.0, 0.62, 0.25),
	"FILM_CHAIWALA": Color(0.95, 0.85, 0.55),
	"NPC_CONSTABLE": Color(0.62, 0.78, 0.95),
	"NPC_TC": Color(0.9, 0.45, 0.4),
}
const TOAST_X: float = -360.0

var journey: HudJourney = HudJourney.new()
var vitals: HudVitals = HudVitals.new()
var guide: HudGuide = HudGuide.new()
var phone: HudPhone = HudPhone.new()
var ticket: HudTicket = HudTicket.new()
var journal: Journal = Journal.new()
var pause: PausePanel = PausePanel.new()

var _world_ui: Control = Control.new() # hidden while a full-screen panel is up
var _prompt_row: HBoxContainer = null
var _prompt_text: String = ""
var _sub_panel: PanelContainer = null
var _sub_label: RichTextLabel = null
var _sub_timer: float = 0.0
var _sub_person: bool = false # the line on screen is spoken by somebody in the scene
var _caption: Label = null
var _caption_timer: float = 0.0
var _banner: PanelContainer = null
var _banner_bar: ColorRect = null
var _banner_kicker: Label = null
var _banner_en: Label = null
var _banner_mr: Label = null
var _toast: PanelContainer = null
var _toast_title: Label = null
var _toast_body: Label = null
var _title_card: VBoxContainer = null
var _help: HelpOverlay = null
var _debug: Label = null
var _fade: ColorRect = null
var _halt_chip: PanelContainer = null
var _halt_label: Label = null
var _halt_style: StyleBoxFlat = null
var _halt_urgent: bool = false
var _t: float = 0.0
var _sub_tw: Tween = null
var _toast_tw: Tween = null
var _banner_tw: Tween = null


func _ready() -> void:
	layer = 10
	_world_ui.set_anchors_preset(Control.PRESET_FULL_RECT)
	_world_ui.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_world_ui)
	var dot: ColorRect = ColorRect.new()
	dot.color = Color(0.92, 0.95, 0.96, 0.45)
	dot.set_anchors_preset(Control.PRESET_CENTER)
	dot.offset_left = -2.0
	dot.offset_top = -2.0
	dot.offset_right = 2.0
	dot.offset_bottom = 2.0
	dot.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_world_ui.add_child(dot)
	_prompt_row = HBoxContainer.new()
	_prompt_row.alignment = BoxContainer.ALIGNMENT_CENTER
	_prompt_row.set_anchors_preset(Control.PRESET_CENTER)
	_prompt_row.offset_left = -300.0
	_prompt_row.offset_right = 300.0
	_prompt_row.offset_top = 120.0
	_prompt_row.offset_bottom = 154.0
	_prompt_row.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_world_ui.add_child(_prompt_row)
	for c: Control in [journey, vitals, guide] as Array[Control]:
		_world_ui.add_child(c)
	vitals.visible = Config.show_meter_icons
	_build_halt_chip()
	_build_subtitles()
	add_child(phone)
	add_child(ticket)
	add_child(journal)
	_build_banner()
	_build_toast()
	_build_title_card()
	pause.resume_requested.connect(func() -> void: resume_requested.emit())
	pause.menu_requested.connect(func() -> void: menu_requested.emit())
	pause.help_requested.connect(func() -> void: open_help(false))
	add_child(pause)
	_debug = UiTheme.label("", 13, Color(0.58, 0.96, 0.65), UiTheme.FONT_MONO)
	_debug.position = Vector2(14.0, 150.0)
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
			_sub_tw = _fade_node(_sub_panel, 0.0, 0.35, _sub_tw)
	if _caption_timer > 0.0:
		_caption_timer -= delta
		if _caption_timer <= 0.0:
			create_tween().tween_property(_caption, "modulate:a", 0.0, 0.35)
	if _halt_urgent and _halt_chip.visible:
		_halt_chip.modulate.a = 0.72 + 0.28 * sin(_t * 9.0)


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


## Shows one subtitle line: coloured [SPEAKER], dim (language), text (specs §12.4).
func show_subtitle(speaker: String, language: String, text: String, duration_s: float) -> void:
	if not Config.subtitles_enabled:
		return
	# Somebody talking to you is not cut off by the loudspeaker (its lines carry a language).
	if language != "" and _sub_person and _sub_timer > 0.0:
		return
	_sub_person = language == ""
	var col: Color = UiTheme.AMBER
	for key: String in SPEAKER_COLORS:
		if tr(key) == speaker:
			col = SPEAKER_COLORS[key] as Color
	var lang: String = "" if language == "" else "  [color=#8a96a3](%s)[/color]" % language
	var who: String = "" if speaker == "" else "[b][color=#%s]%s[/color][/b]%s   " % [col.to_html(false), speaker.to_upper(), lang]
	_sub_label.text = who + text
	# keep within 2 lines of ~42 chars by wrapping long lines
	var long: bool = text.length() > 70
	_sub_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART if long else TextServer.AUTOWRAP_OFF
	_sub_label.custom_minimum_size = Vector2(760.0 if long else 0.0, 0.0)
	_sub_panel.reset_size()
	_sub_timer = maxf(duration_s, 1.5)
	_sub_tw = _fade_node(_sub_panel, 1.0, 0.2, _sub_tw)


func show_caption(text: String, duration_s: float) -> void:
	if not Config.subtitles_enabled:
		return
	_caption.text = text
	_caption_timer = duration_s
	create_tween().tween_property(_caption, "modulate:a", 1.0, 0.2)


func _build_subtitles() -> void:
	_sub_panel = PanelContainer.new()
	_sub_panel.add_theme_stylebox_override("panel", UiTheme.flat(Color(0.0, 0.0, 0.0, 0.62), Color(0, 0, 0, 0), 0, 6, 18.0))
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
	_caption.modulate.a = 0.0
	add_child(_caption)


# --- halt chip / station banner / notifications / title --------------------------------------

## Top-right departure chip during a halt ("KURLA  ·  Departs in 12 s"); urgent = pulsing red.
## Empty text hides it.
func set_halt_status(text: String, urgent: bool) -> void:
	if text == "":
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
	_halt_style = UiTheme.flat(Color(0.02, 0.025, 0.04, 0.82), UiTheme.AMBER_DEEP, 2, 6, 14.0)
	_halt_chip = PanelContainer.new()
	_halt_chip.add_theme_stylebox_override("panel", _halt_style)
	_halt_chip.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	_halt_chip.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	_halt_chip.offset_top = 24.0
	_halt_chip.offset_right = -28.0
	_halt_chip.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_halt_chip.visible = false
	_world_ui.add_child(_halt_chip)
	_halt_label = UiTheme.label("", 18, UiTheme.AMBER, UiTheme.FONT_BOLD)
	_halt_chip.add_child(_halt_label)


func _build_banner() -> void:
	_banner = PanelContainer.new()
	_banner.add_theme_stylebox_override("panel", UiTheme.flat(Color(0.02, 0.025, 0.04, 0.78), Color(0, 0, 0, 0), 0, 6, 22.0))
	_banner.set_anchors_preset(Control.PRESET_CENTER_TOP)
	_banner.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_banner.offset_top = 30.0
	_banner.modulate.a = 0.0
	_banner.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_world_ui.add_child(_banner)
	var h: HBoxContainer = HBoxContainer.new()
	h.add_theme_constant_override("separation", 16)
	_banner.add_child(h)
	_banner_bar = ColorRect.new()
	_banner_bar.custom_minimum_size = Vector2(5.0, 0.0)
	h.add_child(_banner_bar)
	var v: VBoxContainer = VBoxContainer.new()
	v.add_theme_constant_override("separation", 0)
	h.add_child(v)
	_banner_kicker = UiTheme.label("", 12, UiTheme.TEXT_DIM, UiTheme.FONT_BOLD)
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
	_banner.reset_size()
	if _banner_tw != null:
		_banner_tw.kill()
	_banner_tw = create_tween()
	_banner_tw.set_parallel(true)
	_banner_tw.tween_property(_banner, "modulate:a", 1.0, 0.45)
	_banner_tw.tween_property(_banner, "offset_top", 30.0, 0.45).from(14.0).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	_banner_tw.chain().tween_interval(hold_s)
	_banner_tw.chain().tween_property(_banner, "modulate:a", 0.0, 0.8)


func _build_toast() -> void:
	_toast = PanelContainer.new()
	_toast.add_theme_stylebox_override("panel", UiTheme.card(Color(0.2, 0.3, 0.25), 8))
	_toast.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	_toast.custom_minimum_size = Vector2(-TOAST_X - 28.0, 0.0)
	_toast.offset_left = TOAST_X
	_toast.offset_right = -28.0
	_toast.offset_top = 72.0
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
	_toast_body.custom_minimum_size = Vector2(-TOAST_X - 60.0, 0.0)
	v.add_child(_toast_body)


## Phone notification card (top-right) with a small shake, like a buzz.
func notify(title: String, body: String, hold_s: float = 5.0) -> void:
	_toast_title.text = title
	_toast_body.text = body
	_toast.reset_size()
	if _toast_tw != null:
		_toast_tw.kill()
	_toast_tw = create_tween()
	_toast_tw.tween_callback(func() -> void: guide.make_room(_toast.offset_top + _toast.size.y))
	_toast_tw.tween_property(_toast, "modulate:a", 1.0, 0.25)
	for i: int in range(4):
		_toast_tw.tween_property(_toast, "offset_left", TOAST_X + (6.0 if i % 2 == 0 else -6.0), 0.04)
	_toast_tw.tween_property(_toast, "offset_left", TOAST_X, 0.04)
	_toast_tw.tween_interval(hold_s)
	_toast_tw.tween_property(_toast, "modulate:a", 0.0, 0.6)
	_toast_tw.tween_callback(func() -> void: guide.make_room(0.0))


func _build_title_card() -> void:
	_title_card = VBoxContainer.new()
	_title_card.alignment = BoxContainer.ALIGNMENT_CENTER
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


# --- help / pause / debug --------------------------------------------------------------------

func open_help(can_skip: bool) -> void:
	if _help != null:
		return
	_help = HelpOverlay.new()
	_help.can_skip_guide = can_skip
	_help.skip_guide_requested.connect(func() -> void: skip_guide_requested.emit())
	_help.closed.connect(func() -> void:
		_help.queue_free()
		_help = null
		help_closed.emit())
	add_child(_help)


func is_help_open() -> bool:
	return _help != null


func set_paused(on: bool) -> void:
	pause.set_open(on)
	_world_ui.visible = not on


func set_debug(visible_on: bool, text: String) -> void:
	_debug.visible = visible_on
	if visible_on:
		_debug.text = text


func _fade_node(n: CanvasItem, a: float, s: float, old: Tween) -> Tween:
	if old != null:
		old.kill()
	var tw: Tween = create_tween()
	tw.tween_property(n, "modulate:a", a, s)
	return tw
