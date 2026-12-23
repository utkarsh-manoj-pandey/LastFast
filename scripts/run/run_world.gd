## The 3D picture of a run: the scaled sub-viewport, the monsoon night around the train, the two
## rain volumes and the final colour pass (specs §9).
class_name RunWorld
extends SubViewportContainer

const POST_SHADER: String = "res://assets/shaders/shd_post_process.gdshader"
const LUT: String = "res://assets/textures/lut/lut_%s.png"
const LUT_FALLBACK: String = "harbour_docks"

var view: SubViewport = null

var _post: ShaderMaterial = null
var _env: WorldEnvironment = null
var _rain: Array[GPUParticles3D] = []
var _rain_bucket: int = -1
var _rain_shelter: float = 2.0
var _biome: String = ""
var _blink: float = 0.0
var _time: float = 0.0
var _sky_now: float = -1.0
var _sky_want: float = 0.3
var _flash: float = 0.0


func _init() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	stretch = true
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	if ResourceLoader.exists(POST_SHADER):
		_post = ShaderMaterial.new()
		_post.shader = load(POST_SHADER) as Shader
		material = _post
	view = SubViewport.new()
	view.size = Vector2i(960, 540)
	view.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	view.audio_listener_enable_3d = true
	add_child(view)
	_env = WorldEnvironment.new()
	_env.environment = NightLook.make_environment()
	view.add_child(_env)
	# One rain volume per side of the coach (specs §9.8). They never overlap the coach, and they
	# step outward past the platform roof while a station is alongside.
	for i: int in range(2):
		var r: GPUParticles3D = _make_rain()
		view.add_child(r)
		_rain.append(r)
	update_rain(0.0, 0.0)


func apply_preset() -> void:
	var spec: Dictionary = Config.get_preset_spec()
	var target_h: int = int(spec["target_height"])
	var win_h: float = get_viewport_rect().size.y if is_inside_tree() else 720.0
	stretch_shrink = 1 if target_h <= 0 else maxi(1, int(round(win_h / float(target_h))))
	view.msaa_3d = int(spec["msaa"]) as Viewport.MSAA
	for r: GPUParticles3D in _rain:
		r.amount = maxi(120, int(spec["rain_count"]) / 2)
	_env.environment.fog_density = float(spec["fog_density"]) * GameData.get_balance("render", "fog_density_scale", 1.0)
	_env.environment.glow_enabled = bool(spec.get("glow", false))
	if _post != null:
		_post.set_shader_parameter("enable_full_fx", bool(spec["post_full"]))


func set_biome(biome: String) -> void:
	var kit: Dictionary = (GameData.scenery.get("kits", {}) as Dictionary).get(str((GameData.scenery.get("biomes", {}) as Dictionary).get(biome, "city")), {}) as Dictionary
	_sky_want = float(kit.get("sky", 0.3))
	if _sky_now < 0.0:
		_sky_now = _sky_want
	if _post == null or biome == _biome:
		return
	var path: String = LUT % biome
	if not ResourceLoader.exists(path):
		path = LUT % LUT_FALLBACK
	if ResourceLoader.exists(path):
		_post.set_shader_parameter("lut_tex", load(path))
		_biome = biome


## Per-frame colour pass. `lens_rain` only while braced in the doorway of a moving train.
func update_post(delta: float, neend: float, dhadkan: float, blink_target: float, lens_rain: float, coach13: bool) -> void:
	if _post == null:
		return
	_time += delta
	_blink = lerpf(_blink, blink_target, minf(1.0, delta * 14.0))
	var n: float = neend / 100.0
	var blur: bool = bool(Config.get_preset_spec()["neend_blur"])
	_post.set_shader_parameter("time_sec", _time)
	_post.set_shader_parameter("blink_amount", 0.0 if Config.reduce_flicker else _blink)
	_post.set_shader_parameter("vignette_strength", 0.34 + dhadkan / 100.0 * 0.42)
	_post.set_shader_parameter("chromatic_aberration", 0.0 if Config.reduce_flicker else (0.001 + n * 0.0045))
	_post.set_shader_parameter("neend_blur", maxf(0.0, (n - 0.35) / 0.65) if blur else 0.0)
	_post.set_shader_parameter("lens_rain", lens_rain)
	_post.set_shader_parameter("coach13_tint", 1.0 if coach13 else 0.0)


