## Loads every sound named in data/sounds.json and plays them by name: picks a variant (never the
## same twice running), adds pitch jitter and the level from balance.json → audio.
class_name SoundBank
extends Node

const ROOT: String = "res://assets/audio/"
const SILENT_DB: float = -80.0

class Entry:
	extends RefCounted
	var streams: Array[AudioStream] = []
	var voices: Array[AudioStreamPlayer] = []
	var base_db: float = 0.0
	var jitter: float = 0.0
	var next_voice: int = 0
	var last_variant: int = -1

class Bed:
	extends RefCounted
	var player: AudioStreamPlayer = null
	var target_db: float = SILENT_DB

var _rng: RandomNumberGenerator = RandomNumberGenerator.new()
var _sfx: Dictionary[StringName, Entry] = {}
var _beds: Dictionary[StringName, Bed] = {}
var _bed_list: Array[Bed] = []


func _ready() -> void:
	var defs: Dictionary = GameData.sounds
	var levels: Dictionary = GameData.balance.get("audio", {})
	var sfx: Dictionary = defs.get("sfx", {})
	for id: String in sfx:
		_add_sfx(StringName(id), sfx[id], levels)
	var beds: Dictionary = defs.get("beds", {})
	for id: String in beds:
		_add_bed(StringName(id), beds[id])


## The stream that picks variants, and where each loop starts.
func setup(rng: RandomNumberGenerator) -> void:
	_rng = rng
	for b: Bed in _bed_list:
		b.player.volume_db = SILENT_DB
		b.target_db = SILENT_DB
		b.player.play(_rng.randf() * b.player.stream.get_length())


func has(id: StringName) -> bool:
	return _sfx.has(id)


## Plays a sound. `gain_db` is added to its level, `pitch` multiplies its jittered pitch.
func play(id: StringName, gain_db: float = 0.0, pitch: float = 1.0) -> void:
	var e: Entry = _sfx.get(id)
	if e == null:
		return
	var v: AudioStreamPlayer = e.voices[e.next_voice]
	e.next_voice = (e.next_voice + 1) % e.voices.size()
	var n: int = e.streams.size()
	if n > 1:
		var k: int = _rng.randi_range(0, n - 2)
		e.last_variant = k + 1 if k >= e.last_variant and e.last_variant >= 0 else k
		v.stream = e.streams[e.last_variant]
	v.volume_db = e.base_db + gain_db
	v.pitch_scale = pitch * _rng.randf_range(1.0 - e.jitter, 1.0 + e.jitter)
	v.play()


func set_bed(id: StringName, db: float, pitch: float = 1.0) -> void:
	var b: Bed = _beds.get(id)
	if b != null:
		b.target_db = db
		b.player.pitch_scale = pitch


func fade_beds(step_db: float) -> void:
	for b: Bed in _bed_list:
		b.player.volume_db = move_toward(b.player.volume_db, b.target_db, step_db)


func _add_sfx(id: StringName, def: Dictionary, levels: Dictionary) -> void:
	var e: Entry = Entry.new()
	var file: String = str(def.get("file", ""))
	var count: int = int(def.get("count", 1))
	for i: int in range(count):
		var path: String = ROOT + (file % (i + 1) if "%" in file else file)
		if ResourceLoader.exists(path):
			e.streams.append(load(path) as AudioStream)
	if e.streams.is_empty():
		push_warning("SoundBank: no file for '%s'" % id)
		return
	e.base_db = float(levels.get(str(def.get("db", "")), 0.0))
	e.jitter = float(def.get("pitch_jitter", 0.0))
	for i: int in range(int(def.get("voices", 1))):
		e.voices.append(_player(e.streams[0], str(def.get("bus", "Master"))))
	_sfx[id] = e


func _add_bed(id: StringName, def: Dictionary) -> void:
	var path: String = ROOT + str(def.get("file", ""))
	if not ResourceLoader.exists(path):
		push_warning("SoundBank: no file for bed '%s'" % id)
		return
	var stream: AudioStreamOggVorbis = load(path) as AudioStreamOggVorbis
	stream.loop = true
	var b: Bed = Bed.new()
	b.player = _player(stream, str(def.get("bus", "Master")))
	b.player.volume_db = SILENT_DB
	_beds[id] = b
	_bed_list.append(b)


func _player(stream: AudioStream, bus_name: String) -> AudioStreamPlayer:
	var p: AudioStreamPlayer = AudioStreamPlayer.new()
	p.stream = stream
	p.bus = StringName(bus_name) if AudioServer.get_bus_index(bus_name) >= 0 else &"Master"
	add_child(p)
	return p
