## Handles faded, threaded scene transitions and carries the active run request.
extends Node

const FADE_OUT_S: float = 0.45
const FADE_IN_S: float = 0.7
## Screens that play the menu theme; every other scene fades it out (the run has its own soundscape).
const MUSIC_SCENES: PackedStringArray = ["main_menu.tscn", "route_map.tscn", "ending_screen.tscn"]
const UI_SFX_COOLDOWN_MS: int = 60

var pending_route: Route = null
var pending_seed_text: String = ""
var last_ending_id: String = ""
## What the ending page tells about the ride that just ended.
var last_result: RunResult = null
## Set by the prologue so the Run opens with Aai's message and the title card.
var play_run_intro: bool = false

var _loading_path: String = ""
var _is_transitioning: bool = false
var _fade_layer: CanvasLayer = null
var _fade_rect: ColorRect = null
var _board: Label = null
var _tween: Tween = null
var _music: AudioStreamPlayer = null
var _music_tween: Tween = null
var _ui_hover: AudioStreamPlayer = null
var _ui_select: AudioStreamPlayer = null
var _last_hover_ms: int = 0


func _ready() -> void:
	set_process(false)
	get_tree().root.theme = UiTheme.build()
	_fade_layer = CanvasLayer.new()
	_fade_layer.layer = 120
	add_child(_fade_layer)
	_fade_rect = ColorRect.new()
	_fade_rect.color = UiTheme.INK
	_fade_rect.set_anchors_preset(Control.PRESET_FULL_RECT)
	_fade_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_fade_rect.modulate.a = 0.0
	_fade_layer.add_child(_fade_rect)
	_board = UiTheme.label("", 22, UiTheme.LED, UiTheme.FONT_MONO_BOLD)
	_board.set_anchors_preset(Control.PRESET_BOTTOM_RIGHT)
	_board.offset_left = -520.0
	_board.offset_top = -78.0
	_board.offset_right = -44.0
	_board.offset_bottom = -40.0
	_board.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_fade_rect.add_child(_board)
	_build_ui_audio()
	get_tree().node_added.connect(_on_node_added)
	_sync_music_to_scene.call_deferred()


## At boot the first scene is not loaded through change_to, so match the music to it here.
func _sync_music_to_scene() -> void:
	var cur: Node = get_tree().current_scene
	var path: String = cur.scene_file_path if cur != null else ""
	var on: bool = path.ends_with("boot.tscn")
	for m: String in MUSIC_SCENES:
		on = on or path.ends_with(m)
	_set_music(on)


## Every button anywhere gets a hover tick and a press beep (no per-screen wiring needed).
func _on_node_added(n: Node) -> void:
	var b: BaseButton = n as BaseButton
	if b == null:
		return
	b.focus_entered.connect(_play_hover)
	b.mouse_entered.connect(_play_hover)
	b.pressed.connect(func() -> void:
		if _ui_select != null:
			_ui_select.play())


func _play_hover() -> void:
	var now: int = Time.get_ticks_msec()
	if _ui_hover == null or now - _last_hover_ms < UI_SFX_COOLDOWN_MS:
		return
	_last_hover_ms = now
	_ui_hover.play()


## Fades the menu theme in or out (balance.json → audio.menu_music_*).
func _set_music(on: bool) -> void:
	if _music == null:
		return
	var target_db: float = GameData.get_balance("audio", "menu_music_db", -4.0) if on else -60.0
	var fade_s: float = GameData.get_balance("audio", "menu_music_fade_s", 2.5)
	if on and not _music.playing:
		_music.volume_db = -60.0
		_music.play()
	if _music_tween != null:
		_music_tween.kill()
	_music_tween = create_tween()
	_music_tween.tween_property(_music, "volume_db", target_db, fade_s).set_trans(Tween.TRANS_SINE)
	if not on:
		_music_tween.tween_callback(_music.stop)


