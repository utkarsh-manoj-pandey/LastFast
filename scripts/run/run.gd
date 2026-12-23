## Main Run scene: puts the world, the directors, the guide and the HUD together, and passes input
## and events between them.
extends Node

const ITEM_ACTIONS: Array[StringName] = [&"item_1", &"item_2", &"item_3", &"item_4"]

var _world: RunWorld = null
var _coach: CoachBuilder = null
var _scroller: WorldScroller = null
var _player: PlayerController = null
var _train: TrainController = null
var _player_state: PlayerState = null
var _journey: JourneyDirector = null
var _anomaly_dir: AnomalyDirector = null
var _rules_sys: RulesSystem = null
var _announce_sys: AnnouncementSystem = null
var _audio_dir: AudioDirector = null

var _hud: Hud = null
var _guide: RunGuide = RunGuide.new()
var _debug_visible: bool = false

var _blink_target: float = 0.0
var _boarding: bool = false
var _passengers_stare: bool = false
var _paused: bool = false
var _story: StoryTriggers = StoryTriggers.new()
var _first_anomaly_seen: bool = false
var _locked_ends: Array[bool] = [false, false]
var _departure_warned: bool = false
var _home: Homecoming = Homecoming.new()
var _texts: RunTexts = RunTexts.new()
var _halt_station_name: String = ""
var _dest_name: String = ""


func _ready() -> void:
	if not GameData.is_loaded:
		GameData.load_all()
		Network.build_graph()
	_build_world()
	_build_directors()
	_build_ui()
	_connect_signals()
	_world.apply_preset()

	var route: Route = SceneRouter.pending_route
	var seed_text: String = SceneRouter.pending_seed_text
	if route == null:
		route = Network.find_route("CSMT", "CLA", &"slow", "HB")
		seed_text = RngStreams.make_seed_text("CSMT", "CLA", &"slow", 48213)

	_texts.setup(_journey, _player_state)
	_journey.start(route, seed_text, _train, _player_state, _anomaly_dir, _rules_sys, _announce_sys, _audio_dir)
	_player.rake_coaches = int(GameData.get_balance("train", "rake_coaches", 12.0))
	_dest_name = RunTexts.station(route.destination)
	_coach.set_rules_text(_rules_sys.active_rules)
	var entity_rng: RandomNumberGenerator = _journey.rng_streams.stream("entities")
	_coach.setup_animation(entity_rng, _player.get_look_target())
	_player.gangway = _coach.ends.logic
	_player.seats_taken = _coach.crowd.taken
	_coach.ends.logic.crossed.connect(_on_coach_crossed)
	_coach.ends.logic.door_moved.connect(func(_end: int, opening: bool) -> void: _audio_dir.play_door(opening))
	_coach.signage.set_route(RunTexts.stop_names(route))
	add_child(_guide)
	_guide.setup(_hud, _journey, _player, _player_state, _coach, _anomaly_dir, _rules_sys, _audio_dir)
	_guide.station = _scroller.station
	_enter_coach(_journey.coach_number, 0)
	_scroller.setup_animation(entity_rng)
	_scroller.station.set_service("%s  %s  %s" % [_texts.destination_mr(), _dest_name.to_upper(), "F" if route.mode == &"fast" else "S"])
	# The origin platform is alongside as the run begins, and slides away as the train pulls out.
	_spawn_station(route.origin, _journey.get_door_side_for_stop(route.origin), 0.0)
	_scroller.release_station()
	_world.set_biome(_journey.get_current_biome())
	_scroller.set_biome(_journey.get_current_biome(), true)
	_scroller.prepare(RunTexts.biomes(route))
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
	_start_story()


