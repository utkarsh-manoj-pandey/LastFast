## Loads and validates all JSON data files under res://data/ once at boot.
extends Node

var is_loaded: bool = false
var last_error: String = ""

var lines: Array = []
var lines_by_id: Dictionary = {}
var stations: Array = []
var stations_by_code: Dictionary = {}
var services: Array = []
var transfer_penalty_min: float = 8.0
var same_station_transfer_min: float = 4.0
var balance: Dictionary = {}
var rules: Array = []
var anomalies: Array = []
var anomalies_by_id: Dictionary = {}
var entities: Array = []
var items: Array = []
var items_by_id: Dictionary = {}
var endings: Array = []
var endings_by_id: Dictionary = {}
var messages: Array = []
var lost_items: Array = []
var map_layout: Dictionary = {}
var sounds: Dictionary = {}
var scenery: Dictionary = {}


## Loads all JSON datasets and validates required cross-references.
func load_all() -> bool:
	last_error = ""
	lines_by_id.clear()
	stations_by_code.clear()
	anomalies_by_id.clear()
	items_by_id.clear()
	endings_by_id.clear()

	var lines_doc: Dictionary = _load_json("res://data/lines.json")
	var stations_doc: Dictionary = _load_json("res://data/stations.json")
	var services_doc: Dictionary = _load_json("res://data/services.json")
	var balance_doc: Dictionary = _load_json("res://data/balance.json")
	var rules_doc: Dictionary = _load_json("res://data/rules.json")
	var anomalies_doc: Dictionary = _load_json("res://data/anomalies.json")
	var entities_doc: Dictionary = _load_json("res://data/entities.json")
	var items_doc: Dictionary = _load_json("res://data/items.json")
	var endings_doc: Dictionary = _load_json("res://data/endings.json")
	var messages_doc: Dictionary = _load_json("res://data/lore/messages.json")
	var lost_doc: Dictionary = _load_json("res://data/lore/lost_items.json")
	map_layout = _load_json("res://data/map_layout.json")
	sounds = _load_json("res://data/sounds.json")
	scenery = _load_json("res://data/scenery.json")

	if last_error != "":
		push_error("GameData failed: " + last_error)
		return false

	lines = lines_doc.get("lines", [])
	stations = stations_doc.get("stations", [])
	services = services_doc.get("services", [])
	transfer_penalty_min = float(services_doc.get("transfer_penalty_min", 8.0))
	same_station_transfer_min = float(services_doc.get("same_station_transfer_min", 4.0))
	balance = balance_doc
	rules = rules_doc.get("rules", [])
	anomalies = anomalies_doc.get("anomalies", [])
	entities = entities_doc.get("entities", [])
	items = items_doc.get("items", [])
	endings = endings_doc.get("endings", [])
	messages = messages_doc.get("messages", [])
	lost_items = lost_doc.get("lost_items", [])

	for entry: Variant in stations:
		var st: Dictionary = entry as Dictionary
		var code: String = str(st.get("code", ""))
		if code == "" or stations_by_code.has(code):
			last_error = "Invalid or duplicate station code: " + code
			push_error(last_error)
			return false
		stations_by_code[code] = st

	for entry: Variant in lines:
		var line: Dictionary = entry as Dictionary
		var lid: String = str(line.get("id", ""))
		lines_by_id[lid] = line
		for br_var: Variant in line.get("branches", []):
			var br: Dictionary = br_var as Dictionary
			for code_var: Variant in br.get("stations", []):
				var code: String = str(code_var)
				if not stations_by_code.has(code):
					last_error = "Line %s references unknown station %s" % [lid, code]
					push_error(last_error)
					return false

	for entry: Variant in anomalies:
		var anom: Dictionary = entry as Dictionary
		anomalies_by_id[str(anom.get("id", ""))] = anom
	for entry: Variant in items:
		var item: Dictionary = entry as Dictionary
		items_by_id[str(item.get("id", ""))] = item
	for entry: Variant in endings:
		var ending: Dictionary = entry as Dictionary
		endings_by_id[str(ending.get("id", ""))] = ending

	is_loaded = true
	return true


## Helper to read a nested numeric value from data/balance.json.
func get_balance(section: String, key: String, fallback: float) -> float:
	var sec: Dictionary = balance.get(section, {})
	if sec.has(key):
		return float(sec[key])
	return fallback


func _load_json(path: String) -> Dictionary:
	if not FileAccess.file_exists(path):
		last_error = "Missing data file: " + path
		return {}
	var text: String = FileAccess.get_file_as_string(path)
	var parser: JSON = JSON.new()
	var err: Error = parser.parse(text)
	if err != OK:
		last_error = "JSON parse error in %s line %d: %s" % [path, parser.get_error_line(), parser.get_error_message()]
		return {}
	var data: Variant = parser.data
	if typeof(data) != TYPE_DICTIONARY:
		last_error = "Root of %s must be a JSON object" % path
		return {}
	var dict: Dictionary = data as Dictionary
	if not dict.has("schema_version"):
		last_error = "Missing schema_version in " + path
		return {}
	return dict
