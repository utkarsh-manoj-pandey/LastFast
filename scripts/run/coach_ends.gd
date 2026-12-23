## The two ends of the coach: sliding connecting doors, the bellows corridors behind them, and the
## LED signs above. GangwayLogic decides; this node moves the leaves and the door colliders.
class_name CoachEnds
extends Node3D

const PATH_DOOR: String = "res://assets/models/train/trn_door_end.glb"
const PATH_GANGWAY: String = "res://assets/models/train/trn_gangway.glb"

var logic: GangwayLogic = GangwayLogic.new()
var leds: Array[LedPanel] = []

var _leaves: Array[Node3D] = []
var _blocks: Array[CollisionShape3D] = []
var _slide: float = 0.94


func _init() -> void:
	logic.half_l = CoachLayout.num("half_l")
	logic.end_in = CoachLayout.num("end_in")
	logic.gangway = CoachLayout.num("gangway")
	logic.move_s = GameData.get_balance("train", "end_door_move_s", 0.55)
	logic.auto_reach_m = GameData.get_balance("train", "end_door_auto_reach_m", 1.15)
	_slide = CoachLayout.num("end_door_w") + 0.02


func _ready() -> void:
	var mid: float = logic.half_l + logic.gangway * 0.5
	var body: StaticBody3D = StaticBody3D.new()
	add_child(body)
	for i: int in range(2):
		var s: float = -1.0 if i == 0 else 1.0
		var gw: Node3D = _spawn(PATH_GANGWAY)
		if gw != null:
			gw.position.z = s * mid
			MaterialLibrary.apply(gw)
		var near: Node3D = _spawn(PATH_DOOR)
		var far: Node3D = _spawn(PATH_DOOR)
		for leaf: Node3D in [near, far]:
			if leaf != null:
				leaf.rotation.y = 0.0 if i == 0 else PI
				MaterialLibrary.apply(leaf)
		if near != null:
			near.position.z = s * (logic.half_l + 0.01)
		if far != null:
			far.position.z = s * (logic.half_l + logic.gangway - 0.01)
		_leaves.append(near)
		var hw: float = CoachLayout.num("end_door_w") * 0.5
		_blocks.append(CoachColliders.box(body, Vector3(-hw, 0.0, s * (logic.half_l - 0.02)), Vector3(hw, 2.0, s * (logic.half_l + 0.05))))
		var led: LedPanel = LedPanel.new().setup(Vector2(1.12, 0.115), Color(1.0, 0.26, 0.06))
		led.position = Vector3(0.0, 2.165, s * (logic.end_in - 0.083))
		led.rotation.y = 0.0 if i == 0 else PI
		add_child(led)
		leds.append(led)


## Moves the leaves and tells the caller what the doors did (through GangwayLogic's signals).
func tick(delta: float, player: Vector3, toward: float, locked: Array[bool], power: float) -> void:
	logic.tick(delta, player.x, player.z, toward, locked)
	for i: int in range(2):
		var a: float = logic.amount[i]
		var e: float = a * a * (3.0 - 2.0 * a)
		if _leaves[i] != null:
			_leaves[i].position.x = _slide * e * (1.0 if i == 0 else -1.0)
		_blocks[i].disabled = a > 0.62
	for led: LedPanel in leds:
		led.tick(delta)
		led.set_energy(2.6 * maxf(power, 0.12))


func _spawn(path: String) -> Node3D:
	if not ResourceLoader.exists(path):
		return null
	var n: Node3D = (load(path) as PackedScene).instantiate() as Node3D
	add_child(n)
	return n
