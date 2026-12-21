## Unit tests verifying Blender GLB assets, skeletal animations, and runtime wiring.
extends GutTest


func test_core_glb_assets_exist() -> void:
	var required: Array[String] = [
		"res://assets/models/train/trn_coach_interior.glb",
		"res://assets/models/train/trn_coach_exterior.glb",
		"res://assets/models/train/trn_coach_13_overlay.glb",
		"res://assets/models/train/trn_ceiling_fan.glb",
		"res://assets/models/train/trn_grab_strap.glb",
		"res://assets/models/env/env_platform_straight_10m.glb",
		"res://assets/models/env/env_roof_10m.glb",
		"res://assets/models/env/env_stall_chai.glb",
		"res://assets/models/env/env_board_name.glb",
		"res://assets/models/env/env_board_indicator.glb",
		"res://assets/models/env/env_hero_csmt_bay.glb",
		"res://assets/models/env/env_seg_harbour_docks.glb",
		"res://assets/models/env/env_seg_city_dense.glb",
		"res://assets/models/chr/chr_passenger_a.glb",
		"res://assets/models/chr/chr_tc.glb",
		"res://assets/models/chr/chr_darwaza_wala.glb",
		"res://assets/models/chr/chr_trackwalker.glb",
		"res://assets/models/chr/chr_dog.glb",
		"res://assets/models/chr/chr_chaiwala.glb",
		"res://assets/models/props/prop_tiffin_box.glb",
		"res://assets/models/props/prop_chai_glass.glb",
	]
	for p: String in required:
		assert_true(ResourceLoader.exists(p), "Expected GLB asset to exist: %s" % p)


func test_rigged_characters_have_named_animations() -> void:
	var expected: Dictionary = {
		"res://assets/models/chr/chr_passenger_a.glb": ["idle", "sit", "sit_phone", "doze", "turn_head", "act"],
		"res://assets/models/chr/chr_tc.glb": ["idle", "walk", "turn_head", "act"],
		"res://assets/models/chr/chr_trackwalker.glb": ["idle", "walk", "turn_head", "act"],
		"res://assets/models/chr/chr_dog.glb": ["idle", "walk", "act"],
	}
	for path_var: Variant in expected.keys():
		var path: String = str(path_var)
		var packed: PackedScene = load(path) as PackedScene
		assert_not_null(packed, "Could not load %s" % path)
		var inst: Node = packed.instantiate()
		var ap: AnimationPlayer = inst.find_child("AnimationPlayer", true, false) as AnimationPlayer
		assert_not_null(ap, "Missing AnimationPlayer on %s" % path)
		if ap != null:
			var anim_list: PackedStringArray = ap.get_animation_list()
			for req_anim_var: Variant in expected[path_var]:
				var req_anim: String = str(req_anim_var)
				assert_true(anim_list.has(req_anim), "Missing anim '%s' in %s (got %s)" % [req_anim, path, str(anim_list)])
		inst.free()


func test_balance_contains_animation_tunables() -> void:
	if not GameData.is_loaded:
		GameData.load_all()
	assert_gt(GameData.get_balance("animation", "fan_max_speed_rad_s", 0.0), 0.0)
	assert_gt(GameData.get_balance("animation", "strap_sway_max_rad", 0.0), 0.0)
	assert_gt(GameData.get_balance("animation", "trackwalker_pass_interval_s", 0.0), 0.0)


func test_coach_builder_instantiates_animated_parts_and_coach13_toggle() -> void:
	var coach: CoachBuilder = CoachBuilder.new()
	add_child_autofree(coach)
	assert_eq(coach.fan_pivots.size(), 4, "Should instantiate 4 spinning fan rotors")
	assert_eq(coach.strap_pivots.size(), 30, "Should instantiate 30 swaying grab straps")
	assert_eq(coach.passengers.size(), 3, "Should instantiate 3 rigged seated passengers")
	assert_not_null(coach.coach13_overlay, "Coach 13 overlay GLB should load")
	assert_false(coach.coach13_overlay.visible, "Coach 13 overlay starts hidden")

	coach.set_coach13_mode(true)
	assert_true(coach.coach13_overlay.visible, "Coach 13 overlay visible in Coach 13 mode")
	assert_eq(coach.fan_spin_dir, 0.0, "Fans stop in Coach 13")
	if coach.tc_entity != null:
		assert_true(coach.tc_entity.visible, "TC patrols in Coach 13")

	coach.add_rail_jolt(1.0)
	coach.tick(0.016, 15.0, false, Vector3.ZERO, true)
	coach.set_coach13_mode(false)
	assert_false(coach.coach13_overlay.visible, "Coach 13 overlay hides on escape")


