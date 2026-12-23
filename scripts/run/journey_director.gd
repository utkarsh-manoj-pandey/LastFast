## Owns the run state machine, night clock (00:34->04:00), segments, and endings.
class_name JourneyDirector
extends Node

enum State { BOARDING, RIDING, APPROACHING, HALTED, COACH_13, ENDING }

var route: Route = null
var rng_streams: RngStreams = RngStreams.new()
var state: State = State.BOARDING
var current_stop_index: int = 0
var clock_minutes: float = 34.0
var segment_duration_s: float = 45.0
var segment_elapsed_s: float = 0.0
var approach_announced: bool = false
var player_on_platform: bool = false
var in_coach13: bool = false
var coach13_escapes: int = 0
var run_elapsed_s: float = 0.0
var coach_number: int = 7
## Lost things found on this run (SeasonPass keeps them).
var lore_found: Array[String] = []
## Seconds left in Coach 13 before the last light goes out.
var coach13_left_s: float = 0.0
var coach13_limit_s: float = 75.0

var _last_clock_int: int = -1
var _dawn_min: float = 240.0
var _approach_lead_s: float = 15.0
var _arrival_grace_s: float = 60.0
var _train: TrainController = null
var _player_state: PlayerState = null
var _anomaly_dir: AnomalyDirector = null
var _rules_sys: RulesSystem = null
var _announce_sys: AnnouncementSystem = null
var _audio_dir: AudioDirector = null


## Starts a run using the selected route and shareable seed text.
func start(
	p_route: Route,
	seed_text: String,
	p_train: TrainController,
	p_player: PlayerState,
	p_anom: AnomalyDirector,
	p_rules: RulesSystem,
	p_announce: AnnouncementSystem,
	p_audio: AudioDirector
) -> void:
	route = p_route
	rng_streams.setup(seed_text)
	_train = p_train
	_player_state = p_player
	_anomaly_dir = p_anom
	_rules_sys = p_rules
	_announce_sys = p_announce
	_audio_dir = p_audio

	clock_minutes = GameData.get_balance("clock", "start_min", 34.0)
	_dawn_min = GameData.get_balance("clock", "dawn_min", 240.0)
	_approach_lead_s = GameData.get_balance("train", "approach_lead_s", 15.0)
	_arrival_grace_s = GameData.get_balance("train", "arrival_grace_s", 60.0)
	current_stop_index = 0
	run_elapsed_s = 0.0
	coach13_escapes = 0
	in_coach13 = false
	coach13_limit_s = GameData.get_balance("coach13", "limit_s", 75.0)
	player_on_platform = false
	coach_number = int(GameData.get_balance("train", "start_coach", 7.0))
	lore_found.clear()

	_player_state.setup(route, rng_streams.stream("passengers"))
	_rules_sys.generate(rng_streams.stream("rules"), route.night_rating)
	_anomaly_dir.setup(rng_streams.stream("anomalies"))
	_announce_sys.setup(rng_streams.stream("announcements"))
	_audio_dir.setup(rng_streams.stream("audio_variation"))

	if not _train.halt_completed.is_connected(_on_halt_completed):
		_train.halt_completed.connect(_on_halt_completed)
	if not Events.player_taken.is_connected(_on_player_taken):
		Events.player_taken.connect(_on_player_taken)
	if not Events.blink_started.is_connected(_on_blink_started):
		Events.blink_started.connect(_on_blink_started)

	Events.run_started.emit(route, seed_text)
	_begin_next_segment()


## Advances the run state machine, clock, and directors each physics frame.
func tick(delta: float) -> void:
	if state == State.ENDING or route == null:
		return

	run_elapsed_s += delta
	_train.tick(delta)
	_player_state.tick(delta, _train.is_cruising(), in_coach13)

	if clock_minutes >= _dawn_min:
		trigger_ending("ending_first_local")
		return

	if state == State.COACH_13:
		coach13_left_s -= delta
		if coach13_left_s <= 0.0:
			trigger_ending("ending_pass_holder")
			return

	if state == State.RIDING or state == State.APPROACHING:
		segment_elapsed_s += delta
		var seg_min: float = _get_segment_timetable_min()
		var prev_min: float = clock_minutes
		clock_minutes += (seg_min / maxf(1.0, segment_duration_s)) * delta
		_emit_clock_if_changed(prev_min)

		var remaining: float = segment_duration_s - segment_elapsed_s
		if not approach_announced and remaining <= _approach_lead_s:
			approach_announced = true
			state = State.APPROACHING
			_train.begin_braking(maxf(_train.stopping_distance(), GameData.get_balance("train", "min_approach_m", 70.0)))
			var next_code: String = get_next_stop_code()
			var corr: String = _get_pending_announcement_corruption()
			var door_side: StringName = get_door_side_for_stop(next_code)
			_audio_dir.play_chime()
			_announce_sys.announce_next(next_code, door_side, corr)
			Events.station_approaching.emit(next_code, door_side)

		# Arrive when the train rests on the platform's stopping mark (the timer is only a safety net).
		if approach_announced and (_train.is_stopped_at_mark() or segment_elapsed_s >= segment_duration_s + _arrival_grace_s):
			_arrive_at_next_stop()

	_anomaly_dir.tick(delta, false)


