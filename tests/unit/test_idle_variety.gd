## Unit tests for IdleVariety: background commuters' occasional everyday actions.
extends GutTest

const DT: float = 0.1


func _make(seed_val: int) -> IdleVariety:
	var rng: RandomNumberGenerator = RandomNumberGenerator.new()
	rng.seed = seed_val
	var v: IdleVariety = IdleVariety.new()
	v.gap_min_s = 5.0
	v.gap_max_s = 10.0
	v.hold_min_s = 2.0
	v.hold_max_s = 3.0
	v.setup(rng, &"sit", [&"sit_call", &"sit_yawn", &"sit_read"] as Array[StringName])
	return v


func test_starts_resting() -> void:
	var v: IdleVariety = _make(1)
	assert_eq(v.current, &"sit")
	assert_false(v.is_varying())


func test_varies_then_returns_to_rest() -> void:
	var v: IdleVariety = _make(2)
	var saw_variation: bool = false
	var returned: bool = false
	for i: int in range(400):
		var clip: StringName = v.tick(DT)
		if clip != &"sit":
			saw_variation = true
		elif saw_variation:
			returned = true
			break
	assert_true(saw_variation, "a variation happened within 40 s")
	assert_true(returned, "and the commuter settled back to rest")


func test_never_repeats_a_variation_back_to_back() -> void:
	var v: IdleVariety = _make(3)
	var picks: Array[StringName] = []
	for i: int in range(6000):
		var before: StringName = v.current
		var clip: StringName = v.tick(DT)
		if clip != before and clip != &"sit":
			picks.append(clip)
	assert_gt(picks.size(), 5, "several variations over 10 minutes")
	for i: int in range(1, picks.size()):
		assert_ne(picks[i], picks[i - 1], "no back-to-back repeats")


func test_one_shot_clips_last_their_own_length() -> void:
	var v: IdleVariety = _make(4)
	v.variations = [&"sit_yawn"] as Array[StringName]
	v.clip_seconds = {&"sit_yawn": 4.0}
	var t: float = 0.0
	while v.tick(DT) == &"sit":
		t += DT
	var held: float = 0.0
	while v.tick(DT) == &"sit_yawn":
		held += DT
	assert_almost_eq(held, 4.0, 0.15, "yawn plays for exactly its clip length")


func test_same_seed_same_schedule() -> void:
	var a: IdleVariety = _make(7)
	var b: IdleVariety = _make(7)
	for i: int in range(1000):
		assert_eq(a.tick(DT), b.tick(DT))


func test_no_variations_stays_resting() -> void:
	var v: IdleVariety = IdleVariety.new()
	v.setup(null, &"stand_strap", [] as Array[StringName])
	for i: int in range(100):
		assert_eq(v.tick(DT), &"stand_strap")
