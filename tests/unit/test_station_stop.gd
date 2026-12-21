## Unit tests for station arrival: the train brakes onto the platform's stopping mark (so the
## doors always end up alongside the platform), and the platform side comes from the route leg.
extends GutTest

const DT: float = 1.0 / 60.0


func before_all() -> void:
	if not GameData.is_loaded:
		GameData.load_all()
	Network.build_graph()


func _train_at(speed_mps: float) -> TrainController:
	var t: TrainController = TrainController.new()
	t.depart(22.0)
	t.current_speed_mps = speed_mps
	return t


## Ticks until stopped; returns metres travelled.
func _brake_to_stop(t: TrainController, max_s: float = 120.0) -> float:
	var travelled: float = 0.0
	for i: int in range(int(max_s / DT)):
		var v0: float = t.current_speed_mps
		t.tick(DT)
		travelled += (v0 + t.current_speed_mps) * 0.5 * DT
		if t.is_stopped_at_mark():
			break
	return travelled


func test_stops_exactly_on_the_mark() -> void:
	for d: float in [70.0, 150.0, 220.0, 400.0]:
		var t: TrainController = _train_at(21.0)
		t.begin_braking(d)
		var travelled: float = _brake_to_stop(t)
		assert_true(t.is_stopped_at_mark(), "stopped for d=%.0f" % d)
		assert_almost_eq(travelled, d, 0.3, "stopping point within 30 cm of the mark (d=%.0f)" % d)
		t.free()


func test_default_distance_is_service_brake_distance() -> void:
	var t: TrainController = _train_at(20.0)
	t.begin_braking()
	assert_almost_eq(t.stop_remaining_m, 20.0 * 20.0 / 2.0, 0.01, "v²/2a with a = 1 m/s²")
	t.free()


func test_creeps_up_to_the_mark_after_an_emergency_stop() -> void:
	var t: TrainController = _train_at(21.0)
	t.begin_braking(200.0)
	var travelled: float = 0.0
	for i: int in range(int(2.0 / DT)):
		var v0: float = t.current_speed_mps
		t.tick(DT)
		travelled += (v0 + t.current_speed_mps) * 0.5 * DT
	t.pull_chain()
	travelled += _brake_to_stop(t, 200.0)
	assert_true(t.is_stopped_at_mark(), "still reaches the platform after the chain stop")
	assert_almost_eq(travelled, 200.0, 0.5)
	t.free()


func test_platform_side_follows_the_route_leg() -> void:
	var route: Route = Network.find_route("CSMT", "CLA", &"slow", "HB")
	assert_not_null(route)
	var j: JourneyDirector = JourneyDirector.new()
	j.route = route
	var leg: RouteLeg = route.legs[0]
	var next_code: String = route.all_stops[1]
	var ds: Dictionary = Network.get_station(next_code).get("door_side", {}) as Dictionary
	var expected: String = ""
	for k: Variant in ds.keys():
		if str(k).begins_with(leg.line_id + "_") and str(k).ends_with(":" + leg.direction):
			expected = str(ds[k])
	assert_ne(expected, "", "data has a door side for this leg")
	assert_eq(String(j.get_door_side_for_stop(next_code)), expected)
	j.free()
