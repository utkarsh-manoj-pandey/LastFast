## The train is longer than the coach you are in: neighbours on both sides, a cab at each end, the
## same people through the window as behind the door, and a platform you can walk along.
extends GutTest

const DT: float = 1.0 / 60.0
const TOTAL: int = 12


func before_all() -> void:
	if not GameData.is_loaded:
		GameData.load_all()


func test_neighbours_and_cabs_follow_the_coach_number() -> void:
	var r: RestOfTrain = RestOfTrain.new()
	add_child_autofree(r)
	r.setup("coach", null)
	r.dress(7, TOTAL)
	assert_eq(r.coupled(), 4, "two coaches each way in the middle of the rake")
	assert_false(r.has_cab(-1) or r.has_cab(1))
	r.dress(1, TOTAL)
	assert_eq(r.coupled(), 2, "nothing ahead of the first coach")
	assert_true(r.has_cab(-1), "the motorman's cab")
	r.dress(TOTAL, TOTAL)
	assert_true(r.has_cab(1), "the guard's cab")
	r.dress(7, TOTAL, true)
	assert_eq(r.coupled(), 0, "Coach 13 is coupled to nothing")


func test_the_people_beyond_the_door_are_the_ones_you_meet() -> void:
	var c: CoachCrowd = CoachCrowd.new()
	add_child_autofree(c)
	c.setup(4711, null)
	c.dress(6, 0.8)
	var here: PackedStringArray = c.present_ids()
	c.show_beyond(5, 0.8, -CoachLayout.pitch())
	var seen: Dictionary = {}
	for p: CoachCrowd.Person in c.beyond():
		assert_false(here.has(p.id), "%s cannot sit in two coaches" % p.id)
		seen[p.id] = p.home.origin
	assert_gt(seen.size(), 0)
	c.dress(5, 0.8)
	assert_eq(c.beyond().size(), 0)
	for p: CoachCrowd.Person in c.present:
		assert_true(seen.has(p.id))
		var was: Vector3 = seen.get(p.id, Vector3.INF) as Vector3
		assert_almost_eq(was.z + CoachLayout.pitch(), p.home.origin.z, 0.001, "%s kept their seat" % p.id)


func test_walking_along_the_platform_never_changes_coach() -> void:
	var g: GangwayLogic = GangwayLogic.new()
	watch_signals(g)
	var open: Array[bool] = [false, false]
	for i: int in range(240):
		g.tick(DT, 3.0, -9.0 - float(i) * 0.03, -1.8, open)
	assert_signal_not_emitted(g, "crossed")
	var shut: Array[bool] = [true, true]
	for i: int in range(60):
		g.tick(DT, 0.0, -11.0, -1.0, shut)
	assert_signal_not_emitted(g, "crossed", "a locked end leads nowhere")


func test_every_doorway_along_the_train_can_be_boarded() -> void:
	assert_eq(CoachLayout.doorway_at(0.4), Vector2(0.0, 0.0))
	assert_almost_eq(CoachLayout.doorway_at(-15.3).x, -1.0, 0.001)
	assert_almost_eq(CoachLayout.doorway_at(-15.3).y, 6.4, 0.001, "the last door of the coach ahead")
	assert_almost_eq(CoachLayout.doorway_at(14.9).y, -6.4, 0.001, "the first door of the coach behind")
