## The last minute of a good night: you step off at your own station, the train stays quiet, and the
## dog trots ahead to the stairs. Reaching him ends the ride (README §8.1, "Ghar").
class_name Homecoming
extends RefCounted

signal started

## Way of the dog in the station's own space: past the pillars and the bench to the foot of the stairs.
const PATH: PackedVector3Array = [Vector3(0.75, 0.0, -5.0), Vector3(-1.1, 0.0, -10.0), Vector3(-4.2, 0.0, -10.5), Vector3(-4.45, 0.0, -12.2)]

var on: bool = false

var _slot: Node3D = null
var _dog: CharacterAnimator = null
var _leg: int = 1
var _waiting: bool = false


## `dog` may be null: the stairs still end the ride.
func start(slot: Node3D, dog: CharacterAnimator) -> void:
	on = true
	_slot = slot
	_dog = dog
	_leg = 1
	_waiting = false
	if _dog != null:
		_dog.root.position = PATH[0]
		_dog.play(&"walk", -1.0, _b("dog_gets_up_s", 0.5))
	started.emit()


## Foot of the stairs, in world space.
func goal() -> Vector3:
	return _slot.to_global(PATH[PATH.size() - 1])


## Moves the dog. Returns true once the player has caught up with him at the stairs.
func tick(delta: float, player: Vector3) -> bool:
	if not on:
		return false
	_lead(delta, player)
	var g: Vector3 = goal()
	return Vector2(g.x - player.x, g.z - player.z).length() < _b("reach_m", 2.4)


## He keeps a few metres ahead, and looks back when you fall behind.
func _lead(delta: float, player: Vector3) -> void:
	if _dog == null or _leg >= PATH.size():
		return
	var gap: float = _dog.root.global_position.distance_to(player)
	_waiting = gap > _b("dog_waits_m", 7.0) or (_waiting and gap > _b("dog_goes_m", 4.0))
	if _waiting:
		_dog.play(&"idle")
		return
	_dog.play(&"walk")
	var to: Vector3 = PATH[_leg] - _dog.root.position
	var step: float = _b("dog_mps", 1.3) * delta
	if to.length() <= step:
		_dog.root.position = PATH[_leg]
		_leg += 1
		if _leg >= PATH.size():
			_dog.play(&"sit", -1.0, _b("dog_sits_s", 0.6))
		return
	_dog.root.position += to.normalized() * step
	_dog.root.rotation.y = lerp_angle(_dog.root.rotation.y, atan2(-to.x, -to.z), minf(1.0, delta * 5.0))


static func _b(key: String, fallback: float) -> float:
	return GameData.get_balance("homecoming", key, fallback)
