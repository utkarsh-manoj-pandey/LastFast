## Station graph and Dijkstra route finder (specs §8.1).
extends Node

var _built: bool = false
var _adj: Dictionary = {}
var _station_services: Dictionary = {}
var _service_meta: Dictionary = {}


## Builds the directed graph from GameData.
func build_graph() -> void:
	_adj.clear()
	_station_services.clear()
	_service_meta.clear()

	for svc_var: Variant in GameData.services:
		var svc: Dictionary = svc_var as Dictionary
		var sid: String = str(svc.get("id", ""))
		var lid: String = str(svc.get("line", ""))
		var mode_str: String = str(svc.get("mode", "slow"))
		var stop_rule: String = str(svc.get("stops", "all"))
		var line: Dictionary = GameData.lines_by_id.get(lid, {})
		var br_map: Dictionary = {}
		for br_var: Variant in line.get("branches", []):
			var br: Dictionary = br_var as Dictionary
			br_map[str(br.get("id", ""))] = br.get("stations", [])
		_service_meta[sid] = svc

		for bid_var: Variant in svc.get("branches", []):
			var bid: String = str(bid_var)
			var raw_stations: Array = br_map.get(bid, [])
			var seq: PackedStringArray = PackedStringArray()
			for code_var: Variant in raw_stations:
				var code: String = str(code_var)
				var st: Dictionary = GameData.stations_by_code.get(code, {})
				var fast_map: Dictionary = st.get("fast_halt", {})
				if stop_rule == "all" or bool(fast_map.get(lid, false)):
					seq.append(code)
			for code: String in seq:
				_register_station_service(code, sid, lid)
			for i: int in range(seq.size() - 1):
				var a: String = seq[i]
				var b: String = seq[i + 1]
				var sta: Dictionary = GameData.stations_by_code[a]
				var stb: Dictionary = GameData.stations_by_code[b]
				var ta: float = float((sta.get("timetable_min", {}) as Dictionary).get(lid, 0.0))
				var tb: float = float((stb.get("timetable_min", {}) as Dictionary).get(lid, 0.0))
				var ka: float = float((sta.get("km", {}) as Dictionary).get(lid, 0.0))
				var kb: float = float((stb.get("km", {}) as Dictionary).get(lid, 0.0))
				var dt: float = absf(tb - ta)
				var dk: float = absf(kb - ka)
				var cost: float = maxf(1.0, dt if dt > 0.0 else dk * 1.6)
				_add_edge(a + "|" + sid, b + "|" + sid, b, sid, lid, mode_str, cost, 0, dk, "down")
				_add_edge(b + "|" + sid, a + "|" + sid, a, sid, lid, mode_str, cost, 0, dk, "up")

	for code_var: Variant in _station_services.keys():
		var code: String = str(code_var)
		var list: Array = _station_services[code]
		for i: int in range(list.size()):
			for j: int in range(i + 1, list.size()):
				var s1: Dictionary = list[i] as Dictionary
				var s2: Dictionary = list[j] as Dictionary
				var id1: String = str(s1["sid"])
				var id2: String = str(s2["sid"])
				var same_line: bool = str(s1["lid"]) == str(s2["lid"])
				var pen: float = GameData.same_station_transfer_min if same_line else GameData.transfer_penalty_min
				_add_edge(code + "|" + id1, code + "|" + id2, code, id2, str(s2["lid"]), "slow", pen, 1, 0.0, "transfer")
				_add_edge(code + "|" + id2, code + "|" + id1, code, id1, str(s1["lid"]), "slow", pen, 1, 0.0, "transfer")

	_built = true


## Returns station dictionary by code.
func get_station(code: String) -> Dictionary:
	return GameData.stations_by_code.get(code, {})


## A station's name in the language the player reads (printed signs keep their own languages).
func local_name(code: String) -> String:
	var names: Dictionary = get_station(code).get("name", {}) as Dictionary
	return str(names.get(TranslationServer.get_locale().left(2), names.get("en", code)))


