## Route picker: interactive schematic map on the left, journey card on the right.
## Click stations on the map (FROM, then TO) or use the pickers; Enter boards, Esc goes back.
extends Control

const RATING_PIPS: int = 4

var _map: NetworkMapView = null
var _origin_opt: OptionButton = null
var _dest_opt: OptionButton = null
var _mode_slow: Button = null
var _mode_fast: Button = null
var _headline: Label = null
var _sub_headline: Label = null
var _stats: Label = null
var _rating_label: Label = null
var _rating_pips: Array[ColorRect] = []
var _stop_list: VBoxContainer = null
var _board_btn: Button = null
var _hint: Label = null
var _codes: Array[String] = []
var _current_route: Route = null
var _fast: bool = false
var _pick_origin_next: bool = true


func _ready() -> void:
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	_build_ui()
	_select_code(_origin_opt, "CSMT")
	_select_code(_dest_opt, "CLA")
	_refresh_route()


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("ui_cancel"):
		SceneRouter.change_to("res://scenes/menu/main_menu.tscn")
	elif event is InputEventKey and (event as InputEventKey).pressed and not (event as InputEventKey).echo:
		var k: Key = (event as InputEventKey).physical_keycode
		if k == KEY_ENTER or k == KEY_KP_ENTER:
			_on_board()
		elif k == KEY_F:
			_set_fast(not _fast)


