## Pure logic of the connecting doors: which leaf is open, where the player may walk, and when to
## move them into the neighbouring coach. Walking through is seamless: once the door has shut
## behind the player in the bellows, the world is re-dressed and the door ahead opens.
## Ends: −1 = front (−Z), +1 = rear (+Z).
class_name GangwayLogic
extends RefCounted

const BELLOWS_HALF_W: float = 0.75

signal crossed(end: int)
signal door_moved(end: int, opening: bool)

var half_l: float = 10.3
var end_in: float = 10.14
var gangway: float = 1.15
var move_s: float = 0.55
var auto_reach_m: float = 1.15
var linger_s: float = 1.6

## 0 shut … 1 open, per end (index 0 front, 1 rear).
var amount: PackedFloat32Array = PackedFloat32Array([0.0, 0.0])
var _target: PackedFloat32Array = PackedFloat32Array([0.0, 0.0])
var _idle: PackedFloat32Array = PackedFloat32Array([0.0, 0.0])
var _push: float = 0.0


static func idx(end: int) -> int:
	return 0 if end < 0 else 1


## Asks for a connecting door to open.
func request(end: int) -> void:
	var i: int = idx(end)
	_idle[i] = 0.0
	if _target[i] < 1.0:
		_target[i] = 1.0
		door_moved.emit(end, true)


func is_open(end: int) -> bool:
	return amount[idx(end)] > 0.62


## True while the player stands in the bellows between two coaches.
func in_gangway(z: float) -> bool:
	return absf(z) > half_l + 0.12


## Furthest |z| the player may reach toward `end`.
func z_limit(end: int, z: float) -> float:
	if is_open(end) or (in_gangway(z) and signi(int(signf(z))) == end):
		return half_l + gangway - 0.36
	return end_in - 0.27


## Advances the doors. `toward` is the player's speed along Z; `locked` says which ends are shut for good.
func tick(delta: float, x: float, z: float, toward: float, locked: Array[bool]) -> void:
	var end: int = -1 if z < 0.0 else 1
	var i: int = idx(end)
	var dist: float = end_in - absf(z)
	var in_aisle: bool = absf(x) < 0.42
	# Out on the platform the same z means nothing: only the bellows lead to the next coach.
	var in_bellows: bool = absf(x) < BELLOWS_HALF_W and in_gangway(z) and not locked[i]
	# Walking into the door opens it, so nobody has to discover a key first.
	if in_aisle and dist < auto_reach_m and signf(toward) == float(end) and absf(toward) > 0.4 and not locked[i]:
		_push += delta
		if _push > 0.12:
			request(end)
	else:
		_push = 0.0
	for e: int in [-1, 1]:
		var k: int = idx(e)
		var here: bool = e == end
		if _target[k] >= 1.0:
			if here and in_bellows and absf(z) > half_l + 0.34:
				_target[k] = 0.0
				door_moved.emit(e, false)
			elif not here or dist > auto_reach_m + 0.7:
				_idle[k] += delta
				if _idle[k] > linger_s:
					_target[k] = 0.0
					door_moved.emit(e, false)
			else:
				_idle[k] = 0.0
		amount[k] = move_toward(amount[k], _target[k], delta / maxf(move_s, 0.01))
	if in_bellows and amount[i] <= 0.0 and _target[i] <= 0.0:
		crossed.emit(end)
		# The player now stands in the other end's bellows; the door ahead opens at once.
		amount[i] = 0.0
		request(-end)


func reset() -> void:
	amount = PackedFloat32Array([0.0, 0.0])
	_target = PackedFloat32Array([0.0, 0.0])
	_idle = PackedFloat32Array([0.0, 0.0])
