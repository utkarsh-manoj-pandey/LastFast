## Where things are in the coach: doors, seats, hand grips, lights, fans. Read once from
## data/coach_layout.json, which tools/blender/coach_layout.py writes from the model's own numbers.
class_name CoachLayout
extends RefCounted

const PATH: String = "res://data/coach_layout.json"

static var _doc: Dictionary = {}


static func doc() -> Dictionary:
	if _doc.is_empty():
		var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(PATH))
		_doc = parsed as Dictionary if parsed is Dictionary else {}
	return _doc


static func num(key: String) -> float:
	return float(doc().get(key, 0.0))


## Seats as {p: Array[3], yaw, slot (0 window … 2 aisle), side, bay}.
static func seats() -> Array:
	return doc().get("seats", []) as Array


static func standing() -> Array:
	return doc().get("standing", []) as Array


static func bays() -> Array:
	return doc().get("bays_z", []) as Array


static func vec(v: Variant) -> Vector3:
	var a: Array = v as Array
	return Vector3(float(a[0]), float(a[1]), float(a[2]))


## Distance between the centres of neighbouring coaches (body plus gangway).
static func pitch() -> float:
	return (num("half_l") * 2.0) + num("gangway")


## The doorway nearest to `z` along the train: x = which coach (−1 ahead, 0 this one, 1 behind),
## y = the doorway's z in that coach's own space.
static func doorway_at(z: float) -> Vector2:
	var end: float = signf(z) if absf(z) > (pitch() * 0.5) else 0.0
	var local: float = z - end * pitch()
	var best: float = INF
	for d: Variant in doc().get("door_z", []) as Array:
		if absf(float(d) - local) < absf(best - local):
			best = float(d)
	return Vector2(end, best)


## Index of the nearest seat to `pos` within `reach` metres that is not in `taken`, or −1.
static func nearest_free_seat(pos: Vector3, taken: Dictionary, reach: float, look: Vector3 = Vector3.ZERO, min_cos: float = -1.0) -> int:
	var best: int = -1
	var best_d: float = reach * reach
	var list: Array = seats()
	for i: int in range(list.size()):
		if taken.has(i):
			continue
		var p: Vector3 = vec((list[i] as Dictionary)["p"])
		var to: Vector2 = Vector2(p.x - pos.x, p.z - pos.z)
		var d: float = to.length_squared()
		if d < best_d and (min_cos <= -1.0 or to.normalized().dot(Vector2(look.x, look.z)) >= min_cos):
			best_d = d
			best = i
	return best
