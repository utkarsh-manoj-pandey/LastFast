## The coach loudspeaker (specs §11.7): chime, then "next station" in Marathi, Hindi and English and the
## door side in the player's language, each line with its subtitle. Anomalies corrupt what it says.
class_name AnnouncementSystem
extends Node

## The loudspeaker starts or stops talking (the mixer lowers everything else).
signal speaking_changed(on: bool)

const VOICES: String = "res://assets/audio/vo/"
const LANGS: Array[String] = ["mr", "hi", "en"]
const GHOST_CODE: String = "GHOST"
const GHOST_NAME: Dictionary = { "en": "Shunya Road", "hi": "शून्य रोड", "mr": "शून्य रोड" }
const DOOR_KEYS: Dictionary = {
	&"left": "UI_ANNOUNCE_DOOR_LEFT", &"right": "UI_ANNOUNCE_DOOR_RIGHT",
	&"both": "UI_ANNOUNCE_DOOR_BOTH", &"none": "UI_ANNOUNCE_DOOR_NONE",
}

class Line:
	extends RefCounted
	var stream: AudioStream = null
	var text: String = ""
	var lang: String = ""

var last_corrupted: bool = false
var last_announced_code: String = ""

var _voice: AudioStreamPlayer = null
var _queue: Array[Line] = []
var _wait_s: float = -1.0
var _pitch: float = 1.0
var _sinking: bool = false


func _ready() -> void:
	_voice = AudioStreamPlayer.new()
	_voice.bus = &"Announce" if AudioServer.get_bus_index("Announce") >= 0 else &"Master"
	_voice.volume_db = GameData.get_balance("audio", "voice_db", -2.0)
	add_child(_voice)
	_voice.finished.connect(_on_line_finished)
	set_process(false)


func _process(delta: float) -> void:
	if _sinking and _voice.playing:
		_pitch = maxf(0.45, _pitch - delta * GameData.get_balance("audio", "voice_sink_per_s", 0.05))
		_voice.pitch_scale = _pitch
	if _wait_s < 0.0:
		return
	_wait_s -= delta
	if _wait_s < 0.0:
		_say_next()


## Clears whatever was being said (new run).
func setup(_rng: RandomNumberGenerator) -> void:
	last_corrupted = false
	last_announced_code = ""
	_queue.clear()
	_voice.stop()
	_stop_talking()


func is_speaking() -> bool:
	return is_processing()


## Announces an approaching station. `corruption_type`: "", wrong_station, both_doors, no_doors, pitch_drop.
func announce_next(station_code: String, door_side: StringName, corruption_type: String = "") -> void:
	var st: Dictionary = Network.get_station(station_code)
	if st.is_empty():
		return
	last_corrupted = corruption_type != ""
	var code: String = GHOST_CODE if corruption_type == "wrong_station" else station_code
	var names: Dictionary = GHOST_NAME if corruption_type == "wrong_station" else st.get("name", {})
	var side: StringName = door_side
	if corruption_type == "both_doors":
		side = &"both"
	elif corruption_type == "no_doors":
		side = &"none"
	last_announced_code = str(names.get("en", station_code))

	_queue.clear()
	for lang: String in LANGS:
		_add_line("vo_next_%s_%s" % [code, lang], lang, _next_text(lang) % str(names.get(lang, last_announced_code)))
	var mine: String = _player_language()
	_add_line("vo_doors_%s_%s" % [side, mine], mine, tr(DOOR_KEYS.get(side, "UI_ANNOUNCE_DOOR_LEFT")))
	_sinking = corruption_type == "pitch_drop"
	_pitch = GameData.get_balance("audio", "voice_sink_from", 0.86) if _sinking else 1.0
	_wait_s = GameData.get_balance("audio", "chime_lead_s", 2.3)
	set_process(true)
	speaking_changed.emit(true)


func _add_line(file: String, lang: String, text: String) -> void:
	var l: Line = Line.new()
	var path: String = VOICES + file + ".ogg"
	if ResourceLoader.exists(path):
		l.stream = load(path) as AudioStream
	l.lang = lang
	l.text = text
	_queue.append(l)


func _say_next() -> void:
	if _queue.is_empty():
		_stop_talking()
		return
	var l: Line = _queue.pop_front()
	var gap: float = GameData.get_balance("audio", "voice_gap_s", 0.35)
	var secs: float = l.stream.get_length() / _pitch if l.stream != null else GameData.get_balance("audio", "voice_silent_line_s", 2.4)
	Events.subtitle_shown.emit(tr("SPEAKER_ANNOUNCEMENT"), l.lang.to_upper(), l.text, secs + gap)
	if l.stream == null:
		_wait_s = secs
		return
	_voice.stream = l.stream
	_voice.pitch_scale = _pitch
	_voice.play()


func _on_line_finished() -> void:
	_wait_s = GameData.get_balance("audio", "voice_gap_s", 0.35)


func _stop_talking() -> void:
	_wait_s = -1.0
	_sinking = false
	set_process(false)
	speaking_changed.emit(false)


func _player_language() -> String:
	var lang: String = TranslationServer.get_locale().left(2)
	return lang if lang in LANGS else "en"


## The three lines are always spoken in their own languages, whatever language the game is in.
func _next_text(lang: String) -> String:
	var t: Translation = TranslationServer.get_translation_object(lang)
	return str(t.get_message(&"ANNOUNCE_NEXT")) if t != null and str(t.get_message(&"ANNOUNCE_NEXT")) != "" else tr("ANNOUNCE_NEXT")
