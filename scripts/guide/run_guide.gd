## Everything that keeps the player from being lost: the first ride's lesson, the cards that say
## what is wrong and what to do, the journey strip, the three lost things, the notes. It watches
## the run and talks to the HUD; the rules of the game stay in their own systems.
class_name RunGuide
extends Node

const DATA_PATH: String = "res://data/guide.json"
const _NOTHING: Dictionary = {}
const RULES_AT: Vector3 = Vector3(-1.13, 1.37, 0.944)

var primer: Primer = Primer.new()
var watcher: ResponseWatcher = ResponseWatcher.new()
var lost: LostProperty = null
var people: RunEvents = RunEvents.new()
var chai: ChaiStall = ChaiStall.new()
var station: StationSlot = null

var _hud: Hud = null
var _journey: JourneyDirector = null
var _player: PlayerController = null
var _state: PlayerState = null
var _coach: CoachBuilder = null
var _anoms: AnomalyDirector = null
var _rules: RulesSystem = null
var _audio: AudioDirector = null

var _doc: Dictionary = {}
var _dest: String = ""
var _rules_read: bool = false
var _struck: Array[int] = []
var _found_lines: Array = []
var _broken_now: Dictionary = {} # rules already reported in this stretch of the ride
var _last_pos: Vector3 = Vector3.ZERO
var _last_yaw: float = 0.0
var _last_pitch: float = 0.0
var _near_rules: Dictionary = {}
var _near_thing: Dictionary = {}
var _near_alarm: Dictionary = {}
var _near_chai: Dictionary = {}
var _ui_s: float = 0.0
var _clue_action: Dictionary = {} # active anomaly id → action it wants
var _over_water: bool = false
var _at_home: bool = false


func setup(hud: Hud, journey: JourneyDirector, player: PlayerController, state: PlayerState, coach: CoachBuilder,
		anoms: AnomalyDirector, rules: RulesSystem, audio: AudioDirector) -> void:
	_hud = hud
	_journey = journey
	_player = player
	_state = state
	_coach = coach
	_anoms = anoms
	_rules = rules
	_audio = audio
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(DATA_PATH))
	_doc = parsed as Dictionary if parsed is Dictionary else {}
	_dest = Network.local_name(journey.route.destination)
	_near_rules = {"action": &"read_rules", "prompt": tr("PROMPT_READ_RULES")}
	_near_thing = {"action": &"pick_up", "prompt": ""}
	_near_alarm = {"action": &"pull_chain", "prompt": tr("UI_PROMPT_CHAIN")}
	_near_chai = {"action": &"buy_chai", "prompt": tr("PROMPT_CHAI")}
	chai.setup(_doc.get("chaiwala_lines", []) as Array)
	hud.guide.hint_delay_s = _b("hint_delay_s")
	hud.guide.result_s = _b("result_card_s")
	hud.guide.hints_on = Config.show_hints
	watcher.look_down_rad = _b("look_down_rad")
	watcher.setup(_doc.get("action_hold_s", {}) as Dictionary)
	watcher.satisfied.connect(func(action: String) -> void: _anoms.try_resolve_with_action(action))
	lost = LostProperty.new()
	coach.add_child(lost)
	lost.setup(GameData.lost_items, journey.coach_number, player.rake_coaches, journey.rng_streams.stream("lost_property"))
	add_child(people)
	people.setup(coach.npcs, rules, state, journey.rng_streams.stream("people"), _doc.get("constable_lines", []) as Array)
	people.check_started.connect(_on_check_started)
	people.check_finished.connect(func(_good: bool) -> void: _show_mission())
	Events.anomaly_spawned.connect(_on_anomaly_spawned)
	Events.anomaly_resolved.connect(_on_anomaly_resolved)
	Events.rule_broken.connect(_on_rule_broken)
	Events.coach13_entered.connect(_on_coach13)
	Events.station_departed.connect(_on_departed)
	hud.skip_guide_requested.connect(primer.skip)
	primer.auto_s = _b("primer_auto_s")
	primer.done_s = _b("primer_done_s")
	primer.look_need_rad = _b("look_need_rad")
	primer.walk_need_m = _b("walk_need_m")
	primer.step_changed.connect(_on_step)
	primer.finished.connect(_on_primer_finished)
	hud.journey.set_goal(tr("TRIP_GET_OFF") % _dest)


