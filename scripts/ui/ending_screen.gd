## The last page of a ride: a picture of how it ended, what happened in words, how the night went,
## and what to try next time.
extends Control

const DRIFT_SCALE: float = 1.07
const DRIFT_S: float = 40.0
const TEXT_W: float = 520.0
const KIND_KICKERS: Dictionary = {"good": "END_KICK_GOOD", "bad": "END_KICK_BAD", "neutral": "END_KICK_NEUTRAL"}

var _col: VBoxContainer = null
var _def: Dictionary = {}
var _result: RunResult = null


func _ready() -> void:
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	_result = SceneRouter.last_result if SceneRouter.last_result != null else RunResult.new()
	_def = GameData.endings_by_id.get(SceneRouter.last_ending_id, {}) as Dictionary
	_build_picture()
	_build_text()
	_reveal()


func _build_picture() -> void:
	var bg: ColorRect = ColorRect.new()
	bg.color = UiTheme.INK
	bg.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(bg)
	var path: String = str(_def.get("art", ""))
	if path != "" and ResourceLoader.exists(path):
		var art: TextureRect = TextureRect.new()
		art.texture = load(path) as Texture2D
		art.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		art.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
		art.set_anchors_preset(Control.PRESET_FULL_RECT)
		add_child(art)
		art.pivot_offset = get_viewport_rect().size * Vector2(0.62, 0.45)
		art.modulate = Color(0.0, 0.0, 0.0)
		var tw: Tween = create_tween().set_parallel(true)
		tw.tween_property(art, "modulate", Color.WHITE, 2.6).set_trans(Tween.TRANS_SINE)
		if Config.camera_sway_enabled:
			tw.tween_property(art, "scale", Vector2.ONE * DRIFT_SCALE, DRIFT_S).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)
	var shade: TextureRect = TextureRect.new()
	shade.texture = UiTheme.gradient_tex(PackedFloat32Array([0.0, 0.40, 0.80]),
		PackedColorArray([Color(0.006, 0.010, 0.020, 0.95), Color(0.006, 0.010, 0.020, 0.74), Color(0.006, 0.010, 0.020, 0.0)]), true)
	shade.set_anchors_preset(Control.PRESET_FULL_RECT)
	shade.stretch_mode = TextureRect.STRETCH_SCALE
	add_child(shade)


func _build_text() -> void:
	var margin: MarginContainer = MarginContainer.new()
	margin.set_anchors_preset(Control.PRESET_FULL_RECT)
	margin.add_theme_constant_override("margin_left", 72)
	margin.add_theme_constant_override("margin_top", 48)
	margin.add_theme_constant_override("margin_bottom", 40)
	add_child(margin)
	_col = VBoxContainer.new()
	_col.alignment = BoxContainer.ALIGNMENT_CENTER
	_col.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	_col.custom_minimum_size = Vector2(TEXT_W, 0.0)
	_col.add_theme_constant_override("separation", 10)
	margin.add_child(_col)

	var good: bool = str(_def.get("kind", "")) == "good"
	_col.add_child(UiTheme.label(tr(str(KIND_KICKERS.get(str(_def.get("kind", "bad")), "END_KICK_BAD"))), 14, UiTheme.TEXT_DIM, UiTheme.FONT_BOLD))
	_col.add_child(UiTheme.label(tr(str(_def.get("title_key", ""))), 58, UiTheme.AMBER if good else UiTheme.TEXT, UiTheme.FONT_BOLD))
	_col.add_child(_wrapped(tr(str(_def.get("body_key", ""))), 20, UiTheme.TEXT))
	if good:
		_col.add_child(_sent_message())
	_col.add_child(_gap(8.0))
	_col.add_child(_stats())
	_col.add_child(_gap(4.0))
	_col.add_child(_wrapped(tr(str(_def.get("hint_key", ""))), 16, Color(UiTheme.AMBER, 0.92)))
	_col.add_child(_gap(10.0))
	var again: Button = UiTheme.menu_button(tr("END_AGAIN"), true)
	again.pressed.connect(_ride_again)
	_col.add_child(again)
	var map: Button = UiTheme.menu_button(tr("END_ROUTE"))
	map.pressed.connect(func() -> void: SceneRouter.change_to("res://scenes/route_map/route_map.tscn"))
	_col.add_child(map)
	var menu: Button = UiTheme.menu_button(tr("END_MENU"))
	menu.pressed.connect(_to_menu)
	_col.add_child(menu)
	for b: Button in [again, map, menu]:
		b.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	again.grab_focus.call_deferred()


