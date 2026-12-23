## Meta-progression save system with atomic writes (specs §14).
extends Node

const SAVE_PATH: String = "user://season_pass.json"
const SAVE_SCHEMA_VERSION: int = 1

var data: Dictionary = {
	"schema_version": SAVE_SCHEMA_VERSION,
	"runs_completed": 0,
	"stamps": [],
	"endings": [],
	"lore_found": [],
	"rules_learned": [],
	"previous_selves": [],
	"unlocks": [],
	"coach13_escapes": 0,
	"prologue_seen": false,
	"primer_done": false,
}


func _ready() -> void:
	load_pass()


## Loads SeasonPass state from user://season_pass.json.
func load_pass() -> void:
	if not FileAccess.file_exists(SAVE_PATH):
		return
	var text: String = FileAccess.get_file_as_string(SAVE_PATH)
	var parser: JSON = JSON.new()
	if parser.parse(text) != OK or typeof(parser.data) != TYPE_DICTIONARY:
		push_warning("SeasonPass save unreadable; keeping defaults.")
		return
	var loaded: Dictionary = parser.data as Dictionary
	for key: Variant in data.keys():
		if loaded.has(key):
			data[key] = loaded[key]
	data["schema_version"] = SAVE_SCHEMA_VERSION


## Writes SeasonPass atomically via temp file + rename.
func save_pass() -> bool:
	var tmp_path: String = SAVE_PATH + ".tmp"
	var file: FileAccess = FileAccess.open(tmp_path, FileAccess.WRITE)
	if file == null:
		push_error("SeasonPass failed to open temp save file.")
		return false
	file.store_string(JSON.stringify(data, "\t"))
	file.close()
	var abs_tmp: String = ProjectSettings.globalize_path(tmp_path)
	var abs_dst: String = ProjectSettings.globalize_path(SAVE_PATH)
	return DirAccess.rename_absolute(abs_tmp, abs_dst) == OK


## Records the result of a finished run and updates unlocks.
func record_run(result: RunResult) -> void:
	data["runs_completed"] = int(data["runs_completed"]) + 1
	data["coach13_escapes"] = int(data["coach13_escapes"]) + result.coach13_escapes
	var endings: Array = data["endings"]
	if result.ending_id != "" and not endings.has(result.ending_id):
		endings.append(result.ending_id)
	var stamps: Array = data["stamps"]
	if result.ending_id == "ending_ghar":
		for lid: String in result.line_ids:
			var stamp: String = "%s:%d" % [lid, result.night_rating]
			if not stamps.has(stamp):
				stamps.append(stamp)
	elif result.ending_id == "ending_pass_holder":
		var selves: Array = data["previous_selves"]
		selves.append({"origin": result.origin, "destination": result.destination, "seed": result.seed_text})
	for lore_id: String in result.lore_found:
		var arr: Array = data["lore_found"]
		if not arr.has(lore_id):
			arr.append(lore_id)
	var runs: int = int(data["runs_completed"])
	var unlocks: Array = data["unlocks"]
	if runs >= 3 and not unlocks.has("unlock_metro"):
		unlocks.append("unlock_metro")
	if runs >= 5 and not unlocks.has("unlock_mono"):
		unlocks.append("unlock_mono")
	save_pass()


## Returns true if a SeasonPass unlock id has been earned.
func has_unlock(unlock_id: String) -> bool:
	var unlocks: Array = data.get("unlocks", [])
	return unlocks.has(unlock_id)
