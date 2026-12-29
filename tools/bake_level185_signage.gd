extends SceneTree

## Offline high-resolution typography baker for Level 185 signage & split-flap boards.
## Must run with a real GPU viewport (not --headless):
##   godot --path . --resolution 128x128 --script res://tools/bake_level185_signage.gd
## Uses SystemFont (never copies proprietary .ttf binaries into the repository).
## Outputs only sRGB albedo PNGs; generate_level185_textures.py builds normal/roughness maps.

const SF = preload("res://scripts/level185_splitflap.gd")

var _failures: int = 0
var _mono: Font
var _sans: Font


class BoardCanvas extends Control:
	var draw_cb: Callable

	func _draw() -> void:
		if draw_cb.is_valid():
			draw_cb.call(self)


func _initialize() -> void:
	_run.call_deferred()


func _make_font(names: PackedStringArray, weight: int) -> SystemFont:
	var f := SystemFont.new()
	f.font_names = names
	f.font_weight = weight
	f.antialiasing = TextServer.FONT_ANTIALIASING_GRAY
	f.subpixel_positioning = TextServer.SUBPIXEL_POSITIONING_AUTO
	f.allow_system_fallback = true
	return f


func _render(w: int, h: int, cb: Callable) -> Image:
	var vp := SubViewport.new()
	vp.size = Vector2i(w, h)
	vp.disable_3d = true
	vp.transparent_bg = false
	vp.render_target_clear_mode = SubViewport.CLEAR_MODE_ALWAYS
	vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(vp)

	var c := BoardCanvas.new()
	c.position = Vector2.ZERO
	c.size = Vector2(w, h)
	c.draw_cb = cb
	vp.add_child(c)

	for i in range(5):
		await RenderingServer.frame_post_draw

	var tex := vp.get_texture()
	var img: Image = tex.get_image() if tex != null else null
	if img == null or img.is_empty():
		printerr("Failed to read back SubViewport image (%dx%d)" % [w, h])
		_failures += 1

	root.remove_child(vp)
	vp.free()
	await process_frame

	if img != null:
		img.convert(Image.FORMAT_RGB8)
	return img


func _hash01(a: int, b: int, s: int) -> float:
	var x: int = (a * 374761393 + b * 668265263 + s * 1442695041) & 0x7fffffff
	x = ((x ^ (x >> 13)) * 1274126177) & 0x7fffffff
	x = x ^ (x >> 16)
	return float(x & 0xffff) / 65535.0


func _draw_splitflap_side(is_pos: bool) -> Image:
	var W := 4096
	var H := 2048
	var rows: Array = SF.rows_positive() if is_pos else SF.rows_negative()
	var cal_rows: Array = SF.calibration_rows(is_pos)
	var font: Font = _mono
	var seed_base := 901 if is_pos else 1907

	var cb := func(c: BoardCanvas) -> void:
		c.draw_rect(Rect2(0, 0, W, H), Color(0.025, 0.025, 0.028))
		var cw := float(W) / float(SF.COLS)
		var chh := float(H) / float(SF.ROWS)
		var font_px := 128
		var palette := "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.,#/-"

		for r in range(SF.ROWS):
			var line: String = SF.format_line(rows[r])
			if line.length() < SF.COLS:
				line = line + " ".repeat(SF.COLS - line.length())
			var is_cal: bool = cal_rows.has(r)
			for col in range(SF.COLS):
				var x := float(col) * cw
				var y := float(r) * chh
				var ch := line[col]

				# Deep matte black ABS flaps with subtle per-flap variation (keeps mip averages dark)
				var jitter := 0.88 + 0.24 * _hash01(col, r, seed_base)
				var top_col := Color(0.032 * jitter, 0.032 * jitter, 0.036 * jitter)
				var bot_col := Color(0.024 * jitter, 0.024 * jitter, 0.028 * jitter)

				var repl := _hash01(col, r, seed_base + 31)
				if repl < 0.012:
					top_col = Color(0.05, 0.048, 0.046)
					bot_col = Color(0.04, 0.038, 0.037)

				c.draw_rect(Rect2(x + 0.6, y + 0.8, cw - 1.2, chh * 0.5 - 2.1), top_col)
				c.draw_rect(Rect2(x + 0.6, y + chh * 0.5 + 1.3, cw - 1.2, chh * 0.5 - 2.1), bot_col)

				if is_cal or ch == " ":
					continue

				# Mostly defunct split-flap imperfections: concentrated in destination cells so platform/times stay readable
				var defect_zone := (col >= SF.DEST_C0 and col < SF.DEST_C0 + 22)
				var miss_prob := 0.012 if defect_zone else 0.0015
				var wrong_prob := 0.008 if defect_zone else 0.0008
				var droll := _hash01(col, r, seed_base + 77)
				if droll < miss_prob:
					continue

				var out_ch := ch
				if droll > 1.0 - wrong_prob:
					var idx := int(_hash01(col, r, seed_base + 101) * palette.length()) % palette.length()
					out_ch = palette[idx]

				var base_c := Color(0.94, 0.91, 0.83)
				if col >= SF.PLAT_C0 and col < SF.PLAT_C0 + SF.PLAT_N:
					base_c = Color(0.98, 0.77, 0.24)
				var lum_j := 0.90 + 0.14 * _hash01(col, r, seed_base + 151)
				var col_c := Color(base_c.r * lum_j, base_c.g * lum_j, base_c.b * lum_j)

				# Draw character twice (top & bottom clipped look via thin seam line drawn after) so seam cuts cleanly through glyph
				var pos := Vector2(x, y + chh * 0.84)
				c.draw_string(font, pos, out_ch, HORIZONTAL_ALIGNMENT_CENTER, cw, font_px, col_c)

		# Physical horizontal hinge seams across each cell (drawn over glyphs, as on real split-flap modules)
		for r in range(SF.ROWS):
			var y := float(r) * chh + chh * 0.5
			c.draw_rect(Rect2(0, y - 1.2, W, 2.4), Color(0.01, 0.01, 0.012))
		# Subtle outer frame shadow line
		c.draw_rect(Rect2(0, 0, W, 10), Color(0.01, 0.01, 0.012))
		c.draw_rect(Rect2(0, H - 10, W, 10), Color(0.01, 0.01, 0.012))

	return await _render(W, H, cb)


