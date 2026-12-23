## Everything that lights the coach: the baked fittings (dimmed and tinted through the lightmap
## shader), a few lights that only touch people and props, and the street lamps that sweep past.
class_name CoachLighting
extends Node3D

## Render layer of characters and loose props; the baked shell stays on layer 1.
const DYNAMIC_LAYER: int = 2
const OPENINGS_LEN_M: float = 20.6

static var _openings: ImageTexture = null
const OPENINGS_PX: int = 1024

var enabled: bool = true
var coach13: bool = false
## 0 = steady fittings; 1 = failing badly.
var flicker: float = 0.0
## Current brightness of the fittings, 0..1 (audio and signs follow it).
var power: float = 1.0
## Rows gone dark from the rear end forward (Coach 13 closing in).
var dark_rows: float = 0.0

const ROWS: int = 10

var _mats: Array[ShaderMaterial] = []
var _tube: ShaderMaterial = null
## Health of each row of fittings in this coach: 1 sound, 0 dead, between = a buzzing ballast.
var _health: PackedFloat32Array = PackedFloat32Array()
var _raw: PackedFloat32Array = PackedFloat32Array()
var _spread: PackedFloat32Array = PackedFloat32Array()
## Lights going out one row after another: seconds since it began (−1 = not running), from which end.
var _wave_t: float = -1.0
var _wave_end: int = 1
var _wave_hold: float = 0.0
var _omnis: Array[OmniLight3D] = []
var _lamp_light: OmniLight3D = null
var _lamp: Vector3 = Vector3(4.0, 3.4, 60.0)
var _lamp_gain: float = 1.0
var _time: float = 0.0
var _dip: float = 0.0
var _next_dip: float = 9.0
var _rng: RandomNumberGenerator = RandomNumberGenerator.new()
var _r: Dictionary = {}
var _sent_power: float = -1.0
var _omni_energy: float = 1.0
var _sent_tint: Color = Color(0, 0, 0)


func setup(mats: Array[ShaderMaterial], tube: ShaderMaterial) -> void:
	_health.resize(ROWS)
	_raw.resize(ROWS)
	_spread.resize(ROWS)
	_health.fill(1.0)
	_raw.fill(1.0)
	_spread.fill(1.0)
	_mats = mats
	_tube = tube
	var r: Variant = GameData.balance.get("render", {})
	_r = r if r is Dictionary else {}
	var openings: ImageTexture = openings_texture()
	for m: ShaderMaterial in _mats:
		m.set_shader_parameter("tex_openings", openings)
		m.set_shader_parameter("env_gain", _f("env_gain"))
	var zs: Array = [8.0, 4.0, 0.0, -4.0, -8.0]
	for z: float in zs:
		var l: OmniLight3D = OmniLight3D.new()
		l.position = Vector3(0.0, CoachLayout.num("ceiling_y") - 0.12, z)
		l.omni_range = _f("coach_light_range")
		l.omni_attenuation = _f("coach_light_attenuation")
		l.light_specular = _f("coach_light_specular")
		l.light_cull_mask = 1 << (DYNAMIC_LAYER - 1)
		add_child(l)
		_omnis.append(l)
	_lamp_light = OmniLight3D.new()
	_lamp_light.omni_range = 9.0
	_lamp_light.light_cull_mask = 1 << (DYNAMIC_LAYER - 1)
	_lamp_light.light_color = _c("lamp_color")
	add_child(_lamp_light)


func set_rng(rng: RandomNumberGenerator) -> void:
	_rng.seed = rng.randi()


## Every coach has its own dead and buzzing tubes. Same coach, same tubes, every visit.
func dress(coach: int, run_seed: int) -> void:
	var r: RandomNumberGenerator = RandomNumberGenerator.new()
	r.seed = ("%d:tubes:%d" % [run_seed, coach]).hash()
	_health.fill(1.0)
	for i: int in range(r.randi_range(int(_f("tubes_dead_min")), int(_f("tubes_dead_max")))):
		_health[r.randi_range(0, ROWS - 1)] = 0.0
	var k: int = r.randi_range(0, ROWS - 1)
	if _health[k] > 0.0 and r.randf() < _f("tube_buzz_chance"):
		_health[k] = 0.5


## Puts the rows out one by one from `end` (−1 front, +1 rear) and back on after `hold_s`.
func go_dark_from(end: int, hold_s: float) -> void:
	_wave_t = 0.0
	_wave_end = end
	_wave_hold = hold_s


## `outside` = 0 hides the passing lamps (tunnels, stations).
func tick(delta: float, speed_mps: float, reduce_flicker: bool, outside: float) -> void:
	_time += delta
	var want: float = 1.0 if enabled else 0.0
	if enabled and not reduce_flicker:
		if flicker > 0.01:
			# Failing ballast: bursts of darkness, never a regular strobe.
			var n: float = sin(_time * 11.0) * sin(_time * 17.3 + 1.0) + 0.6 * sin(_time * 31.0)
			want = 0.10 if n > 1.0 - flicker * 1.1 else (0.62 if n > 0.35 else 1.0)
		else:
			# Now and then the supply dips as the pantograph crosses a section gap.
			_next_dip -= delta
			if _next_dip <= 0.0 and speed_mps > 4.0:
				_next_dip = _rng.randf_range(_f("dip_gap_min_s"), _f("dip_gap_max_s"))
				_dip = 0.32
			_dip = maxf(0.0, _dip - delta)
			if _dip > 0.0:
				want = 0.35 if fmod(_dip, 0.16) > 0.07 else 0.85
	elif enabled and flicker > 0.01:
		want = 0.6 + 0.12 * sin(_time * 1.6)
	power = move_toward(power, want, delta * (22.0 if want < power else 9.0))
	_tick_rows(delta, reduce_flicker)
	_push(_f("coach13_power") if coach13 else 1.0, _c("coach13_light_color") if coach13 else _c("coach_light_color"))
	_tick_lamp(delta, speed_mps, outside)


