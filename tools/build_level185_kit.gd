extends SceneTree

## Builds self-contained Level 185 prefabs into res://scenes/level185/modules/mod_l185_*.tscn
## Run AFTER assets imported & mat_l185_*.tres built:
##   godot --headless --path . --script res://tools/build_level185_kit.gd

const SF = preload("res://scripts/level185_splitflap.gd")

const OUT_DIR := "res://scenes/level185/modules"
var _manifest: Dictionary = {}
var _mono_font: Font
var _total_unbound: int = 0


func _init() -> void:
	DirAccess.make_dir_recursive_absolute(OUT_DIR)
	var raw := FileAccess.get_file_as_string("res://tools/level185_kit_manifest.json")
	_manifest = JSON.parse_string(raw)
	assert(_manifest != null and not _manifest.is_empty(), "Failed to parse level185_kit_manifest.json")

	var sf := SystemFont.new()
	sf.font_names = PackedStringArray(["Consolas", "Courier New", "monospace"])
	sf.font_weight = 700
	_mono_font = sf

	_build_all()
	print("Level 185 prefabs built. total_unbound_surfaces=", _total_unbound)
	quit(0 if _total_unbound == 0 else 1)



func _bind_and_audit(node: Node) -> void:
	# Read-only audit: glb_post_import binds authoritative res://materials/*.tres onto imported meshes.
	# Never mutates GLB child surface overrides here (keeps prefabs clean PackedScene instances).
	if node is MeshInstance3D:
		var mi := node as MeshInstance3D
		if mi.mesh:
			for s in range(mi.mesh.get_surface_count()):
				var m: Material = mi.mesh.surface_get_material(s)
				if m == null or not m.resource_path.begins_with("res://materials/"):
					_total_unbound += 1
	for ch in node.get_children():
		_bind_and_audit(ch)


func _inst_glb(stem: String, node_name: String = "") -> Node3D:
	var ps: PackedScene = load("res://assets/models/%s.glb" % stem)
	assert(ps != null, "Missing GLB: " + stem)
	var n := ps.instantiate() as Node3D
	n.name = node_name if node_name != "" else stem
	_bind_and_audit(n)
	return n



func _add_box(body: StaticBody3D, center: Vector3, size: Vector3, name_str: String = "BoxCol") -> void:
	var cs := CollisionShape3D.new()
	cs.name = name_str
	var bs := BoxShape3D.new()
	bs.size = size
	cs.shape = bs
	cs.position = center
	body.add_child(cs)


func _add_ramp_wedge(body: StaticBody3D, s: float, dz: float) -> void:
	# Ramp spans x_local [s*1.26 .. s*1.80] and meets Floor box edge (x=+-1.26, y=1.14) with ZERO overlap.
	var x_in := s * 1.26
	var x_out := s * 1.80
	var y_in := 1.14
	var y_out := 0.915
	var yb := 0.84
	var z0 := dz - 0.53
	var z1 := dz + 0.53
	var pts := PackedVector3Array([
		Vector3(x_in, y_in, z0), Vector3(x_out, y_out, z0),
		Vector3(x_out, y_out, z1), Vector3(x_in, y_in, z1),
		Vector3(x_in, yb, z0), Vector3(x_out, yb, z0),
		Vector3(x_out, yb, z1), Vector3(x_in, yb, z1),
	])
	var cs := CollisionShape3D.new()
	cs.name = "DoorThresholdRamp"
	var sh := ConvexPolygonShape3D.new()
	sh.points = pts
	cs.shape = sh
	body.add_child(cs)


func _set_owner_recursive(node: Node, owner_root: Node) -> void:
	for child in node.get_children():
		child.owner = owner_root
		if child.scene_file_path.is_empty():
			_set_owner_recursive(child, owner_root)


func _save(root: Node3D, file_stem: String) -> void:
	root.name = file_stem
	_set_owner_recursive(root, root)
	var ps := PackedScene.new()
	var err := ps.pack(root)
	assert(err == OK, "Pack failed for " + file_stem)
	var se := ResourceSaver.save(ps, "%s/%s.tscn" % [OUT_DIR, file_stem])
	assert(se == OK, "Save failed for " + file_stem)
	root.free()
	print("  packed ", file_stem)