## Aai's earlier messages are already on the phone; after the prologue, her warning arrives as
## you board and the title card follows (README §2, scene 6).
func _start_story() -> void:
	_story.setup(GameData.messages)
	for m: Dictionary in _story.fire("run_start"):
		_hud.phone.add_message(str(m.get("sender", "")), tr(str(m.get("text_key", ""))), str(m.get("time_text", "")))
	_guide.begin(GameData.get_balance("story", "intro_title_delay_s", 4.0) + 6.0 if SceneRouter.play_run_intro else 0.0)
	if not SceneRouter.play_run_intro:
		return
	SceneRouter.play_run_intro = false
	get_tree().create_timer(GameData.get_balance("story", "intro_message_delay_s", 3.0)).timeout.connect(func() -> void:
		_deliver(_story.fire("neend_40"))
		_hud.show_title_card(GameData.get_balance("story", "intro_title_delay_s", 4.0)))


func _deliver(msgs: Array[Dictionary]) -> void:
	for m: Dictionary in msgs:
		var sender: String = str(m.get("sender", ""))
		var text: String = tr(str(m.get("text_key", "")))
		_hud.phone.add_message(sender, text, str(m.get("time_text", "")))
		_hud.notify(sender, text, GameData.get_balance("story", "message_toast_s", 6.0))
		_audio_dir.play_phone_buzz()
		Events.sound_caption_shown.emit(tr("CAPTION_PHONE"), 2.0)


func _unhandled_input(event: InputEvent) -> void:
	if _hud.is_help_open():
		return
	if event.is_action_pressed("pause"):
		if _hud.journal.is_open():
			_hud.journal.close()
		else:
			_toggle_pause()
	elif _paused:
		return
	elif event.is_action_pressed("help"):
		_open_help()
	elif event.is_action_pressed("journal") or (_hud.journal.is_open() and event.is_action_pressed("interact")):
		_guide.toggle_journal()
	elif event.is_action_pressed("phone_toggle"):
		_player_state.phone_open = not _player_state.phone_open and _player_state.battery > 0.0
		_hud.phone.set_open(_player_state.phone_open)
		_guide.on_phone(_player_state.phone_open)
	elif event.is_action_pressed("check_ticket"):
		var t: Ticket = _player_state.ticket
		var valid: bool = t.is_valid_for(_journey.route.destination)
		_hud.ticket.set_open(not _hud.ticket.is_open(), RunTexts.ticket(t), valid)
		_guide.on_ticket(_hud.ticket.is_open(), valid)
	elif event.is_action_pressed("debug_overlay"):
		_debug_visible = not _debug_visible
		_hud.set_debug(_debug_visible, "")
	else:
		for i: int in range(PlayerState.MAX_SLOTS):
			if event.is_action_pressed(ITEM_ACTIONS[i]):
				_use_item(i)


## H freezes the ride like the pause menu does, and hands it back afterwards.
func _open_help() -> void:
	_paused = true
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	_hud.open_help(_guide.primer.is_running())


func _on_help_closed() -> void:
	if not _hud.pause.visible:
		_paused = false
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED


func _use_item(slot: int) -> void:
	if slot >= _player_state.inventory.size():
		return
	var def: Dictionary = GameData.items_by_id.get(_player_state.inventory[slot], {}) as Dictionary
	if _player_state.use_item_slot(slot):
		_audio_dir.play_pickup()
		_hud.show_caption(tr("ITEM_USED") % tr(str(def.get("name_key", ""))), 2.5)


