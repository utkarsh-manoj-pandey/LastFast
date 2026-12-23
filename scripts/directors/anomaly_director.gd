## Schedules, applies (during blinks / out of view), resolves, and escalates anomalies.
class_name AnomalyDirector
extends Node

signal anomaly_effect_requested(anomaly_def: Dictionary, active: bool)

var active_anomalies: Array[Dictionary] = []
var pending_anomalies: Array[Dictionary] = []
## While true nothing new goes wrong (the first ride's lesson is still being given).
var held: bool = false
var _cooldowns: Dictionary = {}
var _rng: RandomNumberGenerator = RandomNumberGenerator.new()
var _pending_s: float = 0.0
var _pending_apply_s: float = 14.0


## Initializes the director with the run's dedicated anomaly RNG stream.
func setup(rng: RandomNumberGenerator) -> void:
	_rng = rng
	active_anomalies.clear()
	pending_anomalies.clear()
	_cooldowns.clear()
	_pending_apply_s = GameData.get_balance("guide", "pending_apply_s", 14.0)


## Picks anomalies for the newly started riding segment (specs §8.6).
func on_segment_started(night_rating: int, neend: float, dhadkan: float) -> void:
	if held:
		return
	for k_var: Variant in _cooldowns.keys():
		var k: String = str(k_var)
		var rem: int = int(_cooldowns[k]) - 1
		if rem <= 0:
			_cooldowns.erase(k)
		else:
			_cooldowns[k] = rem

	var budget: int = maxi(1, night_rating + int(floor(neend / 35.0)) + (1 if dhadkan > 80.0 else 0))
	var spent: int = 0

	while spent < budget:
		var candidate: Dictionary = _pick_weighted(night_rating, budget - spent)
		if candidate.is_empty():
			break
		var aid: String = str(candidate["id"])
		spent += int(candidate.get("cost", 1))
		_cooldowns[aid] = int(candidate.get("cooldown_segments", 2))
		if bool(candidate.get("requires_out_of_view", true)):
			pending_anomalies.append(candidate)
		else:
			_activate(candidate)


## Flushes pending out-of-view anomalies when the player blinks.
func on_blink() -> void:
	if pending_anomalies.is_empty():
		return
	var next_anom: Dictionary = pending_anomalies.pop_front()
	_activate(next_anom)


## The player has just walked into another coach: whatever was waiting is already there.
func flush_pending() -> void:
	if not held and not pending_anomalies.is_empty():
		_activate(pending_anomalies.pop_front() as Dictionary)


## Ticks timers on active anomalies and escalates ignored ones.
func tick(delta: float, force_apply_pending: bool) -> void:
	# Changes wait for a blink; an alert player who never blinks still gets them after a while.
	_pending_s = _pending_s + delta if not pending_anomalies.is_empty() else 0.0
	if not pending_anomalies.is_empty() and (force_apply_pending or _pending_s >= _pending_apply_s):
		_pending_s = 0.0
		_activate(pending_anomalies.pop_front() as Dictionary)

	for i: int in range(active_anomalies.size() - 1, -1, -1):
		var entry: Dictionary = active_anomalies[i]
		var rem: float = float(entry["remaining"]) - delta
		entry["remaining"] = rem
		if rem <= 0.0:
			var def: Dictionary = entry["def"] as Dictionary
			var esc_id: String = str(def.get("escalation", ""))
			active_anomalies.remove_at(i)
			anomaly_effect_requested.emit(def, false)
			Events.anomaly_resolved.emit(str(def["id"]), false)
			if esc_id != "" and GameData.anomalies_by_id.has(esc_id):
				_activate(GameData.anomalies_by_id[esc_id] as Dictionary)


## Attempts to resolve any active anomaly matching the player's action.
func try_resolve_with_action(action: String) -> bool:
	var resolved_any: bool = false
	for i: int in range(active_anomalies.size() - 1, -1, -1):
		var entry: Dictionary = active_anomalies[i]
		var def: Dictionary = entry["def"] as Dictionary
		if str(def.get("correct_response", "")) == action:
			active_anomalies.remove_at(i)
			anomaly_effect_requested.emit(def, false)
			Events.anomaly_resolved.emit(str(def["id"]), true)
			resolved_any = true
	return resolved_any


## The alarm chain: the train stops dead and so does everything that was wrong with it.
func resolve_all() -> void:
	pending_anomalies.clear()
	while not active_anomalies.is_empty():
		var def: Dictionary = active_anomalies.pop_back()["def"] as Dictionary
		anomaly_effect_requested.emit(def, false)
		Events.anomaly_resolved.emit(str(def["id"]), true)


## Falling asleep wipes the slate: every effect stops, with neither praise nor blame.
func clear() -> void:
	pending_anomalies.clear()
	while not active_anomalies.is_empty():
		anomaly_effect_requested.emit(active_anomalies.pop_back()["def"] as Dictionary, false)


## Returns true if a specific anomaly id is currently active.
func is_active(anomaly_id: String) -> bool:
	for entry: Dictionary in active_anomalies:
		var def: Dictionary = entry["def"] as Dictionary
		if str(def.get("id", "")) == anomaly_id:
			return true
	return false


func _activate(def: Dictionary) -> void:
	var aid: String = str(def["id"])
	if is_active(aid):
		return
	active_anomalies.append({
		"def": def,
		"remaining": float(def.get("timeout_s", 75.0)),
	})
	anomaly_effect_requested.emit(def, true)
	Events.anomaly_spawned.emit(aid)


func _pick_weighted(night_rating: int, remaining_budget: int) -> Dictionary:
	var eligible: Array[Dictionary] = []
	var total_weight: int = 0
	for a_var: Variant in GameData.anomalies:
		var a: Dictionary = a_var as Dictionary
		var aid: String = str(a["id"])
		if int(a.get("min_rating", 0)) > night_rating:
			continue
		if int(a.get("cost", 1)) > remaining_budget:
			continue
		if _cooldowns.has(aid) or is_active(aid):
			continue
		eligible.append(a)
		total_weight += int(a.get("weight", 1))
	if eligible.is_empty() or total_weight <= 0:
		return {}
	var roll: int = _rng.randi_range(1, total_weight)
	var acc: int = 0
	for a: Dictionary in eligible:
		acc += int(a.get("weight", 1))
		if roll <= acc:
			return a
	return eligible[0]
