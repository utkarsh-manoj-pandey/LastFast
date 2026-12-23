## Box colliders for the coach, laid out from the same numbers as the model. Simple boxes keep the
## narrow aisle smooth to walk (the render mesh would snag on every tube).
class_name CoachColliders
extends RefCounted

const WALL_H: float = 2.4


## Builds the static body: floor, side walls with open doorways, bulkheads, benches, partitions.
static func build() -> StaticBody3D:
	var body: StaticBody3D = StaticBody3D.new()
	body.name = "CoachBody"
	var d: Dictionary = CoachLayout.doc()
	var half_w: float = float(d["half_w"])
	var inner: float = float(d["inner_x"])
	var end_in: float = float(d["end_in"])
	var half_l: float = float(d["half_l"])
	var aisle: float = float(d["aisle_half_w"])
	var dw: float = float(d["door_w"]) * 0.5
	var ew: float = float(d["end_door_w"]) * 0.5
	var reach: float = half_l + float(d["gangway"])
	box(body, Vector3(-half_w, -0.4, -reach), Vector3(half_w, 0.0, reach))
	var edges: Array[float] = [-half_l]
	for z: Variant in d["door_z"] as Array:
		edges.append_array([float(z) - dw, float(z) + dw])
	edges.append(half_l)
	for sx: float in [-1.0, 1.0]:
		for i: int in range(0, edges.size(), 2):
			box(body, Vector3(sx * inner, 0.0, edges[i]), Vector3(sx * (half_w + 0.02), WALL_H, edges[i + 1]))
		for sz: float in [-1.0, 1.0]:
			box(body, Vector3(sx * ew, 0.0, sz * end_in), Vector3(sx * half_w, WALL_H, sz * half_l))
			box(body, Vector3(sx * (ew + 0.1), 0.0, sz * half_l), Vector3(sx * half_w, WALL_H, sz * reach))
			# the side of the coaches ahead and behind, and the edge where the train ends
			box(body, Vector3(sx * inner, 0.0, sz * half_l), Vector3(sx * (half_w + 0.02), WALL_H, sz * (reach + CoachLayout.pitch())))
		for b_var: Variant in d["bays_z"] as Array:
			var b: Array = b_var as Array
			for k: int in range(2):
				var z_back: float = float(b[k])
				var dir: float = 1.0 if k == 0 else -1.0
				box(body, Vector3(sx * aisle, 0.0, z_back), Vector3(sx * inner, float(d["seat_h"]), z_back + dir * 0.44))
				box(body, Vector3(sx * aisle, 0.0, z_back - 0.02), Vector3(sx * inner, 1.05, z_back + dir * 0.06))
	return body


## Adds an axis-aligned box between two corners.
static func box(body: StaticBody3D, a: Vector3, b: Vector3) -> CollisionShape3D:
	var cs: CollisionShape3D = CollisionShape3D.new()
	var s: BoxShape3D = BoxShape3D.new()
	s.size = (b - a).abs()
	cs.shape = s
	cs.position = (a + b) * 0.5
	body.add_child(cs)
	return cs