func _physics_process(delta: float) -> void:
	if _paused:
		return

	_journey.tick(delta)
	var spd: float = _train.current_speed_mps
	_player.train_speed_mps = spd
	var halted: bool = _journey.state == JourneyDirector.State.HALTED
	_player.set_context(_journey.in_coach13, halted, _scroller.platform_side if halted else 0.0, _halt_station_name)
	_scroller.tick(delta, spd)
	_scroller.set_train_light(_coach.lighting.power)
	_world.update_sky(delta)
	_world.update_rain(spd, _scroller.get_shelter_side(GameData.get_balance("weather", "shelter_range_m", 45.0)))
	_coach.lighting.dark_rows = _journey.coach13_dark() * float(CoachLighting.ROWS) if _journey.in_coach13 else 0.0
	_coach.tick(delta, spd, Config.reduce_flicker, _player.position, _passengers_stare, 0.0 if halted else 1.0)
	_coach.ends.tick(delta, _player.position, _player.velocity.z, _locked_ends, _coach.lighting.power)
	_audio_dir.set_halted(_journey.state == JourneyDirector.State.HALTED)
	_audio_dir.update_mix(delta, spd, _player_state.neend, _player_state.dhadkan, _player.get_door_proximity(), _journey.in_coach13)
	_journey.player_on_platform = halted and _player.is_outside()
	if not _home.on and _journey.player_on_platform and _journey.is_at_destination():
		_come_home()
	if _home.tick(delta, _player.position):
		_journey.trigger_ending("ending_ghar")
	_update_halt_ui(halted and not _home.on)

	if _player_state.neend >= _story.next_neend:
		_deliver(_story.check_neend(_player_state.neend))
	_guide.tick(delta, halted)
	_update_post(delta)
	_update_ui()


func _build_world() -> void:
	_world = RunWorld.new()
	add_child(_world)
	_coach = CoachBuilder.new()
	_world.view.add_child(_coach)
	_scroller = WorldScroller.new()
	_world.view.add_child(_scroller)
	_player = PlayerController.new()
	_player.position = Vector3(0.0, 0.1, 1.5)
	_world.view.add_child(_player)


func _build_directors() -> void:
	_train = TrainController.new()
	add_child(_train)
	_player_state = PlayerState.new()
	add_child(_player_state)
	_player.bind_state(_player_state)
	_anomaly_dir = AnomalyDirector.new()
	add_child(_anomaly_dir)
	_rules_sys = RulesSystem.new()
	add_child(_rules_sys)
	_announce_sys = AnnouncementSystem.new()
	add_child(_announce_sys)
	_audio_dir = AudioDirector.new()
	add_child(_audio_dir)
	_journey = JourneyDirector.new()
	add_child(_journey)


func _build_ui() -> void:
	_hud = Hud.new()
	add_child(_hud)
	_hud.resume_requested.connect(_toggle_pause)
	_hud.help_closed.connect(_on_help_closed)
	_hud.menu_requested.connect(func() -> void:
		get_tree().paused = false
		SceneRouter.change_to("res://scenes/menu/main_menu.tscn"))


func _connect_signals() -> void:
	_player.interaction_requested.connect(_on_player_interact)
	_audio_dir.rail_joint_crossed.connect(_on_rail_joint_crossed)
	_audio_dir.lightning.connect(_world.lightning)
	_player.footstep.connect(_audio_dir.play_footstep)
	_player.breath.connect(_audio_dir.play_breath)
	_announce_sys.speaking_changed.connect(_audio_dir.set_speaking)
	_anomaly_dir.anomaly_effect_requested.connect(_on_anomaly_effect)
	Events.interact_prompt_changed.connect(func(t: String) -> void: _hud.set_prompt(t))
	Events.subtitle_shown.connect(_hud.show_subtitle)
	Events.sound_caption_shown.connect(_hud.show_caption)
	Events.station_approaching.connect(_on_station_approaching)
	Events.station_arrived.connect(_on_station_arrived)
	Events.station_departed.connect(_on_station_departed)
	Events.blink_started.connect(func(_d: float) -> void: _blink_target = 1.0)
	Events.blink_ended.connect(func() -> void: _blink_target = 0.0)
	Events.coach13_entered.connect(func() -> void:
		_coach.set_coach13_mode(true)
		_audio_dir.play_stinger(&"drop"))
	Events.coach13_escaped.connect(func() -> void: _coach.set_coach13_mode(false))
	Events.ending_triggered.connect(func(_id: String) -> void: SceneRouter.change_to("res://scenes/endings/ending_screen.tscn"))
	Events.graphics_preset_changed.connect(func(_p: StringName) -> void: _world.apply_preset())
	Events.emergency_chain_pulled.connect(_audio_dir.play_alarm_chain)
	_player_state.posture_set.connect(_guide.on_posture)


