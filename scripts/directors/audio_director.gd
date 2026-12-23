## Manages the rail rhythm, ambience beds, brakes, weather, body sounds and dynamic mixing (specs §11).
## Sounds are named in data/sounds.json and played by the SoundBank; every tunable lives in
## balance.json → audio; nothing here allocates per frame.
class_name AudioDirector
extends Node

signal rail_joint_crossed(intensity: float)
## A flash in the clouds; its thunder follows one to three seconds later.
signal lightning

const MAX_PENDING_HITS: int = 8
const SILENT_DB: float = -80.0

var rhythm_anomaly_mode: String = "" # "", "skip", "double"

var _rng: RandomNumberGenerator = RandomNumberGenerator.new()
var _t: Dictionary = {} # cached balance.json → audio
var _bank: SoundBank = null

var _speed_mps: float = 0.0
var _prev_speed_mps: float = 0.0
var _dhadkan: float = 10.0
var _neend: float = 10.0
var _door_proximity: float = 0.0
var _in_coach13: bool = false
var _halted: bool = false
var _fans_on: bool = true
var _lights_failing: bool = false
var _company: int = 0
var _duck: float = 0.0 # 0..1 while the loudspeaker talks
var _speaking: bool = false

var _rail_accum_m: float = 0.0
var _pending_t: PackedFloat32Array = PackedFloat32Array()
var _pending_db: PackedFloat32Array = PackedFloat32Array()
var _heartbeat_timer: float = 0.0
var _thunder_timer: float = 60.0
var _thunder_left: float = -1.0        # seconds between the flash and its sound
var _cough_timer: float = 60.0
var _flicker_timer: float = 0.0
var _braking_squeal_played: bool = false
var _was_moving: bool = false

var _world_filter: AudioEffectLowPassFilter = null
var _exterior_filter: AudioEffectLowPassFilter = null


func _ready() -> void:
	var d: Variant = GameData.balance.get("audio", {})
	_t = d if d is Dictionary else {}
	_pending_t.resize(MAX_PENDING_HITS)
	_pending_db.resize(MAX_PENDING_HITS)
	_pending_t.fill(-1.0)
	_bank = SoundBank.new()
	add_child(_bank)
	_world_filter = _low_pass_of("World")
	_exterior_filter = _low_pass_of("Exterior")


## Configures the RNG stream and starts the looping beds (silent; update_mix fades them in).
func setup(rng: RandomNumberGenerator) -> void:
	_rng = rng
	_bank.setup(rng)
	rhythm_anomaly_mode = ""
	_thunder_timer = _between("thunder_interval")
	_cough_timer = _between("cough_interval")


# --------------------------------------------------------------------------- what is going on
## Tells the mixer the train is standing at a platform (platform ambience, roof rain, no wind).
func set_halted(halted: bool) -> void:
	_halted = halted


## Ceiling fans running or stopped (anomaly); their hum follows.
func set_fans_on(on: bool) -> void:
	_fans_on = on


## How many people share the coach; now and then one of them coughs.
func set_company(people: int) -> void:
	_company = people


## The loudspeaker is talking: everything else steps back.
func set_speaking(on: bool) -> void:
	_speaking = on


## Tubes failing (&"flicker"), going out (&"cut") or coming back (&"on").
func set_lights(state: StringName) -> void:
	_lights_failing = state == &"flicker"
	_flicker_timer = 0.0
	if state == &"cut":
		_bank.play(&"power_cut")
		_caption("CAP_POWER_CUT", 2.6)
	elif state == &"on":
		_bank.play(&"power_on")


## Updates dynamic mixing parameters each frame.
func update_mix(delta: float, speed_mps: float, neend: float, dhadkan: float, door_proximity: float, in_coach13: bool) -> void:
	var accel: float = (speed_mps - _prev_speed_mps) / maxf(delta, 0.0001)
	_prev_speed_mps = speed_mps
	_speed_mps = speed_mps
	_neend = neend
	_dhadkan = dhadkan
	_door_proximity = clampf(door_proximity, 0.0, 1.0)
	_in_coach13 = in_coach13
	_duck = move_toward(_duck, 1.0 if _speaking else 0.0, delta / maxf(0.01, _f("duck_fade_s")))

	# World "underwater" low-pass driven by Neend; exterior opens up near the door (specs §11.4).
	if _world_filter != null:
		_world_filter.cutoff_hz = lerpf(18000.0, 420.0, clampf((_neend - 35.0) / 65.0, 0.0, 1.0))
	if _exterior_filter != null:
		_exterior_filter.cutoff_hz = lerpf(850.0, 18000.0, _door_proximity)

	_update_bed_targets()
	_bank.fade_beds(_f("fade_db_per_s") * delta)
	_update_brakes(accel)
	_update_rail_rhythm(delta)
	_update_heartbeat(delta)
	_update_occasional(delta)


