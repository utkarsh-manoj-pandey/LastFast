## "How to play": what the game wants from you, how you lose, and every key. Opened with H in the
## train, from the pause menu and from the main menu.
class_name HelpOverlay
extends Control

signal closed
signal skip_guide_requested

const TOPICS: Array[Array] = [
	["HELP_GOAL_T", "HELP_GOAL_B"], ["HELP_SLEEP_T", "HELP_SLEEP_B"],
	["HELP_WRONG_T", "HELP_WRONG_B"], ["HELP_GATES_T", "HELP_GATES_B"],
]
const KEYS: Array[Array] = [
	["KEYS_MOVE", "KEY_MOVE"], ["KEYS_MOUSE", "KEY_LOOK"], ["Shift", "KEY_RUN"], ["E", "KEY_USE"],
	["Tab", "KEY_PHONE"], ["T", "KEY_TICKET"], ["F", "KEY_TORCH"], ["Space", "KEY_BREATHE"],
	["J", "KEY_NOTES"], ["1  2", "KEY_ITEMS"], ["C", "KEY_CROUCH"], ["Esc", "KEY_PAUSE"],
]

var can_skip_guide: bool = false
var back_key: String = "HELP_BACK"


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var dim: ColorRect = ColorRect.new()
	dim.color = Color(0.005, 0.01, 0.02, 0.86)
	dim.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(dim)
	var center: CenterContainer = CenterContainer.new()
	center.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(center)
	var v: VBoxContainer = VBoxContainer.new()
	v.custom_minimum_size = Vector2(900.0, 0.0)
	v.add_theme_constant_override("separation", 18)
	center.add_child(v)
	v.add_child(UiTheme.label(tr("HELP_TITLE"), 34, UiTheme.AMBER, UiTheme.FONT_BOLD))
	var topics: GridContainer = GridContainer.new()
	topics.columns = 2
	topics.add_theme_constant_override("h_separation", 34)
	topics.add_theme_constant_override("v_separation", 18)
	v.add_child(topics)
	for t: Array in TOPICS:
		topics.add_child(_topic(tr(str(t[0])), tr(str(t[1]))))
	var line: ColorRect = ColorRect.new()
	line.color = Color(1, 1, 1, 0.12)
	line.custom_minimum_size = Vector2(0.0, 1.0)
	v.add_child(line)
	v.add_child(UiTheme.label(tr("HELP_CONTROLS"), 13, UiTheme.TEXT_DIM, UiTheme.FONT_BOLD))
	var g: GridContainer = GridContainer.new()
	g.columns = 4
	g.add_theme_constant_override("h_separation", 30)
	g.add_theme_constant_override("v_separation", 10)
	v.add_child(g)
	for k: Array in KEYS:
		g.add_child(UiTheme.key_hint(tr(str(k[0])), tr(str(k[1])), 15))
	var row: HBoxContainer = HBoxContainer.new()
	row.add_theme_constant_override("separation", 12)
	v.add_child(row)
	var back: Button = UiTheme.menu_button(tr(back_key), true)
	back.custom_minimum_size = Vector2(280.0, 48.0)
	back.pressed.connect(func() -> void: closed.emit())
	row.add_child(back)
	if can_skip_guide:
		var skip: Button = UiTheme.menu_button(tr("HELP_SKIP"))
		skip.custom_minimum_size = Vector2(320.0, 48.0)
		skip.pressed.connect(func() -> void:
			skip_guide_requested.emit()
			closed.emit())
		row.add_child(skip)
	back.grab_focus()
	modulate.a = 0.0
	create_tween().tween_property(self, "modulate:a", 1.0, 0.18)


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("ui_cancel") or event.is_action_pressed("help"):
		get_viewport().set_input_as_handled()
		closed.emit()


func _topic(title: String, body: String) -> VBoxContainer:
	var v: VBoxContainer = VBoxContainer.new()
	v.add_theme_constant_override("separation", 4)
	v.add_child(UiTheme.label(title, 19, UiTheme.TEXT, UiTheme.FONT_BOLD))
	var b: Label = UiTheme.label(body, 15, Color(0.74, 0.79, 0.83))
	b.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	b.custom_minimum_size = Vector2(433.0, 0.0)
	v.add_child(b)
	return v
