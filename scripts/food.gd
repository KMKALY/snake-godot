extends Node2D

@onready var sprite = $AnimatedSprite2D

func _ready() -> void:
	sprite.play("idle")
	# Randomize wiggle frame for stop-motion style
	sprite.frame = randi() % 3
	sprite.speed_scale = randf_range(0.7, 1.0)