func _build_ui() -> void:
	var bg: ColorRect = ColorRect.new()
	bg.color = UiTheme.INK
	bg.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(bg)

	var root: HBoxContainer = HBoxContainer.new()
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.add_theme_constant_override("separation", 0)
	add_child(root)

	# --- map side ---
	var map_side: MarginContainer = MarginContainer.new()
	map_side.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	for m: String in ["margin_left", "margin_top", "margin_bottom", "margin_right"]:
		map_side.add_theme_constant_override(m, 18)
	root.add_child(map_side)
	var map_frame: PanelContainer = PanelContainer.new()
	var frame_sb: StyleBoxFlat = UiTheme.flat(Color(0.018, 0.026, 0.042), UiTheme.LINE, 1, 12, 0.0)
	map_frame.add_theme_stylebox_override("panel", frame_sb)
	map_side.add_child(map_frame)
	var map_box: Control = Control.new()  # plain Control so overlays can use anchors
	map_frame.add_child(map_box)
	_map = NetworkMapView.new()
	_map.set_anchors_preset(Control.PRESET_FULL_RECT)
	_map.station_clicked.connect(_on_map_station)
	map_box.add_child(_map)

	var overlay: VBoxContainer = VBoxContainer.new()
	overlay.mouse_filter = Control.MOUSE_FILTER_IGNORE
	overlay.add_theme_constant_override("separation", 2)
	var om: MarginContainer = MarginContainer.new()
	om.mouse_filter = Control.MOUSE_FILTER_IGNORE
	om.add_theme_constant_override("margin_left", 20)
	om.add_theme_constant_override("margin_top", 16)
	om.add_child(overlay)
	map_box.add_child(om)
	overlay.add_child(UiTheme.label("MUMBAI SUBURBAN NETWORK", 13, UiTheme.TEXT_FAINT, UiTheme.FONT_BOLD))
	_hint = UiTheme.label("", 15, UiTheme.TEXT_DIM, UiTheme.FONT_MEDIUM)
	overlay.add_child(_hint)
	var legend: HFlowContainer = HFlowContainer.new()
	legend.mouse_filter = Control.MOUSE_FILTER_IGNORE
	legend.add_theme_constant_override("h_separation", 14)
	legend.set_anchors_preset(Control.PRESET_BOTTOM_WIDE)
	legend.offset_left = 18.0
	legend.offset_right = -18.0
	legend.offset_top = -34.0
	legend.offset_bottom = -12.0
	map_box.add_child(legend)
	for l_var: Variant in GameData.lines:
		var l: Dictionary = l_var as Dictionary
		var chip: HBoxContainer = HBoxContainer.new()
		chip.add_theme_constant_override("separation", 6)
		var sw: ColorRect = ColorRect.new()
		sw.color = Color(str(l["color"]))
		sw.custom_minimum_size = Vector2(16.0, 4.0)
		sw.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		chip.add_child(sw)
		chip.add_child(UiTheme.label(str((l["name"] as Dictionary)["en"]), 12, UiTheme.TEXT_DIM))
		legend.add_child(chip)

	# --- journey card ---
	var card: PanelContainer = PanelContainer.new()
	card.custom_minimum_size = Vector2(400.0, 0.0)
	card.add_theme_stylebox_override("panel", UiTheme.flat(UiTheme.PANEL_SOLID, Color(0, 0, 0, 0), 0, 0, 24.0))
	root.add_child(card)
	var col: VBoxContainer = VBoxContainer.new()
	col.add_theme_constant_override("separation", 12)
	card.add_child(col)

	var app: HBoxContainer = HBoxContainer.new()
	var dot: ColorRect = ColorRect.new()
	dot.color = UiTheme.AMBER
	dot.custom_minimum_size = Vector2(10.0, 10.0)
	dot.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	app.add_child(dot)
	app.add_child(UiTheme.label("  PUDHIL STATION", 15, UiTheme.AMBER, UiTheme.FONT_BOLD))
	col.add_child(app)
	col.add_child(UiTheme.label("पुढील स्टेशन  ·  plan tonight's ride home", 13, UiTheme.TEXT_FAINT))

	_origin_opt = _station_picker()
	_dest_opt = _station_picker()
	col.add_child(_field("FROM", _origin_opt))
	var swap: Button = Button.new()
	swap.text = "⇅  swap"
	swap.flat = true
	swap.add_theme_font_size_override("font_size", 13)
	swap.size_flags_horizontal = Control.SIZE_SHRINK_END
	swap.pressed.connect(_swap)
	col.add_child(swap)
	col.add_child(_field("TO", _dest_opt))

	var modes: HBoxContainer = HBoxContainer.new()
	modes.add_theme_constant_override("separation", 6)
	var grp: ButtonGroup = ButtonGroup.new()
	_mode_slow = _mode_button("SLOW  ·  all stations", grp, false)
	_mode_fast = _mode_button("FAST  ·  [F]", grp, true)
	modes.add_child(_mode_slow)
	modes.add_child(_mode_fast)
	col.add_child(modes)

	var sep: ColorRect = ColorRect.new()
	sep.color = UiTheme.LINE
	sep.custom_minimum_size = Vector2(0.0, 1.0)
	col.add_child(sep)

	_headline = UiTheme.label("", 26, UiTheme.TEXT, UiTheme.FONT_BOLD)
	_headline.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	col.add_child(_headline)
	_sub_headline = UiTheme.label("", 14, UiTheme.TEXT_DIM)
	col.add_child(_sub_headline)
	_stats = UiTheme.label("", 15, UiTheme.TEXT, UiTheme.FONT_MONO)
	col.add_child(_stats)

	var rating_row: HBoxContainer = HBoxContainer.new()
	rating_row.add_theme_constant_override("separation", 5)
	rating_row.add_child(UiTheme.label("NIGHT RATING  ", 12, UiTheme.TEXT_FAINT, UiTheme.FONT_BOLD))
	for i: int in range(RATING_PIPS):
		var pip: ColorRect = ColorRect.new()
		pip.custom_minimum_size = Vector2(22.0, 6.0)
		pip.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		rating_row.add_child(pip)
		_rating_pips.append(pip)
	_rating_label = UiTheme.label("", 14, UiTheme.AMBER, UiTheme.FONT_MEDIUM)
	rating_row.add_child(_rating_label)
	col.add_child(rating_row)

	var scroll: ScrollContainer = ScrollContainer.new()
	scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	col.add_child(scroll)
	_stop_list = VBoxContainer.new()
	_stop_list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_stop_list.add_theme_constant_override("separation", 0)
	scroll.add_child(_stop_list)

	var btns: HBoxContainer = HBoxContainer.new()
	btns.add_theme_constant_override("separation", 10)
	var back: Button = UiTheme.menu_button("BACK")
	back.custom_minimum_size = Vector2(110.0, 54.0)
	back.alignment = HORIZONTAL_ALIGNMENT_CENTER
	back.pressed.connect(func() -> void: SceneRouter.change_to("res://scenes/menu/main_menu.tscn"))
	btns.add_child(back)
	_board_btn = UiTheme.menu_button("BOARD THE 00:34  ↵", true)
	_board_btn.custom_minimum_size = Vector2(0.0, 54.0)
	_board_btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_board_btn.alignment = HORIZONTAL_ALIGNMENT_CENTER
	_board_btn.pressed.connect(_on_board)
	btns.add_child(_board_btn)
	col.add_child(btns)

	var sorted_stations: Array = GameData.stations.duplicate()
	sorted_stations.sort_custom(func(a: Variant, b: Variant) -> bool:
		return str(((a as Dictionary)["name"] as Dictionary)["en"]) < str(((b as Dictionary)["name"] as Dictionary)["en"]))
	for st_var: Variant in sorted_stations:
		var st: Dictionary = st_var as Dictionary
		var code: String = str(st["code"])
		var en_name: String = str((st["name"] as Dictionary)["en"])
		var label_text: String = en_name if en_name.to_upper() == code else "%s  ·  %s" % [en_name, code]
		_codes.append(code)
		_origin_opt.add_item(label_text)
		_dest_opt.add_item(label_text)
	_origin_opt.item_selected.connect(func(_i: int) -> void: _refresh_route())
	_dest_opt.item_selected.connect(func(_i: int) -> void: _refresh_route())