# --------------------------------------------------------------------------- one-shots
## Plays the station announcement chime.
func play_chime() -> void:
	_bank.play(&"chime")


## Connecting door sliding open (true) or shut (false).
func play_door(open: bool) -> void:
	_bank.play(&"door_open" if open else &"door_close")


## A locked door's handle rattling.
func play_door_locked() -> void:
	_bank.play(&"door_locked")
	_caption("CAP_DOOR_LOCKED", 2.0)


## The guard's whistle: the train is about to leave.
func play_whistle() -> void:
	_bank.play(&"whistle")
	_caption("CAP_WHISTLE", 2.6)


## Plays one or two long horn blasts.
func play_horn(count: int = 1) -> void:
	_bank.play(&"horn")
	if count >= 2:
		_caption("CAP_HORN_TWO", 3.5)
		get_tree().create_timer(_f("horn_gap_s")).timeout.connect(_bank.play.bind(&"horn"))
	else:
		_caption("CAP_HORN_ONE", 2.8)


## The alarm chain: a pull, the valve, and the brakes biting.
func play_alarm_chain() -> void:
	_bank.play(&"alarm_chain")
	_caption("CAP_CHAIN", 3.0)


## One footstep on the steel floor; `running` steps are louder.
func play_footstep(running: bool) -> void:
	_bank.play(&"footstep", _f("footstep_run_db" if running else "footstep_db") + _rng.randf_range(-1.5, 1.5))


## Breathing in (true) or out (false) for the breathe action.
func play_breath(breathing_in: bool) -> void:
	_bank.play(&"breath_in" if breathing_in else &"breath_out")


## Horror stinger: &"screech" (something has changed) or &"drop" (taken / Coach 13).
func play_stinger(kind: StringName) -> void:
	_bank.play(&"stinger_drop" if kind == &"drop" else &"stinger_reveal")


## A random unintelligible whisper (Entities bus).
func play_whisper() -> void:
	_bank.play(&"whisper")
	_caption("CAP_WHISPER", 2.4)


## Phone vibrating in the pocket (a message arrived).
func play_phone_buzz() -> void:
	_bank.play(&"phone_buzz")


## Something taken off a seat or out of a pocket.
func play_chai() -> void:
	_bank.play(&"chai")


func play_pickup() -> void:
	_bank.play(&"paper")


## The TC's punch clipping a ticket.
func play_ticket_punch() -> void:
	_bank.play(&"ticket_punch")


# --------------------------------------------------------------------------- mixing
func _update_bed_targets() -> void:
	var spd_n: float = clampf(_speed_mps / _f("motor_ref_mps"), 0.0, 1.0)
	var roar_t: float = _roar()
	var wind_t: float = clampf((_speed_mps - _f("wind_min_speed_mps")) / _f("motor_ref_mps"), 0.0, 1.0) * _door_proximity
	var here: float = -_duck * _f("duck_db") # coach sounds step back while the loudspeaker talks
	var c13: bool = _in_coach13
	_bank.set_bed(&"motor", SILENT_DB if c13 else here + lerpf(_f("motor_db_idle"), _f("motor_db_full"), spd_n), lerpf(_f("motor_pitch_min"), _f("motor_pitch_max"), spd_n))
	_bank.set_bed(&"roar", SILENT_DB if c13 or roar_t <= 0.0 else here + lerpf(_f("roar_db_min"), _f("roar_db"), sqrt(roar_t)), lerpf(_f("roar_pitch_min"), _f("roar_pitch_max"), roar_t))
	_bank.set_bed(&"fan", SILENT_DB if c13 or not _fans_on else here + _f("fan_db"))
	_bank.set_bed(&"rain", SILENT_DB if c13 else here + lerpf(_f("rain_db_inside"), _f("rain_db_door"), _door_proximity))
	_bank.set_bed(&"roof", SILENT_DB if c13 else here + _f("roof_rain_db_halted" if _halted else "roof_rain_db"))
	_bank.set_bed(&"wind", SILENT_DB if c13 or wind_t <= 0.01 else here + lerpf(-36.0, _f("wind_db_max"), wind_t))
	_bank.set_bed(&"platform", here + _f("platform_db") if _halted and not c13 else SILENT_DB)
	_bank.set_bed(&"buzz", _f("buzz_db") if _lights_failing and not c13 else SILENT_DB)
	var drone_t: float = 1.0 if c13 else clampf((_dhadkan - _f("drone_from")) / (100.0 - _f("drone_from")), 0.0, 0.85)
	_bank.set_bed(&"drone", SILENT_DB if drone_t <= 0.0 else lerpf(_f("drone_db_min"), _f("drone_db_max"), sqrt(drone_t)))


