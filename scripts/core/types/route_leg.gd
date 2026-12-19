## One continuous ride leg on a single service line.
class_name RouteLeg
extends RefCounted

var line_id: String = ""
var service_id: String = ""
var direction: String = "up"
var stops: PackedStringArray = PackedStringArray()
var board_at: String = ""
var alight_at: String = ""
var km: float = 0.0
var timetable_min: float = 0.0
