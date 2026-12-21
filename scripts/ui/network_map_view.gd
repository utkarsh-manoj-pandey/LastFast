## Schematic, interactive network map (our own design) drawn from data/map_layout.json.
## Click a station to set FROM, then TO; wheel zooms, drag pans. The chosen route glows,
## with a small train marker running along it.
class_name NetworkMapView
extends Control

signal station_clicked(code: String)

const HOVER_RADIUS_PX: float = 12.0
const ZOOM_MIN: float = 0.8
const ZOOM_MAX: float = 3.5
const TRAIN_SPEED: float = 0.12   # route fraction per second

var origin_code: String = ""
var dest_code: String = ""
var route_stops: PackedStringArray = PackedStringArray()

var _pos: Dictionary = {}           # code -> Vector2 (layout units)
var _lines_of: Dictionary = {}      # code -> Array[String] line ids
var _segments: Array = []           # [code_a, code_b, color, offset_index, offset_count, pattern]
var _labels: PackedStringArray = PackedStringArray()
var _layout_size: Vector2 = Vector2(700, 700)
var _offset_px: float = 3.5
var _zoom: float = 1.0
var _pan: Vector2 = Vector2.ZERO
var _dragging: bool = false
var _drag_moved: float = 0.0
var _hover: String = ""
var _t: float = 0.0
var _font: Font = null
var _font_bold: Font = null


func _ready() -> void:
	clip_contents = true
	mouse_filter = Control.MOUSE_FILTER_STOP
	_font = UiTheme.font(UiTheme.FONT_MEDIUM)
	_font_bold = UiTheme.font(UiTheme.FONT_BOLD)
	_build_layout()


func set_route(stops: PackedStringArray, from_code: String, to_code: String) -> void:
	route_stops = stops
	origin_code = from_code
	dest_code = to_code
	_t = 0.0
	queue_redraw()


func _process(delta: float) -> void:
	if route_stops.size() > 1:
		_t = fmod(_t + delta * TRAIN_SPEED, 1.0)
		queue_redraw()


func _build_layout() -> void:
	var layout: Dictionary = GameData.map_layout
	var size_arr: Array = layout.get("size", [700, 700])
	_layout_size = Vector2(float(size_arr[0]), float(size_arr[1]))
	_offset_px = float(layout.get("line_offset_px", 3.5))
	var anchors: Dictionary = layout.get("anchors", {})
	for l: Variant in layout.get("labels", []):
		_labels.append(str(l))
	var seg_lines: Dictionary = {}  # "A|B" -> Array of [line_id, color, pattern]
	for line_var: Variant in GameData.lines:
		var line: Dictionary = line_var as Dictionary
		var lid: String = str(line.get("id", ""))
		var col: Color = Color(str(line.get("color", "#ffffff")))
		var pattern: String = str(line.get("pattern", "solid"))
		for br_var: Variant in line.get("branches", []):
			var codes: Array = (br_var as Dictionary).get("stations", [])
			_place_branch(codes, anchors)
			for i: int in range(codes.size()):
				var c: String = str(codes[i])
				if not _lines_of.has(c):
					_lines_of[c] = []
				if not (_lines_of[c] as Array).has(lid):
					(_lines_of[c] as Array).append(lid)
				if i > 0:
					var a: String = str(codes[i - 1])
					var key: String = (a + "|" + c) if a < c else (c + "|" + a)
					if not seg_lines.has(key):
						seg_lines[key] = []
					var arr: Array = seg_lines[key]
					var seen: bool = false
					for e: Variant in arr:
						if str((e as Array)[0]) == lid:
							seen = true
					if not seen:
						arr.append([lid, col, pattern])
	for key: String in seg_lines.keys():
		var ab: PackedStringArray = key.split("|")
		var arr: Array = seg_lines[key]
		for k: int in range(arr.size()):
			var e: Array = arr[k]
			_segments.append([ab[0], ab[1], e[1], k, arr.size(), e[2]])


