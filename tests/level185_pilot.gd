extends SceneTree

## Level 185 pilot GPU render regression + real-physics first-person traversal suite.
## Run on Windows with D3D12 and a real viewport:
##   godot --path . --resolution 1280x720 --script res://tests/level185_pilot.gd
## Returns 0 on full pass, 1 on any failure/engine error, 2 if D3D12 real viewport unavailable.

class ErrorMonitor extends Logger:
	var failed := false
	var messages: Array[String] = []

	func _log_error(_function: String, _file: String, _line: int, _code: String,
			rationale: String, _editor_notify: bool, error_type: int,
			_script_backtraces: Array[ScriptBacktrace]) -> void:
		if error_type != ERROR_TYPE_WARNING:
			failed = true
			messages.append(rationale)


var _failures: Array[String] = []
var _passes: int = 0


func _initialize() -> void:
	_run.call_deferred()


func _check(cond: bool, label: String, detail: String = "") -> void:
	if cond:
		_passes += 1
		print("PASS: ", label, (" (" + detail + ")") if detail != "" else "")
	else:
		_failures.append(label + (" [" + detail + "]" if detail != "" else ""))
		printerr("FAIL: ", label, " ", detail)


func _release_inputs() -> void:
	for a in ["move_forward", "move_back", "move_left", "move_right", "walk_fast"]:
		Input.action_release(a)


func _physics_ticks(n: int) -> void:
	for i in range(n):
		await physics_frame


func _is_black(frame: Image) -> bool:
	frame.convert(Image.FORMAT_RGB8)
	var rgb := frame.get_data()
	return rgb.count(0) == rgb.size()


func _teleport(player: CharacterBody3D, pos: Vector3, yaw_deg: float = 0.0) -> void:
	_release_inputs()
	player.velocity = Vector3.ZERO
	player.global_position = pos
	var yr := deg_to_rad(yaw_deg)
	player.rotation = Vector3(0.0, yr, 0.0)
	player.set("_target_yaw", yr)
	player.set("_current_yaw", yr)
	player.set("_target_pitch", 0.0)
	player.set("_current_pitch", 0.0)
	await _physics_ticks(20)


func _walk_to(player: CharacterBody3D, target: Vector3, tol: float = 0.20, max_frames: int = 480) -> Dictionary:
	Input.action_press("move_forward")
	var best_d := 1e9
	var stale_frames := 0
	var f := 0
	while f < max_frames:
		var d := target - player.global_position
		var flat := Vector2(d.x, d.z)
		var dist := flat.length()
		if dist < tol:
			_release_inputs()
			await _physics_ticks(12)
			return {"ok": true, "frames": f, "pos": player.global_position}
		if dist < best_d - 0.04:
			best_d = dist
			stale_frames = 0
		else:
			stale_frames += 1
		if stale_frames > 80:
			_release_inputs()
			await _physics_ticks(6)
			return {"ok": false, "reason": "stuck", "pos": player.global_position, "frames": f}
		var yaw := atan2(-flat.x, -flat.y)
		player.set("_target_yaw", yaw)
		player.set("_current_yaw", yaw)
		player.rotation.y = yaw
		await physics_frame
		f += 1
	_release_inputs()
	await _physics_ticks(8)
	return {"ok": false, "reason": "timeout", "pos": player.global_position, "frames": f}


