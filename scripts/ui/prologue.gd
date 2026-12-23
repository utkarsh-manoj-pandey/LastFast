## The prologue (README §2, scenes 1–5): the night you missed the last train. When the rendered
## intro film exists (assets/video/intro_cinematic.ogv, tools/build_film_cut.py) it plays full
## screen and the story text (Aai's chat, the ticket with your stations, subtitles) is overlaid at
## the times in data/lore/prologue.json → video_cues, so it stays localisable and route-specific.
## Without the film, the same story is told on black from `beats`. Either way it ends in the
## board / walk-away choice. Esc skips to the choice.
extends Control

const DATA_PATH: String = "res://data/lore/prologue.json"
const SFX: String = "res://assets/audio/sfx/"
const FILM_RATIO: float = 1920.0 / 816.0
const FILM_CHAT_AT: Vector2 = Vector2(44.0, -256.0)    # from the middle of the screen: over the dark monitor, clear of the phone
const FILM_CHAT_W: float = 440.0
const FILM_LINE_AT: Vector2 = Vector2(-590.0, -196.0)  # from the middle of the bottom edge: one wide row above the captions
const FILM_LINE_W: float = 1180.0
const LINE_OUTLINE_PX: int = 8
const FILM_TICKET_AT: Vector2 = Vector2(-456.0, -150.0)  # from the middle of the right edge

var _beats: Array = []
var _cues: Array = []
var _cue_idx: int = 0
var _video_path: String = ""
var _video: VideoStreamPlayer = null
var _video_mode: bool = false
var _caption: Label = null
var _phone_card: PanelContainer = null
var _phone_title: Label = null
var _phone_text: Label = null
var _walk_lines: Array = []
var _walk_count: int = 0
var _skipping: bool = false
var _choosing: bool = false
var _finished: bool = false
var _vars: Dictionary = {}

var _chat_box: VBoxContainer = null
var _card_title: Label = null
var _card_text: Label = null
var _board: Label = null
var _line_speaker: Label = null
var _line_text: Label = null
var _line_sub: Label = null
var _ticket: PanelContainer = null
var _ticket_text: Label = null
var _hint: Label = null
var _rain: AudioStreamPlayer = null
var _sfx: Dictionary = {}
var _rng: RandomNumberGenerator = RandomNumberGenerator.new()


func _ready() -> void:
	_rng.seed = hash("prologue")
	var doc: Variant = JSON.parse_string(FileAccess.get_file_as_string(DATA_PATH))
	if doc is Dictionary:
		_beats = (doc as Dictionary).get("beats", []) as Array
		_walk_lines = (doc as Dictionary).get("walk_away_lines", []) as Array
		_cues = (doc as Dictionary).get("video_cues", []) as Array
		_video_path = str((doc as Dictionary).get("video", ""))
	_vars = _placeholders()
	_build_ui()
	_build_audio()
	Input.mouse_mode = Input.MOUSE_MODE_HIDDEN
	if _video_path != "" and ResourceLoader.exists(_video_path):
		_start_video.call_deferred()
	else:
		_run.call_deferred()


func _unhandled_input(event: InputEvent) -> void:
	if _finished:
		return
	if _choosing:
		if event.is_action_pressed("interact") or event.is_action_pressed("ui_accept"):
			_board_train()
		elif event.is_action_pressed("move_back") or event.is_action_pressed("ui_cancel"):
			_walk_away()
		return
	if event.is_action_pressed("ui_cancel"):
		if _video_mode:
			_end_video()
		else:
			_skipping = true


func _process(_delta: float) -> void:
	if not _video_mode or _video == null or not _video.is_playing():
		return
	var t: float = _video.stream_position
	while _cue_idx < _cues.size() and float((_cues[_cue_idx] as Dictionary).get("t", 0.0)) <= t:
		_play_cue(_cues[_cue_idx] as Dictionary)
		_cue_idx += 1