func _make_label(txt: String, pos: Vector3, col: Color, pixel_size: float = 0.00185) -> Label3D:
	var l := Label3D.new()
	l.text = txt
	l.font = _mono_font
	l.font_size = 64
	l.pixel_size = pixel_size
	l.modulate = col
	l.outline_size = 0
	l.shaded = false
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	l.position = pos
	return l


func _quad_mesh_node(size: Vector2, mat: Material, pos: Vector3, rot_y_deg: float = 0.0) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var qm := QuadMesh.new()
	qm.size = size
	mi.mesh = qm
	mi.material_override = mat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.position = pos
	mi.rotation_degrees = Vector3(0, rot_y_deg, 0)
	return mi


func _build_simple_glb(stem: String, glb_stem: String, box_colliders: Array = [], force_no_shadow: bool = false) -> void:
	var root := Node3D.new()
	root.add_child(_inst_glb(glb_stem, "Model"))
	if force_no_shadow:
		for mi in root.find_children("*", "MeshInstance3D", true, false):
			(mi as MeshInstance3D).cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			(mi as MeshInstance3D).gi_mode = GeometryInstance3D.GI_MODE_DISABLED
	if not box_colliders.is_empty():
		var body := StaticBody3D.new()
		body.name = "StaticBody3D"
		root.add_child(body)
		for b in box_colliders:
			_add_box(body, b[0], b[1])
	_save(root, stem)


func _build_all() -> void:
	# Roof structure
	_build_simple_glb("mod_l185_arch_rib_primary", "l185_arch_rib_primary")
	_build_simple_glb("mod_l185_arch_rib_secondary", "l185_arch_rib_secondary")
	_build_simple_glb("mod_l185_roof_glass", "l185_roof_glass_skin", [], true)
	_build_simple_glb("mod_l185_roof_slate", "l185_roof_slate_skin")
	_build_simple_glb("mod_l185_roof_bars", "l185_roof_glazing_bars")

	# Outer wall bay: local inner face x=0, thickness to -0.8. Collider covers pilasters up to x=+0.24
	_build_simple_glb("mod_l185_outer_wall_bay", "l185_outer_wall_bay", [
		[Vector3(-0.28, 2.35, 0.0), Vector3(1.04, 7.30, 12.0)],
	])

	# Central arcade bays: opening width 5.0m (z in [-2.5, 2.5]), piers on both sides, lintel above y=4.4
	for kind in ["open", "bricked", "door"]:
		var cols: Array = [
			[Vector3(0.0, 2.75, -4.25), Vector3(1.44, 6.5, 3.5)],
			[Vector3(0.0, 2.75, 4.25), Vector3(1.44, 6.5, 3.5)],
			[Vector3(0.0, 5.2, 0.0), Vector3(1.44, 1.6, 5.0)],  # y 4.4..6.0 lintel
		]
		if kind != "open":
			cols.append([Vector3(0.0, 2.1, 0.0), Vector3(1.44, 4.6, 5.0)])  # y -0.2..4.4 block
		_build_simple_glb("mod_l185_arcade_" + kind, "l185_arcade_bay_" + kind, cols)

	# End screens (local pivot at inner face)
	_build_simple_glb("mod_l185_terminus_screen", "l185_terminus_screen", [
		[Vector3(0.0, 8.0, 0.42), Vector3(61.0, 18.4, 0.24)],
	])
	_build_simple_glb("mod_l185_north_screen", "l185_north_screen", [
		[Vector3(0.0, 8.0, -0.15), Vector3(61.0, 18.4, 0.30)],
	])

	# Platforms & tracks
	_build_simple_glb("mod_l185_platform_strip", "l185_platform_strip", [
		[Vector3(0.0, -0.675, -63.0), Vector3(4.5, 1.35, 126.0)],
	])
	_build_simple_glb("mod_l185_track_corridor", "l185_track_corridor", [
		[Vector3(0.0, -1.26, -63.0), Vector3(3.6, 0.40, 126.0)],
	])
	_build_simple_glb("mod_l185_buffer_stop", "l185_buffer_stop", [
		[Vector3(0.0, 0.60, 0.05), Vector3(2.32, 1.30, 0.90)],
	])
	_build_simple_glb("mod_l185_platform_bench", "l185_platform_bench", [
		[Vector3(0.0, 0.45, -0.03), Vector3(2.20, 0.90, 0.62)],
	])
	_build_simple_glb("mod_l185_end_railing", "l185_end_railing", [
		[Vector3(0.0, 0.55, 0.0), Vector3(2.40, 1.10, 0.12)],
	])

	# Split-flap destination boards (pos & neg GLBs with pre-bound textures + owned Label3D headers)
	_build_splitflap_prefab("mod_l185_splitflap_pos", "l185_splitflap_board_pos")
	_build_splitflap_prefab("mod_l185_splitflap_neg", "l185_splitflap_board_neg")

	# Platform number sign prefabs per label (owned overlay quads pack reliably)
	var sign_keys := {
		"p1": "1", "p2": "2", "p3": "3", "p4": "4",
		"n1": "-1", "n2": "-2", "n3": "-3", "n4": "-4",
	}
	for k in sign_keys.keys():
		_build_sign_prefab("mod_l185_sign_" + k, "res://materials/mat_l185_sign_%s.tres" % k)
	_build_wall_sign_prefab("mod_l185_way_out_sign", "res://materials/mat_l185_sign_way_out.tres")
	_build_wall_sign_prefab("mod_l185_entrance_sign", "res://materials/mat_l185_sign_entrance.tres")

	# Station clock with 3 rotating hands
	_build_clock_prefab()

	# Bogies (visual)
	_build_simple_glb("mod_l185_bogie_2axle", "l185_bogie_2axle")
	_build_simple_glb("mod_l185_bogie_3axle", "l185_bogie_3axle")

	# Locomotives / power cars with bogies and locked cab collision
	_build_loco_prefab("mod_l185_deltic_power", "l185_deltic_body", _manifest["deltic"])
	_build_loco_prefab("mod_l185_hst_power", "l185_hst_power_body", _manifest["hst"])

	# Coaches (interior enterable vs exterior shell)
	_build_coach_prefab("mod_l185_mk1_coach_full", "l185_mk1_coach_full", true, 0)
	_build_coach_prefab("mod_l185_mk1_coach_ext", "l185_mk1_coach_ext", false, 1)
	_build_coach_prefab("mod_l185_mk3_coach_full", "l185_mk3_coach_full", true, 2)
	_build_coach_prefab("mod_l185_mk3_coach_ext", "l185_mk3_coach_ext", false, 3)


