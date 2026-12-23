## The land that slides past the train: a ring of 24 m segments built in Blender (data/scenery.json).
## A new kind of land arrives from the front, one segment at a time, so nothing ever pops in view.
class_name SceneryBelt
extends Node3D

const GLB: String = "res://assets/models/scn/scn_%s_%s.glb"

var _doc: Dictionary = {}
var _protos: Dictionary = {}            # kit -> Array[Node3D], one per variant (never in the tree)
var _slots: Array[Node3D] = []
var _parts: Array[Dictionary] = []      # per slot: kit -> Node3D
var _serial: PackedInt32Array = PackedInt32Array()
var _next_serial: int = 0
var _kit: String = ""
var _len: float = 24.0
var _behind: float = 78.0
var _haze: float = 0.01
var _haze_col: Vector3 = Vector3(0.04, 0.032, 0.026)
var _sky_fill: Vector3 = Vector3.ZERO   # light of the low cloud on the ground = fill + haze × share
var _sky_from_haze: float = 0.0


func _init() -> void:
	_doc = GameData.scenery
	_len = float(_doc.get("segment_m", 24.0))
	_behind = float(_doc.get("behind_m", 78.0))
	var fill: Array = _doc.get("sky_fill", [0.05, 0.05, 0.05]) as Array
	_sky_fill = Vector3(float(fill[0]), float(fill[1]), float(fill[2]))
	_sky_from_haze = float(_doc.get("sky_from_haze", 0.0))
	for i: int in range(int(_doc.get("segments", 9.0))):
		var slot: Node3D = Node3D.new()
		slot.position.z = _behind - _len * (float(i) + 0.5)
		add_child(slot)
		_slots.append(slot)
		_parts.append({})
		_serial.append(i)
	_next_serial = _slots.size()


func _notification(what: int) -> void:
	if what == NOTIFICATION_PREDELETE:
		for list: Variant in _protos.values():
			for n: Variant in list as Array:
				(n as Node).free()


## The kit of a biome ("city", "sea", …).
func kit_of(biome: String) -> String:
	return str((_doc.get("biomes", {}) as Dictionary).get(biome, _doc.get("default", "city")))


func kit_num(kit: String, key: String, fallback: float) -> float:
	return float(((_doc.get("kits", {}) as Dictionary).get(kit, {}) as Dictionary).get(key, fallback))


## Loads every land the route crosses, so changing on the way never touches the disk.
func prepare(biomes: PackedStringArray) -> void:
	for b: String in biomes:
		var kit: String = kit_of(b)
		if _protos.has(kit):
			continue
		var list: Array = []
		for v: Variant in ((_doc.get("kits", {}) as Dictionary).get(kit, {}) as Dictionary).get("variants", ["a"]) as Array:
			var path: String = GLB % [kit, str(v)]
			if ResourceLoader.exists(path):
				var n: Node3D = (load(path) as PackedScene).instantiate() as Node3D
				MaterialLibrary.apply_scenery(n)
				_add_halos(n)
				list.append(n)
		_protos[kit] = list
		for i: int in range(_slots.size()):
			_part(i, kit)


## `at_once` fills the whole view (start of a run); otherwise the land arrives from the front.
func set_biome(biome: String, at_once: bool = false) -> void:
	prepare(PackedStringArray([biome]))
	_kit = kit_of(biome)
	if at_once:
		for i: int in range(_slots.size()):
			_show(i)
		_haze = kit_num(_kit, "haze", 0.01)
		_haze_col = _kit_haze()
		_push_haze()


func tick(delta: float, move_z: float) -> void:
	var total: float = _len * float(_slots.size())
	for i: int in range(_slots.size()):
		var s: Node3D = _slots[i]
		s.position.z += move_z
		if s.position.z > _behind + _len * 0.5:
			s.position.z -= total
			_serial[i] = _next_serial
			_next_serial += 1
			_show(i)
	var k: float = minf(1.0, delta * 0.25)
	var want: float = kit_num(_kit, "haze", 0.01)
	if absf(want - _haze) > 0.0001 or _haze_col.distance_squared_to(_kit_haze()) > 0.000001:
		_haze = lerpf(_haze, want, k)
		_haze_col = _haze_col.lerp(_kit_haze(), k)
		_push_haze()


## 1 = the coach is lit and throws its windows on the ground, 0 = blackout.
func set_train_light(gain: float) -> void:
	MaterialLibrary.set_scenery_param("train_gain", gain * float(_doc.get("train_light", 1.0)))


func _show(i: int) -> void:
	var parts: Dictionary = _parts[i]
	for key: Variant in parts.keys():
		(parts[key] as Node3D).visible = false
	var n: Node3D = _part(i, _kit)
	if n != null:
		n.visible = true


## The node of `kit` in slot i (made once). Neighbouring slots use other variants and, where the
## land allows it, the same segment turned half round.
func _part(i: int, kit: String) -> Node3D:
	var parts: Dictionary = _parts[i]
	if parts.has(kit):
		return parts[kit] as Node3D
	var list: Array = _protos.get(kit, []) as Array
	if list.is_empty():
		return null
	var n: Node3D = (list[i % list.size()] as Node3D).duplicate(0) as Node3D   # 0: copy the edited nodes, not the GLB
	var turn: bool = bool(((_doc.get("kits", {}) as Dictionary).get(kit, {}) as Dictionary).get("turn", true))
	if turn and (i / list.size()) % 2 == 1:
		n.rotation.y = PI
	n.visible = false
	_slots[i].add_child(n)
	parts[kit] = n
	return n


## Lamp glows, one draw call per segment. Blender leaves empties "Halo_<kind>_<n>_<size cm>".
func _add_halos(proto: Node3D) -> void:
	var found: Array[Node3D] = []
	for n: Node in proto.find_children("Halo_*", "Node3D", true, false):
		found.append(n as Node3D)
	if found.is_empty():
		return
	var quad: QuadMesh = QuadMesh.new()
	quad.material = Glow.billboard_material()
	var mm: MultiMesh = MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_colors = true
	mm.mesh = quad
	mm.instance_count = found.size()
	var colours: Dictionary = _doc.get("halo", {}) as Dictionary
	for i: int in range(found.size()):
		var bits: PackedStringArray = String(found[i].name).split("_")
		var size: float = float(bits[bits.size() - 1]) * 0.01
		var c: Array = colours.get(bits[1], [1.0, 0.7, 0.4, 0.5]) as Array
		mm.set_instance_transform(i, Transform3D(Basis.IDENTITY.scaled(Vector3.ONE * size), found[i].position))
		mm.set_instance_color(i, Color(float(c[0]), float(c[1]), float(c[2]), float(c[3])))
		found[i].free()
	var inst: MultiMeshInstance3D = MultiMeshInstance3D.new()
	inst.multimesh = mm
	inst.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	proto.add_child(inst)


func _kit_haze() -> Vector3:
	var a: Array = ((_doc.get("kits", {}) as Dictionary).get(_kit, {}) as Dictionary).get("haze_col", [0.04, 0.032, 0.026]) as Array
	return Vector3(float(a[0]), float(a[1]), float(a[2]))


func _push_haze() -> void:
	MaterialLibrary.set_scenery_param("haze", _haze)
	MaterialLibrary.set_scenery_param("haze_col", _haze_col)
	MaterialLibrary.set_scenery_param("sky_light", _sky_fill + _haze_col * _sky_from_haze)
