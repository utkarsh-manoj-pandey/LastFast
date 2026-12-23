## Everything that is heard or shown on cue exists: sounds, announcements, the intro film's text.
extends GutTest

const PROLOGUE: String = "res://data/lore/prologue.json"
const LINE_KINDS: Array[String] = ["caption", "phone", "line", "seen", "ticket"]


func before_all() -> void:
	if not GameData.is_loaded:
		GameData.load_all()


func _doc(path: String) -> Dictionary:
	var d: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	assert_true(d is Dictionary, path)
	return d as Dictionary if d is Dictionary else {}


func test_every_sound_has_its_files_its_bus_and_its_level() -> void:
	var doc: Dictionary = _doc("res://data/sounds.json")
	for group: String in ["sfx", "beds"]:
		for id: String in (doc[group] as Dictionary).keys():
			var s: Dictionary = (doc[group] as Dictionary)[id] as Dictionary
			assert_gte(AudioServer.get_bus_index(str(s["bus"])), 0, "%s plays on bus %s" % [id, str(s["bus"])])
			for i: int in range(int(s.get("count", 1.0))):
				var f: String = str(s["file"])
				f = f % (i + 1) if f.contains("%") else f
				assert_true(ResourceLoader.exists(SoundBank.ROOT + f), "%s: %s" % [id, f])
			if s.has("db"):
				assert_true((GameData.balance["audio"] as Dictionary).has(str(s["db"])), "%s level %s" % [id, str(s["db"])])


func test_every_station_is_announced_in_three_languages() -> void:
	var missing: PackedStringArray = PackedStringArray()
	for code: String in GameData.stations_by_code.keys() + [AnnouncementSystem.GHOST_CODE]:
		for lang: String in AnnouncementSystem.LANGS:
			if not ResourceLoader.exists("%svo_next_%s_%s.ogg" % [AnnouncementSystem.VOICES, code, lang]):
				missing.append("%s/%s" % [code, lang])
	assert_eq(missing.size(), 0, "no voice for %s" % ", ".join(missing))


func test_doors_are_announced_for_every_side() -> void:
	for side: String in ["left", "right", "both", "none"]:
		for lang: String in AnnouncementSystem.LANGS:
			assert_true(ResourceLoader.exists("%svo_doors_%s_%s.ogg" % [AnnouncementSystem.VOICES, side, lang]), "%s/%s" % [side, lang])


func test_film_text_is_in_order_and_translated() -> void:
	var doc: Dictionary = _doc(PROLOGUE)
	var known: Dictionary = {}
	var f: FileAccess = FileAccess.open("res://localization/strings.csv", FileAccess.READ)
	while f != null and not f.eof_reached():
		var row: PackedStringArray = f.get_csv_line()
		if row.size() == 4:
			known[row[0]] = row
	var last: float = -1.0
	for c_var: Variant in doc["video_cues"] as Array:
		var c: Dictionary = c_var as Dictionary
		assert_gt(float(c["t"]), last, "cues are played in order")
		last = float(c["t"])
		if LINE_KINDS.has(str(c["kind"])):
			for key: String in ["text", "sub", "title", "speaker"]:
				var id: String = str(c.get(key, ""))
				if id.begins_with("FILM_"):
					assert_true(known.has(id), "%s is not in strings.csv" % id)
	assert_true(ResourceLoader.exists(str(doc["video"])), "the film itself")


## The ticket was once placed left of the window's edge, and nobody saw it.
func test_film_overlays_are_on_the_screen() -> void:
	var view: SubViewport = SubViewport.new()
	view.size = Vector2i(1280, 720)
	add_child_autofree(view)
	var p: Control = (load("res://scenes/prologue/prologue.tscn") as PackedScene).instantiate() as Control
	view.add_child(p)
	await wait_physics_frames(3)
	var screen: Rect2 = Rect2(Vector2.ZERO, Vector2(view.size))
	var line_box: Control = (p.get("_line_speaker") as Control).get_parent() as Control
	for c: Control in [p.get("_ticket") as Control, p.get("_chat_box") as Control, p.get("_caption") as Control, line_box]:
		assert_true(screen.encloses(c.get_rect()), "%s at %s" % [c.get_class(), c.get_rect()])
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