## Returns the next station code along the route.
func get_next_stop_code() -> String:
	if route == null or current_stop_index + 1 >= route.all_stops.size():
		return ""
	return route.all_stops[current_stop_index + 1]


## Returns the current station code.
func get_current_stop_code() -> String:
	if route == null or current_stop_index >= route.all_stops.size():
		return ""
	return route.all_stops[current_stop_index]


## Returns the active biome id for the current or approaching station.
func get_current_biome() -> String:
	var code: String = get_next_stop_code()
	if code == "":
		code = get_current_stop_code()
	var st: Dictionary = Network.get_station(code)
	return str(st.get("biome", "harbour_docks"))


## Returns the platform side (&"left" / &"right" / &"both" / &"none") at a station for the
## route leg the train is on there: stations.json keys are "<LINE>_<BRANCH>:<up|down>".
func get_door_side_for_stop(station_code: String) -> StringName:
	var st: Dictionary = Network.get_station(station_code)
	var ds: Dictionary = st.get("door_side", {}) as Dictionary
	var leg: RouteLeg = _leg_arriving_at(station_code)
	if leg != null:
		var suffix: String = ":" + leg.direction
		for k: Variant in ds.keys():
			var key: String = str(k)
			if key.begins_with(leg.line_id + "_") and key.ends_with(suffix):
				return StringName(str(ds[k]))
	return &"left"


## The route leg on which the train pulls into `station_code` (the boarding leg at the origin).
func _leg_arriving_at(station_code: String) -> RouteLeg:
	if route == null:
		return null
	for leg: RouteLeg in route.legs:
		var idx: int = leg.stops.find(station_code)
		if idx > 0:
			return leg
	for leg: RouteLeg in route.legs:
		if leg.stops.has(station_code):
			return leg
	return null


## Stops still ahead, the destination included.
func stops_left() -> int:
	return maxi(0, route.all_stops.size() - 1 - current_stop_index) if route != null else 0


## 0..1 of the whole ride, moving smoothly between stops.
func progress() -> float:
	if route == null or route.all_stops.size() < 2:
		return 0.0
	var part: float = clampf(segment_elapsed_s / maxf(segment_duration_s, 1.0), 0.0, 1.0) if state != State.HALTED else 0.0
	return clampf((float(current_stop_index) + part) / float(route.all_stops.size() - 1), 0.0, 1.0)


## Roughly how long, in real seconds, until the train stands at the destination.
func seconds_left() -> float:
	var n: int = stops_left()
	if n == 0:
		return 0.0
	var lead: float = get_halt_remaining() + segment_duration_s if state == State.HALTED else maxf(0.0, segment_duration_s - segment_elapsed_s)
	return lead + float(n - 1) * (segment_duration_s + _mean_halt_s())


## 0..1 of Coach 13 that has gone dark behind the player.
func coach13_dark() -> float:
	return clampf(1.0 - coach13_left_s / maxf(coach13_limit_s, 1.0), 0.0, 1.0)


## The alarm chain costs minutes of the night, like it does in the timetable.
func on_chain_pulled() -> void:
	clock_minutes += GameData.get_balance("clock", "chain_pull_cost_min", 6.0)


## Seconds before the train leaves the current halt (0 when not halted).
func get_halt_remaining() -> float:
	return _train.get_halt_remaining() if state == State.HALTED and _train != null else 0.0


## True while halted at the run's destination station.
func is_at_destination() -> bool:
	return state == State.HALTED and route != null and get_current_stop_code() == route.destination


## Escapes Coach 13 back into the ride with a night-clock penalty.
func escape_coach13() -> void:
	if state != State.COACH_13:
		return
	in_coach13 = false
	coach13_escapes += 1
	clock_minutes += GameData.get_balance("clock", "coach13_cost_min", 30.0)
	_player_state.neend = 42.0
	_player_state.add_dhadkan(18.0)
	_player_state.battery = maxf(4.0, _player_state.battery - 3.0)
	state = State.RIDING
	_train.depart(19.0)
	Events.coach13_escaped.emit()


