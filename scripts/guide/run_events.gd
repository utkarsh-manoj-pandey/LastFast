## People who want something from the player: the checker and his ticket, the constable and his
## advice. Decides when they come and what follows; the talking goes through subtitles.
class_name RunEvents
extends Node

signal check_started(faceless: bool)
signal check_finished(good: bool)

var npcs: CoachNpcs = null
var rules: RulesSystem = null
var state: PlayerState = null
var rng: RandomNumberGenerator = null
var lines: Array = []

var _segments: int = 0
var _next_check: int = 2
var _pending_check: bool = false
var _wait_s: float = -1.0
var _line_i: int = 0


func setup(p_npcs: CoachNpcs, p_rules: RulesSystem, p_state: PlayerState, p_rng: RandomNumberGenerator, p_lines: Array) -> void:
	npcs = p_npcs
	rules = p_rules
	state = p_state
	rng = p_rng
	lines = p_lines
	_line_i = rng.randi_range(0, maxi(0, lines.size() - 1))
	_next_check = int(_b("first_check_segment"))
	npcs.ticket_demanded.connect(_on_demanded)
	npcs.constable_spoke.connect(_on_constable)


## Called at every departure.
func on_segment() -> void:
	_segments += 1
	if _segments >= _next_check:
		_next_check = _segments + int(_b("check_every_segments"))
		_pending_check = true


func is_waiting_for_ticket() -> bool:
	return _wait_s >= 0.0


func tick(delta: float, player_z: float, calm: bool) -> void:
	if _pending_check and calm:
		var blank: bool = _segments > int(_b("first_check_segment")) and rng.randf() < _b("faceless_chance")
		if npcs.start_check(player_z, blank):
			_pending_check = false
	if _wait_s >= 0.0:
		_wait_s -= delta
		if _wait_s < 0.0:
			_finish(false)


## The player has taken the ticket out in front of him.
func show_ticket(valid: bool) -> bool:
	if _wait_s < 0.0:
		return false
	_finish(true, valid)
	return true


## Leaving the coach ends a check: he forgets, or he remembers.
func on_coach_left() -> void:
	if _wait_s >= 0.0:
		_finish(false)
	_wait_s = -1.0


func _on_demanded(faceless: bool) -> void:
	_wait_s = _b("faceless_wait_s") if faceless else _b("ticket_wait_s")
	if not faceless:
		_say("SAY_TC_ASK")
	check_started.emit(faceless)


func _finish(shown: bool, valid: bool = true) -> void:
	var blank: bool = npcs.checker_faceless
	_wait_s = -1.0
	var good: bool = shown != blank
	if blank:
		_say("SAY_BLANK_TOOK" if shown else "SAY_BLANK_LEFT")
		if shown:
			rules.report(&"player_showed_ticket", {"tc_has_no_face": true})
	else:
		_say(("SAY_TC_OK" if valid else "SAY_TC_OLD") if shown else "SAY_TC_NONE")
		Events.ticket_checked.emit(shown and valid)
	state.add_dhadkan(_b("check_good_dhadkan") if good else _b("check_bad_dhadkan"))
	npcs.end_check()
	check_finished.emit(good)


func _on_constable() -> void:
	if lines.is_empty():
		return
	Events.subtitle_shown.emit(tr("NPC_CONSTABLE"), "", tr(str(lines[_line_i % lines.size()])), _b("speech_s"))
	_line_i += 1


func _say(key: String) -> void:
	var who: String = "" if key.begins_with("SAY_BLANK") else tr("NPC_TC")
	Events.subtitle_shown.emit(who, "", tr(key), _b("speech_s"))


static func _b(key: String) -> float:
	return GameData.get_balance("people", key, 1.0)