# --------------------------------------------------------------------------- film
func _start_video() -> void:
	var stream: VideoStream = load(_video_path) as VideoStream
	if stream == null:
		_run()
		return
	_video_mode = true
	# Keep the picture clear: Aai's chat beside the phone, the ticket on the right.
	_chat_box.custom_minimum_size = Vector2(FILM_CHAT_W, 0.0)
	_pin(_chat_box, Control.PRESET_CENTER, FILM_CHAT_AT)
	_pin(_ticket, Control.PRESET_CENTER_RIGHT, FILM_TICKET_AT)
	var line_box: Control = _line_speaker.get_parent() as Control
	line_box.custom_minimum_size = Vector2(FILM_LINE_W, 0.0)
	_pin(line_box, Control.PRESET_CENTER_BOTTOM, FILM_LINE_AT)
	# The film is 2.35:1; the bars above and below are the screen's own black, never burned in.
	var frame: AspectRatioContainer = AspectRatioContainer.new()
	frame.ratio = FILM_RATIO
	frame.set_anchors_preset(Control.PRESET_FULL_RECT)
	frame.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(frame)
	move_child(frame, 1)  # above the ink background, below every overlay
	_video = VideoStreamPlayer.new()
	_video.stream = stream
	_video.expand = true
	_video.mouse_filter = Control.MOUSE_FILTER_IGNORE
	frame.add_child(_video)
	_video.finished.connect(_end_video)
	_video.play()


## Puts the top left corner of `c` at `at`, measured from an anchor. (Setting `position` on a control that is
## already on screen measures from the corner of the window instead.)
func _pin(c: Control, anchor: Control.LayoutPreset, at: Vector2) -> void:
	c.set_anchors_preset(anchor)
	c.set_begin(at)
	c.set_end(at)
	c.grow_horizontal = Control.GROW_DIRECTION_END
	c.grow_vertical = Control.GROW_DIRECTION_END


## Film over (or skipped): clear the overlays and offer the choice on the last, dark frame.
func _end_video() -> void:
	if not _video_mode:
		return
	_video_mode = false
	if _video != null:
		_video.stop()
		var tw: Tween = create_tween()
		tw.tween_property(_video, "modulate:a", 0.0, 0.6)
	for c: CanvasItem in [_caption, _phone_card, _ticket, _line_speaker.get_parent() as CanvasItem, _chat_box]:
		c.modulate.a = 0.0
	for c: Node in _chat_box.get_children():
		c.queue_free()
	_chat_box.modulate.a = 1.0
	await _play_beat({"kind": "choice"})


## One timed overlay; never blocks the film (each presentation runs as its own coroutine).
func _play_cue(b: Dictionary) -> void:
	var hold: float = float(b.get("hold", 3.0))
	match str(b.get("kind", "")):
		"chat":
			_add_chat(str(b.get("sender", "")), _fmt(str(b.get("text", ""))), tr(str(b.get("sub", ""))), str(b.get("time", "")))
		"seen", "clear", "ticket", "line":
			_play_beat(b)
		"caption":
			_show_caption(_fmt(str(b.get("text", ""))), hold)
		"phone":
			_show_phone(_fmt(str(b.get("title", ""))), _fmt(str(b.get("text", ""))), hold)


func _show_caption(text: String, hold: float) -> void:
	_caption.text = text
	await _fade_in(_caption, 0.5)
	await _wait(hold)
	await _fade_out(_caption)


func _show_phone(title: String, text: String, hold: float) -> void:
	_phone_title.text = title
	_phone_text.text = text
	var tw: Tween = create_tween().set_parallel(true)
	tw.tween_property(_phone_card, "modulate:a", 1.0, 0.3)
	tw.tween_property(_phone_card, "offset_top", 36.0, 0.35).from(12.0).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	await _wait(hold)
	await _fade_out(_phone_card)


func _run() -> void:
	for beat_v: Variant in _beats:
		if _finished:
			return
		var beat: Dictionary = beat_v as Dictionary
		if _skipping and str(beat.get("kind", "")) != "choice":
			continue
		await _play_beat(beat)