## Anchored stations keep their position; the rest are spaced evenly between anchors.
func _place_branch(codes: Array, anchors: Dictionary) -> void:
	var last_anchor: int = -1
	for i: int in range(codes.size()):
		var c: String = str(codes[i])
		if not anchors.has(c):
			continue
		var p: Array = anchors[c]
		_pos[c] = Vector2(float(p[0]), float(p[1]))
		if last_anchor >= 0 and i - last_anchor > 1:
			var a: Vector2 = _pos[str(codes[last_anchor])]
			var b: Vector2 = _pos[c]
			for j: int in range(last_anchor + 1, i):
				var cj: String = str(codes[j])
				if not _pos.has(cj):
					_pos[cj] = a.lerp(b, float(j - last_anchor) / float(i - last_anchor))
		last_anchor = i


func _to_screen(p: Vector2) -> Vector2:
	var s: float = minf(size.x / _layout_size.x, size.y / _layout_size.y) * 0.94 * _zoom
	var centre: Vector2 = size * 0.5 + _pan
	return centre + (p - _layout_size * 0.5) * s


func _gui_input(event: InputEvent) -> void:
	if event is InputEventMouseButton:
		var mb: InputEventMouseButton = event as InputEventMouseButton
		if mb.button_index == MOUSE_BUTTON_WHEEL_UP or mb.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			if mb.pressed:
				var before: float = _zoom
				_zoom = clampf(_zoom * (1.15 if mb.button_index == MOUSE_BUTTON_WHEEL_UP else 1.0 / 1.15), ZOOM_MIN, ZOOM_MAX)
				var c: Vector2 = size * 0.5 + _pan
				_pan += (mb.position - c) * (1.0 - _zoom / before)
				queue_redraw()
			accept_event()
		elif mb.button_index == MOUSE_BUTTON_LEFT:
			if mb.pressed:
				_dragging = true
				_drag_moved = 0.0
			else:
				_dragging = false
				if _drag_moved < 6.0 and _hover != "":
					station_clicked.emit(_hover)
			accept_event()
	elif event is InputEventMouseMotion:
		var mm: InputEventMouseMotion = event as InputEventMouseMotion
		if _dragging:
			_pan += mm.relative
			_drag_moved += mm.relative.length()
		var best: String = ""
		var best_d: float = HOVER_RADIUS_PX
		for code: String in _pos.keys():
			var d: float = _to_screen(_pos[code]).distance_to(mm.position)
			if d < best_d:
				best_d = d
				best = code
		if best != _hover or _dragging:
			_hover = best
			mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND if _hover != "" else Control.CURSOR_ARROW
			queue_redraw()


