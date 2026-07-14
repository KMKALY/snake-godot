extends Node2D

const GRID_SIZE = Vector2i(20, 15)
const CELL_SIZE = 64

@onready var snake = $Snake
@onready var food = $Food
@onready var ui = $UI
@onready var camera = $Camera2D
@onready var sfx_step = $SfxStep
@onready var sfx_eat = $SfxEat
@onready var sfx_game_over = $SfxGameOver
@onready var music = $Music

var step_high: bool = false

var score: int = 0
var high_score: int = 0
var food_grid_pos: Vector2i = Vector2i.ZERO

func _ready() -> void:
	# Connect signals from Snake
	snake.collided_with_wall.connect(on_game_over)
	snake.collided_with_self.connect(on_game_over)
	snake.stepped.connect(_on_snake_stepped)
	
	# Connect UI signals
	ui.start_button_pressed.connect(start_new_game)
	
	# Initial UI state
	ui.show_main_menu(high_score)

	# Loop the music (WAV doesn't loop by itself)
	music.finished.connect(music.play)

func start_new_game() -> void:
	score = 0
	ui.update_score(score)
	ui.hide_menus()
	snake.reset_snake()
	spawn_food()
	snake.start_game()

func _on_snake_stepped() -> void:
	# Blip retro en cada paso, alternando un semitono como secuenciador
	step_high = not step_high
	sfx_step.pitch_scale = 1.059 if step_high else 1.0
	sfx_step.play()

func on_game_over() -> void:
	snake.stop_game()
	sfx_game_over.play()
	if score > high_score:
		high_score = score
	ui.show_game_over(score, high_score)
	if camera.has_method("shake"):
		camera.shake(0.4, 15.0)

func spawn_food() -> void:
	var valid_positions = []
	for x in range(GRID_SIZE.x):
		for y in range(GRID_SIZE.y):
			var pos = Vector2i(x, y)
			if not pos in snake.body_positions:
				valid_positions.append(pos)
				
	if valid_positions.size() > 0:
		food_grid_pos = valid_positions[randi() % valid_positions.size()]
		# Center food in the cell
		food.position = Vector2(food_grid_pos.x * CELL_SIZE + CELL_SIZE / 2, food_grid_pos.y * CELL_SIZE + CELL_SIZE / 2)
		food.visible = true
	else:
		# Board is full, player wins! (Theoretical max)
		on_game_over()

func _process(_delta: float) -> void:
	if not snake.is_active:
		return
		
	# Check if snake head reached the food
	if snake.body_positions.size() > 0 and snake.body_positions[0] == food_grid_pos:
		snake.grow()
		score += 10
		ui.update_score(score)
		sfx_eat.play()
		spawn_food()
		# Add eating camera shake effect
		if camera.has_method("shake"):
			camera.shake(0.2, 8.0)
