## Unit tests for Network route finding and Night Rating (specs §16.1).
extends GutTest


func before_all() -> void:
	if not GameData.is_loaded:
		GameData.load_all()
	Network.build_graph()


func test_csmt_to_kurla_harbour_direct() -> void:
	var r: Route = Network.find_route("CSMT", "CLA", &"slow", "HB")
	assert_not_null(r, "Route should exist")
	assert_eq(r.transfer_count, 0, "Should be direct")
	assert_eq(r.legs[0].line_id, "HB", "Should prefer Harbour line")


func test_churchgate_to_csmt_via_dadar() -> void:
	var r: Route = Network.find_route("CCG", "CSMT", &"slow")
	assert_not_null(r, "Route should exist")
	assert_true(r.all_stops.has("DDR"), "Should transfer via Dadar")
	assert_eq(r.transfer_count, 1, "Should have one interchange")


func test_thane_to_vashi_trans_harbour() -> void:
	var r: Route = Network.find_route("TNA", "VSH", &"slow")
	assert_not_null(r, "Route should exist")
	assert_eq(r.legs[0].line_id, "TH", "Should use Trans-Harbour")


func test_nerul_to_uran() -> void:
	var r: Route = Network.find_route("NEU", "URAN", &"slow")
	assert_not_null(r, "Route should exist")
	assert_eq(r.legs[0].line_id, "UR", "Should use Uran line")


func test_fast_stops_fewer_than_slow() -> void:
	var slow_r: Route = Network.find_route("CCG", "BVI", &"slow")
	var fast_r: Route = Network.find_route("CCG", "BVI", &"fast")
	assert_lt(fast_r.all_stops.size(), slow_r.all_stops.size(), "Fast train should stop fewer times")


func test_station_names_follow_the_language() -> void:
	var was: String = TranslationServer.get_locale()
	TranslationServer.set_locale("hi")
	assert_eq(Network.local_name("CLA"), str((Network.get_station("CLA")["name"] as Dictionary)["hi"]))
	TranslationServer.set_locale("en")
	assert_eq(Network.local_name("CLA"), "Kurla")
	assert_eq(Network.local_name("NOWHERE"), "NOWHERE", "an unknown code is shown as it is")
	TranslationServer.set_locale(was)
