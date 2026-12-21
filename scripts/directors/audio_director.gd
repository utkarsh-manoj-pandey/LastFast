## Manages the rail rhythm, ambience beds, brakes, weather, body sounds and dynamic mixing (specs §11).
## Every tunable lives in balance.json → audio; nothing here allocates per frame.
class_name AudioDirector
extends Node

signal rail_joint_crossed(intensity: float)

const SFX: String = "res://assets/audio/sfx/"
const AMB: String = "res://assets/audio/amb/"
const MUS: String = "res://assets/audio/mus/"
const MAX_PENDING_HITS: int = 8
const SILENT_DB: float = -80.0

var rhythm_anomaly_mode: String = "" # "", "skip", "double"

var _rng: RandomNumberGenerator = RandomNumberGenerator.new()
var _t: Dictionary = {} # cached balance.json → audio

var _speed_mps: float = 0.0
var _prev_speed_mps: float = 0.0
var _dhadkan: float = 10.0
var _neend: float = 10.0
var _door_proximity: float = 0.0
var _in_coach13: bool = false
var _halted: bool = false
var _fans_on: bool = true

var _rail_accum_m: float = 0.0
var _pending_t: PackedFloat32Array = PackedFloat32Array()
var _pending_db: PackedFloat32Array = PackedFloat32Array()
var _heartbeat_timer: float = 0.0
var _thunder_timer: float = 60.0
var _braking_squeal_played: bool = false
var _was_moving: bool = false

var _rail_players: Array[AudioStreamPlayer] = []
var _rail_idx: int = 0
var _step_players: Array[AudioStreamPlayer] = []
var _step_idx: int = 0
var _sfx_chime: AudioStreamPlayer = null
var _sfx_door_open: AudioStreamPlayer = null
var _sfx_door_close: AudioStreamPlayer = null
var _sfx_door_locked: AudioStreamPlayer = null
var _sfx_whistle: AudioStreamPlayer = null
var _sfx_horn: AudioStreamPlayer = null
var _sfx_heart: AudioStreamPlayer = null
var _sfx_squeal: AudioStreamPlayer = null
var _sfx_air: AudioStreamPlayer = null
var _sfx_thunder: Array[AudioStreamPlayer] = []
var _sfx_breath_in: AudioStreamPlayer = null
var _sfx_breath_out: AudioStreamPlayer = null
var _sfx_stinger_screech: AudioStreamPlayer = null
var _sfx_stinger_drop: AudioStreamPlayer = null
var _sfx_whispers: Array[AudioStreamPlayer] = []
var _sfx_phone: AudioStreamPlayer = null
var _sfx_ticket: Array[AudioStreamPlayer] = []

# Looping beds and their target/current volumes (dB), faded at fade_db_per_s.
var _beds: Array[AudioStreamPlayer] = []
var _bed_target_db: PackedFloat32Array = PackedFloat32Array()
var _amb_motor: AudioStreamPlayer = null
var _amb_roar: AudioStreamPlayer = null
var _amb_rain: AudioStreamPlayer = null
var _amb_roof: AudioStreamPlayer = null
var _amb_fan: AudioStreamPlayer = null
var _amb_wind: AudioStreamPlayer = null
var _amb_platform: AudioStreamPlayer = null
var _amb_drone: AudioStreamPlayer = null

var _world_filter: AudioEffectLowPassFilter = null
var _exterior_filter: AudioEffectLowPassFilter = null


func _ready() -> void:
	_load_tuning()
	_pending_t.resize(MAX_PENDING_HITS)
	_pending_db.resize(MAX_PENDING_HITS)
	_pending_t.fill(-1.0)
	_setup_players()
	_cache_bus_filters()


## Configures the RNG stream and starts the looping beds (silent; update_mix fades them in).
func setup(rng: RandomNumberGenerator) -> void:
	_rng = rng
	rhythm_anomaly_mode = ""
	_thunder_timer = _rng.randf_range(_f("thunder_interval_min_s"), _f("thunder_interval_max_s"))
	for b: AudioStreamPlayer in _beds:
		b.volume_db = SILENT_DB
		b.play(_rng.randf() * _stream_len(b))


## Tells the mixer the train is standing at a platform (platform ambience, roof rain, no wind).
func set_halted(halted: bool) -> void:
	_halted = halted