func _play_beat(b: Dictionary) -> void:
	var hold: float = float(b.get("hold", 3.0))
	match str(b.get("kind", "")):
		"wait":
			await _wait(float(b.get("s", 1.0)))
		"ambience":
			if _rain != null:
				if bool(b.get("on", true)):
					_rain.play()
				else:
					_rain.stop()  # all at once, completely
		"chat":
			_play_sfx("phone_ping")
			_add_chat(str(b.get("sender", "")), _fmt(str(b.get("text", ""))), tr(str(b.get("sub", ""))), str(b.get("time", "")))
			await _wait(2.6)
		"seen":
			var seen: Label = UiTheme.label(tr(str(b.get("text", ""))), 15, UiTheme.TEXT_FAINT, UiTheme.FONT_MEDIUM)
			seen.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
			_chat_box.add_child(seen)
		"clear":
			await _fade_out(_chat_box)
			for c: Node in _chat_box.get_children():
				c.queue_free()
			_chat_box.modulate.a = 1.0
		"card":
			if b.has("sfx"):
				_play_sfx(str(b["sfx"]))
			await _show_card(str(b.get("title", "")), _fmt(str(b.get("text", ""))), hold)
		"board":
			await _show_board(_fmt(str(b.get("text", ""))), hold, bool(b.get("flicker", false)))
		"line":
			await _show_line(tr(str(b.get("speaker", ""))), _fmt(str(b.get("text", ""))), tr(str(b.get("sub", ""))), hold)
		"ticket":
			if not _video_mode:
				_play_sfx("ticket")  # the film has its own print sound
			_ticket_text.text = _fmt(str(b.get("text", "")))
			await _fade_in(_ticket, 0.6)
			await _wait(hold)
			await _fade_out(_ticket)
		"sfx":
			_play_sfx(str(b.get("id", "")))
			await _wait(0.8)
		"choice":
			_skipping = false
			_choosing = true
			_hint.text = "[E]  %s          [S / ↓]  %s" % [tr("FILM_BOARD"), tr("FILM_WALK_AWAY")]
			await _fade_in(_hint, 0.8)


# --------------------------------------------------------------------------- choice
func _walk_away() -> void:
	if _walk_count >= _walk_lines.size():
		return
	_choosing = false
	_hint.modulate.a = 0.0
	var line: String = str(_walk_lines[_walk_count])
	_walk_count += 1
	_play_sfx("footsteps")
	await _show_card("", line, 4.5)
	if _walk_count >= _walk_lines.size():
		await _wait(0.8)
		_board_train()
		return
	_choosing = true
	await _fade_in(_hint, 0.6)


func _board_train() -> void:
	if _finished:
		return
	_finished = true
	_choosing = false
	_hint.modulate.a = 0.0
	SeasonPass.data["prologue_seen"] = true
	SeasonPass.save_pass()
	SceneRouter.play_run_intro = true
	SceneRouter.change_to("res://scenes/run/run.tscn", "00:00  S  ???  13")


# --------------------------------------------------------------------------- presentation
func _show_card(title: String, text: String, hold: float) -> void:
	_card_title.text = title
	_card_text.text = text
	_card_text.visible_ratio = 0.0
	_card_title.modulate.a = 0.0
	_card_text.modulate.a = 1.0
	await _fade_in(_card_title, 0.5)
	var tw: Tween = create_tween()
	tw.tween_property(_card_text, "visible_ratio", 1.0, clampf(text.length() * 0.028, 0.6, 3.2))
	await tw.finished
	await _wait(hold)
	var out: Tween = create_tween().set_parallel(true)
	out.tween_property(_card_title, "modulate:a", 0.0, 0.6)
	out.tween_property(_card_text, "modulate:a", 0.0, 0.6)
	await out.finished


func _show_board(text: String, hold: float, flicker: bool) -> void:
	_board.text = text
	await _fade_in(_board, 0.4)
	if flicker:
		for i: int in range(9):
			_board.modulate.a = 0.15 if i % 2 == 0 else 1.0
			await _wait(_rng.randf_range(0.04, 0.16))
		_board.modulate.a = 1.0
	await _wait(hold)
	await _fade_out(_board)


func _show_line(speaker: String, text: String, sub: String, hold: float) -> void:
	_line_speaker.text = speaker
	_line_text.text = text
	_line_sub.text = sub
	var box: Control = _line_speaker.get_parent() as Control
	await _fade_in(box, 0.4)
	await _wait(hold)
	await _fade_out(box)


func _add_chat(sender: String, text: String, sub: String, time_text: String) -> void:
	var bubble: PanelContainer = PanelContainer.new()
	bubble.add_theme_stylebox_override("panel", UiTheme.card(UiTheme.LINE, 14))
	var v: VBoxContainer = VBoxContainer.new()
	v.add_theme_constant_override("separation", 2)
	bubble.add_child(v)
	v.add_child(UiTheme.label(sender, 14, UiTheme.AMBER, UiTheme.FONT_BOLD))
	v.add_child(UiTheme.label(text, 22, UiTheme.TEXT, UiTheme.FONT_MEDIUM))
	if sub != "":
		v.add_child(UiTheme.label(sub, 15, UiTheme.TEXT_DIM))
	var t: Label = UiTheme.label(time_text, 13, UiTheme.TEXT_FAINT, UiTheme.FONT_MONO)
	t.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	v.add_child(t)
	bubble.modulate.a = 0.0
	_chat_box.add_child(bubble)
	_fade_in(bubble, 0.35)