func _station_picker() -> OptionButton:
	var o: OptionButton = OptionButton.new()
	o.custom_minimum_size = Vector2(0.0, 42.0)
	o.fit_to_longest_item = false
	o.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	return o


func _field(caption: String, ctrl: Control) -> HBoxContainer:
	var row: HBoxContainer = HBoxContainer.new()
	row.add_theme_constant_override("separation", 10)
	var l: Label = UiTheme.label(caption, 12, UiTheme.TEXT_FAINT, UiTheme.FONT_BOLD)
	l.custom_minimum_size = Vector2(40.0, 0.0)
	row.add_child(l)
	row.add_child(ctrl)
	return row


func _mode_button(text: String, grp: ButtonGroup, fast: bool) -> Button:
	var b: Button = Button.new()
	b.text = text
	b.toggle_mode = true
	b.button_group = grp
	b.button_pressed = fast == _fast
	b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	b.custom_minimum_size = Vector2(0.0, 38.0)
	b.add_theme_font_size_override("font_size", 14)
	b.pressed.connect(func() -> void: _set_fast(fast))
	return b


func _set_fast(on: bool) -> void:
	_fast = on
	_mode_fast.set_pressed_no_signal(on)
	_mode_slow.set_pressed_no_signal(not on)
	_refresh_route()


func _select_code(opt: OptionButton, code: String) -> void:
	var i: int = _codes.find(code)
	if i >= 0:
		opt.select(i)


func _swap() -> void:
	var a: int = _origin_opt.selected
	_origin_opt.select(_dest_opt.selected)
	_dest_opt.select(a)
	_refresh_route()


func _on_map_station(code: String) -> void:
	if _pick_origin_next:
		_select_code(_origin_opt, code)
	else:
		_select_code(_dest_opt, code)
	_pick_origin_next = not _pick_origin_next
	_refresh_route()


func _station_name(code: String) -> String:
	return str((Network.get_station(code).get("name", {}) as Dictionary).get("en", code))


