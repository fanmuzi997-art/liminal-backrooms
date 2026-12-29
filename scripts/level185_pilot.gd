extends Node3D

## Runtime controller for Level 185 pilot scene.
## - Extends player camera far plane to 165m for long platform vistas (L0 player.tscn untouched).
## - Updates in-world split-flap header date/time labels from system clock.
## - Rotates 3D analog station clock hands to current system time.

const SF = preload("res://scripts/level185_splitflap.gd")

@export var camera_far: float = 165.0
@export var walk_fov: float = 66.0
@export var initial_pitch_deg: float = 4.5

var _clock_accum: float = 0.0


func _ready() -> void:
	var player := get_node_or_null("Player")
	if player:
		var cam := player.find_child("Camera3D", true, false) as Camera3D
		if cam:
			cam.far = camera_far
			cam.fov = walk_fov
		var pivot := player.get_node_or_null("CameraPivot") as Node3D
		if pivot:
			pivot.rotation_degrees.x = initial_pitch_deg
			player.set("_target_pitch", deg_to_rad(initial_pitch_deg))
			player.set("_current_pitch", deg_to_rad(initial_pitch_deg))
	_refresh_clock_text()


func _process(delta: float) -> void:
	_clock_accum += delta
	var now := Time.get_datetime_dict_from_system()
	_update_clock_hands(now)
	if _clock_accum >= 0.5:
		_clock_accum = 0.0
		_refresh_clock_text(now)


func _refresh_clock_text(now: Dictionary = {}) -> void:
	var d := now if not now.is_empty() else Time.get_datetime_dict_from_system()
	var txt := SF.format_clock_text(d)
	for n in get_tree().get_nodes_in_group("l185_clock_labels"):
		if n is Label3D and (n as Label3D).text != txt:
			(n as Label3D).text = txt


func _update_clock_hands(d: Dictionary) -> void:
	var h := int(d.get("hour", 11)) % 12
	var m := int(d.get("minute", 30))
	var s := int(d.get("second", 0))
	var hour_deg := -30.0 * (float(h) + float(m) / 60.0)
	var min_deg := -6.0 * (float(m) + float(s) / 60.0)
	var sec_deg := -6.0 * float(s)
	for n in get_tree().get_nodes_in_group("l185_hour_hands"):
		(n as Node3D).rotation_degrees.z = hour_deg
	for n in get_tree().get_nodes_in_group("l185_min_hands"):
		(n as Node3D).rotation_degrees.z = min_deg
	for n in get_tree().get_nodes_in_group("l185_sec_hands"):
		(n as Node3D).rotation_degrees.z = sec_deg
