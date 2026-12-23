## Notices when the player is doing what an anomaly asks for. Some answers are a key press; the
## others are a way of behaving (torch off, eyes down, away from the door) kept up for a moment.
class_name ResponseWatcher
extends RefCounted

signal satisfied(action: String)

# What the player is doing right now; Run fills these in before every tick.
var torch_on: bool = false
var breathing: bool = false
var facing_person: bool = false
var pitch: float = 0.0
var door_proximity: float = 0.0
var posture: StringName = &"stand"

var look_down_rad: float = 0.55
var door_far: float = 0.25

var _hold_s: Dictionary = {}
var _held: Dictionary = {} # action → seconds kept up so far


## `hold_s`: action → seconds it must be kept up (data/guide.json).
func setup(hold_s: Dictionary) -> void:
	_hold_s = hold_s
	_held.clear()


func watch(action: String) -> void:
	if _hold_s.has(action) and not _held.has(action):
		_held[action] = 0.0


func unwatch(action: String) -> void:
	_held.erase(action)


func is_watching(action: String) -> bool:
	return _held.has(action)


## 0..1 how much of `action` is done.
func progress(action: String) -> float:
	if not _held.has(action):
		return 0.0
	return clampf(float(_held[action]) / maxf(float(_hold_s[action]), 0.01), 0.0, 1.0)


func tick(delta: float) -> void:
	if _held.is_empty():
		return
	for action: String in _held:
		if not _doing(action):
			_held[action] = 0.0
			continue
		_held[action] = float(_held[action]) + delta
		if float(_held[action]) >= float(_hold_s[action]):
			_held.erase(action)
			satisfied.emit(action)
			return # the dictionary changed; the rest wait one tick


func _doing(action: String) -> bool:
	match action:
		"turn_off_torch":
			return not torch_on
		"hold_breathe":
			return breathing
		"look_away":
			return not facing_person
		"look_down":
			return pitch < -look_down_rad
		"stay_away_door":
			return door_proximity <= door_far and posture != &"door"
		"stand_up":
			return posture != &"sit"
		"hold_strap":
			return posture == &"strap"
		"stand_at_door":
			return posture == &"door"
	return false