func _build_ui_audio() -> void:
	_music = _make_audio("res://assets/audio/mus/mus_menu_theme_loop.ogg", "Music")
	if _music != null and _music.stream is AudioStreamOggVorbis:
		(_music.stream as AudioStreamOggVorbis).loop = true
	_ui_hover = _make_audio("res://assets/audio/sfx/sfx_ui_hover.wav", "UI")
	_ui_select = _make_audio("res://assets/audio/sfx/sfx_ui_select.wav", "UI")
	if _ui_hover != null:
		_ui_hover.volume_db = GameData.get_balance("audio", "ui_hover_db", -10.0)
	if _ui_select != null:
		_ui_select.volume_db = GameData.get_balance("audio", "ui_select_db", -6.0)


func _make_audio(path: String, bus: String) -> AudioStreamPlayer:
	if not ResourceLoader.exists(path):
		return null
	var p: AudioStreamPlayer = AudioStreamPlayer.new()
	p.stream = load(path) as AudioStream
	p.bus = bus if AudioServer.get_bus_index(bus) >= 0 else &"Master"
	p.process_mode = Node.PROCESS_MODE_ALWAYS
	add_child(p)
	return p


## Stores the route + seed for the Run scene and changes to it (via the prologue on a first run).
func start_run(route: Route, seed_text: String) -> void:
	pending_route = route
	pending_seed_text = seed_text
	var first_run: bool = int(SeasonPass.data.get("runs_completed", 0)) == 0 and not bool(SeasonPass.data.get("prologue_seen", false))
	change_to("res://scenes/prologue/prologue.tscn" if first_run else "res://scenes/run/run.tscn")


## Fades to black, loads the scene on a thread, swaps it in, and fades back.
func change_to(scene_path: String, board_text: String = "") -> void:
	if _is_transitioning:
		return
	_is_transitioning = true
	_loading_path = scene_path
	var music_on: bool = false
	for m: String in MUSIC_SCENES:
		music_on = music_on or scene_path.ends_with(m)
	_set_music(music_on)
	_board.text = board_text if board_text != "" else _default_board_text(scene_path)
	_fade_rect.mouse_filter = Control.MOUSE_FILTER_STOP
	if _tween != null:
		_tween.kill()
	_tween = create_tween()
	_tween.tween_property(_fade_rect, "modulate:a", 1.0, FADE_OUT_S).set_trans(Tween.TRANS_SINE)
	await _tween.finished
	if ResourceLoader.load_threaded_request(scene_path) == OK:
		set_process(true)
	else:
		_finish(load(scene_path) as PackedScene)


func _process(_delta: float) -> void:
	if not _is_transitioning:
		set_process(false)
		return
	var status: ResourceLoader.ThreadLoadStatus = ResourceLoader.load_threaded_get_status(_loading_path)
	if status == ResourceLoader.THREAD_LOAD_LOADED:
		set_process(false)
		_finish(ResourceLoader.load_threaded_get(_loading_path) as PackedScene)
	elif status == ResourceLoader.THREAD_LOAD_FAILED or status == ResourceLoader.THREAD_LOAD_INVALID_RESOURCE:
		set_process(false)
		_finish(load(_loading_path) as PackedScene)


func _finish(packed: PackedScene) -> void:
	if packed != null:
		get_tree().change_scene_to_packed(packed)
	# Let the new scene build its world for a couple of frames before revealing it.
	await get_tree().process_frame
	await get_tree().process_frame
	_is_transitioning = false
	if _tween != null:
		_tween.kill()
	_tween = create_tween()
	_tween.tween_property(_fade_rect, "modulate:a", 0.0, FADE_IN_S).set_trans(Tween.TRANS_SINE)
	_fade_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE


func _default_board_text(scene_path: String) -> String:
	if scene_path.ends_with("run.tscn") and pending_route != null:
		var dest: Dictionary = Network.get_station(pending_route.destination)
		var dest_name: String = str((dest.get("name", {}) as Dictionary).get("en", pending_route.destination))
		return "00:34   %s   %s   12" % ["F" if pending_route.mode == &"fast" else "S", dest_name.to_upper()]
	return "00:00   S   ???   13"