## Starts the lesson on the first ride (or when asked for again in the settings).
func begin(delay_s: float) -> void:
	_last_pos = _player.position
	if not wants_primer():
		return
	_anoms.held = true
	get_tree().create_timer(delay_s + _b("primer_delay_s")).timeout.connect(func() -> void:
		primer.start(_doc.get("primer", []) as Array))


static func wants_primer() -> bool:
	return not bool(SeasonPass.data.get("primer_done", false))


## The player is now in coach `n`; `end` is the way they went (−1 forward, +1 back, 0 at the start).
func on_coach_entered(n: int, end: int) -> void:
	lost.dress(n, _coach.crowd.taken)
	if end != 0:
		primer.complete("gate")
		people.on_coach_left()
	if end < 0:
		_anoms.try_resolve_with_action("move_coach_forward_at_halt")
	_anoms.flush_pending()
	_show_mission()


func on_phone(open: bool) -> void:
	_hud.guide.step_aside(open)
	if open:
		primer.complete("phone")
		_anoms.try_resolve_with_action("check_phone")


func on_ticket(open: bool, valid: bool) -> void:
	if not open:
		return
	primer.complete("ticket")
	people.show_ticket(valid)
	_anoms.try_resolve_with_action("check_ticket")


func on_posture(posture: StringName) -> void:
	if posture == &"strap":
		primer.complete("sleep")
	elif posture == &"sit":
		_report(&"player_sat_when_sleepy", {"neend_above_60": _state.neend > 60.0})
		var seat: int = _player.seat_index
		if seat >= 0 and int((CoachLayout.seats()[seat] as Dictionary)["slot"]) == 0:
			_report(&"player_sat_window_seat", {"segment_crossed_water": _over_water})
	elif posture == &"door":
		_report(&"player_at_open_door", {"announcement_corrupted": _anoms.is_active("anom_announce_wrong_station") or _anoms.is_active("anom_announce_both_doors")})


## E on something close by. Returns true when it was ours.
func interact(action: StringName) -> bool:
	if action == &"read_rules":
		_rules_read = true
		primer.complete("rules")
		toggle_journal(true)
		return true
	if action == &"pick_up":
		_pick_up()
		return true
	if action == &"buy_chai":
		_audio.play_chai()
		station.pour()
		Events.subtitle_shown.emit(tr("FILM_CHAIWALA"), "", tr(chai.drink(_state)), GameData.get_balance("people", "speech_s", 4.5))
		return true
	return false


func toggle_journal(force_open: bool = false) -> void:
	if _hud.journal.is_open() and not force_open:
		_hud.journal.close()
		return
	var lines: PackedStringArray = PackedStringArray()
	if _rules_read:
		for r: Dictionary in _rules.active_rules:
			lines.append(tr(str(r.get("text_key", ""))))
	_hud.journal.open(lines, _struck, _found_lines, _rules.broken_count)


func tick(delta: float, halted: bool) -> void:
	_watch_player(delta)
	primer.tick(delta)
	people.tick(delta, _player.position.z, not halted and not _journey.in_coach13 and not primer.is_running() and _anoms.active_anomalies.is_empty())
	if _coach.npcs.constable_near(_player.position, GameData.get_balance("people", "constable_calm_m", 3.5)):
		_state.add_dhadkan(GameData.get_balance("people", "constable_calm_per_s", -0.9) * delta)
	if _state.torch_on and _anoms.is_active("anom_lights_flicker_heavy"):
		_report(&"player_torch_on", {"lights_flickering_out": true})
	_update_nearby(halted)
	_ui_s -= delta
	if _ui_s <= 0.0:
		_ui_s = 0.1
		_update_strip(halted)
		_update_clues()


# --- what the player is doing ------------------------------------------------------------------

func _watch_player(delta: float) -> void:
	var yaw: float = _player.rotation.y
	if primer.is_running():
		primer.add_look(angle_difference(_last_yaw, yaw))
		primer.add_look(_player.look_pitch - _last_pitch)
		if not _player.is_stepping():
			primer.add_walk(Vector2(_player.position.x - _last_pos.x, _player.position.z - _last_pos.z).length())
	_last_yaw = yaw
	_last_pitch = _player.look_pitch
	_last_pos = _player.position
	if _clue_action.is_empty():
		return
	watcher.torch_on = _state.torch_on
	watcher.breathing = _state.breathing
	watcher.pitch = _player.look_pitch
	watcher.posture = _state.posture
	watcher.door_proximity = _player.get_door_proximity()
	watcher.facing_person = _facing_person()
	watcher.tick(delta)


