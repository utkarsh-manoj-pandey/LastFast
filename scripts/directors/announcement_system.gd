## Builds trilingual station announcements and emits subtitled corruption states.
class_name AnnouncementSystem
extends Node

var last_corrupted: bool = false
var last_announced_code: String = ""
var _rng: RandomNumberGenerator = RandomNumberGenerator.new()


## Initializes the system with its dedicated RNG stream.
func setup(rng: RandomNumberGenerator) -> void:
	_rng = rng
	last_corrupted = false
	last_announced_code = ""


## Plays/emits the trilingual announcement for an approaching station.
func announce_next(station_code: String, door_side: StringName, corruption_type: String = "") -> void:
	var st: Dictionary = Network.get_station(station_code)
	if st.is_empty():
		return
	var names: Dictionary = st.get("name", {})
	var mr_name: String = str(names.get("mr", station_code))
	var hi_name: String = str(names.get("hi", station_code))
	var en_name: String = str(names.get("en", station_code))
	var effective_door: StringName = door_side
	last_corrupted = corruption_type != ""

	if corruption_type == "wrong_station":
		mr_name = "शून्य रोड"
		hi_name = "शून्य रोड"
		en_name = "Shunya Road"
	elif corruption_type == "both_doors":
		effective_door = &"both"
	elif corruption_type == "no_doors":
		effective_door = &"none"

	last_announced_code = en_name
	var door_en: String = _door_text_en(effective_door)
	var line: String = "Pudhil station: %s. Agla station: %s. Next station: %s. %s" % [mr_name, hi_name, en_name, door_en]
	Events.subtitle_shown.emit("ANNOUNCEMENT", "MR/HI/EN", line, 6.5)


func _door_text_en(door_side: StringName) -> String:
	match door_side:
		&"left":
			return tr("UI_ANNOUNCE_DOOR_LEFT")
		&"right":
			return tr("UI_ANNOUNCE_DOOR_RIGHT")
		&"both":
			return tr("UI_ANNOUNCE_DOOR_BOTH")
		&"none":
			return tr("UI_ANNOUNCE_DOOR_NONE")
		_:
			return tr("UI_ANNOUNCE_DOOR_LEFT")
