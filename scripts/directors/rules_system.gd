## Selects the run's rules (including 1 false rule) and checks violations (specs §7.5).
class_name RulesSystem
extends Node

var active_rules: Array[Dictionary] = []
var broken_count: int = 0
var _false_rule_ids: Array[String] = []


## Picks 5-8 rules from GameData deterministically for the current run.
func generate(rng: RandomNumberGenerator, night_rating: int) -> Array[Dictionary]:
	active_rules.clear()
	_false_rule_ids.clear()
	broken_count = 0

	var pool: Array[Dictionary] = []
	for r_var: Variant in GameData.rules:
		var r: Dictionary = r_var as Dictionary
		if int(r.get("min_rating", 0)) <= night_rating:
			pool.append(r)

	# Fisher-Yates shuffle using subsystem RNG
	for i: int in range(pool.size() - 1, 0, -1):
		var j: int = rng.randi_range(0, i)
		var tmp: Dictionary = pool[i]
		pool[i] = pool[j]
		pool[j] = tmp

	var target_count: int = mini(pool.size(), clampi(5 + night_rating, 5, 8))
	for i: int in range(target_count):
		active_rules.append(pool[i])

	# Mark 1 rule as false (2 on Terahwa Dabba)
	var false_needed: int = 2 if night_rating >= 4 else 1
	for r: Dictionary in active_rules:
		if _false_rule_ids.size() >= false_needed:
			break
		if bool(r.get("can_be_false", false)):
			_false_rule_ids.append(str(r["id"]))

	return active_rules


## Checks whether a player action breaks any active (true) rule.
func report(action: StringName, context: Dictionary) -> Array[String]:
	var triggered: Array[String] = []
	for r: Dictionary in active_rules:
		var rid: String = str(r["id"])
		if _false_rule_ids.has(rid):
			continue
		if str(r.get("watches", "")) != String(action):
			continue
		var cond: String = str(r.get("condition", ""))
		if cond == "" or bool(context.get(cond, false)):
			broken_count += 1
			triggered.append(rid)
			Events.rule_broken.emit(rid)
	return triggered


## Returns true if a rule id was chosen to be a false rule in this run.
func is_false_rule(rule_id: String) -> bool:
	return _false_rule_ids.has(rule_id)
