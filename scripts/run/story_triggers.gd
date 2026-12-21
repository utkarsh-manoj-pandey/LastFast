## Pure logic: decides when each lore message (data/lore/messages.json) reaches the phone.
## Triggers: "run_start", "anomaly_first", any named event, and "neend_<n>" (Neend ≥ n).
## Each message is delivered at most once per run.
class_name StoryTriggers
extends RefCounted

var _messages: Array[Dictionary] = []
var _delivered: Dictionary = {}
## Lowest undelivered "neend_<n>" threshold (INF when none) — lets callers skip per-frame checks.
var next_neend: float = INF


func setup(messages: Array) -> void:
	_messages.clear()
	_delivered.clear()
	for m: Variant in messages:
		if m is Dictionary:
			_messages.append(m as Dictionary)
	_update_next_neend()


## Messages for a named trigger that have not been delivered yet (and marks them delivered).
func fire(trigger: String) -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	for m: Dictionary in _messages:
		if str(m.get("trigger", "")) == trigger:
			_take(m, out)
	return out


## Messages whose "neend_<n>" threshold has been reached.
func check_neend(neend: float) -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	for m: Dictionary in _messages:
		var trig: String = str(m.get("trigger", ""))
		if trig.begins_with("neend_") and neend >= trig.trim_prefix("neend_").to_float():
			_take(m, out)
	return out


func is_delivered(id: String) -> bool:
	return _delivered.has(id)


func _take(m: Dictionary, out: Array[Dictionary]) -> void:
	var id: String = str(m.get("id", ""))
	if _delivered.has(id):
		return
	_delivered[id] = true
	out.append(m)
	_update_next_neend()


func _update_next_neend() -> void:
	next_neend = INF
	for m: Dictionary in _messages:
		var trig: String = str(m.get("trigger", ""))
		if trig.begins_with("neend_") and not _delivered.has(str(m.get("id", ""))):
			next_neend = minf(next_neend, trig.trim_prefix("neend_").to_float())
