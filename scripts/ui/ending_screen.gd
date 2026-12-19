## Ending card screen displaying the run outcome and return to Main Menu.
extends Control


func _ready() -> void:
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	var bg: ColorRect = ColorRect.new()
	bg.color = Color(0.015, 0.018, 0.03)
	bg.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(bg)

	var v: VBoxContainer = VBoxContainer.new()
	v.set_anchors_preset(Control.PRESET_CENTER)
	v.offset_left = -360.0
	v.offset_top = -180.0
	v.offset_right = 360.0
	v.offset_bottom = 180.0
	v.add_theme_constant_override("separation", 20)
	add_child(v)

	var def: Dictionary = GameData.endings_by_id.get(SceneRouter.last_ending_id, {})
	var title: Label = Label.new()
	title.text = tr(str(def.get("title_key", "END_GHAR_TITLE")))
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	title.add_theme_font_size_override("font_size", 42)
	title.add_theme_color_override("font_color", Color(1.0, 0.65, 0.25))
	v.add_child(title)

	var body: Label = Label.new()
	body.text = SceneRouter.last_ending_summary
	body.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	body.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	body.add_theme_font_size_override("font_size", 20)
	v.add_child(body)

	var btn: Button = Button.new()
	btn.text = "RETURN TO PLATFORM"
	btn.custom_minimum_size = Vector2(260.0, 48.0)
	btn.pressed.connect(func() -> void: SceneRouter.change_to("res://scenes/menu/main_menu.tscn"))
	v.add_child(btn)
