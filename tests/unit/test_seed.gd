## Unit tests for deterministic per-subsystem RNG streams and RulesSystem.
extends GutTest


func before_all() -> void:
	if not GameData.is_loaded:
		GameData.load_all()


func test_same_seed_produces_identical_streams() -> void:
	var a: RngStreams = RngStreams.new()
	var b: RngStreams = RngStreams.new()
	a.setup("LF-CSMT-CLA-S-48213")
	b.setup("LF-CSMT-CLA-S-48213")
	for _i: int in range(5):
		assert_eq(a.stream("anomalies").randi(), b.stream("anomalies").randi())
		assert_eq(a.stream("rules").randi(), b.stream("rules").randi())


func test_rules_selection_is_deterministic() -> void:
	var s1: RngStreams = RngStreams.new()
	var s2: RngStreams = RngStreams.new()
	s1.setup("LF-CSMT-CLA-S-12345")
	s2.setup("LF-CSMT-CLA-S-12345")
	var r1: RulesSystem = RulesSystem.new()
	var r2: RulesSystem = RulesSystem.new()
	var list1: Array[Dictionary] = r1.generate(s1.stream("rules"), 1)
	var list2: Array[Dictionary] = r2.generate(s2.stream("rules"), 1)
	assert_eq(list1.size(), list2.size())
	assert_eq(str(list1[0]["id"]), str(list2[0]["id"]))
	r1.free()
	r2.free()