func _draw_number_sign(label: String, key: String) -> void:
	var W := 1024
	var H := 512
	var font: Font = _sans
	var cb := func(c: BoardCanvas) -> void:
		c.draw_rect(Rect2(0, 0, W, H), Color(0.055, 0.06, 0.07))
		# Enamel plate with dark blue-black border
		c.draw_rect(Rect2(18, 18, W - 36, H - 36), Color(0.88, 0.86, 0.79))
		c.draw_rect(Rect2(34, 34, W - 68, H - 68), Color(0.07, 0.08, 0.10))
		c.draw_rect(Rect2(48, 48, W - 96, H - 96), Color(0.885, 0.865, 0.80))
		var fpx := 330 if label.length() == 1 else 290
		var txt_size: Vector2 = font.get_string_size(label, HORIZONTAL_ALIGNMENT_LEFT, -1, fpx)
		var x := (float(W) - txt_size.x) * 0.5
		var y := float(H) * 0.5 + txt_size.y * 0.34
		c.draw_string(font, Vector2(x, y), label, HORIZONTAL_ALIGNMENT_LEFT, -1, fpx, Color(0.055, 0.06, 0.07))
	var img := await _render(W, H, cb)
	_save(img, "res://assets/textures/l185_sign_num_%s_albedo.png" % key)


func _draw_wayfinding(label: String, key: String) -> void:
	var W := 1024
	var H := 384
	var font: Font = _sans
	var cb := func(c: BoardCanvas) -> void:
		c.draw_rect(Rect2(0, 0, W, H), Color(0.04, 0.05, 0.06))
		# British Rail dark green/navy enamel direction plate with white lettering
		c.draw_rect(Rect2(14, 14, W - 28, H - 28), Color(0.08, 0.17, 0.15))
		c.draw_rect(Rect2(26, 26, W - 52, H - 52), Color(0.07, 0.15, 0.13))
		var fpx := 138 if label.length() <= 8 else 108
		var txt_size: Vector2 = font.get_string_size(label, HORIZONTAL_ALIGNMENT_LEFT, -1, fpx)
		while txt_size.x > float(W - 110):
			fpx -= 4
			txt_size = font.get_string_size(label, HORIZONTAL_ALIGNMENT_LEFT, -1, fpx)
		var x := (float(W) - txt_size.x) * 0.5
		var y := float(H) * 0.5 + txt_size.y * 0.34
		c.draw_string(font, Vector2(x, y), label, HORIZONTAL_ALIGNMENT_LEFT, -1, fpx, Color(0.92, 0.92, 0.88))
	var img := await _render(W, H, cb)
	_save(img, "res://assets/textures/l185_sign_%s_albedo.png" % key)