func _build_splitflap_prefab(stem: String, glb_stem: String) -> void:
	var root := Node3D.new()
	root.add_child(_inst_glb(glb_stem, "BoardModel"))
	root.scale = Vector3.ONE * 1.3
	var yel := Color(0.96, 0.78, 0.28)
	var ivory := Color(0.93, 0.90, 0.82)
	var w_g := 4.608
	var cw := w_g / float(SF.COLS)
	var plat_x := -w_g * 0.5 + (float(SF.PLAT_C0) + float(SF.PLAT_N) * 0.5) * cw
	var arr_x := -w_g * 0.5 + (float(SF.ARR_C0) + float(SF.ARR_N) * 0.5) * cw
	var dest_x := -w_g * 0.5 + (float(SF.DEST_C0) + float(SF.DEST_N) * 0.5) * cw
	var dep_x := -w_g * 0.5 + (float(SF.DEP_C0) + float(SF.DEP_N) * 0.5) * cw
	var ld_plat := _make_label("PLAT", Vector3(plat_x + 0.45 * cw, 1.305, 0.165), yel, 0.0029)
	root.add_child(ld_plat)
	root.add_child(_make_label("ARR.", Vector3(arr_x, 1.305, 0.165), yel, 0.0029))
	var dest_left_x := -w_g * 0.5 + float(SF.DEST_C0) * cw
	var ld_dest := _make_label("DESTINATION", Vector3(dest_left_x + 0.04, 1.305, 0.165), yel, 0.0029)
	ld_dest.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
	root.add_child(ld_dest)
	root.add_child(_make_label("DEP.", Vector3(dep_x, 1.305, 0.165), yel, 0.0029))
	var clk := _make_label(SF.format_clock_text(Time.get_datetime_dict_from_system()), Vector3(0.0, 1.625, 0.165), ivory, 0.0026)
	clk.name = "ClockLabel"
	clk.add_to_group("l185_clock_labels", true)
	root.add_child(clk)
	_save(root, stem)