func _facing_person() -> bool:
	var fwd: Vector3 = -_player.transform.basis.z
	var reach: float = _b("face_person_m")
	var cone: float = _b("face_person_cos")
	for p: CoachCrowd.Person in _coach.crowd.present:
		var to: Vector3 = p.home.origin - _player.position
		to.y = 0.0
		var d: float = to.length()
		if p.root.visible and d < reach and d > 0.2 and fwd.dot(to / d) > cone:
			return true
	return false


func _update_nearby(halted: bool) -> void:
	var thing: LostProperty.Thing = lost.in_reach(_player.position, _b("pickup_reach_m")) if not _journey.in_coach13 else null
	if thing != null:
		_near_thing["prompt"] = tr("PROMPT_PICK_UP") % tr(str(thing.def.get("title_key", "")))
		_player.nearby = _near_thing
		return
	if halted and _player.is_outside():
		var open: bool = not _at_home and station != null and chai.in_reach(station.counter(), _player.position, -_player.transform.basis.z)
		_player.nearby = _near_chai if open else _NOTHING
		return
	var to: Vector3 = RULES_AT - _player.position
	to.y = 0.0
	var d: float = to.length()
	var near: bool = d < _b("rules_reach_m") and _player.position.z < RULES_AT.z and -_player.transform.basis.z.dot(to / maxf(d, 0.01)) > 0.5
	if near and not _journey.in_coach13:
		_player.nearby = _near_rules
	elif not halted and not _journey.in_coach13 and _coach.alarm_in_reach(_player.position, _player.look_pitch, _b("alarm_reach_m")):
		_player.nearby = _near_alarm
	else:
		_player.nearby = _NOTHING


# --- lost things -------------------------------------------------------------------------------

func _pick_up() -> void:
	var t: LostProperty.Thing = lost.in_reach(_player.position, _b("pickup_reach_m") * 1.3)
	if t == null:
		return
	lost.take(t)
	var body: String = tr(str(t.def.get("text_key", "")))
	var effect: Dictionary = t.def.get("effect", {}) as Dictionary
	if effect.has("neend"):
		_state.add_neend(float(effect["neend"]))
	if bool(effect.get("reveal_false_rule", false)):
		var i: int = false_rule_index()
		if i >= 0 and not _struck.has(i):
			_struck.append(i)
		body = body % (i + 1)
	if bool(effect.get("coach13_key", false)):
		_journey.coach13_limit_s = GameData.get_balance("coach13", "key_limit_s", 150.0)
	var title: String = tr(str(t.def.get("title_key", "")))
	_found_lines.append([title, body])
	if not _journey.lore_found.has(str(t.def.get("id", ""))):
		_journey.lore_found.append(str(t.def.get("id", "")))
	_audio.play_pickup()
	_hud.notify(title.to_upper(), body, 9.0)
	_hud.show_caption(tr(str(t.def.get("got_key", ""))), 6.0)
	_show_mission()


## Place on the wall sheet of the first rule that is a lie, or −1.
func false_rule_index() -> int:
	for i: int in range(_rules.active_rules.size()):
		if _rules.is_false_rule(str(_rules.active_rules[i].get("id", ""))):
			return i
	return -1


# --- HUD ---------------------------------------------------------------------------------------

func _show_mission() -> void:
	if people.is_waiting_for_ticket():
		return
	var n: int = lost.found_count()
	if n >= lost.things.size():
		_hud.journey.set_mission(tr("MISSION_LOST_DONE"), "")
	else:
		_hud.journey.set_mission(tr("MISSION_LOST") % n, tr("MISSION_LOST_HERE") if lost.is_here() else tr("MISSION_LOST_HINT") % lost.next_coach())


func _update_strip(halted: bool) -> void:
	if _at_home:
		return
	var j: HudJourney = _hud.journey
	j.set_strip_visible(not _journey.in_coach13)
	if _journey.in_coach13:
		j.set_goal(tr("OBJ_COACH13"), true)
		return
	var here: bool = _journey.is_at_destination()
	var late: bool = halted and _player.is_outside() and _journey.get_halt_remaining() < _b("get_back_on_s")
	j.set_goal(tr("TRIP_HERE") if here else (tr("OBJ_GET_BACK_ON") if late else tr("TRIP_GET_OFF") % _dest), here or late)
	var stops: int = _journey.route.all_stops.size()
	var left: int = _journey.stops_left()
	var mins: int = maxi(1, int(ceil(_journey.seconds_left() / 60.0)))
	var text: String = "" if left <= 0 else (tr("TRIP_LEFT_ONE") % mins if left == 1 else tr("TRIP_LEFT") % [left, mins])
	j.set_trip(stops, _journey.progress() * float(stops - 1), text, UiTheme.AMBER)