func _draw_clock_face() -> void:
	var W := 1024
	var H := 1024
	var font: Font = _sans
	var numerals := ["XII", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI"]
	var cb := func(c: BoardCanvas) -> void:
		c.draw_rect(Rect2(0, 0, W, H), Color(0.06, 0.065, 0.07))
		var center := Vector2(W * 0.5, H * 0.5)
		# Draw cream dial as concentric filled circles (smooth antialiasing)
		for r_step in range(490, 0, -1):
			var shade := 0.90 - 0.035 * (1.0 - float(r_step) / 490.0)
			c.draw_circle(center, float(r_step), Color(shade, shade * 0.98, shade * 0.91))
		# Minute track outer ring
		for i in range(360):
			if i % 6 != 0:
				continue
			var ang := float(i) * TAU / 360.0
			var major := (i % 30 == 0)
			var r0 := 424.0 if major else 442.0
			var r1 := 468.0
			var w := 7.0 if major else 3.0
			var dir := Vector2(sin(ang), -cos(ang))
			c.draw_line(center + dir * r0, center + dir * r1, Color(0.07, 0.075, 0.08), w, true)
		for i in range(12):
			var ang := float(i) * TAU / 12.0
			var dir := Vector2(sin(ang), -cos(ang))
			c.draw_line(center + dir * 406, center + dir * 470, Color(0.06, 0.065, 0.07), 9.0, true)
		# Roman numerals, upright
		var fpx := 86
		for i in range(12):
			var ang := float(i) * TAU / 12.0
			var label: String = numerals[i]
			var r_text := 342.0
			var pos_c := center + Vector2(sin(ang), -cos(ang)) * r_text
			var sz: Vector2 = font.get_string_size(label, HORIZONTAL_ALIGNMENT_LEFT, -1, fpx)
			var x := pos_c.x - sz.x * 0.5
			var y := pos_c.y + sz.y * 0.34
			c.draw_string(font, Vector2(x, y), label, HORIZONTAL_ALIGNMENT_LEFT, -1, fpx, Color(0.06, 0.065, 0.07))
		# Center pin hub
		c.draw_circle(center, 20.0, Color(0.05, 0.05, 0.055))
	var img := await _render(W, H, cb)
	_save(img, "res://assets/textures/l185_clock_face_albedo.png")


func _draw_coach_dest(label: String, idx: int) -> void:
	var W := 1024
	var H := 256
	var font: Font = _sans
	var cb := func(c: BoardCanvas) -> void:
		c.draw_rect(Rect2(0, 0, W, H), Color(0.05, 0.05, 0.055))
		c.draw_rect(Rect2(12, 12, W - 24, H - 24), Color(0.86, 0.845, 0.77))
		c.draw_rect(Rect2(26, 26, W - 52, H - 52), Color(0.05, 0.05, 0.06))
		c.draw_rect(Rect2(32, 32, W - 64, H - 64), Color(0.87, 0.85, 0.78))
		var fpx := 126
		var txt_size: Vector2 = font.get_string_size(label, HORIZONTAL_ALIGNMENT_LEFT, -1, fpx)
		while txt_size.x > float(W - 130):
			fpx -= 2
			txt_size = font.get_string_size(label, HORIZONTAL_ALIGNMENT_LEFT, -1, fpx)
		var x := (float(W) - txt_size.x) * 0.5
		var y := float(H) * 0.5 + txt_size.y * 0.34
		c.draw_string(font, Vector2(x, y), label, HORIZONTAL_ALIGNMENT_LEFT, -1, fpx, Color(0.05, 0.05, 0.06))
	var img := await _render(W, H, cb)
	_save(img, "res://assets/textures/l185_coach_dest_%d_albedo.png" % idx)


func _save(img: Image, res_path: String) -> void:
	if img == null or img.is_empty():
		_failures += 1
		return
	var err := img.save_png(res_path)
	if err != OK:
		printerr("Failed saving ", res_path, " err=", err)
		_failures += 1
	else:
		print("Baked ", res_path, " ", img.get_size())


func _run() -> void:
	if RenderingServer.get_rendering_device() == null:
		printerr("Signage baker requires a real GPU RenderingDevice (run without --headless).")
		quit(2)
		return

	_mono = _make_font(PackedStringArray(["Consolas", "Courier New", "monospace"]), 700)
	_sans = _make_font(PackedStringArray(["Arial", "Bahnschrift", "sans-serif"]), 700)

	print("Baking split-flap destination boards (positive & negative)...")
	_save(await _draw_splitflap_side(true), "res://assets/textures/l185_splitflap_pos_albedo.png")
	_save(await _draw_splitflap_side(false), "res://assets/textures/l185_splitflap_neg_albedo.png")

	var num_defs := [
		["1", "p1"], ["2", "p2"], ["3", "p3"], ["4", "p4"],
		["-1", "n1"], ["-2", "n2"], ["-3", "n3"], ["-4", "n4"],
	]
	for d in num_defs:
		await _draw_number_sign(d[0], d[1])

	await _draw_wayfinding("WAY OUT", "way_out")
	await _draw_wayfinding("ENTRANCE", "entrance")
	await _draw_clock_face()

	var dest_names := ["CAMP", "FIELD OF WHEAT", "REDWORLD", "SUBCARRIER", "THE PROGRESSIVE DECAY", "TO BE AT SEA"]
	for i in range(dest_names.size()):
		await _draw_coach_dest(dest_names[i], i)

	print("Level 185 signage bake complete, failures=", _failures)
	quit(1 if _failures > 0 else 0)
