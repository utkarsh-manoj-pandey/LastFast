## The tea stall on the platform: one glass of cutting chai per halt. It opens the eye, less with
## every glass, and it costs the seconds you need to be back on the train.
class_name ChaiStall
extends RefCounted

var glasses: int = 0

var _served: bool = false
var _lines: Array = []


func setup(lines: Array) -> void:
	_lines = lines


## A new station: he has poured the next glass.
func reopen() -> void:
	_served = false


## True when the player stands at the counter and looks at him (`counter` is his own place behind it).
func in_reach(counter: Vector3, player: Vector3, facing: Vector3) -> bool:
	if _served or not counter.is_finite():
		return false
	var to: Vector3 = Vector3(counter.x - player.x, 0.0, counter.z - player.z)
	var d: float = to.length()
	return d < _b("reach_m", 3.3) and facing.dot(to / maxf(d, 0.01)) > _b("look_cos", 0.75)


## Drinks the glass. Returns what he says (a key of strings.csv).
func drink(state: PlayerState) -> String:
	_served = true
	var strength: float = pow(_b("fade_per_glass", 0.7), float(glasses))
	state.add_neend(_b("neend", -24.0) * strength)
	state.add_dhadkan(_b("dhadkan", -6.0) * strength)
	var line: String = str(_lines[glasses % _lines.size()]) if not _lines.is_empty() else ""
	glasses += 1
	return line


static func _b(key: String, fallback: float) -> float:
	return GameData.get_balance("chai", key, fallback)
