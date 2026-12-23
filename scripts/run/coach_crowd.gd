## The commuters of one coach. Every coach of the rake has its own people: the cast list
## (data/commuters.json) is shuffled once per run and dealt out coach by coach, so the faces in
## two neighbouring coaches never repeat, and walking back finds the same people where they were.
class_name CoachCrowd
extends Node3D

const CAST_PATH: String = "res://data/commuters.json"
const KNEE_ROOM_M: float = 1.1

class Person:
	extends RefCounted
	var id: String = ""
	var root: Node3D = null
	var ca: CharacterAnimator = null
	var standing: bool = false
	var resting: Array[StringName] = []
	var extras: Array[StringName] = []
	var hand: Vector3 = Vector3.ZERO
	var variety: IdleVariety = IdleVariety.new()
	var body: StaticBody3D = null
	var home: Transform3D = Transform3D.IDENTITY
	var seat: int = -1


## seat index → true for every occupied seat of the current coach.
var taken: Dictionary = {}
var present: Array[Person] = []

var _sitters: Array[Person] = []
var _standers: Array[Person] = []
var _seed: int = 0
var _look_target: Node3D = null
var _lurch: float = 0.0
var _time: float = 0.0
var _coach: int = 0
var _still_grips: Array[int] = []
var _beyond: Array[Person] = []
var _beyond_n: int = 0


## Loads the whole cast once (hidden), so changing coach never touches the disk.
func setup(run_seed: int, look_target: Node3D) -> void:
	_seed = run_seed
	_look_target = look_target
	if _sitters.is_empty() and _standers.is_empty():
		for c_var: Variant in cast_list():
			_load_person(c_var as Dictionary)
	var rng: RandomNumberGenerator = _rng_for(-1)
	_shuffle(_sitters, rng)
	_shuffle(_standers, rng)


## Seats coach `n`'s people. `fullness` 0..1 thins the crowd as the night goes on.
func dress(n: int, fullness: float) -> void:
	_coach = n
	taken.clear()
	present.clear()
	_beyond.clear()
	_beyond_n = 0
	_still_grips.clear()
	for p: Person in _sitters + _standers:
		_put_away(p)
	_fill(n, fullness, 0.0, present, taken, _still_grips)


## Shows the people of neighbouring coach `n`, `dz` metres along the train, as seen through the
## connecting door or from the platform. They keep their seats when that coach becomes this one.
func show_beyond(n: int, fullness: float, dz: float) -> void:
	if n == _beyond_n:
		return
	clear_beyond()
	_beyond_n = n
	_fill(n, fullness, dz, _beyond, {}, [])


func clear_beyond() -> void:
	for p: Person in _beyond:
		_put_away(p)
	_beyond.clear()
	_beyond_n = 0


## People shown in the neighbouring coach right now.
func beyond() -> Array[Person]:
	return _beyond


func _fill(n: int, fullness: float, dz: float, into: Array[Person], seated: Dictionary, held: Array[int]) -> void:
	if _sitters.is_empty():
		return
	var rng: RandomNumberGenerator = _rng_for(n)
	var most: int = maxi(1, mini(int(_b("crowd_sit_max", 9.0)), int(floor(float(_sitters.size()) / 2.0))))
	var count: int = clampi(int(round(lerpf(_b("crowd_sit_min", 4.0), float(most), fullness))) + rng.randi_range(-1, 1), 1, most)
	var seats: Array = CoachLayout.seats()
	var used_bays: Dictionary = {}
	for i: int in range(count):
		var p: Person = _sitters[(n * most + i) % _sitters.size()]
		var s: int = _pick_seat(rng, seats, used_bays, seated)
		if s >= 0:
			seated[s] = true
			p.seat = s
			_sit(p, seats[s] as Dictionary, dz, rng)
			into.append(p)
	var stand_most: int = maxi(0, int(floor(float(_standers.size()) / 2.0)))
	var stand_n: int = mini(stand_most, rng.randi_range(0, int(_b("crowd_stand_max", 2.0))))
	var spots: Array = CoachLayout.standing()
	var used: Dictionary = {}
	for i: int in range(stand_n):
		var k: int = rng.randi_range(0, spots.size() - 1)
		if used.has(k / 2):
			continue
		used[k / 2] = true
		var who: Person = _standers[(n * maxi(stand_most, 1) + i) % _standers.size()]
		_stand(who, spots[k] as Dictionary, dz, held, rng)
		into.append(who)


## Grip positions someone is holding; the coach hides the swinging copy there.
func held_grips() -> Array[int]:
	return _still_grips