func _refresh_route() -> void:
	if _codes.is_empty():
		return
	var from_c: String = _codes[_origin_opt.selected]
	var to_c: String = _codes[_dest_opt.selected]
	_hint.text = "Click a station to set  %s" % ("FROM" if _pick_origin_next else "TO") + "   ·   wheel to zoom, drag to pan"
	var mode: StringName = &"fast" if _fast else &"slow"
	var pref: String = "HB" if from_c == "CSMT" and to_c == "CLA" else ""
	_current_route = Network.find_route(from_c, to_c, mode, pref) if from_c != to_c else null
	for c: Node in _stop_list.get_children():
		c.queue_free()
	if _current_route == null:
		_map.set_route(PackedStringArray(), from_c, to_c)
		_headline.text = "No train tonight"
		_sub_headline.text = "Pick two different stations."
		_stats.text = ""
		_rating_label.text = ""
		for p: ColorRect in _rating_pips:
			p.color = Color(0.15, 0.18, 0.22)
		_board_btn.disabled = true
		return
	_board_btn.disabled = false
	_map.set_route(_current_route.all_stops, from_c, to_c)
	_headline.text = "%s  →  %s" % [_station_name(from_c), _station_name(to_c)]
	var mr_from: String = str((Network.get_station(from_c).get("name", {}) as Dictionary).get("mr", ""))
	var mr_to: String = str((Network.get_station(to_c).get("name", {}) as Dictionary).get("mr", ""))
	_sub_headline.text = "%s  →  %s" % [mr_from, mr_to]
	_stats.text = "%2d stops   %5.1f km   ~%d min   %d change%s" % [
		maxi(0, _current_route.all_stops.size() - 1), _current_route.total_km,
		int(round(_current_route.total_timetable_min)), _current_route.transfer_count,
		"" if _current_route.transfer_count == 1 else "s"]
	var rating: int = clampi(_current_route.night_rating, 0, RATING_PIPS)
	for i: int in range(RATING_PIPS):
		_rating_pips[i].color = (UiTheme.DANGER if rating >= 3 else UiTheme.AMBER) if i <= rating else Color(0.15, 0.18, 0.22)
	_rating_label.text = "  " + _current_route.get_rating_label()
	_fill_stops()


func _fill_stops() -> void:
	var line_color: Dictionary = {}
	for l_var: Variant in GameData.lines:
		var l: Dictionary = l_var as Dictionary
		line_color[str(l["id"])] = Color(str(l["color"]))
	var leg_of: Dictionary = {}
	for leg: RouteLeg in _current_route.legs:
		for c: String in leg.stops:
			if not leg_of.has(c):
				leg_of[c] = leg.line_id
	var n: int = _current_route.all_stops.size()
	for i: int in range(n):
		var code: String = _current_route.all_stops[i]
		var row: HBoxContainer = HBoxContainer.new()
		row.add_theme_constant_override("separation", 12)
		var bar: ColorRect = ColorRect.new()
		bar.color = line_color.get(str(leg_of.get(code, "")), UiTheme.LINE)
		bar.custom_minimum_size = Vector2(4.0, 26.0)
		row.add_child(bar)
		var end: bool = i == 0 or i == n - 1
		var name_l: Label = UiTheme.label(_station_name(code), 15 if end else 14, UiTheme.TEXT if end else UiTheme.TEXT_DIM, UiTheme.FONT_BOLD if end else UiTheme.FONT_REGULAR)
		name_l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		row.add_child(name_l)
		var st: Dictionary = Network.get_station(code)
		if bool(st.get("interchange", false)):
			row.add_child(UiTheme.label("⇄", 14, UiTheme.AMBER))
		_stop_list.add_child(row)


func _on_board() -> void:
	if _current_route == null:
		return
	var seed_text: String = RngStreams.make_seed_text(
		_current_route.origin, _current_route.destination, _current_route.mode, Time.get_ticks_msec() % 100000)
	SceneRouter.start_run(_current_route, seed_text)
