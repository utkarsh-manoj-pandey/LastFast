## The two things that end a run, as pictures: an eye that closes as sleep comes and a heart that
## beats faster with fear. No numbers; they stay faint until they matter.
class_name HudVitals
extends Control

const ICON: float = 46.0
const GAP: float = 18.0

var neend: float = 0.0
var dhadkan: float = 0.0

var _phase: float = 0.0
var _lid: float = 0.0
var _a_eye: float = 0.3
var _a_heart: float = 0.3


func _ready() -> void:
	set_anchors_preset(Control.PRESET_BOTTOM_LEFT)
	offset_left = 28.0
	offset_top = -ICON - 26.0
	offset_right = 28.0 + ICON * 2.0 + GAP
	offset_bottom = -26.0
	mouse_filter = Control.MOUSE_FILTER_IGNORE


func _process(delta: float) -> void:
	if not visible:
		return
	_phase = fmod(_phase + delta * lerpf(1.0, 2.6, dhadkan / 100.0), 1.0)
	_lid = lerpf(_lid, neend / 100.0, minf(1.0, delta * 3.0))
	_a_eye = lerpf(_a_eye, 0.45 + 0.55 * smoothstep(20.0, 55.0, neend), minf(1.0, delta * 3.0))
	_a_heart = lerpf(_a_heart, 0.45 + 0.55 * smoothstep(25.0, 60.0, dhadkan), minf(1.0, delta * 3.0))
	queue_redraw()


func _draw() -> void:
	_draw_eye(Vector2(ICON * 0.5, ICON * 0.5))
	_draw_heart(Vector2(ICON * 1.5 + GAP, ICON * 0.5))


func _ring(c: Vector2, v: float, col: Color, a: float) -> void:
	draw_circle(c, ICON * 0.5, Color(0.01, 0.015, 0.03, 0.55 * a), true, -1.0, true)
	draw_arc(c, ICON * 0.5 - 1.5, 0.0, TAU, 40, Color(1, 1, 1, 0.14 * a), 2.5, true)
	if v > 0.01:
		draw_arc(c, ICON * 0.5 - 1.5, -PI * 0.5, -PI * 0.5 + TAU * v, 40, Color(col, a), 2.5, true)


func _draw_eye(c: Vector2) -> void:
	var col: Color = UiTheme.TEXT.lerp(UiTheme.AMBER, smoothstep(0.3, 0.6, _lid)).lerp(UiTheme.DANGER, smoothstep(0.7, 0.95, _lid))
	_ring(c, _lid, col, _a_eye)
	var open: float = 1.0 - _lid
	var w: float = ICON * 0.29
	var h: float = ICON * 0.20 * open
	var up: PackedVector2Array = PackedVector2Array()
	var low: PackedVector2Array = PackedVector2Array()
	for i: int in range(13):
		var t: float = float(i) / 12.0
		var x: float = lerpf(-w, w, t)
		var k: float = 1.0 - pow(absf(t * 2.0 - 1.0), 2.2)
		up.append(c + Vector2(x, -h * k + ICON * 0.03 * k * _lid))
		low.append(c + Vector2(x, ICON * 0.13 * k))
	draw_polyline(up, Color(col, _a_eye), 2.4, true)
	draw_polyline(low, Color(col, _a_eye), 2.0, true)
	var r: float = minf(ICON * 0.105, (h + ICON * 0.13) * 0.42)
	if r > 1.0:
		draw_circle(c + Vector2(0.0, (ICON * 0.13 - h) * 0.5), r, Color(col, _a_eye), true, -1.0, true)


func _draw_heart(c: Vector2) -> void:
	var v: float = dhadkan / 100.0
	var col: Color = UiTheme.TEXT.lerp(UiTheme.DANGER, smoothstep(0.2, 0.7, v))
	_ring(c, v, col, _a_heart)
	var beat: float = 1.0 + (0.05 + 0.13 * v) * exp(-fmod(_phase, 1.0) * 7.0)
	var pts: PackedVector2Array = PackedVector2Array()
	for i: int in range(25):
		var t: float = float(i) / 24.0 * TAU
		var x: float = 16.0 * pow(sin(t), 3.0)
		var y: float = 13.0 * cos(t) - 5.0 * cos(2.0 * t) - 2.0 * cos(3.0 * t) - cos(4.0 * t)
		pts.append(c + Vector2(x, -y - 1.0) * ICON * 0.0155 * beat)
	pts.remove_at(24) # the curve closes itself
	draw_colored_polygon(pts, Color(col, _a_heart))
