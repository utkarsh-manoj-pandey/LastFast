## Controls the train's speed curve, doors, emergency chain, and halt timing.
class_name TrainController
extends Node

signal speed_changed(speed_mps: float)
signal halt_completed()

var current_speed_mps: float = 0.0
var target_speed_mps: float = 0.0
var doors_open: bool = false
var is_halted: bool = true
var is_chain_stopped: bool = false
## Metres left to the stopping mark while braking for a station (−1 when not braking for one).
var stop_remaining_m: float = -1.0

var _accel: float = 0.9
var _brake: float = 1.0
var _max_speed: float = 22.0
var _chain_timer: float = 0.0
var _halt_remaining: float = 0.0


func _ready() -> void:
	_accel = GameData.get_balance("train", "accel_mps2", 0.9)
	_brake = GameData.get_balance("train", "brake_mps2", 1.0)
	_max_speed = GameData.get_balance("train", "max_speed_mps", 22.0)


## Starts accelerating toward cruise speed.
func depart(cruise_mps: float = -1.0) -> void:
	doors_open = false
	is_halted = false
	is_chain_stopped = false
	stop_remaining_m = -1.0
	target_speed_mps = _max_speed if cruise_mps < 0.0 else minf(cruise_mps, _max_speed)


## Begins braking to stop exactly `distance_m` ahead (default: the comfortable service-brake
## distance from the current speed). The station platform is spawned at this mark, so the
## coach doors always come to rest alongside it.
func begin_braking(distance_m: float = -1.0) -> void:
	target_speed_mps = 0.0
	stop_remaining_m = distance_m if distance_m > 0.0 else stopping_distance()


## Distance (m) the service brake needs to stop from the current speed.
func stopping_distance() -> float:
	return current_speed_mps * current_speed_mps / (2.0 * maxf(_brake, 0.01))


## Opens doors and starts the station halt countdown.
func enter_halt(duration_s: float) -> void:
	current_speed_mps = 0.0
	target_speed_mps = 0.0
	is_halted = true
	doors_open = true
	_halt_remaining = duration_s
	stop_remaining_m = -1.0
	speed_changed.emit(0.0)


## Pulls the emergency alarm chain, halting the train in the dark temporarily.
func pull_chain() -> void:
	if is_halted or is_chain_stopped:
		return
	is_chain_stopped = true
	target_speed_mps = 0.0
	_chain_timer = 14.0
	Events.emergency_chain_pulled.emit()


## Updates train speed and active halt/chain timers.
func tick(delta: float) -> void:
	var prev: float = current_speed_mps
	if stop_remaining_m > 0.0 and not is_chain_stopped and not is_halted:
		# Closed-loop service brake: follow the curve v = √(2·a·d) down to the stopping mark.
		# Below the curve (e.g. after an emergency-chain stop short of the platform) it creeps up to it.
		var v_curve: float = minf(sqrt(2.0 * _brake * stop_remaining_m), _max_speed)
		if current_speed_mps > v_curve:
			var decel_s: float = minf(current_speed_mps * current_speed_mps / (2.0 * stop_remaining_m), _brake * 2.5)
			current_speed_mps = maxf(0.0, current_speed_mps - decel_s * delta)
		else:
			current_speed_mps = minf(v_curve, current_speed_mps + _accel * delta)
	elif current_speed_mps < target_speed_mps:
		current_speed_mps = minf(target_speed_mps, current_speed_mps + _accel * delta)
	elif current_speed_mps > target_speed_mps:
		var decel: float = _brake * (2.6 if is_chain_stopped else 1.0)
		current_speed_mps = maxf(target_speed_mps, current_speed_mps - decel * delta)

	if stop_remaining_m > 0.0:
		stop_remaining_m = maxf(0.0, stop_remaining_m - (prev + current_speed_mps) * 0.5 * delta)
		if stop_remaining_m <= GameData.get_balance("train", "stop_tolerance_m", 0.05):
			current_speed_mps = 0.0
			stop_remaining_m = 0.0

	if absf(current_speed_mps - prev) > 0.001:
		speed_changed.emit(current_speed_mps)

	if is_chain_stopped and current_speed_mps <= 0.05:
		_chain_timer -= delta
		if _chain_timer <= 0.0:
			is_chain_stopped = false
			target_speed_mps = _max_speed * 0.85

	if is_halted and _halt_remaining > 0.0:
		_halt_remaining -= delta
		if _halt_remaining <= 0.0:
			halt_completed.emit()


## True once the train has come to rest on the station stopping mark.
func is_stopped_at_mark() -> bool:
	return stop_remaining_m == 0.0 and current_speed_mps <= 0.0


## Returns true if moving steadily at cruising speed.
func is_cruising() -> bool:
	return not is_halted and not is_chain_stopped and current_speed_mps > 12.0


## Returns remaining seconds in the current station halt.
func get_halt_remaining() -> float:
	return maxf(0.0, _halt_remaining)