func _fade_in(c: CanvasItem, s: float) -> void:
	var tw: Tween = create_tween()
	tw.tween_property(c, "modulate:a", 1.0, 0.0 if _skipping else s)
	await tw.finished


func _fade_out(c: CanvasItem) -> void:
	var tw: Tween = create_tween()
	tw.tween_property(c, "modulate:a", 0.0, 0.0 if _skipping else 0.6)
	await tw.finished


func _wait(s: float) -> void:
	if _skipping:
		return
	await get_tree().create_timer(s).timeout


func _fmt(text: String) -> String:
	return tr(text).format(_vars, "{_}")


func _placeholders() -> Dictionary:
	var route: Route = SceneRouter.pending_route
	var origin: String = "CSMT"
	var dest: String = "KURLA"
	if route != null:
		origin = str((Network.get_station(route.origin).get("name", {}) as Dictionary).get("en", route.origin)).to_upper()
		dest = str((Network.get_station(route.destination).get("name", {}) as Dictionary).get("en", route.destination)).to_upper()
	return {
		"ORIGIN": origin,
		"DEST": dest,
		"DATE": str((GameData.balance.get("story", {}) as Dictionary).get("ticket_date", "")),
	}


func _play_sfx(id: String) -> void:
	if id == "footsteps":
		for i: int in range(6):
			get_tree().create_timer(0.42 * float(i)).timeout.connect(func() -> void:
				var p: AudioStreamPlayer = _sfx.get("step_%d" % (i % 4)) as AudioStreamPlayer
				if p != null:
					p.pitch_scale = _rng.randf_range(0.93, 1.05)
					p.play())
		return
	var player: AudioStreamPlayer = _sfx.get(id) as AudioStreamPlayer
	if player != null:
		player.play()