func _on_rail_joint_crossed(intensity: float) -> void:
	if _coach != null:
		_coach.add_rail_jolt(intensity)
	if _player != null:
		_player.add_jolt(intensity)


func _on_player_interact(action: StringName) -> void:
	match action:
		&"sit":
			_take_seat(_player.seat_index)
		&"stand":
			_leave_seat()
		&"toggle_strap":
			var next_p: StringName = &"stand" if _player_state.posture == &"strap" else &"strap"
			_player_state.set_posture(next_p)
		&"toggle_door":
			var next_p: StringName = &"stand" if _player_state.posture == &"door" else &"door"
			_player_state.set_posture(next_p)
		&"alight":
			# Step across the gap onto the platform, square to the nearest doorway.
			var side: float = _scroller.platform_side
			_player_state.set_posture(&"stand")
			_player.step_to(Vector3(side * 2.7, _player.position.y, CoachLayout.doorway_at(_player.position.z).y), GameData.get_balance("train", "step_off_s", 0.55))
			_audio_dir.play_footstep(false)
		&"board":
			_board()
		&"coach_forward":
			_use_end_door(-1)
		&"coach_back":
			_use_end_door(1)
		&"pull_chain":
			_train.pull_chain()
			_journey.on_chain_pulled()
			_player_state.add_dhadkan(GameData.get_balance("clock", "chain_dhadkan", 18.0))
			_anomaly_dir.resolve_all()
			_rules_sys.report(&"player_pulled_chain", {"riding": true})
		&"escape_coach13":
			_journey.escape_coach13()
		_:
			_guide.interact(action)


## Sits down in a real, free seat: step over, turn round, face the bay.
func _take_seat(index: int) -> void:
	if index < 0 or index >= CoachLayout.seats().size() or _player.is_stepping():
		return
	var seat: Dictionary = CoachLayout.seats()[index] as Dictionary
	var secs: float = GameData.get_balance("player", "sit_move_s", 0.8)
	var at: Vector3 = CoachLayout.vec(seat["p"])
	_player_state.set_posture(&"sit")
	_player.is_locked_in_seat = true
	_player.step_to(Vector3(at.x, _player.position.y, at.z), secs)
	_player.turn_to(float(seat["yaw"]), secs)


## Gets up and steps back out to the aisle beside the bay.
func _leave_seat() -> void:
	if _player.is_stepping():
		return
	_player_state.set_posture(&"stand")
	var secs: float = GameData.get_balance("player", "sit_move_s", 0.8)
	var yaw: float = _player.rotation.y
	_player.step_to(Vector3(0.0, _player.position.y, _player.position.z - cos(yaw) * GameData.get_balance("player", "stand_step_m", 0.45)), secs)
	get_tree().create_timer(secs).timeout.connect(func() -> void: _player.is_locked_in_seat = false)


func _on_anomaly_effect(anom_def: Dictionary, active: bool) -> void:
	var aid: String = str(anom_def.get("id", ""))
	_coach.apply_anomaly(anom_def, active)
	if aid == "anom_passenger_stare":
		_passengers_stare = active
	elif aid == "anom_water_rising":
		_scroller.set_water_rise(active)
	elif aid == "anom_rhythm_skip":
		_audio_dir.rhythm_anomaly_mode = "skip" if active else ""
	elif aid == "anom_rhythm_double":
		_audio_dir.rhythm_anomaly_mode = "double" if active else ""
	elif aid == "anom_fan_stop_all":
		_audio_dir.set_fans_on(not active)
	elif aid == "anom_lights_blackout":
		_audio_dir.set_lights(&"cut" if active else &"on")
	elif aid == "anom_lights_flicker_heavy":
		_audio_dir.set_lights(&"flicker" if active else &"steady")
	elif aid == "anom_horn_double" and active:
		_audio_dir.play_horn(2)
	elif aid == "anom_ticket_corrupt_date" and active:
		_player_state.ticket.corrupt("date", GameData.balance.get("story", {}).get("lost_night", ""))
	if active:
		_player_state.add_dhadkan(8.0)
		if not _first_anomaly_seen:
			_first_anomaly_seen = true
			_deliver(_story.fire("anomaly_first"))