func _run() -> void:
	if RenderingServer.get_rendering_device() == null or RenderingServer.get_current_rendering_driver_name() != "d3d12":
		printerr("Level 185 test requires Windows D3D12 and a real viewport.")
		quit(2)
		return

	var monitor := ErrorMonitor.new()
	OS.add_logger(monitor)

	var packed: PackedScene = load("res://scenes/main/level185_pilot.tscn")
	_check(packed != null, "level185_pilot.tscn loads cleanly")
	if packed == null:
		OS.remove_logger(monitor)
		quit(1)
		return

	var scene: Node3D = packed.instantiate() as Node3D
	root.add_child(scene)
	var player := scene.get_node("Player") as CharacterBody3D
	var cam := player.get_node("CameraPivot/Camera3D") as Camera3D
	# Keep player's real script active so physics and controls are genuinely exercised.
	for i in range(30):
		await RenderingServer.frame_post_draw

	# Camera far plane extended on L185 instance only; player.tscn shared resource untouched
	_check(cam.far >= 160.0, "Level 185 player camera far plane extended (>=160m)", "far=%.1f" % cam.far)
	_check(ProjectSettings.get_setting("application/run/main_scene") == "res://scenes/main/level185_pilot.tscn",
		   "Default project main_scene is Level 185 pilot")

	# ------------------------------------------------------------------
	# PART A: D3D12 multi-viewpoint black-frame & engine error sweep
	# ------------------------------------------------------------------
	# Open floor viewpoints away from walls/benches; player physics active & idle.
	var sweep_views := [
		[Vector3(-2.85, 0.05, 15.4), 0.0, 4.0],     # spawn concourse view
		[Vector3(-2.85, 0.05, 15.4), 170.0, 22.0],  # turn around to south lunette windows & clock
		[Vector3(-3.6, 0.05, -4.0), -12.0, 38.0],   # platform 1 looking up at skylight vault
		[Vector3(-2.6, 0.05, -14.0), -95.0, 6.0],   # facing east through open central arcade arch z~0? look along arches
		[Vector3(2.85, 0.05, -20.0), 15.0, -18.0],  # platform -1 looking down & tracks
		[Vector3(-6.9, 0.275, -16.0), 0.0, 2.0],    # inside enterable coach aisle (floor +0.225)
		[Vector3(11.5, 0.05, 13.5), -35.0, 12.0],   # negative platform HST view
		[Vector3(-25.6, 0.05, -98.0), 25.0, 18.0],  # far outer platform looking at long hall
	]
	var sweep_frames := 0
	var black_fail := false
	for sv in sweep_views:
		_release_inputs()
		player.velocity = Vector3.ZERO
		player.global_position = sv[0]
		var base_yaw: float = float(sv[1])
		var base_pitch: float = float(sv[2])
		for k in range(42):
			var yaw := base_yaw + float(k) * 8.5
			var pitch := base_pitch + sin(float(k) * 0.35) * 24.0
			player.rotation.y = deg_to_rad(yaw)
			player.set("_target_yaw", deg_to_rad(yaw))
			player.set("_current_yaw", deg_to_rad(yaw))
			player.set("_target_pitch", deg_to_rad(pitch))
			player.set("_current_pitch", deg_to_rad(pitch))
			player.set("velocity", Vector3(0.0, player.velocity.y, 0.0))
			await RenderingServer.frame_post_draw
			sweep_frames += 1
			var img := root.get_texture().get_image()
			if img == null or img.is_empty() or _is_black(img):
				black_fail = true
				printerr("Render failure at view ", sv, " subframe ", k)
				break
		if black_fail:
			break

	_check(not black_fail and not monitor.failed, "D3D12 multi-angle render sweep has zero black frames & zero engine errors",
		   "frames=%d" % sweep_frames)
	if monitor.failed:
		for m in monitor.messages.slice(0, 5):
			printerr("Engine error captured: ", m)

	# ------------------------------------------------------------------
	# PART B: Real-physics first-person traversal with controller active
	# ------------------------------------------------------------------
	# 1. Spawn settles on concourse platform deck at Y ~= 0
	await _teleport(player, Vector3(-2.85, 0.05, 15.4), 4.0)
	await _physics_ticks(40)
	_check(absf(player.global_position.y) < 0.06 and absf(player.velocity.y) < 0.4,
		   "Spawn settles grounded on concourse Y=0", "y=%.3f" % player.global_position.y)

	# 2. Walk straight along Platform 1 clear lane (X = -4.0, avoiding centre benches at X = -2.85)
	await _teleport(player, Vector3(-2.85, 0.05, 14.5), 0.0)
	var r_lane0 := await _walk_to(player, Vector3(-4.0, 0.0, 12.0), 0.25)
	var r_lane1 := await _walk_to(player, Vector3(-4.0, 0.0, -8.0), 0.25, 1600)
	_check(r_lane0["ok"] and r_lane1["ok"] and absf(player.global_position.y) < 0.06,
		   "Walks 20m+ north along Platform 1 without obstruction",
		   "end=%s ok=%s/%s" % [str(player.global_position), str(r_lane0["ok"]), str(r_lane1["ok"])])

	# 3. Traverse open central brick arch at z = 0 from Platform 1 to Platform -1 on flat floor
	await _teleport(player, Vector3(-3.4, 0.05, 0.0), 0.0)
	var r_arch_a := await _walk_to(player, Vector3(-1.2, 0.0, 0.0), 0.16)
	var r_arch_b := await _walk_to(player, Vector3(2.9, 0.0, 0.0), 0.20)
	_check(r_arch_a["ok"] and r_arch_b["ok"] and player.global_position.x > 2.3 and absf(player.global_position.y) < 0.06,
		   "Walks through open brick arcade arch (z=0) from Platform 1 to Platform -1",
		   "end=%s" % str(player.global_position))

	# 4a. Bricked-up arch at z = -24 blocks passage
	await _teleport(player, Vector3(-2.2, 0.05, -24.0), 0.0)
	await _walk_to(player, Vector3(2.5, 0.0, -24.0), 0.2, 120)
	_check(player.global_position.x < -0.5, "Bricked-up arch (z=-24) physically blocks crossing",
		   "x=%.3f" % player.global_position.x)

	# 4b. Closed door arch at z = -60 blocks passage
	await _teleport(player, Vector3(-2.2, 0.05, -60.0), 0.0)
	await _walk_to(player, Vector3(2.5, 0.0, -60.0), 0.2, 120)
	_check(player.global_position.x < -0.5, "Closed-door arch (z=-60) physically blocks crossing",
		   "x=%.3f" % player.global_position.x)

	# 4c. Locked locomotive body / cab cannot be entered (Deltic cab on Track X=-6.9, cab near z~0)
	await _teleport(player, Vector3(-4.6, 0.05, -1.0), 0.0)
	await _walk_to(player, Vector3(-6.9, 0.0, -1.0), 0.15, 150)
	_check(player.global_position.x > -5.6, "Locomotive cab is locked (solid collision prevents entry)",
		   "x=%.3f" % player.global_position.x)

	# 5. Board Consist A Coach 1 from Platform 1 through open side door at z = -12.80
	# Coach 1 centre z = -23.20, door z_local +10.4 -> world z = -12.80. Track X = -6.9.
	await _teleport(player, Vector3(-4.65, 0.05, -12.80), 0.0)
	var r_door_in := await _walk_to(player, Vector3(-6.18, 0.225, -12.80), 0.13, 360)
	_check(r_door_in["ok"] and absf(player.global_position.y - 0.225) < 0.07,
		   "Boards enterable Coach 1 via threshold ramp to cabin floor (Y~=+0.225m)",
		   "pos=%s" % str(player.global_position))

	# Walk to central aisle and down coach through gangway into Coach 2 (centre z = -46.50)
	var r_aisle0 := await _walk_to(player, Vector3(-6.9, 0.225, -15.5), 0.16, 500)
	var r_aisle1 := await _walk_to(player, Vector3(-6.9, 0.225, -31.0), 0.18, 1050)
	var r_gang := await _walk_to(player, Vector3(-6.9, 0.225, -39.5), 0.20, 900)
	_check(r_aisle0["ok"] and r_aisle1["ok"] and r_gang["ok"] and player.global_position.z < -37.5 and absf(player.global_position.y - 0.225) < 0.08,
		   "Walks down Coach 1 aisle and crosses gangway into Coach 2",
		   "end=%s legs=%s/%s/%s" % [str(player.global_position), str(r_aisle0["ok"]), str(r_aisle1["ok"]), str(r_gang["ok"])])

	# Exit Coach 2 through front door on -X side onto Platform 2.
	# Coach 2 centre z = -46.50, front door z_local +10.4 -> world z = -36.10. Platform 2 face X = -8.70.
	var r_exit_align := await _walk_to(player, Vector3(-7.58, 0.225, -36.10), 0.14, 360)
	var r_exit_out := await _walk_to(player, Vector3(-9.6, 0.0, -36.10), 0.22, 360)
	_check(r_exit_align["ok"] and r_exit_out["ok"] and player.global_position.x < -9.0 and absf(player.global_position.y) < 0.07,
		   "Exits Coach 2 through opposite open door down ramp onto Platform 2",
		   "end=%s align=%s out=%s" % [str(player.global_position), str(r_exit_align["ok"]), str(r_exit_out["ok"])])

	# 6. Track drop and barrow ramp recovery loop on empty Track X = -23.1
	# Descend Ramp 1 from Platform 4 face (-24.9, y=0) to track floor (y=-1.06) around z = -104
	await _teleport(player, Vector3(-25.6, 0.05, -104.0), 0.0)
	var r_down := await _walk_to(player, Vector3(-22.0, -1.06, -104.0), 0.25, 480)
	_check(r_down["ok"] and absf(player.global_position.y - (-1.06)) < 0.08,
		   "Walks down barrow ramp from Platform 4 onto track level (Y~=-1.06m)",
		   "pos=%s" % str(player.global_position))

	# Walk along clear track floor to Ramp 2 bottom approach (-23.8, z = -110) then climb to Platform 3 (-20.6)
	var r_track_walk := await _walk_to(player, Vector3(-23.8, -1.06, -110.0), 0.20, 480)
	var r_up := await _walk_to(player, Vector3(-20.6, 0.0, -110.0), 0.22, 480)
	_check(r_track_walk["ok"] and r_up["ok"] and player.global_position.x > -21.2 and absf(player.global_position.y) < 0.07,
		   "Climbs barrow ramp from track level back onto Platform 3 (full recovery loop)",
		   "end=%s walk=%s up=%s" % [str(player.global_position), str(r_track_walk["ok"]), str(r_up["ok"])])

	# 7. Boundary check: closed main entrance doors & north barrier prevent leaving pilot (no cross-level change)
	await _teleport(player, Vector3(0.0, 0.05, 15.0), 180.0)
	await _walk_to(player, Vector3(0.0, 0.0, 21.0), 0.2, 150)
	_check(player.global_position.z < 18.2 and is_instance_valid(scene) and scene.get_parent() == root,
		   "South main entrance doors block exit (no cross-level transition)", "z=%.3f" % player.global_position.z)
	var l0_worlds := 0
	for n in root.find_children("*", "Node3D", true, false):
		var s: Script = (n as Node).get_script() as Script
		if s != null and s.resource_path.ends_with("level0_world.gd"):
			l0_worlds += 1
	_check(l0_worlds == 0, "No Level 0 streaming world co-loaded alongside Level 185 pilot")

	# Clean shutdown: release inputs, remove scene and free before quitting so no leaked RIDs/ObjectDB.
	_release_inputs()
	root.remove_child(scene)
	scene.queue_free()
	for i in range(4):
		await process_frame
	OS.remove_logger(monitor)

	_check(not monitor.failed, "Zero non-warning engine errors across all GPU & physics tests",
		   "engine_error_count=%d" % monitor.messages.size())
	if monitor.failed:
		for m in monitor.messages.slice(0, 8):
			printerr("Engine error: ", m)

	print("=== Level 185 pilot test summary: passes=%d failures=%d ===" % [_passes, _failures.size()])
	quit(0 if _failures.is_empty() else 1)
