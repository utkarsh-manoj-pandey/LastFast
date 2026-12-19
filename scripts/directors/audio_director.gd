## Manages procedural rail rhythm, heartbeat, ambience, and dynamic low-pass mixing.
class_name AudioDirector
extends Node

const RAIL_LENGTH_M: float = 13.0
const BOGIE_WHEELBASE_M: float = 2.9

var rhythm_anomaly_mode: String = "" # "", "skip", "double"

var _rng: RandomNumberGenerator = RandomNumberGenerator.new()
var _rail_accum_m: float = 0.0
var _pending_second_axle: float = -1.0
var _heartbeat_timer: float = 0.0
var _speed_mps: float = 0.0
var _dhadkan: float = 10.0
var _neend: float = 10.0
var _door_proximity: float = 0.0
var _in_coach13: bool = false

var _rail_players: Array[AudioStreamPlayer] = []
var _rail_idx: int = 0
var _sfx_chime: AudioStreamPlayer = null
var _sfx_horn: AudioStreamPlayer = null
var _sfx_heart: AudioStreamPlayer = null
var _amb_rain: AudioStreamPlayer = null
var _amb_motor: AudioStreamPlayer = null
var _amb_drone: AudioStreamPlayer = null
var _world_filter: AudioEffectLowPassFilter = null
var _exterior_filter: AudioEffectLowPassFilter = null


func _ready() -> void:
	_setup_players()
	_cache_bus_filters()


## Configures RNG stream and starts looping beds.
func setup(rng: RandomNumberGenerator) -> void:
	_rng = rng
	rhythm_anomaly_mode = ""
	if _amb_rain != null and _amb_rain.stream != null:
		_amb_rain.play()
	if _amb_motor != null and _amb_motor.stream != null:
		_amb_motor.play()
	if _amb_drone != null and _amb_drone.stream != null:
		_amb_drone.play()


## Updates dynamic mixing parameters each frame.
func update_mix(delta: float, speed_mps: float, neend: float, dhadkan: float, door_proximity: float, in_coach13: bool) -> void:
	_speed_mps = speed_mps
	_neend = neend
	_dhadkan = dhadkan
	_door_proximity = clampf(door_proximity, 0.0, 1.0)
	_in_coach13 = in_coach13

	# World underwater low-pass driven by Neend (specs §11.4)
	if _world_filter != null:
		var cutoff: float = lerpf(18000.0, 420.0, clampf((_neend - 35.0) / 65.0, 0.0, 1.0))
		_world_filter.cutoff_hz = cutoff

	# Exterior low-pass driven by distance to open door
	if _exterior_filter != null:
		_exterior_filter.cutoff_hz = lerpf(850.0, 18000.0, _door_proximity)

	# Motor hum scales with train speed
	if _amb_motor != null:
		var target_db: float = -48.0 if _in_coach13 else lerpf(-28.0, -10.0, clampf(_speed_mps / 22.0, 0.0, 1.0))
		_amb_motor.volume_db = target_db

	if _amb_rain != null:
		_amb_rain.volume_db = -50.0 if _in_coach13 else lerpf(-24.0, -7.0, _door_proximity)

	if _amb_drone != null:
		var drone_t: float = 1.0 if _in_coach13 else clampf((_dhadkan - 35.0) / 65.0, 0.0, 0.85)
		_amb_drone.volume_db = lerpf(-52.0, -9.0, drone_t)

	# Rail joint rhythm generator (specs §11.5)
	if not _in_coach13 and _speed_mps > 0.6:
		_rail_accum_m += _speed_mps * delta
		if _pending_second_axle > 0.0:
			_pending_second_axle -= delta
			if _pending_second_axle <= 0.0:
				_play_rail_hit(-3.5)
		if _rail_accum_m >= RAIL_LENGTH_M:
			_rail_accum_m -= RAIL_LENGTH_M
			if rhythm_anomaly_mode == "skip" and _rng.randf() < 0.4:
				pass
			else:
				_play_rail_hit(0.0)
				_pending_second_axle = maxf(0.08, BOGIE_WHEELBASE_M / maxf(1.0, _speed_mps))
				if rhythm_anomaly_mode == "double":
					_play_rail_hit(-6.0)

	# Heartbeat pulse (specs §8.5)
	if _dhadkan > 38.0 and _sfx_heart != null and _sfx_heart.stream != null:
		var bpm: float = 70.0 + _dhadkan * 0.9
		_heartbeat_timer += delta
		if _heartbeat_timer >= 60.0 / bpm:
			_heartbeat_timer = 0.0
			_sfx_heart.volume_db = lerpf(-24.0, -4.0, clampf((_dhadkan - 38.0) / 62.0, 0.0, 1.0))
			_sfx_heart.play()


