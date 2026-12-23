## A dot-matrix LED sign (over the coach doors, on platforms, on the cab): text drawn into a tiny
## viewport and shown as dots by shd_led.gdshader. Long text scrolls.
class_name LedPanel
extends MeshInstance3D

const ROWS: int = 24
const SHADER_PATH: String = "res://assets/shaders/shd_led.gdshader"
const FONT_PATH: String = "res://assets/fonts/NotoSans-Bold.ttf"
const FONT_DEVA_PATH: String = "res://assets/fonts/NotoSansDevanagari-Bold.ttf"

var _vp: SubViewport = null
var _label: Label = null
var _mat: ShaderMaterial = null
var _cols: int = 192
var _scroll: float = 0.0
var _text_w: float = 0.0
var _speed: float = 34.0


## `size_m` is the lit area in metres; the sign faces +Z.
func setup(size_m: Vector2, color: Color, scroll_px_s: float = 34.0) -> LedPanel:
	_speed = scroll_px_s
	_cols = int(round(size_m.x / size_m.y * float(ROWS)))
	var q: QuadMesh = QuadMesh.new()
	q.size = size_m
	mesh = q
	_vp = SubViewport.new()
	_vp.size = Vector2i(_cols, ROWS)
	_vp.disable_3d = true
	_vp.transparent_bg = false
	_vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
	add_child(_vp)
	var bg: ColorRect = ColorRect.new()
	bg.color = Color.BLACK
	bg.size = Vector2(_cols, ROWS)
	_vp.add_child(bg)
	_label = Label.new()
	var f: FontVariation = FontVariation.new()
	f.base_font = load(FONT_PATH) as Font
	f.fallbacks = [load(FONT_DEVA_PATH) as Font]
	_label.add_theme_font_override("font", f)
	_label.add_theme_font_size_override("font_size", 17)
	_label.position = Vector2(2.0, -1.0)
	_vp.add_child(_label)
	_mat = ShaderMaterial.new()
	_mat.shader = load(SHADER_PATH) as Shader
	_mat.set_shader_parameter("src", _vp.get_texture())
	_mat.set_shader_parameter("cells", Vector2(_cols, ROWS))
	_mat.set_shader_parameter("lit", Vector3(color.r, color.g, color.b))
	material_override = _mat
	return self


func set_text(text: String) -> void:
	if _label == null or _label.text == text:
		return
	_label.text = text
	_label.reset_size()
	_text_w = _label.get_theme_font("font").get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, 17).x
	_scroll = 0.0
	_label.position.x = maxf(2.0, (float(_cols) - _text_w) * 0.5)
	_vp.render_target_update_mode = SubViewport.UPDATE_ONCE


## 0 = steady; up to 1 = dots flicker on and off (something is wrong with this sign).
func set_glitch(amount: float) -> void:
	_mat.set_shader_parameter("glitch", amount)


## Dims the whole sign (blackout).
func set_energy(e: float) -> void:
	_mat.set_shader_parameter("energy", e)


func tick(delta: float) -> void:
	if _label == null or _text_w <= float(_cols) - 4.0:
		return
	var before: int = int(_scroll)
	_scroll = fmod(_scroll + _speed * delta, _text_w + float(_cols))
	if int(_scroll) != before:
		_label.position.x = float(_cols) - float(int(_scroll))
		_vp.render_target_update_mode = SubViewport.UPDATE_ONCE
