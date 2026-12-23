## Tracks Neend, Dhadkan, phone battery, blinks, breathing, ticket, and inventory.
class_name PlayerState
extends Node

## Posture changed by the player's own action.
signal posture_set(posture: StringName)

const MAX_SLOTS: int = 4

var neend: float = 12.0
var dhadkan: float = 10.0
var battery: float = 14.0
var posture: StringName = &"stand" # &"sit", &"stand", &"strap", &"door", &"crouch"
var phone_open: bool = false
var torch_on: bool = false
var camera_mode: bool = false
var breathing: bool = false
var ticket: Ticket = Ticket.new()
var inventory: Array[String] = ["item_chai", "item_water"]

var _blink_timer: float = 0.0
var _blink_active_remaining: float = 0.0
var _breathe_phase: float = 0.0
var _rng: RandomNumberGenerator = RandomNumberGenerator.new()


## Initializes state and RNG from the run seed and route.
func setup(route: Route, rng: RandomNumberGenerator) -> void:
	_rng = rng
	neend = 10.0
	dhadkan = 10.0
	battery = GameData.get_balance("battery", "start_percent", 14.0)
	posture = &"stand"
	phone_open = false
	torch_on = false
	camera_mode = false
	breathing = false
	_blink_timer = 0.0
	_blink_active_remaining = 0.0
	inventory = ["item_chai", "item_water"]
	# The ticket is dated tomorrow, and after midnight it is tomorrow: a good ticket.
	ticket.configure(route.origin, route.destination, str(_story("ticket_date")), str(_story("ticket_date")))
	Events.neend_changed.emit(neend)
	Events.dhadkan_changed.emit(dhadkan)
	Events.battery_changed.emit(battery)
	Events.posture_changed.emit(posture)


## Advances Neend, Dhadkan, battery drain, and micro-sleep blinks.
func tick(delta: float, is_cruising: bool, in_coach13: bool) -> void:
	if _blink_active_remaining > 0.0:
		_blink_active_remaining = maxf(0.0, _blink_active_remaining - delta)
		if _blink_active_remaining <= 0.0:
			Events.blink_ended.emit()

	var rate: float = _get_posture_neend_rate()
	if is_cruising and rate > 0.0:
		rate *= GameData.get_balance("neend", "rhythm_mult", 1.25)
	if dhadkan > 60.0:
		rate += GameData.get_balance("neend", "high_dhadkan_per_s", -0.22)
	if phone_open and battery > 0.0:
		rate += GameData.get_balance("neend", "phone_per_s", -0.35)
	if in_coach13:
		rate = 0.0

	add_neend(rate * delta)

	# Dhadkan decay / breathing / open-door tension
	if posture == &"door" and is_cruising:
		add_dhadkan(GameData.get_balance("dhadkan", "door_danger_per_s", 0.65) * delta)

	var decay: float = GameData.get_balance("dhadkan", "calm_decay_per_s", 1.5)
	if breathing:
		_breathe_phase += delta
		var half_cycle: float = GameData.get_balance("dhadkan", "breathe_half_cycle_s", 4.0)
		var mod_t: float = fmod(_breathe_phase, half_cycle * 2.0)
		var is_smooth: bool = mod_t < half_cycle * 1.95
		if is_smooth:
			decay = GameData.get_balance("dhadkan", "breathe_decay_per_s", 6.5)
	else:
		_breathe_phase = 0.0
	add_dhadkan(-decay * delta)

	# Battery drain
	var drain: float = 0.0
	if phone_open:
		drain += GameData.get_balance("battery", "screen_per_s", 0.05)
	if torch_on:
		drain += GameData.get_balance("battery", "torch_per_s", 0.08)
	if camera_mode and phone_open:
		drain += GameData.get_balance("battery", "camera_per_s", 0.12)
	if drain > 0.0 and battery > 0.0:
		battery = maxf(0.0, battery - drain * delta)
		if battery <= 0.0:
			torch_on = false
			phone_open = false
			camera_mode = false
		Events.battery_changed.emit(battery)

	# Micro-sleep blinks (specs §8.4)
	var blink_thr: float = GameData.get_balance("neend", "blink_threshold", 40.0)
	if neend >= blink_thr and _blink_active_remaining <= 0.0 and not in_coach13:
		_blink_timer += delta
		var interval: float = GameData.get_balance("neend", "blink_roll_interval_s", 8.0)
		if _blink_timer >= interval:
			_blink_timer = 0.0
			var prob: float = ((neend - blink_thr) / maxf(1.0, 100.0 - blink_thr)) * 0.5
			if _rng.randf() < prob:
				var long_thr: float = GameData.get_balance("neend", "long_blink_threshold", 70.0)
				var dur: float = _rng.randf_range(1.4, 3.2) if neend >= long_thr else 0.28
				_blink_active_remaining = dur
				Events.blink_started.emit(dur)


## Adds delta to Neend and triggers Coach 13 at 100.
func add_neend(amount: float) -> void:
	var prev: float = neend
	neend = clampf(neend + amount, 0.0, 100.0)
	if absf(neend - prev) > 0.001:
		Events.neend_changed.emit(neend)
	if neend >= 100.0 and prev < 100.0:
		Events.player_taken.emit("sleep")


## Adds delta to Dhadkan.
func add_dhadkan(amount: float) -> void:
	var prev: float = dhadkan
	dhadkan = clampf(dhadkan + amount, 0.0, 100.0)
	if absf(dhadkan - prev) > 0.001:
		Events.dhadkan_changed.emit(dhadkan)


## Changes player posture.
func set_posture(new_posture: StringName) -> void:
	if posture == new_posture:
		return
	posture = new_posture
	Events.posture_changed.emit(posture)
	posture_set.emit(posture)


## Uses an item from the 4-slot pocket inventory.
func use_item_slot(slot_index: int) -> bool:
	if slot_index < 0 or slot_index >= inventory.size():
		return false
	var item_id: String = inventory[slot_index]
	var def: Dictionary = GameData.items_by_id.get(item_id, {})
	if def.is_empty():
		return false
	var effect: Dictionary = def.get("effect", {})
	if effect.has("neend"):
		add_neend(float(effect["neend"]))
	if effect.has("dhadkan"):
		add_dhadkan(float(effect["dhadkan"]))
	if effect.has("battery"):
		battery = clampf(battery + float(effect["battery"]), 0.0, 100.0)
		Events.battery_changed.emit(battery)
	if bool(effect.get("fix_ticket", false)):
		ticket.repair(ticket.to_code)
	if bool(def.get("consumable", true)):
		inventory.remove_at(slot_index)
	return true


## Returns true if currently mid-blink.
func is_blinking() -> bool:
	return _blink_active_remaining > 0.0


func _get_posture_neend_rate() -> float:
	match posture:
		&"sit":
			return GameData.get_balance("neend", "sit_per_s", 0.48)
		&"strap":
			return GameData.get_balance("neend", "strap_per_s", -0.12)
		&"door":
			return GameData.get_balance("neend", "door_per_s", -1.4)
		_:
			return GameData.get_balance("neend", "stand_per_s", 0.08)


static func _story(key: String) -> Variant:
	return (GameData.balance.get("story", {}) as Dictionary).get(key, "")
