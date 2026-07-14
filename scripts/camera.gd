extends Camera2D

var shake_intensity: float = 0.0
var shake_decay: float = 5.0

var jitter_timer: float = 0.0
var jitter_interval: float = 0.12 # ~8 FPS camera jitter
var current_jitter: Vector2 = Vector2.ZERO

func _ready() -> void:
	randomize()

func shake(intensity: float, decay: float = 5.0) -> void:
	shake_intensity = intensity
	shake_decay = decay

func _process(delta: float) -> void:
	# Update constant subtle camera jitter (simulates a hand-captured tripod camera)
	jitter_timer += delta
	if jitter_timer >= jitter_interval:
		jitter_timer -= jitter_interval
		current_jitter = Vector2(randf_range(-1.5, 1.5), randf_range(-1.5, 1.5))
		
	# Update collision/eat shake
	var shake_offset = Vector2.ZERO
	if shake_intensity > 0.0:
		shake_intensity = move_toward(shake_intensity, 0.0, shake_decay * delta)
		shake_offset = Vector2(
			randf_range(-1.0, 1.0) * shake_intensity * 25.0,
			randf_range(-1.0, 1.0) * shake_intensity * 25.0
		)
		
	# Apply final offset (offset is a built-in property of Camera2D)
	offset = current_jitter + shake_offset