## Ceiling fans running or stopped (anomaly); their hum follows.
func set_fans_on(on: bool) -> void:
	_fans_on = on


## Updates dynamic mixing parameters each frame.
func update_mix(delta: float, speed_mps: float, neend: float, dhadkan: float, door_proximity: float, in_coach13: bool) -> void:
	var accel: float = (speed_mps - _prev_speed_mps) / maxf(delta, 0.0001)
	_prev_speed_mps = speed_mps
	_speed_mps = speed_mps
	_neend = neend
	_dhadkan = dhadkan
	_door_proximity = clampf(door_proximity, 0.0, 1.0)
	_in_coach13 = in_coach13

	# World "underwater" low-pass driven by Neend; exterior opens up near the door (specs §11.4).
	if _world_filter != null:
		_world_filter.cutoff_hz = lerpf(18000.0, 420.0, clampf((_neend - 35.0) / 65.0, 0.0, 1.0))
	if _exterior_filter != null:
		_exterior_filter.cutoff_hz = lerpf(850.0, 18000.0, _door_proximity)

	_update_bed_targets()
	_fade_beds(delta)
	_update_brakes(accel)
	_update_rail_rhythm(delta)
	_update_heartbeat(delta)
	_update_thunder(delta)


## Plays the station announcement chime.
func play_chime() -> void:
	_play(_sfx_chime)


## Connecting door sliding open (true) or shut (false).
func play_door(open: bool) -> void:
	_play(_sfx_door_open if open else _sfx_door_close)


## A locked door's handle rattling.
func play_door_locked() -> void:
	_play(_sfx_door_locked)
	Events.sound_caption_shown.emit("[handle rattles — locked]", 2.0)


## The guard's two-tone whistle: the train is about to leave.
func play_whistle() -> void:
	_play(_sfx_whistle)
	Events.sound_caption_shown.emit("[guard's whistle — train leaving]", 2.6)


## Plays one or two long horn blasts.
func play_horn(count: int = 1) -> void:
	if _sfx_horn == null:
		return
	_sfx_horn.pitch_scale = _rng.randf_range(0.98, 1.02)
	_sfx_horn.play()
	if count >= 2:
		Events.sound_caption_shown.emit("[horn — two long]", 3.5)
		get_tree().create_timer(_f("horn_gap_s")).timeout.connect(func() -> void:
			if is_instance_valid(_sfx_horn):
				_sfx_horn.play()
		)
	else:
		Events.sound_caption_shown.emit("[horn — one long]", 2.8)


## One footstep on the steel floor; `running` steps are louder.
func play_footstep(running: bool) -> void:
	if _step_players.is_empty():
		return
	var p: AudioStreamPlayer = _step_players[_step_idx]
	_step_idx = (_step_idx + 1 + _rng.randi_range(0, 1)) % _step_players.size()
	var jitter: float = _f("footstep_pitch_jitter")
	p.pitch_scale = _rng.randf_range(1.0 - jitter, 1.0 + jitter)
	p.volume_db = _f("footstep_run_db" if running else "footstep_db") + _rng.randf_range(-1.5, 1.5)
	p.play()


## Breathing in (true) or out (false) for the breathe action.
func play_breath(breathing_in: bool) -> void:
	_play(_sfx_breath_in if breathing_in else _sfx_breath_out)


## Horror stinger: &"screech" (anomaly reveal) or &"drop" (taken / Coach 13).
func play_stinger(kind: StringName) -> void:
	_play(_sfx_stinger_drop if kind == &"drop" else _sfx_stinger_screech)


## A random unintelligible whisper (Entities bus).
func play_whisper() -> void:
	if _sfx_whispers.is_empty():
		return
	var p: AudioStreamPlayer = _sfx_whispers[_rng.randi() % _sfx_whispers.size()]
	p.pitch_scale = _rng.randf_range(0.9, 1.05)
	p.play()
	Events.sound_caption_shown.emit("[whispering — very close]", 2.4)


## Phone vibrating in the pocket (a message arrived).
func play_phone_buzz() -> void:
	_play(_sfx_phone)


## The TC's punch clipping a ticket.
func play_ticket_punch() -> void:
	if _sfx_ticket.is_empty():
		return
	_play(_sfx_ticket[_rng.randi() % _sfx_ticket.size()])


