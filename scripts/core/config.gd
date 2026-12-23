## Manages user settings, graphics presets, iGPU auto-detection, and accessibility.
extends Node

const SETTINGS_PATH: String = "user://settings.cfg"

const PRESET_SPECS: Dictionary = {
	&"potato": {
		"target_height": 480,
		"msaa": 0,
		"shadows": false,
		"shadow_size": 512,
		"max_lights": 2,
		"fog_density": 0.055,
		"rain_count": 300,
		"post_full": false,
		"neend_blur": false,
		"per_vertex": true,
		"glow": false,
	},
	&"low": {
		"target_height": 540,
		"msaa": 0,
		"shadows": false,
		"shadow_size": 512,
		"max_lights": 2,
		"fog_density": 0.045,
		"rain_count": 600,
		"post_full": true,
		"neend_blur": true,
		"per_vertex": true,
		"glow": false,
	},
	&"medium": {
		"target_height": 720,
		"msaa": 1,
		"shadows": true,
		"shadow_size": 1024,
		"max_lights": 3,
		"fog_density": 0.038,
		"rain_count": 1000,
		"post_full": true,
		"neend_blur": true,
		"per_vertex": false,
		"glow": true,
	},
	&"high": {
		"target_height": 0,
		"msaa": 2,
		"shadows": true,
		"shadow_size": 2048,
		"max_lights": 4,
		"fog_density": 0.032,
		"rain_count": 1500,
		"post_full": true,
		"neend_blur": true,
		"per_vertex": false,
		"glow": true,
	},
}

var graphics_preset: StringName = &"low"
var reduce_flicker: bool = false
var camera_sway_enabled: bool = true
var subtitles_enabled: bool = true
var show_meter_icons: bool = true
## Clue cards also say what to do about it.
var show_hints: bool = true
var locale_code: String = "en"
var master_volume: float = 0.85
var voice_volume: float = 1.0
var mouse_sensitivity: float = 0.0022
var vsync_enabled: bool = true
## Laptop scheme: ← → turn the view instead of side-stepping.
var arrow_keys_turn: bool = false


func _ready() -> void:
	load_settings()
	_apply_locale_and_display()


## Detects integrated GPUs and selects Low (iGPU) or Medium (dGPU) on first launch.
func detect_default_preset() -> StringName:
	var gpu: String = RenderingServer.get_video_adapter_name()
	var lower: String = gpu.to_lower()
	var igpu_tokens: PackedStringArray = [
		"intel",
		"radeon vega",
		"radeon graphics",
		"uhd",
		"iris",
		"vega",
		"llvmpipe",
	]
	for token: String in igpu_tokens:
		if lower.contains(token):
			return &"low"
	return &"medium"


## Returns the spec dictionary for the active graphics preset.
func get_preset_spec() -> Dictionary:
	if PRESET_SPECS.has(graphics_preset):
		return PRESET_SPECS[graphics_preset] as Dictionary
	return PRESET_SPECS[&"low"] as Dictionary


## Updates the active graphics preset and notifies rendering nodes.
func set_graphics_preset(preset: StringName) -> void:
	if not PRESET_SPECS.has(preset):
		return
	graphics_preset = preset
	Events.graphics_preset_changed.emit(preset)
	save_settings()


## Loads settings from disk or creates defaults using iGPU detection.
func load_settings() -> void:
	var cfg: ConfigFile = ConfigFile.new()
	var err: Error = cfg.load(SETTINGS_PATH)
	if err != OK:
		graphics_preset = detect_default_preset()
		if OS.get_locale_language() in ["hi", "mr"]:
			locale_code = OS.get_locale_language()
		save_settings()
		return
	graphics_preset = StringName(str(cfg.get_value("graphics", "preset", String(detect_default_preset()))))
	vsync_enabled = bool(cfg.get_value("graphics", "vsync", true))
	reduce_flicker = bool(cfg.get_value("accessibility", "reduce_flicker", false))
	camera_sway_enabled = bool(cfg.get_value("accessibility", "camera_sway", true))
	subtitles_enabled = bool(cfg.get_value("accessibility", "subtitles", true))
	show_meter_icons = bool(cfg.get_value("accessibility", "show_vitals", true))
	show_hints = bool(cfg.get_value("accessibility", "show_hints", true))
	locale_code = str(cfg.get_value("general", "locale", "en"))
	master_volume = float(cfg.get_value("audio", "master_volume", 0.85))
	voice_volume = float(cfg.get_value("audio", "voice_volume", 1.0))
	mouse_sensitivity = float(cfg.get_value("controls", "mouse_sensitivity", 0.0022))
	arrow_keys_turn = bool(cfg.get_value("controls", "arrow_keys_turn", false))


## Switches the language of everything shown from now on, and remembers it.
func set_language(code: String) -> void:
	locale_code = code
	TranslationServer.set_locale(code)
	save_settings()


## Persists current settings to user://settings.cfg.
func save_settings() -> void:
	var cfg: ConfigFile = ConfigFile.new()
	cfg.set_value("graphics", "preset", String(graphics_preset))
	cfg.set_value("graphics", "vsync", vsync_enabled)
	cfg.set_value("accessibility", "reduce_flicker", reduce_flicker)
	cfg.set_value("controls", "arrow_keys_turn", arrow_keys_turn)
	cfg.set_value("accessibility", "camera_sway", camera_sway_enabled)
	cfg.set_value("accessibility", "subtitles", subtitles_enabled)
	cfg.set_value("accessibility", "show_vitals", show_meter_icons)
	cfg.set_value("accessibility", "show_hints", show_hints)
	cfg.set_value("general", "locale", locale_code)
	cfg.set_value("audio", "master_volume", master_volume)
	cfg.set_value("audio", "voice_volume", voice_volume)
	cfg.set_value("controls", "mouse_sensitivity", mouse_sensitivity)
	cfg.save(SETTINGS_PATH)


## Applies language and V-Sync settings.
func _apply_locale_and_display() -> void:
	TranslationServer.set_locale(locale_code)
	var mode: DisplayServer.VSyncMode = DisplayServer.VSYNC_ENABLED if vsync_enabled else DisplayServer.VSYNC_DISABLED
	DisplayServer.window_set_vsync_mode(mode)
	var master_idx: int = AudioServer.get_bus_index("Master")
	if master_idx >= 0:
		AudioServer.set_bus_volume_db(master_idx, linear_to_db(maxf(0.001, master_volume)))
