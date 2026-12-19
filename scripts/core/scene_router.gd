## Handles threaded scene transitions and carries the active run request.
extends Node

var pending_route: Route = null
var pending_seed_text: String = ""
var last_ending_id: String = ""
var last_ending_summary: String = ""

var _loading_path: String = ""
var _is_transitioning: bool = false


## Stores the route + seed for the Run scene and changes to it.
func start_run(route: Route, seed_text: String) -> void:
	pending_route = route
	pending_seed_text = seed_text
	change_to("res://scenes/run/run.tscn")


## Transitions to a scene using ResourceLoader threaded loading.
func change_to(scene_path: String) -> void:
	if _is_transitioning:
		return
	get_tree().change_scene_to_file(scene_path)


func _ready() -> void:
	set_process(false)


func _process(_delta: float) -> void:
	if not _is_transitioning:
		set_process(false)
		return
	var status: ResourceLoader.ThreadLoadStatus = ResourceLoader.load_threaded_get_status(_loading_path)
	if status == ResourceLoader.THREAD_LOAD_LOADED:
		var packed: PackedScene = ResourceLoader.load_threaded_get(_loading_path) as PackedScene
		_is_transitioning = false
		set_process(false)
		get_tree().change_scene_to_packed(packed)
	elif status == ResourceLoader.THREAD_LOAD_FAILED or status == ResourceLoader.THREAD_LOAD_INVALID_RESOURCE:
		_is_transitioning = false
		set_process(false)
		get_tree().change_scene_to_file(_loading_path)