# --------------------------------------------------------------------------- mixing
func _update_bed_targets() -> void:
	var spd_n: float = clampf(_speed_mps / _f("motor_ref_mps"), 0.0, 1.0)
	var roar_t: float = clampf(inverse_lerp(_f("roar_start_mps"), _f("roar_full_mps"), _speed_mps), 0.0, 1.0)
	var c13: bool = _in_coach13
	if _amb_motor != null:
		_amb_motor.pitch_scale = lerpf(_f("motor_pitch_min"), _f("motor_pitch_max"), spd_n)
	if _amb_roar != null:
		_amb_roar.pitch_scale = lerpf(0.85, 1.1, roar_t)
	_set_target(_amb_motor, SILENT_DB if c13 else lerpf(_f("motor_db_idle"), _f("motor_db_full"), spd_n))
	_set_target(_amb_roar, SILENT_DB if c13 or roar_t <= 0.0 else lerpf(-30.0, _f("roar_db"), roar_t))
	_set_target(_amb_fan, SILENT_DB if c13 or not _fans_on else _f("fan_db"))
	_set_target(_amb_rain, SILENT_DB if c13 else lerpf(_f("rain_db_inside"), _f("rain_db_door"), _door_proximity))
	_set_target(_amb_roof, SILENT_DB if c13 else _f("roof_rain_db_halted" if _halted else "roof_rain_db"))
	var wind_t: float = clampf((_speed_mps - _f("wind_min_speed_mps")) / _f("motor_ref_mps"), 0.0, 1.0) * _door_proximity
	_set_target(_amb_wind, SILENT_DB if c13 or wind_t <= 0.01 else lerpf(-36.0, _f("wind_db_max"), wind_t))
	_set_target(_amb_platform, _f("platform_db") if _halted and not c13 else SILENT_DB)
	var drone_t: float = 1.0 if c13 else clampf((_dhadkan - 35.0) / 65.0, 0.0, 0.85)
	_set_target(_amb_drone, lerpf(_f("drone_db_min"), _f("drone_db_max"), drone_t))


func _set_target(p: AudioStreamPlayer, db: float) -> void:
	if p == null:
		return
	var i: int = _beds.find(p)
	if i >= 0:
		_bed_target_db[i] = db


func _fade_beds(delta: float) -> void:
	var step: float = _f("fade_db_per_s") * delta
	for i: int in range(_beds.size()):
		var b: AudioStreamPlayer = _beds[i]
		b.volume_db = move_toward(b.volume_db, _bed_target_db[i], step)


func _update_brakes(accel_mps2: float) -> void:
	var moving: bool = _speed_mps > 0.3
	if moving and accel_mps2 < -_f("brake_squeal_decel_mps2") and _speed_mps < _f("brake_squeal_max_speed_mps"):
		if not _braking_squeal_played and _sfx_squeal != null:
			_braking_squeal_played = true
			_sfx_squeal.pitch_scale = _rng.randf_range(0.94, 1.06)
			_sfx_squeal.play()
	elif accel_mps2 > 0.05:
		_braking_squeal_played = false
	if _was_moving and not moving and not _in_coach13:
		_play(_sfx_air)
	_was_moving = moving


## Rail rhythm (specs §11.5): per joint, this bogie's two axles, then the next coach's bogie pair
## quieter and later. Above roar_start the clicks duck under the continuous roar.
func _update_rail_rhythm(delta: float) -> void:
	for i: int in range(MAX_PENDING_HITS):
		if _pending_t[i] >= 0.0:
			_pending_t[i] -= delta
			if _pending_t[i] < 0.0:
				_play_rail_hit(_pending_db[i])
				rail_joint_crossed.emit(clampf(1.0 + _pending_db[i] / 12.0, 0.2, 1.0))
	if _in_coach13 or _speed_mps <= 0.6:
		return
	_rail_accum_m += _speed_mps * delta
	if _rail_accum_m < _f("rail_length_m"):
		return
	_rail_accum_m -= _f("rail_length_m")
	if rhythm_anomaly_mode == "skip" and _rng.randf() < 0.4:
		return
	var v: float = maxf(1.0, _speed_mps)
	var wheelbase_s: float = _f("bogie_wheelbase_m") / v
	var gap_s: float = _f("bogie_gap_m") / v
	var far_db: float = _f("rail_far_bogie_db")
	_play_rail_hit(0.0)
	rail_joint_crossed.emit(1.0)
	_queue_hit(wheelbase_s, -3.5)
	_queue_hit(gap_s, far_db)
	_queue_hit(gap_s + wheelbase_s, far_db - 3.0)
	if rhythm_anomaly_mode == "double":
		_queue_hit(wheelbase_s * 0.5, -6.0)