func _update_clues() -> void:
	for e: Dictionary in _anoms.active_anomalies:
		var id: String = str((e["def"] as Dictionary).get("id", ""))
		_hud.guide.update_clue(id, float(e["remaining"]), watcher.progress(str(_clue_action.get(id, ""))))


func _on_anomaly_spawned(id: String) -> void:
	var def: Dictionary = GameData.anomalies_by_id.get(id, {}) as Dictionary
	var action: String = str(def.get("correct_response", ""))
	_clue_action[id] = action
	watcher.watch(action)
	var clue: String = str((_doc.get("clues", {}) as Dictionary).get(id, ""))
	var act: String = str((_doc.get("actions", {}) as Dictionary).get(action, ""))
	if clue != "" and act != "":
		_hud.guide.add_clue(id, tr(clue), tr(act), float(def.get("timeout_s", _b("clue_bar_s"))))


func _on_anomaly_resolved(id: String, good: bool) -> void:
	var action: String = str(_clue_action.get(id, ""))
	_clue_action.erase(id)
	if not _clue_action.values().has(action):
		watcher.unwatch(action)
	_hud.guide.close_clue(id, good)
	_state.add_dhadkan(_b("solve_dhadkan") if good else _b("fail_dhadkan"))
	_state.add_neend(_b("solve_neend") if good else _b("fail_neend"))
	if good and id == "anom_ticket_corrupt_date":
		_state.ticket.repair(_journey.route.destination) # you looked in time; the ink settles
	if not good and id == "anom_fan_reverse":
		_report(&"player_stayed_coach", {"anomaly_active_fan_reverse": true})


## The ride is won: only the way to the stairs is left on screen.
func on_home() -> void:
	_at_home = true
	_on_coach13()
	primer.skip()
	_hud.journey.set_goal(tr("TRIP_HOME"), true)
	_hud.journey.set_strip_visible(false)


## Down here there is one thing to do; nothing from upstairs matters.
func _on_coach13() -> void:
	for action: Variant in _clue_action.values():
		watcher.unwatch(str(action))
	_clue_action.clear()
	_hud.guide.clear_clues()


func _on_departed(_code: String) -> void:
	_broken_now.clear()
	chai.reopen()
	_over_water = _journey.get_current_biome() in ["creek_bridge", "sea_front"]
	people.on_segment()
	if not _player.is_outside():
		_anoms.try_resolve_with_action("stay_on_train")


func _on_check_started(faceless: bool) -> void:
	_hud.journey.set_mission(tr("MISSION_TICKET_BLANK" if faceless else "MISSION_TICKET"), "")
	_audio.play_ticket_punch()


func _report(action: StringName, context: Dictionary) -> void:
	if _broken_now.has(action):
		return
	if not _rules.report(action, context).is_empty():
		_broken_now[action] = true


func _on_rule_broken(id: String) -> void:
	for r: Dictionary in _rules.active_rules:
		if str(r.get("id", "")) == id:
			_state.add_dhadkan(float((r.get("on_break", {}) as Dictionary).get("dhadkan", 10.0)))
			_hud.notify(tr("HUD_RULE_BROKEN"), tr(str(r.get("text_key", ""))), 5.0)


func _on_step(i: int) -> void:
	var s: Dictionary = primer.steps[i] as Dictionary
	var body: String = tr(str(s.get("body_key", "")))
	if str(s.get("id", "")) == Primer.LAST_STEP:
		body = body % [_journey.stops_left(), _dest]
	_hud.guide.show_step(tr("GUIDE_KICKER") % [i + 1, primer.steps.size()], tr(str(s.get("title_key", ""))), body, s.get("keys", []) as Array)


func _on_primer_finished(_skipped: bool) -> void:
	_hud.guide.hide_primer()
	_anoms.held = false
	SeasonPass.data["primer_done"] = true
	SeasonPass.save_pass()


static func _b(key: String) -> float:
	return GameData.get_balance("guide", key, 1.0)