func _tick_rows(delta: float, steady: bool) -> void:
	var step: float = maxf(_f("wave_row_s"), 0.01)
	if _wave_t >= 0.0:
		_wave_t += delta
		if _wave_t > step * float(ROWS) + _wave_hold:
			_wave_t = -1.0
	for i: int in range(ROWS):
		var v: float = 1.0 if _health[i] >= 1.0 else 0.0
		if _health[i] > 0.0 and _health[i] < 1.0:
			var n: float = sin(_time * 23.0 + float(i)) * sin(_time * 7.1) + 0.5 * sin(_time * 41.0)
			v = 0.55 if steady else (0.85 if n > -0.25 else 0.12)
		if _wave_t >= 0.0:
			var order: int = i if _wave_end < 0 else ROWS - 1 - i
			# Row 0 is the rear one (+Z).
			order = ROWS - 1 - order
			if _wave_t > float(order) * step:
				v = 0.0
		if float(i) < dark_rows:
			v = 0.0
		_raw[i] = move_toward(_raw[i], v, delta * 14.0)
	for i: int in range(ROWS):
		_spread[i] = _raw[i] * 0.66 + (_raw[maxi(i - 1, 0)] + _raw[mini(i + 1, ROWS - 1)]) * 0.14 + 0.06 * minf(1.0, _raw[i] + 0.5)
	for m: ShaderMaterial in _mats:
		m.set_shader_parameter("row_power", _spread)
	if _tube != null:
		_tube.set_shader_parameter("row_raw", _raw)
	for k: int in range(_omnis.size()):
		_omnis[k].light_energy = _omni_energy * (_spread[k * 2] + _spread[k * 2 + 1]) * 0.5


func _push(gain: float, tint: Color) -> void:
	var p: float = power * gain * _f("lightmap_energy")
	if absf(p - _sent_power) > 0.004 or tint != _sent_tint:
		_sent_power = p
		_sent_tint = tint
		var t: Vector3 = Vector3(tint.r, tint.g, tint.b)
		var nf: Color = _c("night_fill")
		for m: ShaderMaterial in _mats:
			m.set_shader_parameter("power", p)
			m.set_shader_parameter("light_tint", t)
			m.set_shader_parameter("night_fill", Vector3(nf.r, nf.g, nf.b))
		if _tube != null:
			_tube.set_shader_parameter("energy", _f("tube_emission_energy") * power * gain)
			_tube.set_shader_parameter("light_tint", t)
		_omni_energy = _f("coach_light_energy") * power * gain
		for l: OmniLight3D in _omnis:
			l.light_color = tint.linear_to_srgb()


func _tick_lamp(delta: float, speed_mps: float, outside: float) -> void:
	_lamp.z += speed_mps * delta
	if _lamp.z > _f("lamp_spacing_m") * 0.5:
		_lamp.z -= _f("lamp_spacing_m")
		_lamp.x = _f("lamp_x") * (1.0 if _rng.randf() < 0.5 else -1.0)
		_lamp_gain = 0.0 if _rng.randf() < 0.12 else _rng.randf_range(0.7, 1.15)
	var on: float = _lamp_gain * outside
	var c: Color = _c("lamp_color")
	var e: float = _f("lamp_energy") * on
	for m: ShaderMaterial in _mats:
		m.set_shader_parameter("lamp_pos", _lamp)
		m.set_shader_parameter("lamp_col", Vector3(c.r, c.g, c.b) * e)
	_lamp_light.position = _lamp
	_lamp_light.light_energy = e * 0.7
	_lamp_light.visible = on > 0.01 and absf(_lamp.z) < 14.0


## Where one coach is open along its length (R windows, G doorways); also used by the land outside,
## which is lit through the same holes.
static func openings_texture() -> ImageTexture:
	if _openings != null:
		return _openings
	var img: Image = Image.create(OPENINGS_PX, 1, false, Image.FORMAT_RG8)
	var w: float = OPENINGS_LEN_M
	for i: int in range(OPENINGS_PX):
		var z: float = (float(i) + 0.5) / float(OPENINGS_PX) * w - w * 0.5
		var win: float = 0.0
		for b_var: Variant in CoachLayout.bays():
			var b: Array = b_var as Array
			var c: float = (float(b[0]) + float(b[1])) * 0.5
			var half: float = minf(0.56, (float(b[1]) - float(b[0])) * 0.5 - 0.13) - 0.03
			win = maxf(win, 1.0 if absf(z - c) < half else 0.0)
		var door: float = 0.0
		for dz_var: Variant in CoachLayout.doc().get("door_z", []) as Array:
			door = maxf(door, 1.0 if absf(z - float(dz_var)) < CoachLayout.num("door_w") * 0.5 else 0.0)
		img.set_pixel(i, 0, Color(win, door, 0.0))
	img.generate_mipmaps()
	_openings = ImageTexture.create_from_image(img)
	return _openings


func _f(key: String) -> float:
	return float(_r.get(key, 0.0))


func _c(key: String) -> Color:
	var a: Array = _r.get(key, [1.0, 1.0, 1.0]) as Array
	return Color(float(a[0]), float(a[1]), float(a[2]))
