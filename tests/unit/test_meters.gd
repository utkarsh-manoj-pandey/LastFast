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
	t.configure("CSMT", "CLA", "21-12-2026", "20-12-2026")
	assert_false(t.is_valid_for("CLA"), "Tomorrow date should fail validation")
	t.repair("CLA")
	assert_true(t.is_valid_for("CLA"), "Repaired ticket should validate")
