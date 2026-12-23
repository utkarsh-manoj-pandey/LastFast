## What the ride says about itself: names, colours and lines of text for the HUD, the phone, the
## ticket and the boards. Reads the journey and the player's state, changes nothing.
class_name RunTexts
extends RefCounted

var _journey: JourneyDirector = null
var _state: PlayerState = null


func setup(journey: JourneyDirector, state: PlayerState) -> void:
	_journey = journey
	_state = state


static func station(code: String) -> String:
	return str((Network.get_station(code).get("name", {}) as Dictionary).get("en", code))


func destination_mr() -> String:
	return str((Network.get_station(_journey.route.destination).get("name", {}) as Dictionary).get("mr", ""))


static func stop_names(route: Route) -> PackedStringArray:
	var out: PackedStringArray = PackedStringArray()
	for code: String in route.all_stops:
		out.append(station(code))
	return out


static func biomes(route: Route) -> PackedStringArray:
	var out: PackedStringArray = PackedStringArray()
	for code: String in route.all_stops:
		var b: String = str(Network.get_station(code).get("biome", ""))
		if b != "" and not out.has(b):
			out.append(b)
	return out


func line_color() -> Color:
	if _journey.route == null or _journey.route.legs.is_empty():
		return UiTheme.AMBER
	var leg: RouteLeg = _journey.route.legs[0]
	for l: RouteLeg in _journey.route.legs:
		if l.stops.has(_journey.get_next_stop_code()) or l.stops.has(_journey.get_current_stop_code()):
			leg = l
			break
	var line: Dictionary = Network.get_line(leg.line_id)
	var hex: String = str(line.get("color", ""))
	return Color.from_string(hex, UiTheme.AMBER) if hex != "" else UiTheme.AMBER


static func ticket(t: Ticket) -> String:
	return "SECOND CLASS   ADULT   ×1\n\nFROM  %s\nTO    %s\nVIA   ---\nDATE  %s\nFARE  ₹ 10.00" % [
		station(t.from_code).to_upper(), station(t.to_code).to_upper(), t.date_text]


func _item_names() -> String:
	var out: PackedStringArray = PackedStringArray()
	for i: int in range(_state.inventory.size()):
		out.append("%d %s" % [i + 1, tr(str((GameData.items_by_id.get(_state.inventory[i], {}) as Dictionary).get("name_key", "")))])
	return "   ".join(out)


func phone() -> Dictionary:
	var mins: int = int(_journey.clock_minutes)
	var next_code: String = _journey.get_next_stop_code()
	var names: Dictionary = (Network.get_station(next_code).get("name", {}) as Dictionary) if next_code != "" else {}
	var stops: PackedStringArray = _journey.route.all_stops
	var idx: int = stops.find(next_code)
	var upcoming: PackedStringArray = PackedStringArray()
	if idx >= 0:
		for i: int in range(idx + 1, mini(idx + 4, stops.size())):
			upcoming.append("·  " + Network.local_name(stops[i]))
	return {
		"time": "%02d:%02d" % [(mins / 60) % 24, mins % 60],
		"battery": _state.battery,
		"next_en": tr("UI_TERMINUS") if next_code == "" else str(names.get("en", next_code)),
		"next_mr": str(names.get("mr", "")),
		"progress": "" if idx < 0 else tr("PHONE_STOP_OF") % [idx, stops.size() - 1, Network.local_name(_journey.route.destination)],
		"upcoming": "\n".join(upcoming),
		"torch": _state.torch_on,
		"items": _item_names(),
	}
