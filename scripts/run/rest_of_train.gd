## The rest of the rake: the coaches ahead of and behind the one you are in, and a cab at each end.
## From the platform or a doorway you see whole coaches; from inside, only the room beyond each
## connecting door. They share the first coach's meshes and materials, so the lights dim together.
class_name RestOfTrain
extends Node3D

const TRAIN: String = "res://assets/models/train/"
## What can be made out in another coach.
const SEEN_INSIDE: PackedStringArray = ["CoachWalls", "TubelightTubes", "Int_m_ceiling", "Int_m_floor", "Int_m_dado", "Int_m_yellow",
	"Int_m_chequer", "Int_m_posters", "Int_m_red"]
## Seats of the next coach; two coaches away nobody can tell.
const SEEN_NEXT: String = "CoachBenches"
## Poles, racks and fan cages: half of a coach's triangles, drawn only when you stand near that coach.
const SEEN_CLOSE: PackedStringArray = ["Int_m_steel", "Int_m_grey"]
const FRONT: int = 0
const REAR: int = 1

## Offsets in coaches from the one the player is in, e.g. [−1, 1, −2, 2].
var _places: PackedInt32Array = PackedInt32Array()
var _shells: Array[Node3D] = []
var _rooms: Array[Node3D] = []
var _there: Array[bool] = []
var _fine: Array[Node3D] = []           # the close-up parts of the coaches at −1 and +1
var _close_z: float = 6.0
var _cabs: Array[Node3D] = [null, null]
var _cab_there: Array[bool] = [false, false]
## Black behind the window of a connecting door that has no coach beyond it.
var _blinds: Array[Node3D] = []


## Builds everything once. `tube` is the shared material of the tubelights.
func setup(lightmap: String, tube: Material) -> void:
	var each_way: int = int(GameData.get_balance("train", "rest_each_way", 2.0))
	for d: int in range(1, each_way + 1):
		for s: int in [-1, 1]:
			var z: float = float(s * d) * CoachLayout.pitch()
			var shell: Node3D = _spawn("trn_coach_exterior.glb", z)
			if shell != null:
				MaterialLibrary.apply(shell)
				CoachCrowd.set_layers(shell)
			var room: Node3D = _spawn("trn_coach_interior.glb", z)
			if room != null:
				_strip(room, d == 1, s)
				MaterialLibrary.apply(room, lightmap)
				var tubes: MeshInstance3D = room.find_child("TubelightTubes", true, false) as MeshInstance3D
				if tubes != null and tube != null:
					tubes.material_override = tube
				if d == 1:
					_shut_far_end(room, float(s))
			_places.append(s * d)
			_shells.append(shell)
			_rooms.append(room)
			_there.append(false)
	for i: int in range(2):
		_cabs[i] = _spawn("trn_cab_front.glb", 0.0)
		if _cabs[i] != null:
			_drop(_cabs[i], "Cab_m_taillight" if i == FRONT else "Cab_m_headlight")
			_cabs[i].rotation.y = 0.0 if i == FRONT else PI
			MaterialLibrary.apply(_cabs[i])
			CoachCrowd.set_layers(_cabs[i])
		_blinds.append(_blind(-1.0 if i == FRONT else 1.0))
	_close_z = GameData.get_balance("train", "rest_close_from_z", 6.0)
	tick(false, 0.0)


## Puts coach `n` of `total` in the middle: which neighbours exist, and where the train ends.
## `alone`: Coach 13 is coupled to nothing.
func dress(n: int, total: int, alone: bool = false) -> void:
	for i: int in range(_places.size()):
		var k: int = n + _places[i]
		_there[i] = not alone and k >= 1 and k <= total
	var reach: int = _places.size() / 2
	var ahead: PackedInt32Array = PackedInt32Array([n - 1, total - n])
	for i: int in range(2):
		_cab_there[i] = not alone and ahead[i] <= reach
		if _cabs[i] != null:
			_cabs[i].position.z = (-1.0 if i == FRONT else 1.0) * (float(ahead[i]) * CoachLayout.pitch() + CoachLayout.num("half_l"))
		_blinds[i].visible = alone or ahead[i] <= 0


## `outside`: the player is on the platform or at an open doorway and can see along the train.
## `z`: how far along this coach they stand.
func tick(outside: bool, z: float) -> void:
	for f: Node3D in _fine:
		f.visible = float(f.get_meta(&"end")) * z > _close_z
	for i: int in range(_places.size()):
		if _shells[i] != null:
			_shells[i].visible = outside and _there[i]
		if _rooms[i] != null:
			_rooms[i].visible = _there[i] and (outside or absi(_places[i]) == 1)
	for i: int in range(2):
		if _cabs[i] != null:
			_cabs[i].visible = outside and _cab_there[i]


## How many coaches are coupled on, for the tests and the debug overlay.
func coupled() -> int:
	return _there.count(true)


func has_cab(end: int) -> bool:
	return _cab_there[FRONT if end < 0 else REAR]


func _spawn(file: String, z: float) -> Node3D:
	if not ResourceLoader.exists(TRAIN + file):
		return null
	var n: Node3D = (load(TRAIN + file) as PackedScene).instantiate() as Node3D
	n.position.z = z
	add_child(n)
	return n


## The door at the other end of the next coach, with a dark corridor behind its window.
func _shut_far_end(room: Node3D, s: float) -> void:
	var leaf: Node3D = _spawn("trn_door_end.glb", 0.0)
	if leaf == null:
		return
	leaf.reparent(room, false)
	leaf.position.z = s * (CoachLayout.num("half_l") + 0.01)
	leaf.rotation.y = 0.0 if s < 0.0 else PI
	MaterialLibrary.apply(leaf)
	_blind(s).reparent(room, false)


func _strip(room: Node3D, close: bool, s: int) -> void:
	for n: Node in room.find_children("*", "MeshInstance3D", true, false):
		if close and SEEN_CLOSE.has(String(n.name)):
			n.set_meta(&"end", s)
			_fine.append(n as Node3D)
		elif not (close and n.name == SEEN_NEXT) and not SEEN_INSIDE.has(String(n.name)):
			n.free()


func _drop(root: Node3D, part: String) -> void:
	var n: Node = root.find_child(part, true, false)
	if n != null:
		n.free()


func _blind(s: float) -> MeshInstance3D:
	var mi: MeshInstance3D = MeshInstance3D.new()
	var q: QuadMesh = QuadMesh.new()
	q.size = Vector2(CoachLayout.num("end_door_w") + 0.3, 2.3)
	mi.mesh = q
	var m: StandardMaterial3D = StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.albedo_color = Color.BLACK
	mi.material_override = m
	mi.position = Vector3(0.0, 1.15, s * (CoachLayout.num("half_l") + 0.10))
	mi.rotation.y = 0.0 if s < 0.0 else PI
	add_child(mi)
	return mi