func _build_sign_prefab(stem: String, mat_path: String) -> void:
	var root := Node3D.new()
	root.add_child(_inst_glb("l185_platform_sign", "FrameModel"))
	var m: Material = load(mat_path)
	assert(m != null, "Missing sign material " + mat_path)
	# Owned overlay faces on prefab root (pack reliably; cover default GLB face cleanly)
	var f1 := _quad_mesh_node(Vector2(0.965, 0.482), m, Vector3(0, 0, 0.0285), 0.0)
	f1.name = "SignFaceFront"
	root.add_child(f1)
	var f2 := _quad_mesh_node(Vector2(0.965, 0.482), m, Vector3(0, 0, -0.0285), 180.0)
	f2.name = "SignFaceBack"
	root.add_child(f2)
	_save(root, stem)


func _build_wall_sign_prefab(stem: String, mat_path: String) -> void:
	var root := Node3D.new()
	root.add_child(_inst_glb("l185_wall_sign", "FrameModel"))
	var m: Material = load(mat_path)
	assert(m != null, "Missing wall sign material " + mat_path)
	var f1 := _quad_mesh_node(Vector2(1.20, 0.45), m, Vector3(0, 0, 0.0035), 0.0)
	f1.name = "SignFaceFront"
	root.add_child(f1)
	_save(root, stem)


func _build_clock_prefab() -> void:
	var root := Node3D.new()
	root.name = "mod_l185_station_clock"
	root.add_child(_inst_glb("l185_station_clock", "ClockModel"))

	var hand_mat: Material = load("res://materials/mat_l185_clock_hand.tres")
	var sec_mat: Material = load("res://materials/mat_l185_buffer_red.tres")
	var defs := [
		["HourHand", Vector3(0, 0, 0.114), Vector3(0.055, 0.40, 0.012), 0.13, hand_mat, "l185_hour_hands"],
		["MinuteHand", Vector3(0, 0, 0.119), Vector3(0.040, 0.58, 0.012), 0.20, hand_mat, "l185_min_hands"],
		["SecondHand", Vector3(0, 0, 0.124), Vector3(0.013, 0.62, 0.008), 0.20, sec_mat, "l185_sec_hands"],
	]
	for d in defs:
		var pivot := Node3D.new()
		pivot.name = d[0]
		pivot.position = d[1]
		pivot.add_to_group(d[5], true)
		var mi := MeshInstance3D.new()
		var bm := BoxMesh.new()
		bm.size = d[2]
		mi.mesh = bm
		mi.material_override = d[4]
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		mi.position = Vector3(0, float(d[3]), 0)
		pivot.add_child(mi)
		root.add_child(pivot)

	# Centre pin hub
	var hub := MeshInstance3D.new()
	var cm := CylinderMesh.new()
	cm.top_radius = 0.035
	cm.bottom_radius = 0.035
	cm.height = 0.025
	cm.radial_segments = 16
	hub.mesh = cm
	hub.material_override = hand_mat
	hub.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	hub.position = Vector3(0, 0, 0.13)
	hub.rotation_degrees = Vector3(90, 0, 0)
	root.add_child(hub)

	_save(root, "mod_l185_station_clock")


func _build_loco_prefab(stem: String, body_glb: String, info: Dictionary) -> void:
	var root := Node3D.new()
	root.name = stem
	root.add_child(_inst_glb(body_glb, "LocoBody"))
	var L: float = info["L"]
	for bz in info["bogie_z_local"]:
		var bglb := "l185_bogie_3axle" if str(info["bogie_scene"]).contains("3axle") else "l185_bogie_2axle"
		var b := _inst_glb(bglb, "Bogie")
		b.position = Vector3(0.0, 0.0, float(bz))
		root.add_child(b)

	var body := StaticBody3D.new()
	body.name = "LocoCollider"
	root.add_child(body)
	# Locked cab & solid outer body envelope (y above rail 0.875..3.825)
	_add_box(body, Vector3(0.0, 2.35, 0.0), Vector3(2.72, 2.95, L))
	_save(root, stem)