## The glow of the cloud follows the land below it, and lightning dies away.
func update_sky(delta: float) -> void:
	_sky_now = lerpf(_sky_now, _sky_want, minf(1.0, delta * 0.25))
	_flash = maxf(0.0, _flash - delta * 2.6)
	var m: ShaderMaterial = _env.environment.sky.sky_material as ShaderMaterial
	m.set_shader_parameter("energy", _sky_now)
	# Two strokes, the second weaker; steady players get a soft glow instead.
	var stroke: float = _flash if Config.reduce_flicker else _flash * (0.55 + 0.45 * sin(_flash * 26.0))
	m.set_shader_parameter("flash", stroke * (0.35 if Config.reduce_flicker else 1.0))


## Lightning somewhere in the cloud; the thunder follows from AudioDirector.
func lightning() -> void:
	_flash = 1.0


## Re-aims both rain volumes for the train speed and the side (−1 / +1 / 0) a roof shelters.
## Only touches the particle materials when the 1 m/s speed bucket or the shelter side changes.
func update_rain(speed_mps: float, shelter: float) -> void:
	var bucket: int = int(speed_mps)
	if bucket == _rain_bucket and shelter == _rain_shelter:
		return
	_rain_bucket = bucket
	_rain_shelter = shelter
	var spd: float = float(bucket)
	var top_y: float = _w("rain_top_y")
	var lifetime: float = _w("rain_lifetime_s")
	# In the coach's frame the air (and the rain in it) rushes backwards (+Z) at train speed.
	var vel: Vector3 = Vector3(0.0, -_w("rain_fall_mps"), spd)
	for i: int in range(2):
		var side: float = -1.0 if i == 0 else 1.0
		var sheltered: bool = shelter == side
		var inner: float = _w("rain_sheltered_inner_x" if sheltered else "rain_inner_x")
		var outer: float = _w("rain_sheltered_outer_x" if sheltered else "rain_outer_x")
		# Spawn further forward at speed so the drift keeps rain alongside the coach.
		_rain[i].position = Vector3(side * (inner + outer) * 0.5, top_y, -spd * lifetime * 0.5)
		var pm: ParticleProcessMaterial = _rain[i].process_material as ParticleProcessMaterial
		pm.emission_box_extents = Vector3((outer - inner) * 0.5, 0.35, _w("rain_half_length_z"))
		pm.direction = vel.normalized()
		pm.initial_velocity_min = vel.length() * 0.9
		pm.initial_velocity_max = vel.length() * 1.1


func _make_rain() -> GPUParticles3D:
	var rp: GPUParticles3D = GPUParticles3D.new()
	rp.amount = 420
	rp.lifetime = _w("rain_lifetime_s")
	var half_len: float = _w("rain_half_length_z")
	var outer: float = _w("rain_sheltered_outer_x")
	var top_y: float = _w("rain_top_y")
	# Generous cull box: drops fall ~10 m and drift up to ~20 m backwards at full speed.
	rp.visibility_aabb = AABB(Vector3(-outer, -top_y - 8.0, -half_len - 24.0), Vector3(outer * 2.0, top_y + 10.0, half_len * 2.0 + 48.0))
	var pm: ParticleProcessMaterial = ParticleProcessMaterial.new()
	pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	pm.spread = 3.0
	# Streaks tilt along their velocity, so rain slants past the windows as the train moves.
	pm.particle_flag_align_y = true
	rp.process_material = pm
	rp.draw_pass_1 = NightLook.make_rain_mesh()
	return rp


static func _w(key: String) -> float:
	return GameData.get_balance("weather", key, 1.0)
