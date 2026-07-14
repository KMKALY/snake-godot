extends Node2D

@onready var sprite = $AnimatedSprite2D

func setup(type: String, rot_degrees: float) -> void:
	# Set rotation
	rotation_degrees = rot_degrees
	
	# Select appropriate animation
	if type == "head":
		sprite.play("head")
	elif type == "tail":
		sprite.play("tail")
	else:
		sprite.play("body")
		
	# Randomize starting frame so segments don't wiggle in perfect sync
	if sprite.sprite_frames:
		sprite.frame = randi() % 3
		# Adjust speed slightly to add variety to stop-motion wiggles
		sprite.speed_scale = randf_range(0.8, 1.2)
