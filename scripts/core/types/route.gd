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
func get_rating_key() -> String:
	return "RATING_%d" % clampi(night_rating, 0, 4)