## Aai's phone, at last: your message with two blue ticks.
func _sent_message() -> Control:
	var bubble: PanelContainer = PanelContainer.new()
	bubble.add_theme_stylebox_override("panel", UiTheme.flat(Color(0.05, 0.16, 0.13, 0.95), Color(0.12, 0.30, 0.24), 1, 12, 14.0))
	bubble.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	var row: HBoxContainer = HBoxContainer.new()
	row.add_theme_constant_override("separation", 14)
	bubble.add_child(row)
	row.add_child(UiTheme.label(tr("END_MESSAGE"), 19, UiTheme.TEXT, UiTheme.FONT_MEDIUM))
	row.add_child(UiTheme.label("✓✓", 15, Color(0.35, 0.72, 1.0), UiTheme.FONT_BOLD))
	return bubble


func _stats() -> GridContainer:
	var g: GridContainer = GridContainer.new()
	g.columns = 2
	g.add_theme_constant_override("h_separation", 26)
	g.add_theme_constant_override("v_separation", 3)
	var secs: int = int(_result.duration_s)
	var rows: Array[Array] = [
		["END_STAT_ROUTE", "%s → %s" % [Network.local_name(_result.origin), Network.local_name(_result.destination)]],
		["END_STAT_STOPS", tr("END_OF") % [_result.stops_ridden, _result.stops_total]],
		["END_STAT_TIME", "%d:%02d" % [secs / 60, secs % 60]],
		["END_STAT_LOST", tr("END_OF") % [_result.lore_found.size(), GameData.lost_items.size()]],
		["END_STAT_RULES", str(_result.rules_broken)],
		["END_STAT_FOUND", tr("END_OF") % [(SeasonPass.data.get("endings", []) as Array).size(), GameData.endings.size()]],
	]
	for row: Array in rows:
		g.add_child(UiTheme.label(tr(str(row[0])), 15, UiTheme.TEXT_DIM))
		g.add_child(UiTheme.label(str(row[1]), 15, UiTheme.TEXT, UiTheme.FONT_BOLD))
	return g


## The lines come up one after another, the buttons last.
func _reveal() -> void:
	var tw: Tween = create_tween().set_parallel(true)
	var i: int = 0
	for c: Node in _col.get_children():
		var item: CanvasItem = c as CanvasItem
		item.modulate.a = 0.0
		tw.tween_property(item, "modulate:a", 1.0, 0.7).set_delay(0.5 + 0.22 * float(i))
		i += 1


func _ride_again() -> void:
	var route: Route = SceneRouter.pending_route
	if route == null:
		_to_menu()
		return
	SceneRouter.start_run(route, RngStreams.make_seed_text(route.origin, route.destination, route.mode, Time.get_ticks_msec() % 100000))


func _to_menu() -> void:
	SceneRouter.change_to("res://scenes/menu/main_menu.tscn")


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("ui_cancel"):
		get_viewport().set_input_as_handled()
		_to_menu()


func _gap(h: float) -> Control:
	var c: Control = Control.new()
	c.custom_minimum_size = Vector2(0.0, h)
	return c


func _wrapped(text: String, px: int, c: Color) -> Label:
	var l: Label = UiTheme.label(text, px, c)
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.custom_minimum_size = Vector2(TEXT_W, 0.0)
	return l
