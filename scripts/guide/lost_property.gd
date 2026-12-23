## Three things left behind on this train, each on an empty seat of some coach. They turn out to be
## the player's own (README §3: hinted, never said).
class_name LostProperty
extends Node3D

const PROPS: String = "res://assets/models/props/"

class Thing:
	extends RefCounted
	var def: Dictionary = {}
	var coach: int = 0
	var node: Node3D = null
	var found: bool = false

var things: Array[Thing] = []

var _here: Thing = null
var _coach: int = 0


## Deals the things out over the rake. `rng` is this run's own stream.
func setup(defs: Array, start_coach: int, rake: int, rng: RandomNumberGenerator) -> void:
	for d_var: Variant in defs:
		var d: Dictionary = d_var as Dictionary
		var t: Thing = Thing.new()
		t.def = d
		t.coach = pick_coach(d.get("coach_offsets", [-1]) as Array, start_coach, rake, rng)
		var path: String = PROPS + str(d.get("prop", "")) + ".glb"
		if ResourceLoader.exists(path):
			t.node = (load(path) as PackedScene).instantiate() as Node3D
			t.node.visible = false
			add_child(t.node)
			CoachCrowd.set_layers(t.node)
		things.append(t)


static func pick_coach(offsets: Array, start_coach: int, rake: int, rng: RandomNumberGenerator) -> int:
	var off: int = int(offsets[rng.randi_range(0, offsets.size() - 1)])
	return clampi(start_coach + off, 1, rake)


## Lays out whatever belongs in coach `n`, on a seat that is free (and marks it taken).
func dress(n: int, taken: Dictionary) -> void:
	_coach = n
	_here = null
	for t: Thing in things:
		if t.node != null:
			t.node.visible = false
		if t.coach != n or t.found or t.node == null:
			continue
		var seats: Array = CoachLayout.seats()
		for i: int in range(seats.size()):
			var k: int = (i * 7 + n * 5) % seats.size()
			var s: Dictionary = seats[k] as Dictionary
			if int(s["slot"]) != 2 or taken.has(k):
				continue
			taken[k] = true
			var at: Vector3 = CoachLayout.vec(s["p"])
			t.node.position = at + Vector3(0.0, CoachLayout.num("seat_h"), 0.0)
			t.node.rotation.y = float(s["yaw"]) + 0.5
			t.node.visible = true
			_here = t
			break


## The thing lying within reach, or null.
func in_reach(pos: Vector3, reach: float) -> Thing:
	if _here == null or _here.found:
		return null
	var d: Vector2 = Vector2(_here.node.position.x - pos.x, _here.node.position.z - pos.z)
	return _here if d.length() < reach else null


func take(t: Thing) -> void:
	t.found = true
	if t.node != null:
		t.node.visible = false
	if _here == t:
		_here = null


func found_count() -> int:
	var n: int = 0
	for t: Thing in things:
		n += 1 if t.found else 0
	return n


## The nearest coach that still holds something, or 0 when everything has been found.
func next_coach() -> int:
	var best: int = 0
	for t: Thing in things:
		if not t.found and (best == 0 or absi(t.coach - _coach) < absi(best - _coach)):
			best = t.coach
	return best


func is_here() -> bool:
	return _here != null