func _draw() -> void:
	draw_rect(Rect2(Vector2.ZERO, size), Color(0.018, 0.026, 0.042))
	# faint survey grid
	var grid_col: Color = Color(0.2, 0.3, 0.4, 0.07)
	var step: float = 50.0
	var gx: float = 0.0
	while gx <= _layout_size.x:
		draw_line(_to_screen(Vector2(gx, 0)), _to_screen(Vector2(gx, _layout_size.y)), grid_col, 1.0)
		gx += step
	var gy: float = 0.0
	while gy <= _layout_size.y:
		draw_line(_to_screen(Vector2(0, gy)), _to_screen(Vector2(_layout_size.x, gy)), grid_col, 1.0)
		gy += step

	var has_route: bool = route_stops.size() > 1
	var w: float = clampf(3.2 * _zoom, 2.5, 7.0)
	for seg: Array in _segments:
		var a: Vector2 = _to_screen(_pos[seg[0]])
		var b: Vector2 = _to_screen(_pos[seg[1]])
		var n: Vector2 = (b - a).orthogonal().normalized()
		var off: float = (float(seg[3]) - (float(seg[4]) - 1.0) * 0.5) * _offset_px * 1.6 * minf(_zoom, 2.0)
		var col: Color = seg[2]
		if has_route:
			col = col.darkened(0.55)
			col.a = 0.55
		if str(seg[5]) == "solid":
			draw_line(a + n * off, b + n * off, col, w, true)
		else:
			draw_dashed_line(a + n * off, b + n * off, col, w * 0.8, 6.0 if str(seg[5]) == "dashed" else 2.5, true, true)

	# the chosen route on top: soft glow + bright core
	if has_route:
		var pts: PackedVector2Array = PackedVector2Array()
		for c: String in route_stops:
			if _pos.has(c):
				pts.append(_to_screen(_pos[c]))
		if pts.size() > 1:
			draw_polyline(pts, Color(UiTheme.AMBER, 0.18), w * 4.0, true)
			draw_polyline(pts, Color(UiTheme.AMBER, 0.35), w * 2.2, true)
			draw_polyline(pts, Color(1.0, 0.86, 0.55), w * 0.9, true)
			_draw_train(pts)

	# stations
	for code: String in _pos.keys():
		var p: Vector2 = _to_screen(_pos[code])
		var lines: Array = _lines_of.get(code, [])
		var on_route: bool = has_route and route_stops.has(code)
		var r: float = clampf(2.6 * _zoom, 2.2, 5.0)
		if lines.size() > 1:
			draw_circle(p, r + 2.6, Color(0.02, 0.03, 0.05))
			draw_circle(p, r + 1.4, Color(0.95, 0.96, 0.94) if (not has_route or on_route) else Color(0.5, 0.52, 0.55))
		else:
			draw_circle(p, r, Color(0.9, 0.92, 0.9) if on_route else Color(0.62, 0.66, 0.7, 0.6 if has_route else 0.9))
	for code: String in [origin_code, dest_code]:
		if _pos.has(code):
			var p: Vector2 = _to_screen(_pos[code])
			draw_circle(p, 9.0, Color(UiTheme.AMBER, 0.25))
			draw_arc(p, 9.0, 0.0, TAU, 24, UiTheme.AMBER, 2.0, true)

	# labels: key stations, route ends, hover
	var fs: int = int(clampf(11.0 * sqrt(_zoom), 10.0, 16.0))
	for code: String in _labels:
		if _pos.has(code) and code != _hover and code != origin_code and code != dest_code:
			_label(code, fs, Color(0.75, 0.8, 0.84, 0.55 if has_route else 0.85), _font)
	if _zoom > 1.9:
		for code: String in _pos.keys():
			if not _labels.has(code) and code != _hover:
				_label(code, fs - 1, Color(0.7, 0.75, 0.8, 0.5), _font)
	for code: String in [origin_code, dest_code]:
		if _pos.has(code):
			_label(code, fs + 3, UiTheme.AMBER, _font_bold, true)
	if _hover != "":
		_label(_hover, fs + 3, Color.WHITE, _font_bold, true)


func _label(code: String, fs: int, col: Color, font: Font, boxed: bool = false) -> void:
	var st: Dictionary = Network.get_station(code)
	var text: String = str((st.get("name", {}) as Dictionary).get("en", code))
	var p: Vector2 = _to_screen(_pos[code]) + Vector2(9.0, -7.0)
	var sz: Vector2 = font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, fs)
	if p.x + sz.x > size.x - 6.0:
		p.x -= sz.x + 18.0
	if boxed:
		draw_rect(Rect2(p + Vector2(-5, -sz.y + 3), sz + Vector2(10, 6)), Color(0.02, 0.025, 0.04, 0.88))
	draw_string_outline(font, p, text, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, 4, Color(0.01, 0.015, 0.03, 0.9))
	draw_string(font, p, text, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, col)


func _draw_train(pts: PackedVector2Array) -> void:
	var total: float = 0.0
	for i: int in range(1, pts.size()):
		total += pts[i - 1].distance_to(pts[i])
	var want: float = total * _t
	for i: int in range(1, pts.size()):
		var seg_len: float = pts[i - 1].distance_to(pts[i])
		if want <= seg_len and seg_len > 0.0:
			var p: Vector2 = pts[i - 1].lerp(pts[i], want / seg_len)
			draw_circle(p, 7.0, Color(1.0, 0.5, 0.15, 0.35))
			draw_circle(p, 4.0, Color(1.0, 0.95, 0.85))
			return
		want -= seg_len