## Advances everyone. `accel` leans them, `jolt` rocks them, `stare` turns every head to you.
func tick(delta: float, accel: float, jolt: float, stare: bool) -> void:
	_time += delta
	var max_lean: float = _b("passenger_lean_max_rad", 0.06)
	_lurch = lerpf(_lurch, clampf(-accel * _b("passenger_lean_gain", 0.02), -max_lean, max_lean), minf(1.0, delta * 3.0))
	for i: int in range(present.size()):
		var p: Person = present[i]
		var roll: float = sin(_time * 7.3 + float(i) * 1.9) * jolt * _b("passenger_jolt_lean_rad", 0.025)
		if not p.standing:
			p.ca.apply_lean(_lurch * (1.0 + 0.2 * float(i % 2)), roll)
		var clip: StringName = p.variety.tick(delta)
		if stare and p.ca.player.has_animation(&"turn_head") and not p.standing:
			clip = &"turn_head"
		p.ca.play(clip, -1.0, _b("variety_blend_s", 0.6))
		p.ca.tick_look(delta, stare, _b("stare_look_rate", 0.8))


## Hides or shows one ordinary commuter (the "someone is missing" anomaly). Returns their id.
func set_one_missing(missing: bool) -> String:
	for p: Person in present:
		if not p.standing:
			p.root.visible = not missing
			return p.id
	return ""


## Everyone gone (Coach 13).
func set_all_visible(v: bool) -> void:
	for p: Person in present:
		p.root.visible = v
		if p.body != null:
			p.body.process_mode = Node.PROCESS_MODE_INHERIT if v else Node.PROCESS_MODE_DISABLED


## The nearest visible commuter within `reach` metres of `pos`, or null.
func nearest(pos: Vector3, reach: float) -> Person:
	var best: Person = null
	var best_d: float = reach * reach
	for p: Person in present:
		var d: float = Vector2(p.home.origin.x - pos.x, p.home.origin.z - pos.z).length_squared()
		if p.root.visible and d < best_d:
			best_d = d
			best = p
	return best


func _load_person(c: Dictionary) -> void:
	var p: Person = make_person(c, self)
	if p == null:
		return
	p.ca.enable_look_at(_look_target, _b("stare_look_limit_rad", 1.3), _b("stare_look_smooth_s", 0.35))
	if p.standing:
		p.body = make_body()
		p.root.add_child(p.body)
	(_standers if p.standing else _sitters).append(p)


## Every commuter in data/commuters.json, as dictionaries.
static func cast_list() -> Array:
	var doc: Variant = JSON.parse_string(FileAccess.get_file_as_string(CAST_PATH))
	return (doc as Dictionary).get("commuters", []) as Array if doc is Dictionary else []


## Instantiates one commuter under `parent` (also used for the people waiting on platforms).
static func make_person(c: Dictionary, parent: Node3D) -> Person:
	var path: String = "res://assets/models/chr/%s.glb" % str(c.get("glb", ""))
	if not ResourceLoader.exists(path):
		return null
	var root: Node3D = (load(path) as PackedScene).instantiate() as Node3D
	if root == null:
		return null
	var p: Person = Person.new()
	p.id = str(c.get("id", ""))
	p.root = root
	p.standing = str(c.get("pose", "sit")) == "stand"
	for r: Variant in c.get("rest", []) as Array:
		p.resting.append(StringName(str(r)))
	for e: Variant in c.get("extras", []) as Array:
		p.extras.append(StringName(str(e)))
	if c.has("hand"):
		p.hand = CoachLayout.vec(c["hand"])
	parent.add_child(root)
	set_layers(root)
	p.ca = CharacterAnimator.attach(root)
	if p.ca == null:
		root.queue_free()
		return null
	return p


## Who is in the coach right now (ids of data/commuters.json).
func present_ids() -> PackedStringArray:
	var out: PackedStringArray = PackedStringArray()
	for p: Person in present:
		out.append(p.id)
	return out


## Characters live on their own render layer so only the coach's people-lights touch them.
static func set_layers(root: Node) -> void:
	for n: Node in root.find_children("*", "VisualInstance3D", true, false):
		(n as VisualInstance3D).layers = 1 << (CoachLighting.DYNAMIC_LAYER - 1)


## A standing person's collider.
static func make_body() -> StaticBody3D:
	var b: StaticBody3D = StaticBody3D.new()
	var cs: CollisionShape3D = CollisionShape3D.new()
	var cap: CapsuleShape3D = CapsuleShape3D.new()
	cap.radius = 0.20
	cap.height = 1.65
	cs.shape = cap
	cs.position.y = 0.83
	b.add_child(cs)
	return b


func _put_away(p: Person) -> void:
	p.root.visible = false
	p.seat = -1
	p.ca.player.pause()
	if p.body != null:
		p.body.process_mode = Node.PROCESS_MODE_DISABLED


func _sit(p: Person, seat: Dictionary, dz: float, rng: RandomNumberGenerator) -> void:
	var clip_i: int = rng.randi_range(0, maxi(0, p.resting.size() - 1))
	var jitter: float = rng.randf_range(-0.05, 0.05)
	settle(p, Transform3D(Basis(Vector3.UP, float(seat["yaw"]) + jitter), CoachLayout.vec(seat["p"]) + Vector3(0.0, 0.0, dz)), rng, clip_i)


