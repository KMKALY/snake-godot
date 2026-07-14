extends Node2D

signal collided_with_self
signal collided_with_wall
signal ate_food
signal stepped

const SegmentScene = preload("res://scenes/snake_segment.tscn")
const GRID_SIZE = Vector2i(20, 15)
const CELL_SIZE = 64

var body_positions: Array[Vector2i] = []
var direction: Vector2i = Vector2i(1, 0)
var next_direction: Vector2i = Vector2i(1, 0)
var grow_pending: int = 0
var is_active: bool = false

var step_time: float = 0.16 # Low frame rate movement (~6 steps per sec) for stop motion
var time_accum: float = 0.0

# Swipe (celular): un deslizamiento = un cambio de direccion
const SWIPE_MIN_DIST = 40.0
var touch_start: Vector2 = Vector2.ZERO
var swipe_done: bool = false

# Reference to the container of segment instances
@onready var segments_container = $Segments

func _ready() -> void:
	reset_snake()

func reset_snake() -> void:
	# Clear existing segment nodes
	for child in segments_container.get_children():
		child.queue_free()
	
	body_positions.clear()
	# Spawn in the middle of the board
	var start_pos = Vector2i(10, 7)
	body_positions.append(start_pos)
	body_positions.append(start_pos - Vector2i(1, 0))
	body_positions.append(start_pos - Vector2i(2, 0))
	
	direction = Vector2i(1, 0)
	next_direction = Vector2i(1, 0)
	grow_pending = 0
	time_accum = 0.0
	is_active = false
	
	update_visuals()

func start_game() -> void:
	is_active = true

func stop_game() -> void:
	is_active = false

func _process(delta: float) -> void:
	if not is_active:
		return
		
	handle_input()
	
	time_accum += delta
	if time_accum >= step_time:
		time_accum -= step_time
		move_step()

func _unhandled_input(event: InputEvent) -> void:
	if not is_active:
		return
	if event is InputEventScreenTouch:
		if event.pressed:
			touch_start = event.position
			swipe_done = false
	elif event is InputEventScreenDrag and not swipe_done:
		var delta: Vector2 = event.position - touch_start
		if delta.length() < SWIPE_MIN_DIST:
			return
		swipe_done = true
		if abs(delta.x) > abs(delta.y):
			if delta.x > 0 and direction.x != -1:
				next_direction = Vector2i(1, 0)
			elif delta.x < 0 and direction.x != 1:
				next_direction = Vector2i(-1, 0)
		else:
			if delta.y > 0 and direction.y != -1:
				next_direction = Vector2i(0, 1)
			elif delta.y < 0 and direction.y != 1:
				next_direction = Vector2i(0, -1)

func handle_input() -> void:
	# Check keyboard input (Arrows and WASD)
	if (Input.is_action_just_pressed("ui_right") or Input.is_key_pressed(KEY_D) or Input.is_key_pressed(KEY_RIGHT)) and direction.x != -1:
		next_direction = Vector2i(1, 0)
	elif (Input.is_action_just_pressed("ui_left") or Input.is_key_pressed(KEY_A) or Input.is_key_pressed(KEY_LEFT)) and direction.x != 1:
		next_direction = Vector2i(-1, 0)
	elif (Input.is_action_just_pressed("ui_down") or Input.is_key_pressed(KEY_S) or Input.is_key_pressed(KEY_DOWN)) and direction.y != -1:
		next_direction = Vector2i(0, 1)
	elif (Input.is_action_just_pressed("ui_up") or Input.is_key_pressed(KEY_W) or Input.is_key_pressed(KEY_UP)) and direction.y != 1:
		next_direction = Vector2i(0, -1)

func move_step() -> void:
	direction = next_direction
	var current_head = body_positions[0]
	var new_head = current_head + direction
	
	# Wall collision
	if new_head.x < 0 or new_head.x >= GRID_SIZE.x or new_head.y < 0 or new_head.y >= GRID_SIZE.y:
		collided_with_wall.emit()
		return
		
	# Self collision
	# Note: ignore the tail end if it is going to move, but if we are growing,
	# the tail segment remains, so check the entire body.
	var collision_body = body_positions.slice(0, body_positions.size() - (1 if grow_pending == 0 else 0))
	if new_head in collision_body:
		collided_with_self.emit()
		return
		
	# Move logic
	body_positions.insert(0, new_head)

	if grow_pending > 0:
		grow_pending -= 1
	else:
		body_positions.pop_back()

	stepped.emit()
		
	update_visuals()

func grow() -> void:
	grow_pending += 1
	ate_food.emit()

func update_visuals() -> void:
	# Clear old segment visuals
	for child in segments_container.get_children():
		child.queue_free()
		
	for i in range(body_positions.size()):
		var pos = body_positions[i]
		var segment = SegmentScene.instantiate()
		segments_container.add_child(segment)
		
		# Center in grid cell
		var cell_center = Vector2(pos.x * CELL_SIZE + CELL_SIZE / 2.0, pos.y * CELL_SIZE + CELL_SIZE / 2.0)

		# Add subtle wiggle offset to the segment position for stop-motion feel
		var wiggle = Vector2(randf_range(-2.5, 2.5), randf_range(-2.5, 2.5))
		segment.position = cell_center + wiggle

		# Head renders above the body, body above the tail
		segment.z_index = body_positions.size() - i

		# Determine segment type, scale and rotation
		var type = "body"
		var rot_deg = 0.0
		var s_val = 0.35 # Thick body scale by default

		if i == 0:
			type = "head"
			rot_deg = get_rotation_from_dir(direction)
			s_val = 0.38 # Head slightly bigger than the body
		elif i == body_positions.size() - 1:
			type = "tail"
			# Tail points to the segment before it (taper is baked into the sprite)
			var dir_to_prev = body_positions[i-1] - pos
			rot_deg = get_rotation_from_dir(dir_to_prev)
			s_val = 0.35
		else:
			type = "body"
			# Body elements can just have a default or random rotation to look hand-placed
			rot_deg = (pos.x * 37 + pos.y * 59) % 4 * 90.0 # deterministically pseudo-random angle
			s_val = 0.35

		# Rotation/scale jitter: nothing stays perfectly identical between steps,
		# like clay re-placed by hand for every photo
		rot_deg += randf_range(-4.0, 4.0)
		var s_jit = s_val * randf_range(0.96, 1.04)
		segment.scale = Vector2(s_jit, s_jit)
		segment.setup(type, rot_deg)

func get_rotation_from_dir(dir: Vector2i) -> float:
	if dir == Vector2i(1, 0):
		return 0.0
	elif dir == Vector2i(0, 1):
		return 90.0
	elif dir == Vector2i(-1, 0):
		return 180.0
	elif dir == Vector2i(0, -1):
		return 270.0
	return 0.0
