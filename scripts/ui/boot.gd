## Boot scene: loads JSON data, builds the station graph, and enters MainMenu.
extends Control


func _ready() -> void:
	var bg: ColorRect = ColorRect.new()
	bg.color = Color(0.02, 0.027, 0.05)
	bg.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(bg)

	var label: Label = Label.new()
	label.text = "00:00  S  ???  13"
	label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	label.set_anchors_preset(Control.PRESET_FULL_RECT)
	label.add_theme_font_size_override("font_size", 32)
	label.add_theme_color_override("font_color", Color(1.0, 0.36, 0.14))
	add_child(label)

	if not GameData.load_all():
		label.text = "DATA ERROR:\n" + GameData.last_error
		return

	Network.build_graph()
	call_deferred("_go_menu")


func _go_menu() -> void:
	SceneRouter.change_to("res://scenes/menu/main_menu.tscn")
