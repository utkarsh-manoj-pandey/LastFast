## Printed and painted text in the coach that the game changes: coach numbers, the route strip,
## the rules sheet beside the No Smoking plate, and the poster that learns your face.
class_name CoachSignage
extends Node3D

const FONT: String = "res://assets/fonts/NotoSans-Bold.ttf"
const FONT_DEVA: String = "res://assets/fonts/NotoSansDevanagari-Bold.ttf"
const DEVA_DIGITS: String = "०१२३४५६७८९"
const INK: Color = Color(0.10, 0.10, 0.12)

var _numbers: Array[Label3D] = []
var _route: Label3D = null
var _rules: Label3D = null
var _poster: Label3D = null
var _route_text: String = ""
var _font: FontVariation = null


func _ready() -> void:
	_font = FontVariation.new()
	_font.base_font = load(FONT) as Font
	_font.fallbacks = [load(FONT_DEVA) as Font]
	var end_in: float = CoachLayout.num("end_in")
	for s: float in [-1.0, 1.0]:
		# Stencilled on the bulkhead beside the connecting door, both ends.
		var n: Label3D = _label(Vector3(-s * -0.82, 1.80, s * (end_in - 0.004)), 0.0 if s < 0.0 else PI, 96, Color(0.08, 0.20, 0.20))
		n.pixel_size = 0.0011
		_numbers.append(n)
	var x: float = CoachLayout.num("inner_x")
	_paper(Vector3(-1.13, 1.37, 0.944), PI, Vector2(0.46, 0.55), Color(0.84, 0.81, 0.70))
	_rules = _label(Vector3(-1.13 + 0.205, 1.37 + 0.255, 0.941), PI, 26, INK)
	_rules.pixel_size = 0.00072
	_rules.width = 570.0
	_rules.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_rules.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
	_rules.vertical_alignment = VERTICAL_ALIGNMENT_TOP
	_paper(Vector3(-x + 0.004, 1.80, -3.2), PI * 0.5, Vector2(1.10, 0.075), Color(0.86, 0.85, 0.78))
	_route = _label(Vector3(-x + 0.007, 1.80, -3.2), PI * 0.5, 30, INK)
	_route.pixel_size = 0.0011
	# The MISSING notice is print; this strip is what the anomaly writes across it.
	_poster = _label(Vector3(-1.18, 0.98, -5.42), 0.0, 42, Color(0.72, 0.05, 0.04))
	_poster.pixel_size = 0.0010
	_poster.visible = false


func set_number(n: int) -> void:
	for l: Label3D in _numbers:
		l.text = "%02d\n%s" % [n, deva(n)]
		l.modulate = Color(0.62, 0.05, 0.03) if n == 13 else Color(0.08, 0.20, 0.20)


func set_route(stops: PackedStringArray) -> void:
	_route_text = "  •  ".join(stops)
	_route.text = _route_text


func set_route_wrong(wrong: bool) -> void:
	_route.text = tr("SIGN_ROUTE_WRONG") if wrong else _route_text
	_route.modulate = Color(0.62, 0.05, 0.03) if wrong else INK


func set_missing_poster_is_you(on: bool) -> void:
	_poster.visible = on
	_poster.text = tr("SIGN_POSTER_YOU")


func set_rules(rules: Array[Dictionary]) -> void:
	var out: PackedStringArray = PackedStringArray([tr("RULES_TITLE"), ""])
	for i: int in range(rules.size()):
		out.append("%d. %s" % [i + 1, tr(str(rules[i].get("text_key", "")))])
	_rules.text = "\n".join(out)


## 7 → "०७".
static func deva(n: int) -> String:
	var out: String = ""
	for c: String in "%02d" % n:
		out += DEVA_DIGITS[c.to_int()]
	return out


func _paper(at: Vector3, yaw: float, size: Vector2, c: Color) -> void:
	var mi: MeshInstance3D = MeshInstance3D.new()
	var q: QuadMesh = QuadMesh.new()
	q.size = size
	mi.mesh = q
	var m: StandardMaterial3D = StandardMaterial3D.new()
	m.albedo_color = c
	m.roughness = 0.9
	mi.material_override = m
	mi.position = at
	mi.rotation.y = yaw
	mi.layers = 1 << (CoachLighting.DYNAMIC_LAYER - 1)
	add_child(mi)


func _label(at: Vector3, yaw: float, size: int, c: Color) -> Label3D:
	var l: Label3D = Label3D.new()
	l.font = _font
	l.font_size = size
	l.modulate = c
	l.outline_size = 0
	l.position = at
	l.rotation.y = yaw
	l.shaded = true
	l.double_sided = false
	l.layers = 1 << (CoachLighting.DYNAMIC_LAYER - 1)
	add_child(l)
	return l
