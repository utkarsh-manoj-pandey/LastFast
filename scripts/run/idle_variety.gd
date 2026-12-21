## Pure logic: what one background character is doing right now. They hold a resting clip
## (sitting, holding the strap) and, every so often, briefly do something else (yawn, take a
## call, watch the lights go by) before settling back. Timing comes from the caller's RNG stream.
class_name IdleVariety
extends RefCounted

var resting: StringName = &""
var variations: Array[StringName] = []
var gap_min_s: float = 14.0
var gap_max_s: float = 35.0
## Seconds a looping variation is held; one-shot clips use their own length (see clip_seconds).
var hold_min_s: float = 6.0
var hold_max_s: float = 14.0
## Lengths of one-shot clips (clip → seconds). Those play exactly once.
var clip_seconds: Dictionary = {}

var current: StringName = &""
var _rng: RandomNumberGenerator = null
var _timer: float = 0.0
var _last_variation: StringName = &""


## Starts at rest, with a random delay before the first variation.
func setup(rng: RandomNumberGenerator, p_resting: StringName, p_variations: Array[StringName]) -> void:
	_rng = rng
	resting = p_resting
	variations = p_variations
	current = resting
	_timer = _rand(gap_min_s * 0.3, gap_max_s)


## Advances time; returns the clip that should be playing now.
func tick(delta: float) -> StringName:
	if variations.is_empty():
		return resting
	_timer -= delta
	if _timer > 0.0:
		return current
	if current == resting:
		current = _pick_variation()
		_last_variation = current
		_timer = float(clip_seconds[current]) if clip_seconds.has(current) else _rand(hold_min_s, hold_max_s)
	else:
		current = resting
		_timer = _rand(gap_min_s, gap_max_s)
	return current


## True while a variation (not the resting clip) is playing.
func is_varying() -> bool:
	return current != resting


func _pick_variation() -> StringName:
	if variations.size() == 1:
		return variations[0]
	# Never the same thing twice in a row: people don't yawn back-to-back.
	for _i: int in range(4):
		var v: StringName = variations[_rng.randi() % variations.size() if _rng != null else 0]
		if v != _last_variation:
			return v
	return variations[0] if variations[0] != _last_variation else variations[1]


func _rand(a: float, b: float) -> float:
	return _rng.randf_range(a, b) if _rng != null else (a + b) * 0.5
