## Unit tests for AisleWalker: how the constable and the ticket checker walk the aisle.
extends GutTest

const DT: float = 1.0 / 60.0


func _make(start_z: float, dir: float) -> AisleWalker:
	var rng: RandomNumberGenerator = RandomNumberGenerator.new()
	rng.seed = 42
	var w: AisleWalker = AisleWalker.new()
	w.setup(rng, 1.0, -5.0, 5.0, start_z, dir)
	w.pause_every_m = 0.0  # no random pauses unless a test asks for them
	return w


func _run(w: AisleWalker, seconds: float, player_z: float, can_engage: bool) -> void:
	for i: int in range(int(seconds / DT)):
		w.tick(DT, player_z, can_engage)


func test_walks_and_turns_around_at_the_ends() -> void:
	var w: AisleWalker = _make(0.0, -1.0)
	_run(w, 6.0, 100.0, false)
	assert_almost_eq(w.dir, 1.0, 0.001, "turned around at z_min")
	assert_between(w.z, -5.0, 5.0, "stays inside the aisle")
	_run(w, 12.0, 100.0, false)
	assert_between(w.z, -5.0, 5.0, "still inside after many passes")


func test_turns_smoothly_not_instantly() -> void:
	var w: AisleWalker = _make(-4.99, -1.0)
	w.turn_rate_rad_s = 3.0
	w.tick(DT, 100.0, false)
	w.tick(DT, 100.0, false)
	assert_almost_eq(w.dir, 1.0, 0.001)
	assert_gt(absf(angle_difference(w.yaw, PI)), 0.01, "still mid-turn after two ticks")
	_run(w, 2.0, 100.0, false)
	assert_almost_eq(absf(angle_difference(w.yaw, PI)), 0.0, 0.001, "finished turning to face +Z")


func test_engages_player_ahead_then_cools_down() -> void:
	var w: AisleWalker = _make(3.0, -1.0)
	w.engage_range_m = 1.5
	w.engage_s = 2.0
	w.engage_cooldown_s = 10.0
	_run(w, 2.0, 0.0, true)
	assert_eq(w.state, AisleWalker.State.ENGAGE, "stops at the player")
	var z_stop: float = w.z
	_run(w, 1.0, 0.0, true)
	assert_almost_eq(w.z, z_stop, 0.0001, "does not move while engaging")
	_run(w, 1.5, 0.0, true)
	assert_eq(w.state, AisleWalker.State.WALK, "walks on after engage_s")
	_run(w, 0.5, 0.0, true)
	assert_ne(w.state, AisleWalker.State.ENGAGE, "cooldown prevents re-engaging immediately")


func test_never_engages_when_not_allowed() -> void:
	var w: AisleWalker = _make(2.0, -1.0)
	_run(w, 5.0, 0.0, false)
	assert_ne(w.state, AisleWalker.State.ENGAGE)


func test_random_pauses_happen_and_end() -> void:
	var w: AisleWalker = _make(0.0, 1.0)
	w.pause_every_m = 2.0
	w.pause_min_s = 0.5
	w.pause_max_s = 1.0
	w.reset(0.0, 1.0)
	var paused: bool = false
	var walked_after: bool = false
	for i: int in range(int(10.0 / DT)):
		w.tick(DT, 100.0, false)
		if w.state == AisleWalker.State.PAUSE:
			paused = true
		elif paused and w.state == AisleWalker.State.WALK:
			walked_after = true
	assert_true(paused, "paused at least once")
	assert_true(walked_after, "resumed walking after a pause")


func test_same_seed_same_path() -> void:
	var a: AisleWalker = _make(0.0, 1.0)
	var b: AisleWalker = _make(0.0, 1.0)
	a.pause_every_m = 2.0
	b.pause_every_m = 2.0
	a.reset(0.0, 1.0)
	b.reset(0.0, 1.0)
	_run(a, 7.0, 100.0, false)
	_run(b, 7.0, 100.0, false)
	assert_almost_eq(a.z, b.z, 0.0001, "deterministic for a seed (specs §8.7)")
