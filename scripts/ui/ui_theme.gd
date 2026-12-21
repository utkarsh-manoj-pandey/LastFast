## Shared look for every 2D screen: fonts (Noto, OFL), the night-rail palette, and style helpers.
## Applied once to the root Window at boot, so every Control inherits it (specs §12).
class_name UiTheme
extends RefCounted

const FONT_REGULAR: String = "res://assets/fonts/NotoSans-Regular.ttf"
const FONT_MEDIUM: String = "res://assets/fonts/NotoSans-Medium.ttf"
const FONT_BOLD: String = "res://assets/fonts/NotoSans-Bold.ttf"
const FONT_DEVA: String = "res://assets/fonts/NotoSansDevanagari-Regular.ttf"
const FONT_DEVA_BOLD: String = "res://assets/fonts/NotoSansDevanagari-Bold.ttf"
const FONT_MONO: String = "res://assets/fonts/NotoSansMono-Regular.ttf"
const FONT_MONO_BOLD: String = "res://assets/fonts/NotoSansMono-Bold.ttf"

# Palette: wet night, sodium lamps, LED indicator boards.
const INK: Color = Color(0.012, 0.018, 0.032)
const PANEL: Color = Color(0.028, 0.038, 0.058, 0.90)
const PANEL_SOLID: Color = Color(0.035, 0.046, 0.068)
const LINE: Color = Color(0.20, 0.27, 0.34, 0.85)
const TEXT: Color = Color(0.93, 0.94, 0.92)
const TEXT_DIM: Color = Color(0.60, 0.66, 0.71)
const TEXT_FAINT: Color = Color(0.40, 0.46, 0.52)
const AMBER: Color = Color(0.98, 0.68, 0.24)
const AMBER_DEEP: Color = Color(0.72, 0.38, 0.08)
const LED: Color = Color(1.0, 0.36, 0.12)
const LED_DIM: Color = Color(0.30, 0.07, 0.03)
const DANGER: Color = Color(0.86, 0.18, 0.16)
const PAPER: Color = Color(0.93, 0.90, 0.80)
const PAPER_INK: Color = Color(0.13, 0.11, 0.09)

static var _fonts: Dictionary = {}


## Loads (once) a font with Devanagari fallback so mr/hi strings render in any label.
static func font(path: String) -> Font:
	if _fonts.has(path):
		return _fonts[path] as Font
	var f: FontFile = load(path) as FontFile
	if f == null:
		return ThemeDB.fallback_font
	if path != FONT_DEVA and path != FONT_DEVA_BOLD:
		var deva: FontFile = load(FONT_DEVA_BOLD if path == FONT_BOLD else FONT_DEVA) as FontFile
		if deva != null:
			f.fallbacks = [deva]
	_fonts[path] = f
	return f


## The global theme: dark glass panels, flat buttons with an amber focus edge.
static func build() -> Theme:
	var t: Theme = Theme.new()
	t.default_font = font(FONT_REGULAR)
	t.default_font_size = 17

	t.set_color("font_color", "Label", TEXT)
	t.set_color("font_color", "Button", TEXT)
	t.set_color("font_hover_color", "Button", Color.WHITE)
	t.set_color("font_pressed_color", "Button", AMBER)
	t.set_color("font_focus_color", "Button", Color.WHITE)
	t.set_color("font_disabled_color", "Button", TEXT_FAINT)
	t.set_font("font", "Button", font(FONT_MEDIUM))

	t.set_stylebox("normal", "Button", flat(Color(0.06, 0.08, 0.11, 0.80), LINE, 1, 6))
	t.set_stylebox("hover", "Button", flat(Color(0.10, 0.13, 0.17, 0.95), AMBER, 1, 6))
	t.set_stylebox("pressed", "Button", flat(Color(0.16, 0.11, 0.06, 0.95), AMBER, 2, 6))
	t.set_stylebox("focus", "Button", flat(Color(0, 0, 0, 0), AMBER, 2, 6))
	t.set_stylebox("disabled", "Button", flat(Color(0.05, 0.06, 0.08, 0.6), Color(0.15, 0.18, 0.2), 1, 6))

	for cls: String in ["CheckButton", "CheckBox", "OptionButton"]:
		t.set_color("font_color", cls, TEXT)
		t.set_color("font_hover_color", cls, Color.WHITE)
		t.set_color("font_pressed_color", cls, TEXT)
		t.set_color("font_focus_color", cls, Color.WHITE)
		t.set_stylebox("normal", cls, flat(Color(0.06, 0.08, 0.11, 0.80), LINE, 1, 6))
		t.set_stylebox("hover", cls, flat(Color(0.10, 0.13, 0.17, 0.95), AMBER, 1, 6))
		t.set_stylebox("pressed", cls, flat(Color(0.10, 0.13, 0.17, 0.95), AMBER, 1, 6))
		t.set_stylebox("focus", cls, flat(Color(0, 0, 0, 0), AMBER, 2, 6))

	t.set_stylebox("panel", "PanelContainer", flat(PANEL, LINE, 1, 10))
	t.set_stylebox("panel", "PopupMenu", flat(PANEL_SOLID, LINE, 1, 6))
	t.set_color("font_color", "PopupMenu", TEXT)
	t.set_color("font_hover_color", "PopupMenu", Color.WHITE)
	t.set_stylebox("hover", "PopupMenu", flat(Color(0.16, 0.12, 0.06), AMBER, 0, 4))

	t.set_stylebox("normal", "LineEdit", flat(Color(0.04, 0.05, 0.08, 0.95), LINE, 1, 6))
	t.set_stylebox("focus", "LineEdit", flat(Color(0, 0, 0, 0), AMBER, 2, 6))
	t.set_color("font_color", "LineEdit", TEXT)
	t.set_color("font_placeholder_color", "LineEdit", TEXT_FAINT)

	var grab: StyleBoxFlat = flat(AMBER, AMBER, 0, 4)
	t.set_stylebox("slider", "HSlider", flat(Color(0.12, 0.15, 0.19), LINE, 0, 3))
	t.set_stylebox("grabber_area", "HSlider", grab)
	t.set_stylebox("grabber_area_highlight", "HSlider", grab)

	var sb_scroll: StyleBoxFlat = flat(Color(0.2, 0.25, 0.3, 0.6), Color(0, 0, 0, 0), 0, 3)
	t.set_stylebox("grabber", "VScrollBar", sb_scroll)
	t.set_stylebox("grabber_highlight", "VScrollBar", flat(AMBER, Color(0, 0, 0, 0), 0, 3))
	t.set_stylebox("grabber_pressed", "VScrollBar", flat(AMBER, Color(0, 0, 0, 0), 0, 3))
	t.set_stylebox("scroll", "VScrollBar", flat(Color(0, 0, 0, 0.2), Color(0, 0, 0, 0), 0, 3))
	return t


