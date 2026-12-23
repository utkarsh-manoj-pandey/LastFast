## The tea stall: within arm's reach only, one glass per halt, and every glass helps less.
extends GutTest

const COUNTER: Vector3 = Vector3(-5.4, 0.0, -6.0)
const TOWARDS: Vector3 = Vector3(-1.0, 0.0, 0.0)

var _state: PlayerState = null


func before_each() -> void:
	_state = PlayerState.new()
	add_child_autofree(_state)
	_state.neend = 90.0


func test_he_serves_whoever_stands_at_the_counter_and_looks_at_him() -> void:
	var stall: ChaiStall = ChaiStall.new()
	var near: Vector3 = COUNTER + Vector3(2.9, 0.0, 0.0)
	assert_true(stall.in_reach(COUNTER, near, TOWARDS))
	assert_false(stall.in_reach(COUNTER, near, -TOWARDS), "with your back to him")
	assert_false(stall.in_reach(COUNTER, near + Vector3(3.0, 0.0, 0.0), TOWARDS), "from the train")
	assert_false(stall.in_reach(Vector3.INF, near, TOWARDS), "a station without a stall")


func test_one_glass_per_halt_and_each_helps_less() -> void:
	var stall: ChaiStall = ChaiStall.new()
	stall.setup(["SAY_CHAI_1", "SAY_CHAI_2"])
	var near: Vector3 = COUNTER + Vector3(2.9, 0.0, 0.0)
	assert_eq(stall.drink(_state), "SAY_CHAI_1")
	var first: float = 90.0 - _state.neend
	assert_gt(first, 5.0, "chai opens the eye")
	assert_false(stall.in_reach(COUNTER, near, TOWARDS), "one glass per halt")
	stall.reopen()
	assert_true(stall.in_reach(COUNTER, near, TOWARDS), "the next station pours again")
	var before: float = _state.neend
	assert_eq(stall.drink(_state), "SAY_CHAI_2")
	assert_lt(before - _state.neend, first, "the second glass helps less")
