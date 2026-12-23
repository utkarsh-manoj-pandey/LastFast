## The coach and the people in it: seats that face the right way, a different crowd in every coach,
## hands that reach their grips, and connecting doors that open when somebody walks up to them.
extends GutTest

const DT: float = 1.0 / 60.0
const UNLOCKED: Array[bool] = [false, false]


func before_all() -> void:
	if not GameData.is_loaded:
		GameData.load_all()


func _crowd(run_seed: int) -> CoachCrowd:
	var c: CoachCrowd = CoachCrowd.new()
	add_child_autofree(c)
	c.setup(run_seed, null)
	return c


func test_every_seat_leaves_room_for_the_legs() -> void:
	var half_w: float = CoachLayout.num("inner_x")
	var half_l: float = CoachLayout.num("end_in")
	var seats: Array = CoachLayout.seats()
	assert_gt(seats.size(), 60, "a suburban coach seats many people")
	for s_var: Variant in seats:
		var s: Dictionary = s_var as Dictionary
		var at: Vector3 = CoachLayout.vec(s["p"])
		var ahead: Vector3 = Basis(Vector3.UP, float(s["yaw"])) * Vector3.FORWARD
		var knees: Vector3 = at + ahead * 0.62
		assert_true(absf(knees.x) < half_w and absf(knees.z) < half_l, "seat at %s faces a wall" % str(at))
		for o_var: Variant in seats:
			var o: Vector3 = CoachLayout.vec((o_var as Dictionary)["p"])
			if absf(o.x - at.x) < 0.2 and o != at:
				var gap: float = (o - at).dot(ahead)
				assert_true(gap < 0.0 or gap > 0.9, "no room at all between %s and %s" % [str(at), str(o)])


func test_neighbouring_coaches_hold_different_people() -> void:
	var c: CoachCrowd = _crowd(4711)
	for n: int in range(1, 12):
		c.dress(n, 1.0)
		var here: PackedStringArray = c.present_ids()
		c.dress(n + 1, 1.0)
		var next: PackedStringArray = c.present_ids()
		assert_gt(here.size(), 2, "coach %d is not empty" % n)
		for id: String in here:
			assert_eq(here.count(id), 1, "%s is in coach %d twice" % [id, n])
			assert_false(next.has(id), "%s is in coach %d and in the next one" % [id, n])


func test_the_same_seed_gives_the_same_crowd() -> void:
	var a: CoachCrowd = _crowd(99)
	var b: CoachCrowd = _crowd(99)
	a.dress(5, 0.8)
	b.dress(5, 0.8)
	assert_eq(a.present_ids(), b.present_ids())
	assert_eq(a.taken.keys(), b.taken.keys())


func test_sitters_sit_on_their_seat_and_standers_stand_on_the_floor() -> void:
	var c: CoachCrowd = _crowd(7)
	var seats: Array = CoachLayout.seats()
	for n: int in range(1, 9):
		c.dress(n, 1.0)
		for p: CoachCrowd.Person in c.present:
			assert_almost_eq(p.root.position.y, 0.0, 0.02, "%s floats" % p.id)
			if p.seat >= 0:
				var at: Vector3 = CoachLayout.vec((seats[p.seat] as Dictionary)["p"])
				assert_lt(Vector2(p.root.position.x - at.x, p.root.position.z - at.z).length(), 0.12, "%s sits beside the seat" % p.id)


func test_nobody_sits_knee_to_knee() -> void:
	var c: CoachCrowd = _crowd(31)
	var seats: Array = CoachLayout.seats()
	for n: int in range(1, 13):
		c.dress(n, 1.0)
		var at: Array[Vector3] = []
		for s: Variant in c.taken.keys():
			at.append(CoachLayout.vec((seats[int(s)] as Dictionary)["p"]))
		for i: int in range(at.size()):
			for j: int in range(i):
				var close: bool = absf(at[i].x - at[j].x) < 0.25 and absf(at[i].z - at[j].z) < CoachCrowd.KNEE_ROOM_M
				assert_false(close, "coach %d: %s and %s" % [n, str(at[i]), str(at[j])])


func test_raised_hands_end_at_a_grip() -> void:
	# A body placed by its hand: feet on the floor, hand where a grip hangs (specs §10.8).
	var height: float = CoachLayout.num("rail_y") - CoachLayout.num("grip_drop")
	for c_var: Variant in CoachCrowd.cast_list():
		var c: Dictionary = c_var as Dictionary
		if str(c["pose"]) == "stand":
			assert_almost_eq(CoachLayout.vec(c["hand"]).y, height, 0.12, "%s holds the air" % str(c["id"]))


func test_walking_up_to_a_connecting_door_opens_it() -> void:
	var g: GangwayLogic = GangwayLogic.new()
	watch_signals(g)
	var z: float = 9.4
	for i: int in range(240):
		g.tick(DT, 0.0, z, 1.6, UNLOCKED)
		z = minf(z + 1.6 * DT, g.z_limit(1, z))
	assert_signal_emitted_with_parameters(g, "door_moved", [1, true], 0)
	assert_signal_emitted(g, "crossed", "nobody should get stuck in front of an open door")


func test_both_ends_work_and_a_locked_door_stays_shut() -> void:
	var g: GangwayLogic = GangwayLogic.new()
	for i: int in range(60):
		g.tick(DT, 0.0, -9.6, -1.6, UNLOCKED)
	assert_true(g.is_open(-1), "the rear door opens as well")
	assert_false(g.is_open(1), "only the door you walk to opens")
	g.reset()
	var locked: Array[bool] = [true, true]
	for i: int in range(120):
		g.tick(DT, 0.0, 9.6, 1.6, locked)
	assert_false(g.is_open(1))
	assert_lt(g.z_limit(1, 9.6), CoachLayout.num("end_in"), "a shut door is solid")


func test_nobody_opens_a_door_by_walking_away_from_it() -> void:
	var g: GangwayLogic = GangwayLogic.new()
	for i: int in range(120):
		g.tick(DT, 0.0, 9.6, -1.6, UNLOCKED)
	assert_false(g.is_open(1))


func test_coach_builder_dresses_fans_grips_and_coach13() -> void:
	var coach: CoachBuilder = CoachBuilder.new()
	add_child_autofree(coach)
	assert_eq(coach.fan_pivots.size(), (CoachLayout.doc()["fans"] as Array).size(), "every fan of the layout turns")
	assert_not_null(coach.coach13_overlay)
	assert_false(coach.coach13_overlay.visible, "Coach 13 is a secret until it happens")
	coach.set_coach13_mode(true)
	assert_true(coach.coach13_overlay.visible)
	assert_eq(coach.fan_spin_dir, 0.0, "the fans stop in Coach 13")
	coach.add_rail_jolt(1.0)
	coach.tick(0.016, 15.0, false, Vector3.ZERO, true)
	coach.set_coach13_mode(false)
	assert_false(coach.coach13_overlay.visible)


func test_a_seat_is_only_offered_when_you_look_at_it() -> void:
	var at: Vector3 = Vector3(0.0, 0.0, 1.5)
	assert_eq(CoachLayout.nearest_free_seat(at, {}, 1.15, Vector3.FORWARD, 0.72), -1, "looking down the aisle")
	assert_gt(CoachLayout.nearest_free_seat(at, {}, 1.15, Vector3(0.9, 0.0, -0.4).normalized(), 0.72), -1, "looking at the bench")