func _queue_hit(delay_s: float, gain_db: float) -> void:
	for i: int in range(MAX_PENDING_HITS):
		if _pending_t[i] < 0.0:
			_pending_t[i] = maxf(0.02, delay_s)
			_pending_db[i] = gain_db
			return


func _play_rail_hit(gain_offset_db: float) -> void:
	if _rail_players.is_empty():
		return
	var p: AudioStreamPlayer = _rail_players[_rail_idx]
	_rail_idx = (_rail_idx + 1) % _rail_players.size()
	var jit: float = _f("rail_hit_pitch_jitter")
	p.pitch_scale = _rng.randf_range(1.0 - jit, 1.0 + jit)
	var spd_gain: float = lerpf(_f("rail_hit_db_slow"), _f("rail_hit_db_fast"), clampf(_speed_mps / 18.0, 0.0, 1.0))
	var roar_t: float = clampf(inverse_lerp(_f("roar_start_mps"), _f("roar_full_mps"), _speed_mps), 0.0, 1.0)
	var db_jit: float = _f("rail_hit_db_jitter")
	p.volume_db = spd_gain + gain_offset_db + roar_t * _f("rail_hit_roar_duck_db") + _rng.randf_range(-db_jit, db_jit)
	p.play()


func _update_heartbeat(delta: float) -> void:
	var threshold: float = _f("heartbeat_threshold")
	if _dhadkan <= threshold or _sfx_heart == null:
		return
	var bpm: float = 70.0 + _dhadkan * 0.9
	_heartbeat_timer += delta
	if _heartbeat_timer >= 60.0 / bpm:
		_heartbeat_timer = 0.0
		_sfx_heart.volume_db = lerpf(_f("heartbeat_db_min"), _f("heartbeat_db_max"), clampf((_dhadkan - threshold) / (100.0 - threshold), 0.0, 1.0))
		_sfx_heart.play()


func _update_thunder(delta: float) -> void:
	if _sfx_thunder.is_empty() or _in_coach13:
		return
	_thunder_timer -= delta
	if _thunder_timer > 0.0:
		return
	_thunder_timer = _rng.randf_range(_f("thunder_interval_min_s"), _f("thunder_interval_max_s"))
	var p: AudioStreamPlayer = _sfx_thunder[_rng.randi() % _sfx_thunder.size()]
	p.pitch_scale = _rng.randf_range(0.8, 1.1)
	p.volume_db = _f("thunder_db") + _rng.randf_range(-6.0, 0.0)
	p.play()
	Events.sound_caption_shown.emit("[distant thunder]", 2.5)


# --------------------------------------------------------------------------- setup
func _load_tuning() -> void:
	var d: Variant = GameData.balance.get("audio", {}) if GameData != null else {}
	_t = d if d is Dictionary else {}


func _f(key: String) -> float:
	return float(_t.get(key, 0.0))


func _play(p: AudioStreamPlayer) -> void:
	if p != null:
		p.play()


func _stream_len(p: AudioStreamPlayer) -> float:
	return p.stream.get_length() if p.stream != null else 0.0


