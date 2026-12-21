## Unit tests for StoryTriggers: lore messages arrive once, at the right moment.
extends GutTest

const MSGS: Array = [
	{"id": "a", "trigger": "run_start"},
	{"id": "b", "trigger": "run_start"},
	{"id": "c", "trigger": "neend_40"},
	{"id": "d", "trigger": "anomaly_first"},
	{"id": "e", "trigger": "neend_75"},
]


func _make() -> StoryTriggers:
	var s: StoryTriggers = StoryTriggers.new()
	s.setup(MSGS)
	return s


func test_named_trigger_delivers_all_its_messages_once() -> void:
	var s: StoryTriggers = _make()
	assert_eq(s.fire("run_start").size(), 2)
	assert_eq(s.fire("run_start").size(), 0, "never delivered twice")


func test_neend_threshold() -> void:
	var s: StoryTriggers = _make()
	assert_eq(s.next_neend, 40.0)
	assert_eq(s.check_neend(39.9).size(), 0)
	var got: Array[Dictionary] = s.check_neend(40.0)
	assert_eq(got.size(), 1)
	assert_eq(str(got[0]["id"]), "c")
	assert_eq(s.next_neend, 75.0)
	assert_eq(s.check_neend(80.0).size(), 1, "only the higher one is still pending")
	assert_eq(s.next_neend, INF)
	assert_eq(s.check_neend(100.0).size(), 0)


func test_firing_a_neend_message_early_counts_as_delivered() -> void:
	var s: StoryTriggers = _make()
	assert_eq(s.fire("neend_40").size(), 1, "the prologue intro can deliver it on boarding")
	assert_true(s.is_delivered("c"))
	assert_eq(s.check_neend(50.0).size(), 0)


func test_unknown_trigger_is_empty() -> void:
	assert_eq(_make().fire("nope").size(), 0)