func _stand(p: Person, spot: Dictionary, dz: float, held: Array[int], rng: RandomNumberGenerator) -> void:
	var yaw: float = float(spot["yaw"])
	var b: Basis = Basis(Vector3.UP, yaw)
	var at: Vector3 = CoachLayout.vec(spot["p"])
	if p.hand != Vector3.ZERO:
		# Stand exactly where the closed hand meets a real grip.
		var grip: int = _nearest_grip(at)
		if grip >= 0:
			var g: Array = (CoachLayout.doc()["grips"] as Array)[grip] as Array
			var off: Vector3 = b * p.hand
			at = Vector3(float(g[0]) - off.x, 0.0, float(g[1]) - off.z)
			held.append(grip)
	settle(p, Transform3D(b, at + Vector3(0.0, 0.0, dz)), rng, rng.randi_range(0, maxi(0, p.resting.size() - 1)))
	if p.body != null:
		p.body.process_mode = Node.PROCESS_MODE_INHERIT


## Puts a commuter at `xf` in one of their resting clips and starts their small habits.
static func settle(p: Person, xf: Transform3D, rng: RandomNumberGenerator, clip_i: int = 0) -> void:
	p.home = xf
	p.root.transform = xf
	# The lean is applied on top of this pose; without rebasing, people swung back to an old yaw.
	p.ca.rebase()
	p.root.visible = true
	p.ca.randomize_tempo(rng)
	p.ca.current = &""
	var rest: StringName = p.resting[clip_i] if not p.resting.is_empty() else &"idle"
	p.ca.play(rest, rng.randf(), 0.0)
	p.variety.gap_min_s = _b("variety_gap_min_s", 14.0)
	p.variety.gap_max_s = _b("variety_gap_max_s", 35.0)
	p.variety.hold_min_s = _b("variety_hold_min_s", 6.0)
	p.variety.hold_max_s = _b("variety_hold_max_s", 14.0)
	p.variety.clip_seconds = {&"sit_yawn": p.ca.clip_seconds(&"sit_yawn")} if p.ca.player.has_animation(&"sit_yawn") else {}
	var vr: RandomNumberGenerator = RandomNumberGenerator.new()
	vr.seed = rng.randi()
	p.variety.setup(vr, rest, p.extras)


## Window seats first, and strangers leave each other room: one person per bench end where possible.
func _pick_seat(rng: RandomNumberGenerator, seats: Array, used_bays: Dictionary, seated: Dictionary) -> int:
	for attempt: int in range(40):
		var s: int = rng.randi_range(0, seats.size() - 1)
		var seat: Dictionary = seats[s] as Dictionary
		var slot: int = int(seat["slot"])
		if seated.has(s) or (slot == 1 and attempt < 24) or (slot == 2 and rng.randf() < 0.55):
			continue
		var key: String = "%d:%d:%d" % [int(seat["bay"]), int(seat["side"]), int(float(seat["yaw"]) > 1.0)]
		if (used_bays.has(key) and attempt < 30) or _knee_to_knee(seat, seats, seated):
			continue
		used_bays[key] = true
		return s
	return -1


## True when somebody already sits right across: facing benches are too close for two pairs of knees.
func _knee_to_knee(seat: Dictionary, seats: Array, seated: Dictionary) -> bool:
	var at: Vector3 = CoachLayout.vec(seat["p"])
	for s: Variant in seated.keys():
		var other: Vector3 = CoachLayout.vec((seats[int(s)] as Dictionary)["p"])
		if absf(other.x - at.x) < 0.25 and absf(other.z - at.z) < KNEE_ROOM_M:
			return true
	return false


func _nearest_grip(at: Vector3) -> int:
	var best: int = -1
	var best_d: float = 0.36
	var gs: Array = CoachLayout.doc().get("grips", []) as Array
	for i: int in range(gs.size()):
		var g: Array = gs[i] as Array
		var d: float = Vector2(float(g[0]) - at.x, float(g[1]) - at.z).length()
		if d < best_d:
			best_d = d
			best = i
	return best


func _rng_for(n: int) -> RandomNumberGenerator:
	var r: RandomNumberGenerator = RandomNumberGenerator.new()
	r.seed = ("%d:crowd:%d" % [_seed, n]).hash()
	return r


static func _shuffle(list: Array[Person], rng: RandomNumberGenerator) -> void:
	for i: int in range(list.size() - 1, 0, -1):
		var j: int = rng.randi_range(0, i)
		var t: Person = list[i]
		list[i] = list[j]
		list[j] = t


static func _b(key: String, fallback: float) -> float:
	return GameData.get_balance("animation", key, fallback) if GameData.is_loaded else fallback