func _setup_players() -> void:
	for i: int in range(4):
		_append(_rail_players, _make_player(SFX + "sfx_rail_joint_%02d.wav" % (i + 1), "Rail"))
		_append(_step_players, _make_player(SFX + "sfx_footstep_metal_%02d.wav" % (i + 1), "Coach"))
	for i: int in range(3):
		_append(_sfx_whispers, _make_player(SFX + "sfx_whisper_%02d.wav" % (i + 1), "Entities", _f("whisper_db")))
		_append(_sfx_ticket, _make_player(SFX + "sfx_ticket_punch_%02d.wav" % (i + 1), "Coach"))
	for i: int in range(2):
		_append(_sfx_thunder, _make_player(SFX + "sfx_thunder_%02d.wav" % (i + 1), "Exterior"))
	_sfx_chime = _make_player(SFX + "sfx_announce_chime.wav", "Announce")
	_sfx_door_open = _make_player(SFX + "sfx_door_slide_open.wav", "Coach")
	_sfx_door_close = _make_player(SFX + "sfx_door_slide_close.wav", "Coach")
	_sfx_door_locked = _make_player(SFX + "sfx_door_locked.wav", "Coach")
	_sfx_whistle = _make_player(SFX + "sfx_guard_whistle.wav", "Platform")
	_sfx_horn = _make_player(SFX + "sfx_horn_long.wav", "Exterior", _f("horn_db"))
	_sfx_heart = _make_player(SFX + "sfx_heartbeat.wav", "Body")
	_sfx_squeal = _make_player(SFX + "sfx_brake_squeal.wav", "Rail", _f("brake_squeal_db"))
	_sfx_air = _make_player(SFX + "sfx_brake_air_release.wav", "Rail", _f("air_release_db"))
	_sfx_breath_in = _make_player(SFX + "sfx_breath_in.wav", "Body", _f("breath_db"))
	_sfx_breath_out = _make_player(SFX + "sfx_breath_out.wav", "Body", _f("breath_db"))
	_sfx_stinger_screech = _make_player(SFX + "sfx_stinger_screech.wav", "Music", _f("stinger_db"))
	_sfx_stinger_drop = _make_player(SFX + "sfx_stinger_drop.wav", "Music", _f("stinger_db"))
	_sfx_phone = _make_player(SFX + "sfx_phone_buzz.wav", "Body", _f("phone_db"))

	_amb_motor = _make_bed(AMB + "amb_coach_motor_loop.ogg", "Coach")
	_amb_roar = _make_bed(AMB + "amb_rail_roar_loop.ogg", "Rail")
	_amb_rain = _make_bed(AMB + "amb_monsoon_rain_loop.ogg", "Exterior")
	_amb_roof = _make_bed(AMB + "amb_rain_roof_loop.ogg", "Coach")
	_amb_fan = _make_bed(AMB + "amb_coach_fan_loop.ogg", "Coach")
	_amb_wind = _make_bed(AMB + "amb_door_wind_loop.ogg", "Exterior")
	_amb_platform = _make_bed(AMB + "amb_platform_night_loop.ogg", "Platform")
	_amb_drone = _make_bed(MUS + "mus_drone_coach13_loop.ogg", "Music")


func _append(arr: Array[AudioStreamPlayer], p: AudioStreamPlayer) -> void:
	if p != null:
		arr.append(p)


func _make_bed(path: String, bus_name: String) -> AudioStreamPlayer:
	var p: AudioStreamPlayer = _make_player(path, bus_name, SILENT_DB)
	if p == null:
		return null
	var ogg: AudioStreamOggVorbis = p.stream as AudioStreamOggVorbis
	if ogg != null:
		ogg.loop = true
	_beds.append(p)
	_bed_target_db.append(SILENT_DB)
	return p


func _make_player(path: String, bus_name: String, volume_db: float = 0.0) -> AudioStreamPlayer:
	if not ResourceLoader.exists(path):
		push_warning("AudioDirector: missing %s" % path)
		return null
	var p: AudioStreamPlayer = AudioStreamPlayer.new()
	p.stream = load(path) as AudioStream
	p.bus = bus_name if AudioServer.get_bus_index(bus_name) >= 0 else &"Master"
	p.volume_db = volume_db
	add_child(p)
	return p


func _cache_bus_filters() -> void:
	var w_idx: int = AudioServer.get_bus_index("World")
	if w_idx >= 0 and AudioServer.get_bus_effect_count(w_idx) > 0:
		_world_filter = AudioServer.get_bus_effect(w_idx, 0) as AudioEffectLowPassFilter
	var e_idx: int = AudioServer.get_bus_index("Exterior")
	if e_idx >= 0 and AudioServer.get_bus_effect_count(e_idx) > 0:
		_exterior_filter = AudioServer.get_bus_effect(e_idx, 0) as AudioEffectLowPassFilter
