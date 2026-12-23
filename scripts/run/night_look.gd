## The shared monsoon-night look (specs §9.3), used by the Run and the title screen so both
## render the same world. All values come from balance.json → render / weather.
class_name NightLook
extends RefCounted


## No sun; the low cloud glows with the city's sodium light, so fog and background are a warm
## dark grey-brown rather than blue. Fog density and glow are set per preset by the caller.
static func make_environment() -> Environment:
	var r: Dictionary = GameData.balance.get("render", {}) as Dictionary
	var env: Environment = Environment.new()
	env.background_mode = Environment.BG_SKY
	env.sky = make_sky()
	env.reflected_light_source = Environment.REFLECTION_SOURCE_DISABLED
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = _col(r, "ambient_color")
	env.ambient_light_energy = float(r.get("ambient_energy", 0.3))
	env.fog_enabled = true
	env.fog_mode = Environment.FOG_MODE_EXPONENTIAL
	env.fog_light_color = _col(r, "fog_color")
	env.fog_light_energy = float(r.get("fog_energy", 1.0))
	env.fog_sky_affect = 0.0
	env.fog_density = 0.04 * float(r.get("fog_density_scale", 1.0))
	match str(r.get("tonemap", "filmic")):
		"agx":
			env.tonemap_mode = Environment.TONE_MAPPER_AGX
		"aces":
			env.tonemap_mode = Environment.TONE_MAPPER_ACES
		_:
			env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.tonemap_exposure = float(r.get("exposure", 1.0))
	env.tonemap_white = float(r.get("tonemap_white", 6.0))
	env.set(&"tonemap_agx_contrast", float(r.get("agx_contrast", 1.25)))   # softer than the default: dark roofs keep their shape
	env.glow_intensity = float(r.get("glow_intensity", 0.6))
	env.glow_strength = float(r.get("glow_strength", 1.0))
	env.glow_bloom = float(r.get("glow_bloom", 0.0))
	env.glow_hdr_threshold = float(r.get("glow_hdr_threshold", 1.0))
	env.glow_blend_mode = Environment.GLOW_BLEND_MODE_SOFTLIGHT
	env.glow_enabled = bool(Config.get_preset_spec().get("glow", false))
	env.adjustment_enabled = true
	env.adjustment_contrast = float(r.get("contrast", 1.0))
	env.adjustment_saturation = float(r.get("saturation", 1.0))
	return env


## Low cloud lit from below by the city (assets/shaders/shd_night_sky.gdshader).
static func make_sky() -> Sky:
	var m: ShaderMaterial = ShaderMaterial.new()
	m.shader = load("res://assets/shaders/shd_night_sky.gdshader") as Shader
	m.set_shader_parameter("tex_cloud", load(MaterialLibrary.WET_MASK))
	var sky: Sky = Sky.new()
	sky.sky_material = m
	sky.radiance_size = Sky.RADIANCE_SIZE_32
	sky.process_mode = Sky.PROCESS_MODE_QUALITY
	return sky


## Thin rain streaks lit by the scene (visible where coach/platform light falls, gone in the
## dark beyond), with a faint emission so distant rain still reads against the sky glow.
static func make_rain_mesh() -> BoxMesh:
	var rm: BoxMesh = BoxMesh.new()
	rm.size = Vector3(GameData.get_balance("weather", "rain_streak_width_m", 0.005), GameData.get_balance("weather", "rain_streak_length_m", 0.36), 0.002)
	var rmat: StandardMaterial3D = StandardMaterial3D.new()
	rmat.albedo_color = Color(0.78, 0.82, 0.86, GameData.get_balance("weather", "rain_alpha", 0.22))
	rmat.roughness = 0.15
	rmat.emission_enabled = true
	rmat.emission = Color(0.55, 0.5, 0.45)
	rmat.emission_energy_multiplier = GameData.get_balance("weather", "rain_emission", 0.06)
	rmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	rm.material = rmat
	return rm


static func _col(r: Dictionary, key: String) -> Color:
	var a: Array = r.get(key, [0.0, 0.0, 0.0]) as Array
	return Color(float(a[0]), float(a[1]), float(a[2]))