## Flat rounded box with an optional border.
static func flat(bg: Color, border: Color, border_w: int, radius: int, pad: float = 12.0) -> StyleBoxFlat:
	var sb: StyleBoxFlat = StyleBoxFlat.new()
	sb.bg_color = bg
	sb.border_color = border
	sb.set_border_width_all(border_w)
	sb.set_corner_radius_all(radius)
	sb.content_margin_left = pad
	sb.content_margin_right = pad
	sb.content_margin_top = pad * 0.6
	sb.content_margin_bottom = pad * 0.6
	sb.anti_aliasing = true
	return sb


## Dark glass card with a soft shadow, used for in-game overlays.
static func card(accent: Color = LINE, radius: int = 12) -> StyleBoxFlat:
	var sb: StyleBoxFlat = flat(PANEL, accent, 1, radius, 18.0)
	sb.shadow_color = Color(0, 0, 0, 0.55)
	sb.shadow_size = 18
	return sb


## Label with a font, size and colour in one call.
static func label(text: String, size: int, color: Color = TEXT, font_path: String = FONT_REGULAR) -> Label:
	var l: Label = Label.new()
	l.text = text
	l.add_theme_font_override("font", font(font_path))
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	return l


## A keyboard key-cap chip ("E", "Tab") followed by an action word, for prompts.
static func key_hint(key: String, action: String, size: int = 15) -> HBoxContainer:
	var row: HBoxContainer = HBoxContainer.new()
	row.add_theme_constant_override("separation", 8)
	var cap: PanelContainer = PanelContainer.new()
	var sb: StyleBoxFlat = flat(Color(0.92, 0.93, 0.90, 0.95), Color(1, 1, 1, 1), 0, 4, 7.0)
	sb.content_margin_top = 1
	sb.content_margin_bottom = 2
	sb.shadow_color = Color(0, 0, 0, 0.5)
	sb.shadow_size = 3
	sb.shadow_offset = Vector2(0, 2)
	cap.add_theme_stylebox_override("panel", sb)
	var k: Label = label(key, size - 1, INK, FONT_BOLD)
	k.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	cap.add_child(k)
	row.add_child(cap)
	var a: Label = label(action, size, TEXT, FONT_MEDIUM)
	a.add_theme_constant_override("outline_size", 6)
	a.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.75))
	row.add_child(a)
	return row


## Large menu button: left-aligned text, amber bar on hover/focus, optional sub-caption.
static func menu_button(text: String, primary: bool = false) -> Button:
	var b: Button = Button.new()
	b.text = text
	b.alignment = HORIZONTAL_ALIGNMENT_LEFT
	b.custom_minimum_size = Vector2(380.0, 52.0)
	b.add_theme_font_override("font", font(FONT_BOLD))
	b.add_theme_font_size_override("font_size", 19)
	b.focus_mode = Control.FOCUS_ALL
	var normal: StyleBoxFlat = flat(Color(0.75, 0.30, 0.07, 0.92) if primary else Color(0.03, 0.04, 0.06, 0.55), Color(0, 0, 0, 0), 0, 4, 20.0)
	normal.border_width_left = 4
	normal.border_color = Color(1.0, 0.72, 0.36) if primary else Color(0.3, 0.36, 0.42, 0.5)
	var hover: StyleBoxFlat = normal.duplicate() as StyleBoxFlat
	hover.bg_color = Color(0.88, 0.38, 0.09, 0.98) if primary else Color(0.12, 0.10, 0.07, 0.88)
	hover.border_color = AMBER
	hover.border_width_left = 8
	b.add_theme_stylebox_override("normal", normal)
	b.add_theme_stylebox_override("hover", hover)
	b.add_theme_stylebox_override("focus", hover)
	b.add_theme_stylebox_override("pressed", hover)
	b.add_theme_color_override("font_color", Color(1, 0.98, 0.94) if primary else TEXT)
	b.add_theme_color_override("font_hover_color", Color.WHITE)
	b.add_theme_color_override("font_focus_color", Color.WHITE)
	return b


## Vertical gradient texture (top → bottom) for scrims and fades.
static func gradient_tex(stops: PackedFloat32Array, colors: PackedColorArray, horizontal: bool = false) -> GradientTexture2D:
	var g: Gradient = Gradient.new()
	g.offsets = stops
	g.colors = colors
	var gt: GradientTexture2D = GradientTexture2D.new()
	gt.gradient = g
	gt.width = 256
	gt.height = 256
	gt.fill_from = Vector2(0, 0)
	gt.fill_to = Vector2(1, 0) if horizontal else Vector2(0, 1)
	return gt
