## Art-review scene: every rigged character under coach-like light, each playing a clip.
## Run: godot --path . res://tests/visual/character_gallery.tscn  (or via tools/capture_screens.gd)
## Optional user arg --gallery=close frames the faces instead of the whole line-up.
extends Node3D

const CAST: Array = [
	["res://assets/models/chr/chr_tc.glb", &"idle"],
	["res://assets/models/chr/chr_passenger_a.glb", &"sit_phone"],
	["res://assets/models/chr/chr_darwaza_wala.glb", &"idle"],
	["res://assets/models/chr/chr_passenger_b.glb", &"sit"],
	["res://assets/models/chr/chr_hawker.glb", &"act"],
	["res://assets/models/chr/chr_passenger_sleeper.glb", &"doze"],
	["res://assets/models/chr/chr_trackwalker.glb", &"idle"],
	["res://assets/models/chr/chr_sleeper.glb", &"sit"],
	["res://assets/models/chr/chr_chaiwala.glb", &"act"],
	["res://assets/models/chr/chr_dog.glb", &"idle"],
]
const SPACING: float = 0.95


func _ready() -> void:
	var env: WorldEnvironment = WorldEnvironment.new()
	var e: Environment = Environment.new()
	e.background_mode = Environment.BG_COLOR
	e.background_color = Color(0.03, 0.035, 0.05)
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	e.ambient_light_color = Color(0.25, 0.3, 0.38)
	e.ambient_light_energy = 0.6
	e.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.environment = e
	add_child(env)
	var floor_mesh: MeshInstance3D = MeshInstance3D.new()
	var pm: PlaneMesh = PlaneMesh.new()
	pm.size = Vector2(14.0, 6.0)
	floor_mesh.mesh = pm
	var fm: StandardMaterial3D = StandardMaterial3D.new()
	fm.albedo_color = Color(0.18, 0.19, 0.2)
	fm.roughness = 0.6
	floor_mesh.material_override = fm
	add_child(floor_mesh)
	var x0: float = -SPACING * float(CAST.size() - 1) * 0.5
	for i: int in range(CAST.size()):
		var path: String = str(CAST[i][0])
		if not ResourceLoader.exists(path):
			continue
		var inst: Node3D = (load(path) as PackedScene).instantiate() as Node3D
		inst.position = Vector3(x0 + SPACING * float(i), 0.0, 0.0)
		inst.rotation.y = PI  # characters face −Z (glTF forward); turn them to the camera
		add_child(inst)
		var ca: CharacterAnimator = CharacterAnimator.attach(inst)
		if ca != null:
			ca.play(CAST[i][1] as StringName, 0.3)
	for lx: float in [-3.0, 0.0, 3.0]:
		var l: OmniLight3D = OmniLight3D.new()
		l.position = Vector3(lx, 2.5, 1.2)
		l.light_color = Color(0.86, 0.93, 1.0)
		l.light_energy = 1.6
		l.omni_range = 6.0
		add_child(l)
	var key: SpotLight3D = SpotLight3D.new()
	key.position = Vector3(0.0, 2.2, 4.0)
	key.look_at_from_position(key.position, Vector3(0.0, 1.0, 0.0))
	key.spot_angle = 45.0
	key.light_energy = 2.0
	key.spot_range = 10.0
	add_child(key)
	var cam: Camera3D = Camera3D.new()
	var close: bool = OS.get_cmdline_user_args().has("--gallery=close")
	if close:
		cam.position = Vector3(x0 + SPACING * 2.0, 1.45, 1.55)
		cam.look_at_from_position(cam.position, Vector3(x0 + SPACING * 2.0, 1.25, 0.0))
		cam.fov = 50.0
	else:
		cam.position = Vector3(0.0, 1.25, 5.6)
		cam.look_at_from_position(cam.position, Vector3(0.0, 0.85, 0.0))
		cam.fov = 60.0
	add_child(cam)
	cam.make_current()