func _build_coach_prefab(stem: String, glb_stem: String, enterable: bool, cdest_idx: int) -> void:
	var info: Dictionary = _manifest["coach"]
	var L: float = float(info["L"])
	var root := Node3D.new()
	root.name = stem
	root.add_child(_inst_glb(glb_stem, "CoachBody"))
	for bz in info["bogie_z_local"]:
		var b := _inst_glb("l185_bogie_2axle", "Bogie")
		b.position = Vector3(0.0, 0.0, float(bz))
		root.add_child(b)

	# Coach destination plate face overlay owned by prefab root (packs reliably)
	var cm: Material = load("res://materials/mat_l185_cdest_%d.tres" % cdest_idx)
	for sgn in [-1.0, 1.0]:
		var px: float = float(sgn) * (float(info["half_w"]) + 0.030)
		var ry := 90.0 if sgn > 0.0 else -90.0
		var plate := _quad_mesh_node(Vector2(1.36, 0.30), cm, Vector3(px, 2.24, 9.12), ry)
		plate.name = "DestPlateOverlay"
		root.add_child(plate)

	var body := StaticBody3D.new()
	body.name = "CoachCollider"
	root.add_child(body)

	if not enterable:
		_add_box(body, Vector3(0.0, 2.35, 0.0), Vector3(2.72, 2.95, L))
	else:
		# Floor slab x_local in [-1.26, +1.26], including half-gap bridge on both ends (top y_local = 1.14 exact)
		_add_box(body, Vector3(0.0, 0.99, 0.0), Vector3(2.52, 0.30, L + 0.50), "Floor")
		# Side wall segments between door holes
		var dz: Array = info["door_z_local"]
		var dw := float(info["door_w"])
		var d0 := float(dz[0])
		var d1 := float(dz[1])
		var z_intervals := [
			[-L * 0.5, d0 - dw * 0.5],
			[d0 + dw * 0.5, d1 - dw * 0.5],
			[d1 + dw * 0.5, L * 0.5],
		]
		for sgn in [-1.0, 1.0]:
			for iv in z_intervals:
				var za: float = iv[0]
				var zb: float = iv[1]
				var zl := zb - za
				if zl < 0.01:
					continue
				_add_box(body, Vector3(sgn * 1.33, 2.27, (za + zb) * 0.5), Vector3(0.12, 2.26, zl), "SideWall")
		# End walls leaving central 0.96m wide gangway opening
		for sgn_z in [-1.0, 1.0]:
			var zend: float = float(sgn_z) * L * 0.5
			_add_box(body, Vector3(-0.89, 2.295, zend), Vector3(0.82, 2.31, 0.12), "EndWallL")
			_add_box(body, Vector3(0.89, 2.295, zend), Vector3(0.82, 2.31, 0.12), "EndWallR")
		# Doorway threshold ramps at all 4 doorways (both sides)
		for dzc in dz:
			for sgn in [-1.0, 1.0]:
				_add_ramp_wedge(body, sgn, float(dzc))
		# Furniture colliders from manifest (computed from same builder positions)
		for fc in info.get("furniture_colliders", []):
			var c: Array = fc["center"]
			var s: Array = fc["size"]
			_add_box(body, Vector3(float(c[0]), float(c[1]), float(c[2])), Vector3(float(s[0]), float(s[1]), float(s[2])), "Furniture")

		# Two warm interior fill lights (non-shadow -> zero shadow atlas slots, short distance fade)
		for zl in [-7.2, -2.4, 2.4, 7.2]:
			var om := OmniLight3D.new()
			om.name = "CarriageFillLight"
			om.position = Vector3(0.0, 3.10, zl)
			om.omni_range = 8.2
			om.omni_attenuation = 0.9
			om.light_color = Color(1.0, 0.94, 0.82)
			om.light_energy = 1.35
			om.shadow_enabled = false
			om.distance_fade_enabled = true
			om.distance_fade_begin = 14.0
			om.distance_fade_shadow = 15.0
			om.distance_fade_length = 4.0
			root.add_child(om)

	_save(root, stem)
