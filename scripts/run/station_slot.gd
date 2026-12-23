## The platform beside the train: one baked kit (assets/models/env/env_station.glb) that becomes every
## station of the route. Per stop it changes the name boards, the train indicators, the clock, the
## paint and the people waiting on the benches.
class_name StationSlot
extends Node3D

const KIT_PATH: String = "res://assets/models/env/env_station.glb"
const FONT: String = "res://assets/fonts/NotoSans-Bold.ttf"
const FONT_DEVA: String = "res://assets/fonts/NotoSansDevanagari-Bold.ttf"
const DOG_YAW: float = -PI * 0.35
const INK: Color = Color(0.05, 0.05, 0.05)
const LED_SIZE: Vector2 = Vector2(1.46, 0.30)
const CLOCK_SIZE: Vector2 = Vector2(0.58, 0.20)
## What the reflection picture shows, in the kit's own space (metres).
const ROOM_MIN: Vector3 = Vector3(-6.2, 0.0, -30.0)
const ROOM_MAX: Vector3 = Vector3(2.3, 3.6, 30.0)
const ROOM_EYE: Vector3 = Vector3(0.4, 1.55, 0.0)

## True while the platform stands (or is about to stand) beside the train.
var active: bool = false
## −1 platform on the left (−X), +1 on the right, 0 when no station is alongside.
var side: float = 0.0

var _built: bool = false
var _docking: bool = false
var _names: Array[Label3D] = []
var _leds: Array[LedPanel] = []
var _clocks: Array[LedPanel] = []
var _painted: Dictionary = {}          # material name -> ShaderMaterial
var _seats: Array[Transform3D] = []
var _pool: Array[CoachCrowd.Person] = []
var _sitting: Array[CoachCrowd.Person] = []
var dog: CharacterAnimator = null
var _chaiwala: CharacterAnimator = null
## Set while the dog walks somebody home; he has no time for tricks then.
var dog_busy: bool = false
var _dog_timer: float = 3.0
var _dog_home: Vector3 = Vector3.ZERO
var _chai_timer: float = 4.0
var _rng: RandomNumberGenerator = null
var _service: String = ""


func _ready() -> void:
	visible = false


## Built when the first station is needed (the main menu has none).
func _build() -> void:
	_built = true
	if not ResourceLoader.exists(KIT_PATH):
		push_error("Station kit missing: %s" % KIT_PATH)
		return
	var kit: Node3D = (load(KIT_PATH) as PackedScene).instantiate() as Node3D
	add_child(kit)
	_light_kit(kit)
	_read_markers(kit)
	_dress_animals_and_staff(kit)


## `rng` drives idle timing and who waits where.
func setup(rng: RandomNumberGenerator) -> void:
	_rng = rng
	if not _built:
		_build()
	for ca: CharacterAnimator in [dog, _chaiwala]:
		if ca != null:
			ca.randomize_tempo(rng)
	if _pool.is_empty():
		_load_pool()


## What the indicators say after the clock, e.g. "कुर्ला  KURLA  S".
func set_service(text: String) -> void:
	_service = text


## Places the station `distance_m` ahead on the platform side. 0 m docks it alongside at once.
func arrive(code: String, door_side: StringName, clock_min: int, distance_m: float, avoid: PackedStringArray) -> void:
	if not _built:
		_build()
	var names: Dictionary = Network.get_station(code).get("name", {}) as Dictionary
	var board: String = "%s\n%s\n%s" % [str(names.get("mr", code)), str(names.get("hi", code)), str(names.get("en", code)).to_upper()]
	for l: Label3D in _names:
		l.text = board
	set_clock(clock_min)
	# Right-hand platforms are the same kit turned 180° (never mirrored: a negative scale flips the
	# deck's trimesh collider inside out, so the player fell through it, and mirrors the boards).
	side = 1.0 if door_side == &"right" else -1.0
	position = Vector3(side * _f("offset_x", 4.25), 0.0, -maxf(distance_m, 0.0))
	rotation.y = PI if side > 0.0 else 0.0
	visible = true
	active = true
	_docking = true
	_paint(code)
	_seat_people(code, avoid)
	# The dog greets the train; the chaiwala is mid-pour as the doors line up.
	dog_busy = false
	if dog != null:
		dog.root.position = _dog_home
		dog.root.rotation.y = DOG_YAW
		dog.play(&"act")
		_dog_timer = dog.clip_seconds(&"act") * 2.0
	pour()


## Where a customer looks when he stands at the tea stall, in world space (not finite without one).
func counter() -> Vector3:
	return _chaiwala.root.global_position if active and _chaiwala != null else Vector3.INF


## He pours one more glass.
func pour() -> void:
	if _chaiwala != null:
		_chaiwala.play(&"act")
		_chai_timer = _chaiwala.clip_seconds(&"act")