## Plays the station announcement chime.
func play_chime() -> void:
	if _sfx_chime != null and _sfx_chime.stream != null:
		_sfx_chime.play()


## Plays one or two long horn blasts.
func play_horn(count: int = 1) -> void:
	if _sfx_horn == null or _sfx_horn.stream == null:
		return
	_sfx_horn.play()
	if count >= 2:
		Events.sound_caption_shown.emit("[horn — two long]", 3.5)
		get_tree().create_timer(1.6).timeout.connect(func() -> void:
			if is_instance_valid(_sfx_horn):
				_sfx_horn.play()
		)
	else:
		Events.sound_caption_shown.emit("[horn — one long]", 2.8)


func _play_rail_hit(gain_offset_db: float) -> void:
	if _rail_players.is_empty():
		return
	var p: AudioStreamPlayer = _rail_players[_rail_idx]
	_rail_idx = (_rail_idx + 1) % _rail_players.size()
	if p.stream == null:
		return
	p.pitch_scale = _rng.randf_range(0.96, 1.04)
	var spd_gain: float = lerpf(-18.0, -4.0, clampf(_speed_mps / 18.0, 0.0, 1.0))
	p.volume_db = spd_gain + gain_offset_db + _rng.randf_range(-2.0, 2.0)
	p.play()


func _setup_players() -> void:
	for i: int in range(3):
		var path: String = "res://assets/audio/sfx/sfx_rail_joint_%02d.wav" % (i + 1)
		var p: AudioStreamPlayer = _make_player(path, "Rail")
		if p != null:
			_rail_players.append(p)
	_sfx_chime = _make_player("res://assets/audio/sfx/sfx_announce_chime.wav", "Announce")
	_sfx_horn = _make_player("res://assets/audio/sfx/sfx_horn_long.wav", "Exterior")
	_sfx_heart = _make_player("res://assets/audio/sfx/sfx_heartbeat.wav", "Body")
	_amb_rain = _make_player("res://assets/audio/amb/amb_monsoon_rain_loop.wav", "Exterior")
	_amb_motor = _make_player("res://assets/audio/amb/amb_coach_motor_loop.wav", "Coach")
	_amb_drone = _make_player("res://assets/audio/amb/mus_drone_coach13_loop.wav", "Music")


func _make_player(path: String, bus_name: String) -> AudioStreamPlayer:
	if not ResourceLoader.exists(path):
		return null
	var p: AudioStreamPlayer = AudioStreamPlayer.new()
	p.stream = load(path) as AudioStream
	p.bus = bus_name if AudioServer.get_bus_index(bus_name) >= 0 else "Master"
	add_child(p)
	return p


func _cache_bus_filters() -> void:
	var w_idx: int = AudioServer.get_bus_index("World")
	if w_idx >= 0 and AudioServer.get_bus_effect_count(w_idx) > 0:
		_world_filter = AudioServer.get_bus_effect(w_idx, 0) as AudioEffectLowPassFilter
	var e_idx: int = AudioServer.get_bus_index("Exterior")
	if e_idx >= 0 and AudioServer.get_bus_effect_count(e_idx) > 0:
		_exterior_filter = AudioServer.get_bus_effect(e_idx, 0) as AudioEffectLowPassFilter
