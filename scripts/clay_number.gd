extends HBoxContainer

# Muestra un numero con digitos de plastilina (digit_0..9.png)

const DIGITS: Array[Texture2D] = [
	preload("res://assets/ui/digit_0.png"),
	preload("res://assets/ui/digit_1.png"),
	preload("res://assets/ui/digit_2.png"),
	preload("res://assets/ui/digit_3.png"),
	preload("res://assets/ui/digit_4.png"),
	preload("res://assets/ui/digit_5.png"),
	preload("res://assets/ui/digit_6.png"),
	preload("res://assets/ui/digit_7.png"),
	preload("res://assets/ui/digit_8.png"),
	preload("res://assets/ui/digit_9.png"),
]

@export var digit_height: float = 32.0

func set_value(n: int) -> void:
	for child in get_children():
		child.queue_free()
	var s := str(maxi(n, 0))
	for i in s.length():
		var tr := TextureRect.new()
		tr.texture = DIGITS[s.unicode_at(i) - 48]
		tr.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		tr.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		tr.mouse_filter = Control.MOUSE_FILTER_IGNORE
		var aspect := tr.texture.get_width() / float(tr.texture.get_height())
		tr.custom_minimum_size = Vector2(digit_height * aspect, digit_height)
		add_child(tr)
