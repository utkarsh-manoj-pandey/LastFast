## Drives one rigged Blender character: crossfaded clips, per-character tempo variety,
## a physical lean with the train's motion, and an optional head look-at (specs §10.5, §10.8).
class_name CharacterAnimator
extends RefCounted

## Clips that loop. Everything else (turn_head) plays once and holds its last frame.
const LOOPING: PackedStringArray = [
	"idle", "sit", "sit_phone", "doze", "walk", "act",
	"sit_call", "sit_read", "sit_look_window", "sit_talk", "sit_watch",
	"stand_strap", "stand_strap_look", "stand_strap_phone",
]
const HEAD_BONE: StringName = &"head"

var root: Node3D = null
var player: AnimationPlayer = null
var skeleton: Skeleton3D = null
var look: LookAtModifier3D = null
var current: StringName = &""

var _base_basis: Basis = Basis.IDENTITY
var _blend_s: float = 0.25
var _tempo: float = 1.0
var _speed_mult: float = 1.0


## Wraps a character instance. Returns null when the node has no AnimationPlayer.
static func attach(p_root: Node3D) -> CharacterAnimator:
	if p_root == null:
		return null
	var ap: AnimationPlayer = p_root.find_child("AnimationPlayer", true, false) as AnimationPlayer
	if ap == null:
		return null
	var ca: CharacterAnimator = CharacterAnimator.new()
	ca.root = p_root
	ca.player = ap
	for n: Node in p_root.find_children("*", "Skeleton3D", true, false):
		ca.skeleton = n as Skeleton3D
		break
	ca._base_basis = p_root.basis
	ca._blend_s = _bal("anim_blend_s", 0.25)
	for clip: String in ap.get_animation_list():
		var anim: Animation = ap.get_animation(clip)
		anim.loop_mode = Animation.LOOP_LINEAR if LOOPING.has(clip) else Animation.LOOP_NONE
	return ca


## Gives this character its own tempo (so a row of passengers never breathes in sync).
func randomize_tempo(rng: RandomNumberGenerator) -> void:
	if rng == null:
		return
	var jitter: float = _bal("anim_speed_jitter", 0.08)
	_tempo = 1.0 + rng.randf_range(-jitter, jitter)
	_apply_speed()


## Crossfades to `clip`. `phase` in [0, 1) starts mid-loop (used once at spawn for variety).
func play(clip: StringName, phase: float = -1.0, blend_s: float = -1.0) -> bool:
	if player == null or not player.has_animation(clip):
		return false
	if current == clip and player.is_playing():
		return true
	player.play(clip, _blend_s if blend_s < 0.0 else blend_s)
	if phase >= 0.0:
		player.seek(player.current_animation_length * fposmod(phase, 1.0), true)
	current = clip
	_apply_speed()
	return true


## Extra playback multiplier on top of the tempo (walk clips sync to ground speed with this).
func set_speed(mult: float) -> void:
	_speed_mult = maxf(mult, 0.0)
	_apply_speed()


## Seconds the named clip lasts at the current playback speed.
func clip_seconds(clip: StringName) -> float:
	if player == null or not player.has_animation(clip):
		return 0.0
	return player.get_animation(clip).length / maxf(_tempo * _speed_mult, 0.01)


## Call after moving/rotating the root on purpose, so leaning is relative to the new pose.
func rebase() -> void:
	if root != null:
		_base_basis = root.basis


## Tilts the whole body: `lurch` rad toward the train's front (−Z), `roll` rad sideways (about Z).
func apply_lean(lurch: float, roll: float) -> void:
	if root == null:
		return
	root.basis = Basis(Vector3.RIGHT, -lurch) * Basis(Vector3.BACK, roll) * _base_basis


## Adds a LookAtModifier3D on the head bone aimed at `target` (influence starts at 0).
func enable_look_at(target: Node3D, limit_rad: float, smooth_s: float) -> void:
	if skeleton == null or target == null or look != null:
		return
	if skeleton.find_bone(HEAD_BONE) < 0:
		return
	look = LookAtModifier3D.new()
	look.bone_name = HEAD_BONE
	# Blender +Y (the face) becomes glTF −Z; the head bone's local −Z is the face direction.
	look.forward_axis = SkeletonModifier3D.BONE_AXIS_MINUS_Z
	look.primary_rotation_axis = Vector3.AXIS_Y
	look.use_secondary_rotation = true
	look.use_angle_limitation = true
	look.symmetry_limitation = true
	look.primary_limit_angle = limit_rad * 2.0
	look.secondary_limit_angle = limit_rad
	look.duration = smooth_s
	look.influence = 0.0
	look.active = false
	skeleton.add_child(look)
	look.target_node = look.get_path_to(target)


## Fades the head look-at in or out at `rate` influence per second.
func tick_look(delta: float, want: bool, rate: float) -> void:
	if look == null:
		return
	look.influence = move_toward(look.influence, 1.0 if want else 0.0, rate * delta)
	look.active = look.influence > 0.001


func _apply_speed() -> void:
	if player != null:
		player.speed_scale = _tempo * _speed_mult


static func _bal(key: String, fallback: float) -> float:
	if GameData != null and GameData.is_loaded:
		return GameData.get_balance("animation", key, fallback)
	return fallback