func _on_station_approaching(station_code: String, door_side: StringName) -> void:
	# The platform appears exactly at the train's stopping mark, so it glides in and stops alongside.
	_spawn_station(station_code, door_side, _train.stop_remaining_m)
	var names: Dictionary = Network.get_station(station_code).get("name", {}) as Dictionary
	var stops_left: int = _journey.route.all_stops.size() - 1 - (_journey.current_stop_index + 1)
	var kicker: String = tr("HUD_NEXT_IS_YOURS") if station_code == _journey.route.destination else tr("HUD_NEXT_STATION") % [stops_left, Network.local_name(_journey.route.destination).to_upper()]
	_hud.show_station_banner(kicker, str(names.get("en", station_code)).to_upper(), str(names.get("mr", "")), _texts.line_color(), GameData.get_balance("story", "banner_hold_s", 4.0))
	var biome: String = _journey.get_current_biome()
	_scroller.set_biome(biome)
	_world.set_biome(biome)


func _spawn_station(code: String, door_side: StringName, distance_m: float) -> void:
	_scroller.spawn_station(code, door_side, int(_journey.clock_minutes), distance_m, _coach.crowd.present_ids())


func _on_station_arrived(station_code: String) -> void:
	_halt_station_name = Network.local_name(station_code)
	_departure_warned = false
	var side_key: String = "SIDE_RIGHT" if _scroller.platform_side > 0.0 else "SIDE_LEFT"
	var names: Dictionary = Network.get_station(station_code).get("name", {}) as Dictionary
	_hud.show_station_banner(tr("HUD_ARRIVED") % tr(side_key), str(names.get("en", station_code)).to_upper(), str(names.get("mr", "")), _texts.line_color(), GameData.get_balance("story", "banner_hold_s", 4.0))


func _on_station_departed(_station_code: String) -> void:
	_scroller.release_station()
	_halt_station_name = ""
	_hud.set_halt_status("", false)


## Off at the right station: nothing on the train matters any more, and the dog knows the way.
func _come_home() -> void:
	_scroller.station.dog_busy = true
	_home.start(_scroller.station, _scroller.station.dog)
	_player.is_home = true
	_anomaly_dir.clear()
	_guide.on_home()
	_hud.set_halt_status("", false)


## Halt countdown chip, the guard's whistle before departure, and a shout if you're still outside.
func _update_halt_ui(halted: bool) -> void:
	if not halted:
		return
	var left: float = _journey.get_halt_remaining()
	var warn_s: float = GameData.get_balance("train", "departure_warning_s", 7.0)
	var urgent: bool = left <= warn_s
	_hud.set_halt_status("%s  ·  %s" % [_halt_station_name.to_upper(), tr("HUD_DEPARTS_IN") % int(ceil(left))], urgent)
	if urgent and not _departure_warned:
		_departure_warned = true
		_audio_dir.play_whistle()


## Steps in at the nearest doorway. When that is the coach ahead or behind, the world is re-dressed
## as that coach while the player blinks against the light.
func _board() -> void:
	if _boarding:
		return
	var at: Vector2 = CoachLayout.doorway_at(_player.position.z)
	var end: int = int(at.x)
	var inside: Vector3 = Vector3(signf(_player.position.x) * 1.1, _player.position.y, at.y)
	_audio_dir.play_footstep(false)
	if end == 0:
		_player.step_to(inside, GameData.get_balance("train", "step_off_s", 0.55))
		return
	var shut_s: float = GameData.get_balance("train", "board_blink_s", 0.22)
	_player.step_to(Vector3(signf(_player.position.x) * 2.3, _player.position.y, at.y + float(end) * CoachLayout.pitch()), shut_s)
	_boarding = true
	_blink_target = 1.0
	await get_tree().create_timer(shut_s + 0.03).timeout
	_boarding = false
	_blink_target = 0.0
	_player.position = Vector3(signf(_player.position.x) * 1.5, _player.position.y, at.y)
	_enter_coach(_journey.coach_number + end, end)
	_player.step_to(inside, GameData.get_balance("train", "step_off_s", 0.55) * 0.6)
	_hud.show_caption(tr("HUD_COACH") % _journey.coach_number, 2.0)


