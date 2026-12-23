## Data and files belong together: every land, platform, person and paint the data names exists.
extends GutTest

const STATION: String = "res://assets/models/env/env_station.glb"
const TRAIN: Array[String] = ["coach_interior", "coach_exterior", "cab_front", "coach_13_overlay", "ceiling_fan", "grab_strap", "door_end", "gangway", "alarm_handle"]
const STAFF: Dictionary = {
	"chr_constable": ["walk", "idle", "act"], "chr_tc": ["walk", "idle", "act"], "chr_tc_faceless": ["walk", "idle", "act"],
	"chr_trackwalker": ["walk", "act"], "chr_darwaza_wala": ["idle", "act"], "chr_chaiwala": ["idle", "act"], "chr_dog": ["idle", "walk", "act", "sit"],
	"chr_sleeper": ["sit", "doze", "turn_head"],
}


func before_all() -> void:
	if not GameData.is_loaded:
		GameData.load_all()


func _scene(path: String) -> Node:
	assert_true(ResourceLoader.exists(path), "missing %s" % path)
	return autofree((load(path) as PackedScene).instantiate()) as Node if ResourceLoader.exists(path) else null


func _check_materials(root: Node, what: String) -> void:
	for n: Node in root.find_children("*", "MeshInstance3D", true, false):
		var mesh: Mesh = (n as MeshInstance3D).mesh
		for i: int in range(mesh.get_surface_count()):
			var m: Material = mesh.surface_get_material(i)
			if m != null and m.resource_name.begins_with("m_"):
				var special: bool = m.resource_name in [MaterialLibrary.SCN_PLAIN, MaterialLibrary.SCN_GLOW]
				assert_true(special or MaterialLibrary.table().has(m.resource_name), "%s uses unknown paint %s" % [what, m.resource_name])


func test_every_biome_has_land() -> void:
	var belt: SceneryBelt = SceneryBelt.new()
	autofree(belt)
	var seen: Dictionary = {}
	for code: String in GameData.stations_by_code.keys():
		seen[str(Network.get_station(code).get("biome", ""))] = true
	assert_gt(seen.size(), 10)
	var named: Dictionary = GameData.scenery["biomes"] as Dictionary
	for b: String in seen.keys():
		assert_true(named.has(b), "biome %s has no land of its own" % b)
	var kits: Dictionary = GameData.scenery["kits"] as Dictionary
	for b: String in named.keys():
		assert_true(kits.has(belt.kit_of(b)), "kit of %s" % b)
	for k: String in kits.keys():
		for v: Variant in (kits[k] as Dictionary)["variants"] as Array:
			assert_true(ResourceLoader.exists("res://assets/models/scn/scn_%s_%s.glb" % [k, str(v)]), "%s %s" % [k, str(v)])


func test_land_paints_are_known() -> void:
	for k: String in (GameData.scenery["kits"] as Dictionary).keys():
		var root: Node = _scene("res://assets/models/scn/scn_%s_a.glb" % k)
		if root != null:
			_check_materials(root, k)


func test_unknown_biome_still_shows_land() -> void:
	var belt: SceneryBelt = SceneryBelt.new()
	add_child_autofree(belt)
	assert_eq(belt.kit_of("nowhere"), str(GameData.scenery["default"]))


func test_scroller_switches_land_and_reports_shelter() -> void:
	var w: WorldScroller = WorldScroller.new()
	add_child_autofree(w)
	w.set_biome("creek_bridge", true)
	assert_eq(w.get_current_biome(), "creek_bridge")
	assert_eq(w.get_shelter_side(45.0), 0.0, "no platform, no shelter")


func test_station_kit_has_its_places() -> void:
	var root: Node = _scene(STATION)
	if root == null:
		return
	_check_materials(root, "station")
	for want: String in ["Seat_0a", "Name_0", "Led_0a", "Led_0b", "Clock_0a", "Chai_0", "Dog_0"]:
		assert_not_null(root.find_child(want, true, false), "station marker %s" % want)


func test_platform_people_are_not_also_in_the_coach() -> void:
	var slot: StationSlot = StationSlot.new()
	add_child_autofree(slot)
	var rng: RandomNumberGenerator = RandomNumberGenerator.new()
	rng.seed = 5
	slot.setup(rng)
	slot.arrive("CLA", &"right", 47, 0.0, PackedStringArray(["clerk", "nurse"]))
	assert_true(slot.active)
	assert_eq(slot.side, 1.0)
	assert_gt(slot.scale.x, 0.0, "never mirrored: that breaks the floor and the signs")
	slot.release()


func test_train_and_staff_files() -> void:
	for t: String in TRAIN:
		var root: Node = _scene("res://assets/models/train/trn_%s.glb" % t)
		if root != null:
			_check_materials(root, t)
	for id: String in STAFF.keys():
		_check_clips(id, STAFF[id] as Array)


func test_commuters_have_every_clip_they_are_asked_to_play() -> void:
	var cast: Array = CoachCrowd.cast_list()
	assert_gt(cast.size(), 15, "enough faces for coaches that differ")
	for c_var: Variant in cast:
		var c: Dictionary = c_var as Dictionary
		_check_clips(str(c["glb"]), (c["rest"] as Array) + (c["extras"] as Array))


func _check_clips(glb: String, clips: Array) -> void:
	var root: Node = _scene("res://assets/models/chr/%s.glb" % glb)
	if root == null:
		return
	var ap: AnimationPlayer = root.find_child("AnimationPlayer", true, false) as AnimationPlayer
	assert_not_null(ap, "%s cannot move" % glb)
	if ap != null:
		for clip: Variant in clips:
			assert_true(ap.has_animation(str(clip)), "%s has no clip %s" % [glb, str(clip)])


func test_paint_table_points_at_real_textures() -> void:
	for id: String in MaterialLibrary.table().keys():
		var spec: Dictionary = MaterialLibrary.table()[id] as Dictionary
		if spec.has("tex"):
			assert_true(ResourceLoader.exists(MaterialLibrary.SURF % [str(spec["tex"]), "alb"]), "%s albedo" % id)
		elif spec.has("tex_path"):
			assert_true(ResourceLoader.exists("res://%s_alb.png" % str(spec["tex_path"])), "%s albedo" % id)


func test_animation_tunables() -> void:
	assert_gt(GameData.get_balance("animation", "fan_max_speed_rad_s", 0.0), 0.0)
	assert_gt(GameData.get_balance("animation", "trackwalker_pass_interval_s", 0.0), 0.0)