func set_clock(clock_min: int) -> void:
	var hhmm: String = "%02d:%02d" % [(clock_min / 60) % 24, clock_min % 60]
	for c: LedPanel in _clocks:
		c.set_text(hhmm)
	for l: LedPanel in _leds:
		l.set_text(("%s  %s" % [hhmm, _service]).strip_edges())


## The train has left: the platform stops holding at z = 0 and slides away behind the coach.
func release() -> void:
	_docking = false


## Moves the platform by `move_z` and keeps its people alive. The train brakes onto the mark
## (TrainController.begin_braking), so the platform reaches z = 0 just as the coach stops.
func tick(delta: float, move_z: float) -> void:
	if not active:
		return
	position.z = minf(0.0, position.z + move_z) if _docking else position.z + move_z
	if position.z > _f("leave_z", 82.0):
		visible = false
		active = false
		side = 0.0
		for p: CoachCrowd.Person in _pool:
			p.ca.player.pause()
		return
	for l: LedPanel in _leds:
		l.tick(delta)
	for p: CoachCrowd.Person in _sitting:
		p.ca.play(p.variety.tick(delta), -1.0, _anim("variety_blend_s", 0.6))
	_chai_timer = _alternate(_chaiwala, _chai_timer, delta, 1.0, "chaiwala_pour_gap", 4.0, 9.0, &"idle")
	if not dog_busy:
		_dog_timer = _alternate(dog, _dog_timer, delta, 2.0, "dog_wag_gap", 3.0, 8.0, &"sit")


## Plays the special clip `repeat` times, then the `rest` clip for a random gap. Returns the new timer.
func _alternate(ca: CharacterAnimator, left: float, delta: float, repeat: float, gap: String, lo: float, hi: float, rest: StringName) -> float:
	if ca == null or left > delta:
		return left - delta
	if ca.current == &"act":
		ca.play(rest, -1.0, _anim("rest_blend_s", 0.55))
		var a: float = _anim(gap + "_min_s", lo)
		var b: float = _anim(gap + "_max_s", hi)
		return (a + b) * 0.5 if _rng == null else _rng.randf_range(a, b)
	ca.play(&"act", -1.0, _anim("rest_blend_s", 0.55))
	return ca.clip_seconds(&"act") * repeat


# --- building ------------------------------------------------------------------------------------

func _light_kit(kit: Node3D) -> void:
	var rows: PackedFloat32Array = PackedFloat32Array()
	rows.resize(10)
	rows.fill(1.0)
	for m: ShaderMaterial in MaterialLibrary.apply(kit, "station"):
		m.set_shader_parameter("row_power", rows)
		m.set_shader_parameter("power", _f("light_gain", 1.0))
		m.set_shader_parameter("env_gain", _f("env_gain", 0.9))
		m.set_shader_parameter("night_fill", Vector3.ONE * _f("mist_fill", 0.0))
		m.set_shader_parameter("local_room", 1.0)
		m.set_shader_parameter("room_min", ROOM_MIN)
		m.set_shader_parameter("room_max", ROOM_MAX)
		m.set_shader_parameter("room_eye", ROOM_EYE)
		_painted[m.resource_name] = m
	# The kit is lit by its bake; these only light the people and the dog.
	for z: float in [-12.0, -4.0, 5.0, 13.0]:
		var l: OmniLight3D = OmniLight3D.new()
		l.position = Vector3(-1.8, 3.0, z)
		l.light_color = Color(0.90, 1.0, 0.93)
		l.light_energy = _f("people_light_energy", 1.5)
		l.omni_range = _f("people_light_range", 9.0)
		l.light_cull_mask = 1 << (CoachLighting.DYNAMIC_LAYER - 1)
		add_child(l)


func _read_markers(kit: Node3D) -> void:
	var font: FontVariation = FontVariation.new()
	font.base_font = load(FONT) as Font
	font.fallbacks = [load(FONT_DEVA) as Font]
	for n: Node in kit.find_children("*", "Node3D", true, false):
		var id: String = String(n.name)
		var at: Node3D = n as Node3D
		if id.begins_with("Seat_"):
			# People face the track; the empties only say where.
			_seats.append(Transform3D(Basis(Vector3.UP, -PI * 0.5), _in_slot(at)))
		elif id.begins_with("Name_"):
			var l: Label3D = Label3D.new()
			l.font = font
			l.font_size = 92
			l.pixel_size = 0.0026
			l.line_spacing = -26.0
			l.modulate = INK
			l.outline_size = 0
			l.shaded = false
			l.position = _in_slot(at)
			l.rotation.y = PI * 0.5
			add_child(l)
			_names.append(l)
		elif id.begins_with("Led_") or id.begins_with("Clock_"):
			var clock: bool = id.begins_with("Clock_")
			var led: LedPanel = LedPanel.new()
			var c: Color = _color("clock_color" if clock else "led_color")
			add_child(led)
			led.setup(CLOCK_SIZE if clock else LED_SIZE, c, _f("led_scroll_px_s", 26.0))
			led.position = _in_slot(at)
			led.rotation.y = PI if id.ends_with("a") else 0.0
			(_clocks if clock else _leds).append(led)