## E at a connecting door: opens it, or rattles the handle of one that never opens.
func _use_end_door(end: int) -> void:
	if _locked_ends[GangwayLogic.idx(end)]:
		_audio_dir.play_door_locked()
		_hud.notify(tr("HUD_COACH") % _journey.coach_number, tr("MSG_CAB_LOCKED" if end < 0 else "MSG_REAR_LOCKED"), 3.0)
		return
	_coach.ends.logic.request(end)


## The door has shut behind the player in the bellows: they now stand in the same place at the
## other end of the neighbouring coach, and this model is dressed as that coach.
func _on_coach_crossed(end: int) -> void:
	_player.position.z -= float(end) * CoachLayout.pitch()
	_enter_coach(_journey.coach_number + end, end)
	_hud.show_caption(tr("HUD_COACH") % _journey.coach_number, 2.0)


func _enter_coach(number: int, end: int) -> void:
	_journey.coach_number = number
	_player.coach_number = number
	_locked_ends[0] = number <= 1
	_locked_ends[1] = number >= _player.rake_coaches
	_coach.set_coach_number(number, _coach_fullness())
	for led: LedPanel in _coach.ends.leds:
		led.set_text(tr("LED_COACH") % [number, _dest_name.to_upper()])
	_audio_dir.set_company(_coach.crowd.taken.size())
	_guide.on_coach_entered(number, end)


## The train empties as the night goes on.
func _coach_fullness() -> float:
	var stops: int = maxi(1, _journey.route.all_stops.size() - 1)
	var left: float = 1.0 - float(_journey.current_stop_index) / float(stops)
	return lerpf(GameData.get_balance("train", "fullness_end", 0.35), GameData.get_balance("train", "fullness_start", 0.85), left)


func _update_post(delta: float) -> void:
	# Water on the lens only when actually braced in the open doorway of a moving train,
	# not merely sitting near a door (that smeared "rain" across the coach interior).
	var wet: bool = _player_state.posture == &"door" and not _journey.in_coach13 and _train.current_speed_mps > GameData.get_balance("weather", "lens_rain_min_speed_mps", 1.0)
	_world.update_post(delta, _player_state.neend, _player_state.dhadkan, _blink_target, _player.get_door_proximity() * 0.85 if wet else 0.0, _journey.in_coach13)


func _update_ui() -> void:
	_hud.vitals.neend = _player_state.neend
	_hud.vitals.dhadkan = _player_state.dhadkan
	if _hud.phone.is_open():
		if not _player_state.phone_open: # the battery died in your hand
			_hud.phone.set_open(false)
			_guide.on_phone(false)
		_hud.phone.refresh(_texts.phone())
	if not _debug_visible:
		return
	_hud.set_debug(true, "FPS %d  |  RAM %.0f MB  |  VRAM %.0f MB  |  draws %d  |  prims %d  |  %s %dx%d\nneend %.1f  dhadkan %.1f  speed %.1f m/s  anomalies %d\nseed %s" % [
		Engine.get_frames_per_second(), Performance.get_monitor(Performance.MEMORY_STATIC) / 1048576.0,
		Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED) / 1048576.0,
		int(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)), int(Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME)),
		String(Config.graphics_preset), _world.view.size.x, _world.view.size.y,
		_player_state.neend, _player_state.dhadkan, _train.current_speed_mps, _anomaly_dir.active_anomalies.size(), _journey.rng_streams.seed_text])


func _toggle_pause() -> void:
	_paused = not _paused
	_hud.set_paused(_paused)
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE if _paused else Input.MOUSE_MODE_CAPTURED
