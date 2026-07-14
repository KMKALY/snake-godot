extends CanvasLayer

signal start_button_pressed

const TEX_PAUSE = preload("res://assets/ui/btn_pause.png")
const TEX_PLAY = preload("res://assets/ui/btn_play.png")
const TEX_SOUND_ON = preload("res://assets/ui/btn_sound_on.png")
const TEX_SOUND_OFF = preload("res://assets/ui/btn_sound_off.png")
const TEX_MUSIC_ON = preload("res://assets/ui/btn_music_on.png")
const TEX_MUSIC_OFF = preload("res://assets/ui/btn_music_off.png")

@onready var main_menu = $MainMenu
@onready var game_over_menu = $GameOverMenu
@onready var hud = $HUD
@onready var hud_score_num = $HUD/Row/ScoreNum
@onready var record_num = $MainMenu/RecordRow/RecordNum
@onready var final_score_num = $GameOverMenu/ScoreRow/ScoreNum
@onready var best_score_num = $GameOverMenu/BestRow/BestNum
@onready var pause_panel = $PausePanel
@onready var pause_button = $Buttons/PauseButton
@onready var sound_button = $Buttons/SoundButton
@onready var music_button = $Buttons/MusicButton

var sfx_muted: bool = false
var music_muted: bool = false
var is_paused: bool = false

func _ready() -> void:
	# Connect buttons
	$MainMenu/StartButton.pressed.connect(_on_start_pressed)
	$GameOverMenu/RestartButton.pressed.connect(_on_start_pressed)
	pause_button.pressed.connect(_on_pause_pressed)
	sound_button.pressed.connect(_on_sound_pressed)
	music_button.pressed.connect(_on_music_pressed)

func show_main_menu(high_score: int) -> void:
	_set_paused(false)
	main_menu.visible = true
	game_over_menu.visible = false
	hud.visible = false
	pause_button.visible = false
	record_num.set_value(high_score)

func show_game_over(score: int, high_score: int) -> void:
	_set_paused(false)
	game_over_menu.visible = true
	main_menu.visible = false
	hud.visible = true
	pause_button.visible = false
	final_score_num.set_value(score)
	best_score_num.set_value(high_score)

func hide_menus() -> void:
	main_menu.visible = false
	game_over_menu.visible = false
	hud.visible = true
	pause_button.visible = true

func update_score(score: int) -> void:
	hud_score_num.set_value(score)

func _on_start_pressed() -> void:
	start_button_pressed.emit()

func _on_pause_pressed() -> void:
	_set_paused(not is_paused)

func _set_paused(paused: bool) -> void:
	is_paused = paused
	get_tree().paused = paused
	pause_panel.visible = paused
	pause_button.texture_normal = TEX_PLAY if paused else TEX_PAUSE

func _on_sound_pressed() -> void:
	sfx_muted = not sfx_muted
	AudioServer.set_bus_mute(AudioServer.get_bus_index("SFX"), sfx_muted)
	sound_button.texture_normal = TEX_SOUND_OFF if sfx_muted else TEX_SOUND_ON

func _on_music_pressed() -> void:
	music_muted = not music_muted
	AudioServer.set_bus_mute(AudioServer.get_bus_index("Music"), music_muted)
	music_button.texture_normal = TEX_MUSIC_OFF if music_muted else TEX_MUSIC_ON