func _dress_animals_and_staff(kit: Node3D) -> void:
	var chai: Node3D = kit.find_child("Chai_0", true, false) as Node3D
	if chai != null:
		_chaiwala = _add_character("res://assets/models/chr/chr_chaiwala.glb", _in_slot(chai), -PI * 0.5)
		Glow.halo(self, _in_slot(chai) + Vector3(0.25, 2.2, 0.1), Color(1.0, 0.66, 0.30, 0.30), 0.020)
	var mark: Node3D = kit.find_child("Dog_0", true, false) as Node3D
	if mark != null:
		_dog_home = _in_slot(mark)
		dog = _add_character("res://assets/models/chr/chr_dog.glb", _dog_home, DOG_YAW)
	for z: float in [-33.0, 33.0]:
		Glow.halo(self, Vector3(0.83, 5.0, z), Color(1.0, 0.62, 0.24, 0.55), 0.056)


func _add_character(path: String, at: Vector3, yaw: float) -> CharacterAnimator:
	if not ResourceLoader.exists(path):
		return null
	var n: Node3D = (load(path) as PackedScene).instantiate() as Node3D
	n.position = at
	n.rotation.y = yaw
	add_child(n)
	CoachCrowd.set_layers(n)
	var ca: CharacterAnimator = CharacterAnimator.attach(n)
	if ca != null:
		ca.play(&"idle", 0.0, 0.0)
	return ca


## A few commuters of the cast, loaded once: they share meshes and textures with the coach's people.
func _load_pool() -> void:
	var all: Array[Dictionary] = []
	for c_var: Variant in CoachCrowd.cast_list():
		if str((c_var as Dictionary).get("pose", "sit")) == "sit":
			all.append(c_var as Dictionary)
	var want: int = mini(int(_f("people_pool", 5.0)), all.size())
	for i: int in range(want):
		var c: Dictionary = all.pop_at(_rng.randi_range(0, all.size() - 1)) as Dictionary
		var p: CoachCrowd.Person = CoachCrowd.make_person(c, self)
		if p != null:
			p.root.visible = false
			_pool.append(p)


# --- per stop --------------------------------------------------------------------------------------

func _paint(code: String) -> void:
	var sets: Array = (GameData.balance.get("station", {}) as Dictionary).get("palettes", []) as Array
	if sets.is_empty():
		return
	var pick: Dictionary = sets[absi(code.hash()) % sets.size()] as Dictionary
	for id: Variant in pick.keys():
		if _painted.has(str(id)):
			var a: Array = pick[id] as Array
			(_painted[str(id)] as ShaderMaterial).set_shader_parameter("tint", Vector3(float(a[0]), float(a[1]), float(a[2])))


## Nobody can wait on a bench while they sit in your coach: `avoid` holds the coach's people.
func _seat_people(code: String, avoid: PackedStringArray) -> void:
	_sitting.clear()
	for p: CoachCrowd.Person in _pool:
		p.root.visible = false
	if _pool.is_empty() or _seats.is_empty() or _rng == null:
		return
	var r: RandomNumberGenerator = RandomNumberGenerator.new()
	r.seed = ("%s:%d" % [code, _rng.randi()]).hash()
	var count: int = r.randi_range(int(_f("people_min", 1.0)), int(_f("people_max", 3.0)))
	var free: Array[int] = []
	for i: int in range(_seats.size()):
		free.append(i)
	for p: CoachCrowd.Person in _pool:
		if _sitting.size() >= count or free.is_empty():
			break
		if avoid.has(p.id):
			continue
		var s: int = free.pop_at(r.randi_range(0, free.size() - 1))
		CoachCrowd.settle(p, _seats[s], r)
		_sitting.append(p)


func _in_slot(n: Node3D) -> Vector3:
	var xf: Transform3D = Transform3D.IDENTITY
	var at: Node = n
	while at != null and at != self:
		xf = (at as Node3D).transform * xf
		at = at.get_parent()
	return xf.origin


func _color(key: String) -> Color:
	var a: Array = (GameData.balance.get("station", {}) as Dictionary).get(key, [1.0, 0.5, 0.1]) as Array
	return Color(float(a[0]), float(a[1]), float(a[2]))


static func _f(key: String, fallback: float) -> float:
	return GameData.get_balance("station", key, fallback) if GameData.is_loaded else fallback


static func _anim(key: String, fallback: float) -> float:
	return GameData.get_balance("animation", key, fallback) if GameData.is_loaded else fallback
