## The parts that explain the game: first-ride lesson, answers to anomalies, lost things, text keys.
extends GutTest

const DOC: String = "res://data/guide.json"

var _doc: Dictionary = {}


func before_all() -> void:
	if not GameData.is_loaded:
		GameData.load_all()
	_doc = JSON.parse_string(FileAccess.get_file_as_string(DOC)) as Dictionary


func _primer() -> Primer:
	var p: Primer = Primer.new()
	p.start([{"id": "look"}, {"id": "walk"}, {"id": "phone"}, {"id": "done"}])
	return p


func test_a_step_ends_when_the_player_does_it() -> void:
	var p: Primer = _primer()
	p.add_look(2.0)
	assert_eq(p.current(), "look", "a step stays up long enough to be read")
	p.tick(p.min_s)
	assert_eq(p.current(), "walk")


func test_things_done_early_are_not_taught() -> void:
	var p: Primer = _primer()
	p.complete("walk")
	p.complete("look")
	p.tick(p.min_s)
	assert_eq(p.current(), "phone")


func test_nobody_gets_stuck_on_a_step() -> void:
	var p: Primer = _primer()
	watch_signals(p)
	for i: int in range(4):
		p.tick(p.auto_s)
	assert_false(p.is_running())
	assert_signal_emitted_with_parameters(p, "finished", [false])


func test_the_lesson_can_be_skipped() -> void:
	var p: Primer = _primer()
	watch_signals(p)
	p.skip()
	assert_false(p.is_running())
	assert_signal_emitted_with_parameters(p, "finished", [true])


func test_an_answer_must_be_kept_up() -> void:
	var w: ResponseWatcher = ResponseWatcher.new()
	watch_signals(w)
	w.setup({"hold_breathe": 4.0})
	w.watch("hold_breathe")
	w.breathing = true
	w.tick(3.0)
	assert_signal_not_emitted(w, "satisfied")
	assert_almost_eq(w.progress("hold_breathe"), 0.75, 0.01)
	w.breathing = false
	w.tick(0.1)
	assert_eq(w.progress("hold_breathe"), 0.0, "letting go starts it over")
	w.breathing = true
	w.tick(4.1)
	assert_signal_emitted_with_parameters(w, "satisfied", ["hold_breathe"])
	assert_false(w.is_watching("hold_breathe"))


func test_only_asked_for_answers_count() -> void:
	var w: ResponseWatcher = ResponseWatcher.new()
	watch_signals(w)
	w.setup({"look_down": 1.0})
	w.pitch = -1.0
	w.tick(5.0)
	assert_signal_not_emitted(w, "satisfied")


func test_every_anomaly_has_a_clue_and_an_answer() -> void:
	var clues: Dictionary = _doc["clues"] as Dictionary
	var actions: Dictionary = _doc["actions"] as Dictionary
	var held: Dictionary = _doc["action_hold_s"] as Dictionary
	# Answers given by one key press or by moving through the train.
	var instant: Array[String] = ["move_coach_forward_at_halt", "check_phone", "check_ticket", "stay_on_train"]
	for a_var: Variant in GameData.anomalies:
		var a: Dictionary = a_var as Dictionary
		var id: String = str(a["id"])
		var act: String = str(a["correct_response"])
		assert_true(clues.has(id), id + " has a clue")
		assert_true(actions.has(act), act + " is explained")
		assert_true(held.has(act) or instant.has(act), act + " can be done")
		assert_ne(tr(str(clues.get(id, ""))), str(clues.get(id, "")), id + " clue is translated")


func test_every_text_exists_in_three_languages() -> void:
	var keys: Array[String] = []
	for s_var: Variant in _doc["primer"] as Array:
		keys.append(str((s_var as Dictionary)["title_key"]))
		keys.append(str((s_var as Dictionary)["body_key"]))
	for k: Variant in (_doc["actions"] as Dictionary).values() + (_doc["constable_lines"] as Array):
		keys.append(str(k))
	for d_var: Variant in GameData.lost_items:
		for f: String in ["title_key", "text_key", "got_key"]:
			keys.append(str((d_var as Dictionary)[f]))
	for t: Array in HelpOverlay.TOPICS:
		keys.append_array([str(t[0]), str(t[1])])
	var was: String = TranslationServer.get_locale()
	for loc: String in ["en", "hi", "mr"]:
		TranslationServer.set_locale(loc)
		for k: String in keys:
			assert_ne(tr(k), k, "%s in %s" % [k, loc])
	TranslationServer.set_locale(was)


func test_lost_things_lie_in_real_coaches_and_not_where_you_start() -> void:
	var rng: RandomNumberGenerator = RandomNumberGenerator.new()
	rng.seed = 4
	for d_var: Variant in GameData.lost_items:
		var d: Dictionary = d_var as Dictionary
		for i: int in range(8):
			var c: int = LostProperty.pick_coach(d["coach_offsets"] as Array, 7, 12, rng)
			assert_between(c, 1, 12)
			assert_ne(c, 7)
