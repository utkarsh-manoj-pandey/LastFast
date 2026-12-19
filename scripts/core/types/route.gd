## Computed multi-leg route across the Mumbai Suburban Rail network.
class_name Route
extends RefCounted

var origin: String = ""
var destination: String = ""
var mode: StringName = &"slow"
var legs: Array[RouteLeg] = []
var all_stops: PackedStringArray = PackedStringArray()
var total_km: float = 0.0
var total_timetable_min: float = 0.0
var transfer_count: int = 0
var night_rating: int = 0


## Returns the human-readable Night Rating title.
func get_rating_label() -> String:
	match night_rating:
		0:
			return "Jaagta (Awake)"
		1:
			return "Thaka Hua (Tired)"
		2:
			return "Neend (Sleep)"
		3:
			return "Gehri Neend (Deep Sleep)"
		_:
			return "Terahwa Dabba"