func _roar() -> float:
	return clampf(inverse_lerp(_f("roar_start_mps"), _f("roar_full_mps"), _speed_mps), 0.0, 1.0)


func _update_brakes(accel_mps2: float) -> void:
	var moving: bool = _speed_mps > 0.3
	if moving and accel_mps2 < -_f("brake_squeal_decel_mps2") and _speed_mps < _f("brake_squeal_max_speed_mps"):
		if not _braking_squeal_played:
			_braking_squeal_played = true
			_bank.play(&"brake_squeal")
	elif accel_mps2 > 0.05:
		_braking_squeal_played = false
	if _was_moving and not moving and not _in_coach13:
		_bank.play(&"brake_air")
	_was_moving = moving


## Rail rhythm (specs §11.5): per joint, this bogie's two axles, then the next coach's bogie pair
## quieter and later. As the roar builds up the clicks sink into it.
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
	var spd_gain: float = lerpf(_f("rail_hit_db_slow"), _f("rail_hit_db_fast"), clampf(_speed_mps / 18.0, 0.0, 1.0))
	var db_jit: float = _f("rail_hit_db_jitter")
	var jit: float = _f("rail_hit_pitch_jitter")
	_bank.play(&"rail_joint", spd_gain + gain_offset_db + _roar() * _f("rail_hit_roar_duck_db") + _rng.randf_range(-db_jit, db_jit), _rng.randf_range(1.0 - jit, 1.0 + jit))


func _update_heartbeat(delta: float) -> void:
	var threshold: float = _f("heartbeat_threshold")
	if _dhadkan <= threshold:
		return
	_heartbeat_timer += delta
	if _heartbeat_timer >= 60.0 / (70.0 + _dhadkan * 0.9):
		_heartbeat_timer = 0.0
		_bank.play(&"heartbeat", lerpf(_f("heartbeat_db_min"), _f("heartbeat_db_max"), clampf((_dhadkan - threshold) / (100.0 - threshold), 0.0, 1.0)))


## Things that happen now and then: far thunder, somebody coughing, a tube that cannot make up its mind.
func _update_occasional(delta: float) -> void:
	if _in_coach13:
		return
	_thunder_timer -= delta
	if _thunder_timer <= 0.0:
		_thunder_timer = _between("thunder_interval")
		_thunder_left = _rng.randf_range(0.9, 3.2)
		lightning.emit()
	if _thunder_left > 0.0:
		_thunder_left -= delta
		if _thunder_left <= 0.0:
			_bank.play(&"thunder", _rng.randf_range(-6.0, 0.0))
		_caption("CAP_THUNDER", 2.5)
	_cough_timer -= delta
	if _cough_timer <= 0.0:
		_cough_timer = _between("cough_interval")
		if _company > 0 and not _speaking:
			_bank.play(&"cough", _rng.randf_range(-8.0, 0.0))
	if _lights_failing:
		_flicker_timer -= delta
		if _flicker_timer <= 0.0:
			_flicker_timer = _between("flicker_interval")
			_bank.play(&"light_flicker")


# --------------------------------------------------------------------------- helpers
func _f(key: String) -> float:
	return float(_t.get(key, 0.0))


func _between(key: String) -> float:
	return _rng.randf_range(_f(key + "_min_s"), _f(key + "_max_s"))


func _caption(key: String, seconds: float) -> void:
	Events.sound_caption_shown.emit(tr(key), seconds)


func _low_pass_of(bus_name: String) -> AudioEffectLowPassFilter:
	var i: int = AudioServer.get_bus_index(bus_name)
	return AudioServer.get_bus_effect(i, 0) as AudioEffectLowPassFilter if i >= 0 and AudioServer.get_bus_effect_count(i) > 0 else null
