## Stops left, progress and the "about N minutes" on the journey strip.
extends GutTest

var _j: JourneyDirector = null


func before_each() -> void:
	if not GameData.is_loaded:
		GameData.load_all()
	Network.build_graph()
	_j = JourneyDirector.new()
	add_child_autofree(_j)
	_j.route = Network.find_route("CSMT", "CLA", &"slow", "HB")
	_j.segment_duration_s = 60.0
	_j.state = JourneyDirector.State.RIDING


func test_counts_down_to_the_destination() -> void:
	var n: int = _j.route.all_stops.size()
	assert_eq(_j.stops_left(), n - 1)
	_j.current_stop_index = n - 1
	assert_eq(_j.stops_left(), 0)
	assert_eq(_j.seconds_left(), 0.0)


func test_time_left_shrinks_as_the_train_moves() -> void:
	var before: float = _j.seconds_left()
	_j.segment_elapsed_s = 30.0
	assert_almost_eq(before - _j.seconds_left(), 30.0, 0.01)


func test_one_stop_left_is_just_this_stretch() -> void:
	_j.current_stop_index = _j.route.all_stops.size() - 2
	_j.segment_elapsed_s = 45.0
	assert_almost_eq(_j.seconds_left(), 15.0, 0.01)


func test_progress_never_leaves_the_strip() -> void:
	assert_eq(_j.progress(), 0.0)
	_j.segment_elapsed_s = 9999.0
	assert_between(_j.progress(), 0.0, 1.0)
	_j.current_stop_index = _j.route.all_stops.size() - 1
	assert_eq(_j.progress(), 1.0)


func test_coach_13_goes_dark_in_time() -> void:
	_j.coach13_limit_s = 80.0
	_j.coach13_left_s = 80.0
	assert_eq(_j.coach13_dark(), 0.0)
	_j.coach13_left_s = 20.0
	assert_almost_eq(_j.coach13_dark(), 0.75, 0.001)


func test_longer_routes_take_longer_to_play() -> void:
	var short: int = JourneyDirector.play_minutes(_j.route)
	assert_between(short, 8, 20, "the first ride fits into a break")
	assert_gt(JourneyDirector.play_minutes(Network.find_route("CSMT", "PNVL", &"slow")), short)
