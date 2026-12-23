## Top-left strip that answers "where am I in this game?": the station to get off at, a line of
## stops that fills up, stops and minutes left, and the side mission under it.
class_name HudJourney
extends VBoxContainer

const STRIP_W: float = 330.0
const SHADE_SIZE: Vector2 = Vector2(620.0, 250.0)
const SHADE: Color = Color(0.0, 0.004, 0.012, 0.78)

class Strip:
	extends Control
	var stops: int = 2
	var at: float = 0.0 # stops travelled, with the fraction of the current stretch
	var color: Color = UiTheme.AMBER

	func _draw() -> void:
		var y: float = size.y * 0.5
		var step: float = (size.x - 12.0) / float(maxi(1, stops - 1))
		draw_line(Vector2(6.0, y), Vector2(size.x - 6.0, y), Color(1, 1, 1, 0.22), 3.0, true)
		draw_line(Vector2(6.0, y), Vector2(6.0 + step * at, y), color, 3.0, true)
		for i: int in range(stops):
			var c: Vector2 = Vector2(6.0 + step * float(i), y)
			var last: bool = i == stops - 1
			var passed: bool = float(i) <= at + 0.001
			draw_circle(c, 6.5 if last else 4.0, Color(0.02, 0.03, 0.05, 0.9), true, -1.0, true)
			draw_circle(c, 5.0 if last else 2.8, color if passed or last else Color(1, 1, 1, 0.5), true, -1.0, true)
		draw_circle(Vector2(6.0 + step * at, y), 6.0, Color.WHITE, true, -1.0, true)
		draw_circle(Vector2(6.0 + step * at, y), 3.4, color, true, -1.0, true)

var _title: Label = null
var _strip: Strip = Strip.new()
var _left: Label = null
var _mission: Label = null
var _where: Label = null
var _last_at: float = -1.0
var _shade: GradientTexture2D = GradientTexture2D.new()


func _ready() -> void:
	position = Vector2(30.0, 24.0)
	var g: Gradient = Gradient.new()
	g.offsets = PackedFloat32Array([0.0, 0.45, 1.0])
	g.colors = PackedColorArray([SHADE, Color(SHADE, SHADE.a * 0.62), Color(SHADE, 0.0)])
	_shade.gradient = g
	_shade.fill = GradientTexture2D.FILL_RADIAL
	_shade.fill_from = Vector2.ZERO
	_shade.fill_to = Vector2(1.0, 0.0)
	add_theme_constant_override("separation", 3)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	_title = _text(20, UiTheme.TEXT, UiTheme.FONT_BOLD)
	_strip.custom_minimum_size = Vector2(STRIP_W, 20.0)
	_strip.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_strip)
	_left = _text(15, UiTheme.TEXT, UiTheme.FONT_MEDIUM)
	var gap: Control = Control.new()
	gap.custom_minimum_size = Vector2(0.0, 6.0)
	add_child(gap)
	_mission = _text(14, Color(0.80, 0.85, 0.88), UiTheme.FONT_MEDIUM)
	_where = _text(13, UiTheme.TEXT_DIM, UiTheme.FONT_REGULAR)


## A soft corner shadow keeps the text readable against the lit ceiling.
func _draw() -> void:
	draw_texture_rect(_shade, Rect2(-position, SHADE_SIZE), false)


func set_goal(text: String, urgent: bool = false) -> void:
	_title.text = text
	_title.add_theme_color_override("font_color", UiTheme.AMBER if urgent else UiTheme.TEXT)


## `stops` on the whole route, `at` how many are behind you (with a fraction).
func set_trip(stops: int, at: float, left_text: String, color: Color) -> void:
	_left.text = left_text
	if absf(at - _last_at) < 0.004 and _strip.stops == stops:
		return
	_last_at = at
	_strip.stops = stops
	_strip.at = at
	_strip.color = color
	_strip.queue_redraw()


func set_mission(text: String, where: String) -> void:
	_mission.text = text
	_mission.visible = text != ""
	_where.text = where
	_where.visible = where != ""


## Coach 13 has no route.
func set_strip_visible(on: bool) -> void:
	_strip.visible = on
	_left.visible = on
	_mission.visible = on and _mission.text != ""
	_where.visible = on and _where.text != ""


func _text(px: int, c: Color, font_path: String) -> Label:
	var l: Label = UiTheme.label("", px, c, font_path)
	l.add_theme_constant_override("outline_size", 5)
	l.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.7))
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(l)
	return l
