## The first ride's lesson: one short instruction at a time. A step ends when the player does the
## thing (even if they did it before being asked) or after a while, so nobody can get stuck on it.
class_name Primer
extends RefCounted

signal step_changed(index: int)
signal finished(skipped: bool)

const LAST_STEP: String = "done"

var steps: Array = []
var index: int = -1
var auto_s: float = 45.0
var done_s: float = 8.0
var min_s: float = 1.6
var look_need_rad: float = 1.4
var walk_need_m: float = 3.0

var _done: Dictionary = {}
var _step_s: float = 0.0
var _looked: float = 0.0
var _walked: float = 0.0


func start(p_steps: Array) -> void:
	steps = p_steps
	index = -1
	_done.clear()
	_looked = 0.0
	_walked = 0.0
	_next()


func is_running() -> bool:
	return index >= 0 and index < steps.size()


## Id of the step on screen, or "" when the lesson is over.
func current() -> String:
	return str((steps[index] as Dictionary).get("id", "")) if is_running() else ""


## The player has done the thing a step teaches.
func complete(id: String) -> void:
	if is_running():
		_done[id] = true


func add_look(rad: float) -> void:
	_looked += absf(rad)
	if _looked >= look_need_rad:
		complete("look")


func add_walk(metres: float) -> void:
	_walked += metres
	if _walked >= walk_need_m:
		complete("walk")


func tick(delta: float) -> void:
	if not is_running():
		return
	_step_s += delta
	var id: String = current()
	var limit: float = done_s if id == LAST_STEP else auto_s
	if _step_s >= limit or (_done.has(id) and _step_s >= min_s):
		_next()


func skip() -> void:
	if is_running():
		index = steps.size()
		finished.emit(true)


func _next() -> void:
	index += 1
	while index < steps.size() - 1 and _done.has(current()):
		index += 1
	_step_s = 0.0
	if index >= steps.size():
		finished.emit(false)
	else:
		step_changed.emit(index)
