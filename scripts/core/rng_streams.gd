## Deterministic per-subsystem RandomNumberGenerator streams (specs §8.7).
class_name RngStreams
extends RefCounted

const SUBSYSTEMS: PackedStringArray = [
	"rules",
	"anomalies",
	"entities",
	"stations",
	"passengers",
	"announcements",
	"audio_variation",
]

var seed_text: String = ""
var master_seed: int = 0
var _streams: Dictionary = {}


## Initializes all subsystem RNG streams from a shareable seed string.
func setup(p_seed_text: String) -> void:
	seed_text = p_seed_text
	master_seed = p_seed_text.hash()
	_streams.clear()
	for name: String in SUBSYSTEMS:
		var rng: RandomNumberGenerator = RandomNumberGenerator.new()
		rng.seed = (str(master_seed) + ":" + name).hash()
		_streams[name] = rng


## Returns the RNG stream for a given subsystem.
func stream(name: String) -> RandomNumberGenerator:
	if not _streams.has(name):
		var rng: RandomNumberGenerator = RandomNumberGenerator.new()
		rng.seed = (str(master_seed) + ":" + name).hash()
		_streams[name] = rng
	return _streams[name] as RandomNumberGenerator


## Formats a canonical seed string matching specs §8.7.
static func make_seed_text(origin: String, dest: String, mode: StringName, digits: int) -> String:
	var mode_char: String = "F" if mode == &"fast" else "S"
	return "LF-%s-%s-%s-%05d" % [origin, dest, mode_char, abs(digits) % 100000]