# --------------------------------------------------------------------------- build
func _build_ui() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var bg: ColorRect = ColorRect.new()
	bg.color = UiTheme.INK
	bg.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(bg)

	_chat_box = VBoxContainer.new()
	_chat_box.add_theme_constant_override("separation", 14)
	_chat_box.set_anchors_preset(Control.PRESET_CENTER)
	_chat_box.custom_minimum_size = Vector2(560, 0)
	_chat_box.position = Vector2(-280, -220)
	add_child(_chat_box)

	var card: VBoxContainer = VBoxContainer.new()
	card.set_anchors_preset(Control.PRESET_CENTER)
	card.custom_minimum_size = Vector2(820, 0)
	card.position = Vector2(-410, -70)
	card.add_theme_constant_override("separation", 14)
	add_child(card)
	_card_title = UiTheme.label("", 30, UiTheme.AMBER, UiTheme.FONT_MONO_BOLD)
	_card_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	card.add_child(_card_title)
	_card_text = UiTheme.label("", 26, UiTheme.TEXT, UiTheme.FONT_REGULAR)
	_card_text.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_card_text.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	card.add_child(_card_text)

	_board = UiTheme.label("", 64, UiTheme.LED, UiTheme.FONT_MONO_BOLD)
	_board.set_anchors_preset(Control.PRESET_CENTER)
	_board.custom_minimum_size = Vector2(900, 100)
	_board.position = Vector2(-450, -50)
	_board.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_board.add_theme_color_override("font_shadow_color", Color(UiTheme.LED, 0.45))
	_board.add_theme_constant_override("shadow_outline_size", 14)
	_board.modulate.a = 0.0
	add_child(_board)

	var line_box: VBoxContainer = VBoxContainer.new()
	line_box.set_anchors_preset(Control.PRESET_CENTER_BOTTOM)
	line_box.custom_minimum_size = Vector2(900, 0)
	line_box.position = Vector2(-450, -220)
	line_box.add_theme_constant_override("separation", 6)
	line_box.modulate.a = 0.0
	add_child(line_box)
	_line_speaker = UiTheme.label("", 16, UiTheme.AMBER, UiTheme.FONT_BOLD)
	_line_text = UiTheme.label("", 28, UiTheme.TEXT, UiTheme.FONT_MEDIUM)
	_line_sub = UiTheme.label("", 18, UiTheme.TEXT)
	for l: Label in [_line_speaker, _line_text, _line_sub]:
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		l.add_theme_color_override("font_outline_color", UiTheme.INK)  # readable over a bright picture
		l.add_theme_constant_override("outline_size", LINE_OUTLINE_PX)
		line_box.add_child(l)

	_ticket = PanelContainer.new()
	_ticket.add_theme_stylebox_override("panel", UiTheme.flat(UiTheme.PAPER, UiTheme.AMBER_DEEP, 2, 6, 26.0))
	_ticket.set_anchors_preset(Control.PRESET_CENTER)
	_ticket.position = Vector2(-220, -130)
	_ticket.custom_minimum_size = Vector2(440, 0)
	_ticket.modulate.a = 0.0
	add_child(_ticket)
	_ticket_text = UiTheme.label("", 19, UiTheme.PAPER_INK, UiTheme.FONT_MONO)
	_ticket.add_child(_ticket_text)

	_hint = UiTheme.label("", 22, UiTheme.TEXT, UiTheme.FONT_MONO_BOLD)
	_hint.set_anchors_preset(Control.PRESET_CENTER_BOTTOM)
	_hint.custom_minimum_size = Vector2(900, 40)
	_hint.position = Vector2(-450, -110)
	_hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_hint.modulate.a = 0.0
	add_child(_hint)

	# Film-mode overlays: a narration caption in the lower letterbox, a phone notification top-right
	_caption = UiTheme.label("", 21, Color(0.92, 0.9, 0.84), UiTheme.FONT_MEDIUM)
	_caption.set_anchors_preset(Control.PRESET_CENTER_BOTTOM)
	_caption.custom_minimum_size = Vector2(1000, 40)
	_caption.position = Vector2(-500, -64)
	_caption.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_caption.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_caption.add_theme_constant_override("outline_size", 6)
	_caption.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.8))
	_caption.modulate.a = 0.0
	add_child(_caption)
	_phone_card = PanelContainer.new()
	_phone_card.add_theme_stylebox_override("panel", UiTheme.flat(Color(0.03, 0.035, 0.05, 0.92), UiTheme.LINE, 1, 16, 16.0))
	_phone_card.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	_phone_card.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	_phone_card.offset_right = -36.0
	_phone_card.offset_top = 36.0
	_phone_card.custom_minimum_size = Vector2(400, 0)
	_phone_card.modulate.a = 0.0
	add_child(_phone_card)
	var pv: VBoxContainer = VBoxContainer.new()
	pv.add_theme_constant_override("separation", 4)
	_phone_card.add_child(pv)
	_phone_title = UiTheme.label("", 14, UiTheme.AMBER, UiTheme.FONT_BOLD)
	_phone_text = UiTheme.label("", 19, UiTheme.TEXT, UiTheme.FONT_MEDIUM)
	_phone_text.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	pv.add_child(_phone_title)
	pv.add_child(_phone_text)

	var skip: Label = UiTheme.label("Esc  %s" % tr("FILM_SKIP"), 14, UiTheme.TEXT_FAINT, UiTheme.FONT_MONO)
	skip.set_anchors_preset(Control.PRESET_BOTTOM_RIGHT)
	skip.position = Vector2(-140, -48)
	add_child(skip)


func _build_audio() -> void:
	_rain = _player("res://assets/audio/amb/amb_monsoon_rain_loop.ogg", "Exterior", -6.0)
	if _rain != null and _rain.stream is AudioStreamOggVorbis:
		(_rain.stream as AudioStreamOggVorbis).loop = true
	_sfx["phone_ping"] = _player(SFX + "sfx_phone_ping.wav", "UI", -6.0)
	_sfx["ticket"] = _player(SFX + "sfx_ticket_punch_01.wav", "UI", -4.0)
	_sfx["stinger"] = _player(SFX + "sfx_stinger_screech.wav", "Music", -8.0)
	var chime: AudioStreamPlayer = _player(SFX + "sfx_announce_chime.wav", "Announce", -2.0)
	if chime != null:
		chime.pitch_scale = 0.84  # almost the normal one
	_sfx["chime_low"] = chime
	for i: int in range(4):
		_sfx["step_%d" % i] = _player(SFX + "sfx_footstep_metal_%02d.wav" % (i + 1), "World", -10.0)


func _player(path: String, bus: String, db: float) -> AudioStreamPlayer:
	if not ResourceLoader.exists(path):
		return null
	var p: AudioStreamPlayer = AudioStreamPlayer.new()
	p.stream = load(path) as AudioStream
	p.bus = bus if AudioServer.get_bus_index(bus) >= 0 else &"Master"
	p.volume_db = db
	add_child(p)
	return p
