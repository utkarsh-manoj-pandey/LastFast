## Unit tests for PlayerState Neend, Dhadkan, battery, and ticket validation.
extends GutTest


func before_all() -> void:
	if not GameData.is_loaded:
		GameData.load_all()
	Network.build_graph()


func test_sitting_increases_neend_and_door_reduces_it() -> void:
	var ps: PlayerState = PlayerState.new()
	var route: Route = Network.find_route("CSMT", "CLA", &"slow", "HB")
	var rng: RandomNumberGenerator = RandomNumberGenerator.new()
	rng.seed = 42
	ps.setup(route, rng)
	var start_n: float = ps.neend
	ps.set_posture(&"sit")
	ps.tick(5.0, true, false)
	assert_gt(ps.neend, start_n, "Sitting should raise Neend")
	var seated_n: float = ps.neend
	ps.set_posture(&"door")
	ps.tick(5.0, true, false)
	assert_lt(ps.neend, seated_n, "Standing at open door should lower Neend")
	ps.free()


func test_ticket_prologue_date_mismatch_and_repair() -> void:
	var t: Ticket = Ticket.new()
	t.configure("CSMT", "CLA", "17-07-2026", "16-07-2026")
	assert_false(t.is_valid_for("CLA"), "Tomorrow date should fail validation")
	t.repair("CLA")
	assert_true(t.is_valid_for("CLA"), "Repaired ticket should validate")


func test_the_ticket_you_board_with_is_good() -> void:
	var st: PlayerState = PlayerState.new()
	autofree(st)
	var route: Route = Network.find_route("CSMT", "CLA", &"slow", "HB")
	st.setup(route, RandomNumberGenerator.new())
	assert_true(st.ticket.is_valid_for("CLA"), "dated tomorrow, and after midnight it is tomorrow")
	st.ticket.corrupt("date", "15-07-2016")
	assert_false(st.ticket.is_valid_for("CLA"))
	st.ticket.repair("CLA")
	assert_true(st.ticket.is_valid_for("CLA"))


func test_coach13_starts_with_a_clean_slate() -> void:
	var d: AnomalyDirector = AnomalyDirector.new()
	autofree(d)
	d.setup(RandomNumberGenerator.new())
	var ended: Array[String] = []
	d.anomaly_effect_requested.connect(func(def: Dictionary, on: bool) -> void:
		if not on:
			ended.append(str(def["id"])))
	d._activate(GameData.anomalies_by_id["anom_lights_red"] as Dictionary)
	d._activate(GameData.anomalies_by_id["anom_fan_reverse"] as Dictionary)
	d.clear()
	assert_eq(d.active_anomalies.size(), 0)
	assert_eq(ended.size(), 2, "both effects are switched off again")