## Returns the line dictionary (name, colour, branches…) by line id, e.g. "HB".
func get_line(line_id: String) -> Dictionary:
	return GameData.lines_by_id.get(line_id, {}) as Dictionary


## Computes the lowest-cost route between two stations using Dijkstra.
func find_route(from_code: String, to_code: String, mode: StringName = &"slow", preferred_line: String = "") -> Route:
	if not _built:
		build_graph()
	if not GameData.stations_by_code.has(from_code) or not GameData.stations_by_code.has(to_code):
		return null
	if from_code == to_code:
		return null

	var heap: Array[Dictionary] = []
	var best_cost: Dictionary = {}
	var best_tr: Dictionary = {}
	var best_km: Dictionary = {}
	var prev: Dictionary = {}
	var prev_meta: Dictionary = {}

	var starts: Array = _station_services.get(from_code, [])
	for s_var: Variant in starts:
		var s: Dictionary = s_var as Dictionary
		var sid: String = str(s["sid"])
		var key: String = from_code + "|" + sid
		best_cost[key] = 0.0
		best_tr[key] = 0
		best_km[key] = 0.0
		_heap_push(heap, {"cost": 0.0, "tr": 0, "km": 0.0, "node": key, "code": from_code, "sid": sid})

	var goal_key: String = ""
	while not heap.is_empty():
		var cur: Dictionary = _heap_pop(heap)
		var cur_key: String = str(cur["node"])
		var c_cost: float = float(cur["cost"])
		var c_tr: int = int(cur["tr"])
		var c_km: float = float(cur["km"])
		if c_cost > float(best_cost.get(cur_key, 1e18)) + 0.0001:
			continue
		if str(cur["code"]) == to_code:
			goal_key = cur_key
			break
		var edges: Array = _adj.get(cur_key, [])
		for edge_var: Variant in edges:
			var edge: Dictionary = edge_var as Dictionary
			var lid: String = str(edge["lid"])
			var edge_cost: float = float(edge["cost"])
			var line: Dictionary = GameData.lines_by_id.get(lid, {})
			if mode == &"fast" and str(edge["mode"]) == "slow" and bool(line.get("has_fast", false)) and int(edge["tr"]) == 0:
				edge_cost *= 1.15
			if preferred_line != "" and lid != preferred_line and int(edge["tr"]) == 0:
				edge_cost *= 1.25
			var n_key: String = str(edge["to"])
			var n_cost: float = c_cost + edge_cost
			var n_tr: int = c_tr + int(edge["tr"])
			var n_km: float = c_km + float(edge["km"])
			if _is_better(n_cost, n_tr, n_km, float(best_cost.get(n_key, 1e18)), int(best_tr.get(n_key, 9999)), float(best_km.get(n_key, 1e18))):
				best_cost[n_key] = n_cost
				best_tr[n_key] = n_tr
				best_km[n_key] = n_km
				prev[n_key] = cur_key
				prev_meta[n_key] = edge
				_heap_push(heap, {"cost": n_cost, "tr": n_tr, "km": n_km, "node": n_key, "code": str(edge["code"]), "sid": str(edge["sid"])})

	if goal_key == "":
		return null

	return _reconstruct_route(from_code, to_code, mode, goal_key, prev, prev_meta)


## Computes the Night Rating (0..4) from stop count and dangerous corridors.
func compute_night_rating(stop_count: int, line_ids: Array[String]) -> int:
	var thresholds: Array = GameData.balance.get("night_rating_thresholds_stops", [5, 12, 24, 34])
	var rating: int = 0
	for t_var: Variant in thresholds:
		if stop_count >= int(t_var):
			rating += 1
	if line_ids.has("IR") or line_ids.has("UR"):
		rating = mini(4, rating + 1)
	return clampi(rating, 0, 4)


