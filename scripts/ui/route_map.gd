## Route selector UI: origin, destination, Slow/Fast, Night Rating, and preview.
extends Control

var _origin_opt: OptionButton = null
var _dest_opt: OptionButton = null
var _mode_check: CheckButton = null
var _info_label: Label = null
var _codes: Array[String] = []
var _current_route: Route = null


func _ready() -> void:
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	_build_ui()
	_refresh_route()


func _build_ui() -> void:
	var bg: ColorRect = ColorRect.new()
	bg.color = Color(0.024, 0.032, 0.055)
	bg.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(bg)

	var margin: MarginContainer = MarginContainer.new()
	margin.set_anchors_preset(Control.PRESET_FULL_RECT)
	margin.add_theme_constant_override("margin_left", 40)
	margin.add_theme_constant_override("margin_right", 40)
	margin.add_theme_constant_override("margin_top", 28)
	margin.add_theme_constant_override("margin_bottom", 28)
	add_child(margin)

	var vbox: VBoxContainer = VBoxContainer.new()
	vbox.add_theme_constant_override("separation", 16)
	margin.add_child(vbox)

	var title: Label = Label.new()
	title.text = tr("UI_MAP_TITLE")
	title.add_theme_font_size_override("font_size", 28)
	title.add_theme_color_override("font_color", Color(0.95, 0.78, 0.24))
	vbox.add_child(title)

	var picker_row: HBoxContainer = HBoxContainer.new()
	picker_row.add_theme_constant_override("separation", 18)
	vbox.add_child(picker_row)

	_origin_opt = OptionButton.new()
	_dest_opt = OptionButton.new()
	_origin_opt.custom_minimum_size = Vector2(280.0, 40.0)
	_dest_opt.custom_minimum_size = Vector2(280.0, 40.0)

	var sorted_stations: Array = GameData.stations.duplicate()
	sorted_stations.sort_custom(func(a: Variant, b: Variant) -> bool:
		return str(((a as Dictionary)["name"] as Dictionary)["en"]) < str(((b as Dictionary)["name"] as Dictionary)["en"])
	)
	for st_var: Variant in sorted_stations:
		var st: Dictionary = st_var as Dictionary
		var code: String = str(st["code"])
		var label_text: String = "%s (%s)" % [str((st["name"] as Dictionary)["en"]), code]
		_codes.append(code)
		_origin_opt.add_item(label_text)
		_dest_opt.add_item(label_text)

	var csmt_idx: int = _codes.find("CSMT")
	var cla_idx: int = _codes.find("CLA")
	if csmt_idx >= 0:
		_origin_opt.select(csmt_idx)
	if cla_idx >= 0:
		_dest_opt.select(cla_idx)

	_origin_opt.item_selected.connect(func(_i: int) -> void: _refresh_route())
	_dest_opt.item_selected.connect(func(_i: int) -> void: _refresh_route())

	picker_row.add_child(_origin_opt)
	var arrow: Label = Label.new()
	arrow.text = "→"
	arrow.add_theme_font_size_override("font_size", 24)
	picker_row.add_child(arrow)
	picker_row.add_child(_dest_opt)

	_mode_check = CheckButton.new()
	_mode_check.text = "FAST (F)"
	_mode_check.toggled.connect(func(_on: bool) -> void: _refresh_route())
	picker_row.add_child(_mode_check)

	# Network summary card (original colour-blind-safe line legend)
	var legend_box: GridContainer = GridContainer.new()
	legend_box.columns = 3
	legend_box.add_theme_constant_override("h_separation", 24)
	legend_box.add_theme_constant_override("v_separation", 8)
	vbox.add_child(legend_box)
	for l_var: Variant in GameData.lines:
		var l: Dictionary = l_var as Dictionary
		var lbl: Label = Label.new()
		lbl.text = "■ %s [%s]" % [str((l["name"] as Dictionary)["en"]), str(l["pattern"])]
		lbl.add_theme_color_override("font_color", Color(str(l["color"])))
		legend_box.add_child(lbl)

	var panel: PanelContainer = PanelContainer.new()
	panel.size_flags_vertical = Control.SIZE_EXPAND_FILL
	var sb: StyleBoxFlat = StyleBoxFlat.new()
	sb.bg_color = Color(0.04, 0.055, 0.085)
	sb.border_color = Color(0.18, 0.28, 0.36)
	sb.set_border_width_all(2)
	sb.content_margin_left = 20
	sb.content_margin_right = 20
	sb.content_margin_top = 16
	sb.content_margin_bottom = 16
	panel.add_theme_stylebox_override("panel", sb)
	vbox.add_child(panel)

	_info_label = Label.new()
	_info_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_info_label.add_theme_font_size_override("font_size", 18)
	panel.add_child(_info_label)

	var btn_row: HBoxContainer = HBoxContainer.new()
	btn_row.add_theme_constant_override("separation", 16)
	vbox.add_child(btn_row)

	var btn_back: Button = Button.new()
	btn_back.text = tr("UI_MAP_BACK")
	btn_back.custom_minimum_size = Vector2(140.0, 48.0)
	btn_back.pressed.connect(func() -> void: SceneRouter.change_to("res://scenes/menu/main_menu.tscn"))
	btn_row.add_child(btn_back)

	var btn_board: Button = Button.new()
	btn_board.text = tr("UI_MAP_START")
	btn_board.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	btn_board.custom_minimum_size = Vector2(240.0, 48.0)
	btn_board.add_theme_font_size_override("font_size", 20)
	btn_board.pressed.connect(_on_board)
	btn_row.add_child(btn_board)


func _refresh_route() -> void:
	if _codes.is_empty():
		return
	var from_c: String = _codes[_origin_opt.selected]
	var to_c: String = _codes[_dest_opt.selected]
	var mode: StringName = &"fast" if _mode_check.button_pressed else &"slow"
	var pref: String = "HB" if from_c == "CSMT" and to_c == "CLA" else ""
	_current_route = Network.find_route(from_c, to_c, mode, pref)
	if _current_route == null:
		_info_label.text = "Select two different stations to plot your night journey."
		return
	var names: PackedStringArray = PackedStringArray()
	for c: String in _current_route.all_stops:
		names.append(str(((Network.get_station(c)["name"]) as Dictionary)["en"]))
	_info_label.text = (
		"Route: %s → %s (%s)\n"
		+ "Stops: %d   •   Interchanges: %d   •   Distance: %.1f km   •   Timetable: ~%.0f min\n"
		+ "Night Rating: %s\n\n%s"
	) % [
		from_c, to_c, String(mode).to_upper(),
		maxi(0, _current_route.all_stops.size() - 1),
		_current_route.transfer_count,
		_current_route.total_km,
		_current_route.total_timetable_min,
		_current_route.get_rating_label(),
		"  →  ".join(names),
	]


func _on_board() -> void:
	if _current_route == null:
		return
	var seed_text: String = RngStreams.make_seed_text(
		_current_route.origin, _current_route.destination, _current_route.mode, Time.get_ticks_msec() % 100000
	)
	SceneRouter.start_run(_current_route, seed_text)
