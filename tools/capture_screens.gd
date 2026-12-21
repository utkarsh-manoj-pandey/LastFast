## Dev tool: opens a scene, waits, and saves PNG screenshots of the real rendered game.
## Needs a display (not --headless). Example:
##   godot --path . -s tools/capture_screens.gd -- --scene=res://scenes/run/run.tscn \
##       --out=/tmp/shots --shots=3 --wait=2.0 --interval=1.5
## Optional: --action=<input action> pressed once before the first shot (e.g. phone_toggle).
## Optional: --yaw=<deg> turns the player; --pos=x,y,z moves them (e.g. into a doorway).
extends SceneTree

var _scene: String = "res://scenes/menu/main_menu.tscn"
var _out: String = "user://shots"
var _shots: int = 1
var _wait_s: float = 2.0
var _interval_s: float = 1.0
var _action: String = ""
var _yaw_deg: float = 0.0
var _pos: String = ""


func _initialize() -> void:
	for arg: String in OS.get_cmdline_user_args():
		var kv: PackedStringArray = arg.trim_prefix("--").split("=", true, 1)
		if kv.size() != 2:
			continue
		match kv[0]:
			"scene": _scene = kv[1]
			"out": _out = kv[1]
			"shots": _shots = kv[1].to_int()
			"wait": _wait_s = kv[1].to_float()
			"interval": _interval_s = kv[1].to_float()
			"action": _action = kv[1]
			"yaw": _yaw_deg = kv[1].to_float()
			"pos": _pos = kv[1]
	DirAccess.make_dir_recursive_absolute(_out)
	_run.call_deferred()


func _run() -> void:
	var game_data: Node = root.get_node_or_null("GameData")
	if game_data != null and not bool(game_data.get("is_loaded")):
		game_data.call("load_all")
		root.get_node("Network").call("build_graph")
	change_scene_to_file(_scene)
	await create_timer(_wait_s).timeout
	var players: Array[Node] = root.find_children("*", "CharacterBody3D", true, false)
	for p: Node in players:
		if _yaw_deg != 0.0:
			(p as Node3D).rotate_y(deg_to_rad(_yaw_deg))
		if _pos != "":
			var c: PackedFloat64Array = _pos.split_floats(",")
			(p as Node3D).position = Vector3(c[0], c[1], c[2])
	if _action != "":
		var ev: InputEventAction = InputEventAction.new()
		ev.action = _action
		ev.pressed = true
		root.push_input(ev)
		await create_timer(0.3).timeout
	var stem: String = _scene.get_file().get_basename()
	for i: int in range(_shots):
		await process_frame
		var img: Image = root.get_texture().get_image()
		var path: String = "%s/%s_%02d.png" % [_out, stem, i]
		img.save_png(path)
		print("saved ", path)
		if i < _shots - 1:
			await create_timer(_interval_s).timeout
	quit()
