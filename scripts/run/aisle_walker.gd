## Pure movement logic for an NPC walking the coach aisle (constable, TC): walks end to end,
## turns smoothly, pauses at random spots, and stops to engage the player when close. Nobody walks
## through anybody: with the player in the way the walker stops short, waits, then turns back.
## No nodes, so it is unit-testable; the owner copies `z` / `yaw` onto the character.
class_name AisleWalker
extends RefCounted

enum State { WALK, PAUSE, ENGAGE, WAIT }

var z: float = 0.0
## Facing, as a Node3D rotation.y. GLB characters face −Z, so 0 walks toward −Z and PI toward +Z.
var yaw: float = 0.0
var dir: float = -1.0
var state: State = State.WALK

var speed_mps: float = 1.0
var z_min: float = -7.0
var z_max: float = 7.0
var pause_min_s: float = 2.0
var pause_max_s: float = 5.0
## Average metres walked between pauses (0 = never pause).
var pause_every_m: float = 4.0
var engage_range_m: float = 1.6
var engage_s: float = 3.0
var engage_cooldown_s: float = 20.0
var turn_rate_rad_s: float = 3.0
## Never comes closer to the player than this while they stand in the aisle.
var player_gap_m: float = 0.80
## How long to wait for the player to step aside before turning round.
var patience_s: float = 3.5

var _rng: RandomNumberGenerator = null
var _timer: float = 0.0
var _until_pause_m: float = 0.0
var _cooldown: float = 0.0


func setup(rng: RandomNumberGenerator, p_speed: float, p_z_min: float, p_z_max: float, start_z: float, start_dir: float) -> void:
	_rng = rng
	speed_mps = p_speed
	z_min = minf(p_z_min, p_z_max)
	z_max = maxf(p_z_min, p_z_max)
	z = clampf(start_z, z_min, z_max)
	dir = -1.0 if start_dir < 0.0 else 1.0
	yaw = _yaw_for(dir)
	state = State.WALK
	_timer = 0.0
	_cooldown = 0.0
	_until_pause_m = _next_pause_distance()


## Sets the RNG used for pause lengths and spacing (the run's "entities" stream, specs §8.7).
func set_rng(rng: RandomNumberGenerator) -> void:
	_rng = rng


## Puts the walker back at `start_z`, walking toward `start_dir`, keeping all tuning.
func reset(start_z: float, start_dir: float) -> void:
	setup(_rng, speed_mps, z_min, z_max, start_z, start_dir)


## Advances by `delta`. Returns true on the tick the state changes. `in_the_way`: the player is
## standing in the aisle (not in a seat bay or a doorway), so there is no room to pass.
func tick(delta: float, player_z: float, can_engage: bool, in_the_way: bool = false) -> bool:
	var prev: State = state
	_cooldown = maxf(0.0, _cooldown - delta)
	match state:
		State.WALK:
			var to_player: float = player_z - z
			var ahead: bool = signf(to_player) == dir or absf(to_player) < 0.4
			if can_engage and _cooldown <= 0.0 and ahead and absf(to_player) <= engage_range_m:
				state = State.ENGAGE
				_timer = engage_s
			elif _blocked(player_z, in_the_way):
				state = State.WAIT
				_timer = patience_s
			else:
				var step: float = speed_mps * delta
				z += dir * step
				if z <= z_min:
					z = z_min
					dir = 1.0
				elif z >= z_max:
					z = z_max
					dir = -1.0
				if pause_every_m > 0.0:
					_until_pause_m -= step
					if _until_pause_m <= 0.0:
						state = State.PAUSE
						_timer = _rand_range(pause_min_s, pause_max_s)
		State.WAIT:
			_timer -= delta
			if not _blocked(player_z, in_the_way):
				state = State.WALK
			elif _timer <= 0.0:
				dir = -dir
				state = State.WALK
		State.PAUSE, State.ENGAGE:
			_timer -= delta
			if state == State.ENGAGE and not can_engage:
				_timer = 0.0
			if _timer <= 0.0:
				if state == State.ENGAGE:
					_cooldown = engage_cooldown_s
				state = State.WALK
				_until_pause_m = _next_pause_distance()
	var face_dir: float = dir
	if state == State.ENGAGE and absf(player_z - z) > 0.05:
		face_dir = signf(player_z - z)
	yaw = rotate_toward(yaw, _yaw_for(face_dir), turn_rate_rad_s * delta)
	return state != prev


## True while the walker is actually moving (use it to pick the walk clip).
func is_moving() -> bool:
	return state == State.WALK


func _blocked(player_z: float, in_the_way: bool) -> bool:
	var ahead: float = (player_z - z) * dir
	return in_the_way and ahead > -0.2 and ahead < player_gap_m


func _yaw_for(d: float) -> float:
	return PI if d > 0.0 else 0.0


func _next_pause_distance() -> float:
	if pause_every_m <= 0.0:
		return INF
	return _rand_range(pause_every_m * 0.5, pause_every_m * 1.5)


func _rand_range(a: float, b: float) -> float:
	if _rng == null:
		return (a + b) * 0.5
	return _rng.randf_range(a, b)