## Ends the run and persists SeasonPass progress.
func trigger_ending(ending_id: String) -> void:
	if state == State.ENDING:
		return
	state = State.ENDING
	var res: RunResult = RunResult.new()
	res.seed_text = rng_streams.seed_text
	res.origin = route.origin if route != null else ""
	res.destination = route.destination if route != null else ""
	res.ending_id = ending_id
	res.night_rating = route.night_rating if route != null else 0
	res.coach13_escapes = coach13_escapes
	res.duration_s = run_elapsed_s
	res.lore_found = lore_found
	res.rules_broken = _rules_sys.broken_count if _rules_sys != null else 0
	if route != null:
		res.stops_total = route.all_stops.size() - 1
		res.stops_ridden = mini(current_stop_index, res.stops_total)
		for leg: RouteLeg in route.legs:
			if not res.line_ids.has(leg.line_id):
				res.line_ids.append(leg.line_id)
	SeasonPass.record_run(res)
	SceneRouter.last_ending_id = ending_id
	SceneRouter.last_result = res
	Events.ending_triggered.emit(ending_id)


func _begin_next_segment() -> void:
	if current_stop_index >= route.all_stops.size() - 1:
		trigger_ending("ending_carshed")
		return
	segment_duration_s = segment_seconds(route)
	segment_elapsed_s = 0.0
	approach_announced = false
	state = State.RIDING
	_train.depart(21.0)
	_anomaly_dir.on_segment_started(route.night_rating, _player_state.neend, _player_state.dhadkan)


## Real seconds between two stops of `r`.
static func segment_seconds(r: Route) -> float:
	var dkm: float = maxf(0.8, r.total_km / maxf(1.0, float(r.all_stops.size() - 1)))
	return clampf(GameData.get_balance("segment", "base_s", 28.0) + GameData.get_balance("segment", "per_km_s", 14.0) * dkm,
		GameData.get_balance("segment", "min_s", 38.0), GameData.get_balance("segment", "max_s", 120.0))


## How many minutes of play the whole ride takes: the one number the menu, the map and the ride show.
static func play_minutes(r: Route) -> int:
	var n: int = r.all_stops.size() - 1
	return int(ceil((float(n) * segment_seconds(r) + float(maxi(0, n - 1)) * _mean_halt_s()) / 60.0))


func _arrive_at_next_stop() -> void:
	current_stop_index += 1
	var code: String = get_current_stop_code()
	state = State.HALTED
	var halt_rng: RandomNumberGenerator = rng_streams.stream("stations")
	var span: Array = _halt_span()
	var halt_s: float = halt_rng.randf_range(float(span[0]), float(span[1]))
	if code == route.destination:
		halt_s += GameData.get_balance("train", "destination_extra_halt_s", 8.0)
	_train.enter_halt(halt_s)
	Events.station_arrived.emit(code)


static func _halt_span() -> Array:
	return (GameData.balance.get("train", {}) as Dictionary).get("halt_s", [20.0, 30.0]) as Array


static func _mean_halt_s() -> float:
	var span: Array = _halt_span()
	return (float(span[0]) + float(span[1])) * 0.5


func _on_halt_completed() -> void:
	var code: String = get_current_stop_code()
	if code == route.destination:
		if player_on_platform:
			trigger_ending("ending_ghar")
		else:
			_audio_dir.play_horn(1)
			trigger_ending("ending_carshed")
		return
	if player_on_platform:
		# Off the train at an intermediate station when it pulls out: left behind on a
		# platform the Last Fast never comes back to (README §8, Ending 5).
		trigger_ending("ending_ghost_platform")
		return
	Events.station_departed.emit(code)
	_begin_next_segment()


func _on_player_taken(_cause: String) -> void:
	if state == State.COACH_13 or state == State.ENDING:
		return
	state = State.COACH_13
	in_coach13 = true
	coach13_left_s = coach13_limit_s
	_train.begin_braking()
	_audio_dir.play_horn(2)
	_anomaly_dir.clear()
	Events.coach13_entered.emit()


func _on_blink_started(_duration: float) -> void:
	if state == State.RIDING:
		_anomaly_dir.on_blink()


func _get_segment_timetable_min() -> float:
	if route == null or route.all_stops.size() <= 1:
		return 3.0
	return maxf(1.5, route.total_timetable_min / float(route.all_stops.size() - 1))


func _get_pending_announcement_corruption() -> String:
	if _anomaly_dir.is_active("anom_announce_wrong_station"):
		return "wrong_station"
	if _anomaly_dir.is_active("anom_announce_both_doors"):
		return "both_doors"
	if _anomaly_dir.is_active("anom_announce_no_doors"):
		return "no_doors"
	if _anomaly_dir.is_active("anom_announce_pitch_drop"):
		return "pitch_drop"
	return ""


func _emit_clock_if_changed(_prev: float) -> void:
	var now_int: int = int(floor(clock_minutes))
	if now_int != _last_clock_int:
		_last_clock_int = now_int
		Events.clock_changed.emit(now_int)
