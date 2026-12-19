## Represents the player's paper railway ticket and any active corruptions.
class_name Ticket
extends RefCounted

var from_code: String = ""
var to_code: String = ""
var travel_class: String = "II"
var date_text: String = ""
var expected_date_text: String = ""
var corruptions: Array[String] = []


## Initializes a valid ticket with an optional prologue anomaly date.
func configure(p_from: String, p_to: String, p_date: String, p_expected: String) -> void:
	from_code = p_from
	to_code = p_to
	travel_class = "II"
	date_text = p_date
	expected_date_text = p_expected
	corruptions.clear()


## Applies a ticket corruption tag.
func corrupt(reason: String, value: String) -> void:
	if not corruptions.has(reason):
		corruptions.append(reason)
	if reason == "date":
		date_text = value
	elif reason == "class":
		travel_class = value
	elif reason == "destination":
		to_code = value


## Restores the ticket to valid condition.
func repair(correct_to: String) -> void:
	to_code = correct_to
	travel_class = "II"
	date_text = expected_date_text
	corruptions.clear()


## Returns true if the ticket passes inspection for the destination and class.
func is_valid_for(station_code: String, required_class: String = "II") -> bool:
	if not corruptions.is_empty():
		return false
	if travel_class != required_class:
		return false
	if expected_date_text != "" and date_text != expected_date_text:
		return false
	return to_code == station_code