func test_world_scroller_biome_switching() -> void:
	var scroller: WorldScroller = WorldScroller.new()
	add_child_autofree(scroller)
	scroller.set_biome("creek_bridge")
	assert_eq(scroller.get_current_biome(), "creek_bridge")
	scroller.set_biome("nonexistent_biome")
	assert_eq(scroller.get_current_biome(), "harbour_docks")
	assert_eq(scroller.get_shelter_side(45.0), 0.0)


func test_coach_materials_carry_baked_ao_and_orm() -> void:
	# Realism pass contract: Cycles-baked AO lives in COLOR_0 and the photo-scan ORM brings occlusion.
	var packed: PackedScene = load("res://assets/models/train/trn_coach_interior.glb") as PackedScene
	assert_not_null(packed, "Could not load coach interior")
	if packed == null:
		return
	var inst: Node = packed.instantiate()
	var walls: MeshInstance3D = null
	for n: Node in inst.find_children("CoachWalls*", "MeshInstance3D", true, false):
		walls = n as MeshInstance3D
	assert_not_null(walls, "CoachWalls mesh missing")
	if walls != null:
		var mat: BaseMaterial3D = walls.get_active_material(0) as BaseMaterial3D
		assert_not_null(mat, "CoachWalls has no BaseMaterial3D")
		if mat != null:
			assert_true(mat.vertex_color_use_as_albedo, "Baked AO vertex colours are not applied")
			assert_true(mat.ao_enabled, "ORM occlusion was not imported")
	inst.free()


func test_every_rigged_character_has_the_animations_scripts_play() -> void:
	# coach_builder.gd / world_scroller.gd play these names; a missing one silently freezes the entity.
	var expected: Dictionary = {
		"res://assets/models/chr/chr_passenger_a.glb": ["sit", "sit_phone", "doze", "turn_head"],
		"res://assets/models/chr/chr_passenger_b.glb": ["sit", "sit_phone", "doze", "turn_head"],
		"res://assets/models/chr/chr_passenger_sleeper.glb": ["sit", "sit_phone", "doze", "turn_head"],
		"res://assets/models/chr/chr_sleeper.glb": ["sit", "doze", "turn_head"],
		"res://assets/models/chr/chr_tc.glb": ["walk", "idle", "act"],
		"res://assets/models/chr/chr_darwaza_wala.glb": ["idle", "act"],
		"res://assets/models/chr/chr_chaiwala.glb": ["idle", "act"],
		"res://assets/models/chr/chr_hawker.glb": ["walk", "idle", "act"],
		"res://assets/models/chr/chr_trackwalker.glb": ["walk", "act"],
		"res://assets/models/chr/chr_dog.glb": ["idle", "walk", "act"],
	}
	for path_var: Variant in expected.keys():
		var path: String = str(path_var)
		var packed: PackedScene = load(path) as PackedScene
		assert_not_null(packed, "Could not load %s" % path)
		if packed == null:
			continue
		var inst: Node = packed.instantiate()
		var ap: AnimationPlayer = inst.find_child("AnimationPlayer", true, false) as AnimationPlayer
		assert_not_null(ap, "Missing AnimationPlayer on %s" % path)
		if ap != null:
			for req_anim_var: Variant in expected[path_var]:
				assert_true(ap.has_animation(str(req_anim_var)), "Missing anim '%s' in %s" % [str(req_anim_var), path])
		inst.free()