func _reconstruct_route(from_code: String, to_code: String, mode: StringName, goal_key: String, prev: Dictionary, prev_meta: Dictionary) -> Route:
	var steps: Array[Dictionary] = []
	var cur: String = goal_key
	while prev.has(cur):
		var meta: Dictionary = prev_meta[cur] as Dictionary
		steps.append(meta)
		cur = str(prev[cur])
	steps.reverse()

	var route: Route = Route.new()
	route.origin = from_code
	route.destination = to_code
	route.mode = mode
	route.all_stops.append(from_code)

	var current_leg: RouteLeg = null
	var line_ids: Array[String] = []
	var prev_code: String = from_code

	for step: Dictionary in steps:
		var is_tr: bool = int(step["tr"]) == 1
		if is_tr:
			route.transfer_count += 1
			if current_leg != null:
				route.legs.append(current_leg)
				current_leg = null
			continue
		var sid: String = str(step["sid"])
		var lid: String = str(step["lid"])
		var code: String = str(step["code"])
		if current_leg == null or current_leg.service_id != sid:
			if current_leg != null:
				route.legs.append(current_leg)
			current_leg = RouteLeg.new()
			current_leg.line_id = lid
			current_leg.service_id = sid
			current_leg.direction = str(step["dir"])
			current_leg.board_at = prev_code
			current_leg.stops.append(prev_code)
			if not line_ids.has(lid):
				line_ids.append(lid)
		current_leg.stops.append(code)
		current_leg.alight_at = code
		current_leg.km += float(step["km"])
		current_leg.timetable_min += float(step["cost"])
		route.total_km += float(step["km"])
		route.total_timetable_min += float(step["cost"])
		route.all_stops.append(code)
		prev_code = code

	if current_leg != null:
		route.legs.append(current_leg)

	route.night_rating = compute_night_rating(maxi(1, route.all_stops.size() - 1), line_ids)
	return route


func _register_station_service(code: String, sid: String, lid: String) -> void:
	if not _station_services.has(code):
		_station_services[code] = []
	var arr: Array = _station_services[code]
	for item_var: Variant in arr:
		var item: Dictionary = item_var as Dictionary
		if str(item["sid"]) == sid:
			return
	arr.append({"sid": sid, "lid": lid})


func _add_edge(from_key: String, to_key: String, code: String, sid: String, lid: String, mode_str: String, cost: float, tr: int, km: float, dir: String) -> void:
	if not _adj.has(from_key):
		_adj[from_key] = []
	var arr: Array = _adj[from_key]
	arr.append({
		"to": to_key,
		"code": code,
		"sid": sid,
		"lid": lid,
		"mode": mode_str,
		"cost": cost,
		"tr": tr,
		"km": km,
		"dir": dir,
	})


func _is_better(ac: float, at: int, ak: float, bc: float, bt: int, bk: float) -> bool:
	if absf(ac - bc) > 0.001:
		return ac < bc
	if at != bt:
		return at < bt
	return ak < bk


func _heap_push(heap: Array[Dictionary], item: Dictionary) -> void:
	heap.append(item)
	var i: int = heap.size() - 1
	while i > 0:
		var p: int = (i - 1) >> 1
		if float(heap[i]["cost"]) >= float(heap[p]["cost"]):
			break
		var tmp: Dictionary = heap[i]
		heap[i] = heap[p]
		heap[p] = tmp
		i = p


func _heap_pop(heap: Array[Dictionary]) -> Dictionary:
	var top: Dictionary = heap[0]
	var last: Dictionary = heap.pop_back()
	if not heap.is_empty():
		heap[0] = last
		var n: int = heap.size()
		var i: int = 0
		while true:
			var l: int = 2 * i + 1
			var r: int = 2 * i + 2
			var smallest: int = i
			if l < n and float(heap[l]["cost"]) < float(heap[smallest]["cost"]):
				smallest = l
			if r < n and float(heap[r]["cost"]) < float(heap[smallest]["cost"]):
				smallest = r
			if smallest == i:
				break
			var tmp: Dictionary = heap[i]
			heap[i] = heap[smallest]
			heap[smallest] = tmp
			i = smallest
	return top
