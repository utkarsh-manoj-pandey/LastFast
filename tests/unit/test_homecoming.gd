## The walk home: the dog leads, waits for you, and the stairs end the ride.
extends GutTest


func test_the_dog_leads_to_the_stairs_and_waits() -> void:
	var slot: Node3D = Node3D.new()
	add_child_autofree(slot)
	slot.position = Vector3(-4.25, 0.0, 0.0)
	var dog: CharacterAnimator = CharacterAnimator.new()
	dog.root = Node3D.new()
	slot.add_child(dog.root)
	var h: Homecoming = Homecoming.new()
	h.start(slot, dog)
	var far: Vector3 = slot.to_global(Vector3(2.0, 0.0, 9.0))
	for i: int in range(400):
		assert_false(h.tick(0.05, far), "nobody is at the stairs yet")
	assert_lt(dog.root.position.distance_to(Homecoming.PATH[0]), 1.0, "he waits for somebody who stays behind")
	var me: Vector3 = slot.to_global(Homecoming.PATH[0])
	var ended: bool = false
	for i: int in range(1200):
		var to: Vector3 = dog.root.global_position - me
		if to.length() > 1.5:
			me += to.normalized() * 1.4 * 0.05
		if h.tick(0.05, me):
			ended = true
			break
	assert_true(ended, "following the dog ends the ride")


func test_the_way_is_the_same_on_a_right_hand_platform() -> void:
	var slot: Node3D = Node3D.new()
	add_child_autofree(slot)
	slot.position = Vector3(4.25, 0.0, 0.0)
	slot.rotation.y = PI
	var h: Homecoming = Homecoming.new()
	h.start(slot, null)
	assert_gt(h.goal().x, 4.0, "the stairs are on the platform's side of the train")
	assert_true(h.tick(0.1, h.goal()))
