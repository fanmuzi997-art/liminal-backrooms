extends SceneTree

## Builds authoritative Level 185 materials into res://materials/mat_l185_*.tres.
## Run AFTER the 2K l185 textures are imported by Godot:
##   godot --headless --path . --script res://tools/build_level185_materials.gd
## All paths remain stable so GLB post-import and existing prefabs bind automatically.

var _bad_props: Array[String] = []
var _missing_tex: Array[String] = []


func _setp(m: Material, key: String, val: Variant) -> void:
	if not (key in m):
		_bad_props.append("%s.%s" % [m.resource_name, key])
		return
	m.set(key, val)


func _tex(stem: String) -> Texture2D:
	var p := "res://assets/textures/%s.png" % stem
	if not ResourceLoader.exists(p):
		_missing_tex.append(p)
		return null
	return load(p) as Texture2D


func _save(m: Material, name: String) -> void:
	m.resource_name = name
	var path := "res://materials/%s.tres" % name
	var err := ResourceSaver.save(m, path)
	if err != OK:
		printerr("Failed saving material ", path, " err=", err)


func _std(name: String, cfg: Dictionary) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.resource_name = name
	m.albedo_color = cfg.get("color", Color(1, 1, 1, 1))
	m.roughness = float(cfg.get("roughness", 0.85))
	m.metallic = float(cfg.get("metallic", 0.0))
	m.metallic_specular = float(cfg.get("specular", 0.5))

	if cfg.has("albedo"):
		_setp(m, "albedo_texture", _tex(cfg["albedo"]))
	if cfg.has("normal"):
		_setp(m, "normal_enabled", true)
		_setp(m, "normal_texture", _tex(cfg["normal"]))
		_setp(m, "normal_scale", float(cfg.get("normal_scale", 1.0)))
	if cfg.has("rough_tex"):
		_setp(m, "roughness_texture", _tex(cfg["rough_tex"]))
		_setp(m, "roughness", float(cfg.get("rough_mult", 1.0)))
	if cfg.has("clearcoat"):
		_setp(m, "clearcoat_enabled", true)
		_setp(m, "clearcoat", float(cfg["clearcoat"]))
		_setp(m, "clearcoat_roughness", float(cfg.get("clearcoat_roughness", 0.18)))

	if cfg.has("uv_scale"):
		var s: float = cfg["uv_scale"]
		_setp(m, "uv1_scale", Vector3(s, s, 1.0))
	if cfg.has("triplanar"):
		_setp(m, "uv1_triplanar", true)
		_setp(m, "uv1_world_triplanar", true)
		var ts: float = cfg.get("tri_scale", 1.0)
		_setp(m, "uv1_scale", Vector3(ts, ts, ts))

	if cfg.has("transparent_alpha"):
		_setp(m, "transparency", BaseMaterial3D.TRANSPARENCY_ALPHA)
		_setp(m, "cull_mode", BaseMaterial3D.CULL_DISABLED)
		_setp(m, "depth_draw_mode", BaseMaterial3D.DEPTH_DRAW_DISABLED)
	if cfg.has("emission") or cfg.has("emission_tex"):
		_setp(m, "emission_enabled", true)
		_setp(m, "emission", cfg.get("emission", Color(1, 1, 1)))
		_setp(m, "emission_energy_multiplier", float(cfg.get("emission_energy", 1.0)))
	if cfg.has("emission_tex"):
		_setp(m, "emission_texture", _tex(cfg["emission_tex"]))
	_save(m, name)
	return m


func _shader(name: String, path: String, params: Dictionary) -> ShaderMaterial:
	var sm := ShaderMaterial.new()
	sm.resource_name = name
	sm.shader = load(path) as Shader
	assert(sm.shader != null, "Missing shader: " + path)
	for k in params.keys():
		sm.set_shader_parameter(k, params[k])
	_save(sm, name)
	return sm


func _init() -> void:
	DirAccess.make_dir_recursive_absolute("res://materials")

	# --- Continuous world-space masonry, aggregate and glazing ---
	var clay := {
		"clay_albedo": _tex("l185_brick_clay_albedo"),
		"clay_normal": _tex("l185_brick_clay_normal"),
		"clay_roughness": _tex("l185_brick_clay_roughness"),
		"clay_tile_m": 0.30,
		"clay_normal_strength": 0.68,
		"bump_scale": 0.76,
	}
	var wall := clay.duplicate()
	wall.merge({
		"geometry_bond": false,
		"tint_buff": Color(0.64, 0.52, 0.40),
		"tint_warm": Color(0.56, 0.42, 0.31),
		"tint_burnt": Color(0.40, 0.31, 0.25),
		"mortar_tint": Color(0.40, 0.37, 0.33),
		"soot_strength": 0.30,
		"base_damp_strength": 0.35,
		"damp_base_y": 0.0,
	}, true)
	_shader("mat_l185_brick_wall", "res://shaders/level185_brick.gdshader", wall)
	var voussoir := clay.duplicate()
	voussoir.merge({
		"geometry_bond": true,
		"tint_buff": Color(0.66, 0.54, 0.42),
		"tint_warm": Color(0.58, 0.44, 0.33),
		"tint_burnt": Color(0.42, 0.32, 0.25),
		"mortar_tint": Color(0.40, 0.37, 0.33),
		"soot_strength": 0.24,
		"base_damp_strength": 0.15,
		"damp_base_y": 0.0,
	}, true)
	_shader("mat_l185_brick_voussoir", "res://shaders/level185_brick.gdshader", voussoir)
	var platform_side := clay.duplicate()
	platform_side.merge({
		"geometry_bond": false,
		"tint_buff": Color(0.55, 0.44, 0.32),
		"tint_warm": Color(0.48, 0.36, 0.26),
		"tint_burnt": Color(0.30, 0.23, 0.19),
		"mortar_tint": Color(0.34, 0.31, 0.28),
		"soot_strength": 0.42,
		"base_damp_strength": 0.40,
		"damp_base_y": -1.06,
		"overhang_shadow_y": 0.0,
	}, true)
	_shader("mat_l185_platform_side", "res://shaders/level185_brick.gdshader", platform_side)

	_shader("mat_l185_york_stone", "res://shaders/level185_stone_floor.gdshader", {
		"stone_albedo": _tex("l185_york_stone_albedo"),
		"stone_normal": _tex("l185_york_stone_normal"),
		"stone_roughness": _tex("l185_york_stone_roughness"),
		"stone_tile_m": 0.78,
		"normal_strength": 0.58,
		"tint_light": Color(0.59, 0.54, 0.47),
		"tint_dark": Color(0.45, 0.40, 0.35),
		"damp_amount": 0.40,
	})
	_shader("mat_l185_ballast", "res://shaders/level185_ballast.gdshader", {
		"gravel_albedo": _tex("l185_ballast_albedo"),
		"gravel_normal": _tex("l185_ballast_normal"),
		"gravel_roughness": _tex("l185_ballast_roughness"),
		"gravel_ao": _tex("l185_ballast_ao"),
		"normal_strength": 0.72,
		"tint": Color(0.94, 0.91, 0.87),
		"uv_scale": 0.62,
	})
	_shader("mat_l185_skylight_glass", "res://shaders/level185_skylight_glass.gdshader", {
		"glass_tint": Color(0.88, 0.86, 0.79),
		"base_alpha": 0.10,
		"dirt_alpha": 0.22,
		"sun_direction": Vector3(0.34, -0.86, -0.37).normalized(),
		"scatter_tint": Color(1.0, 0.84, 0.60),
	})

	# --- Dressed stone, traffic paint, ironwork and roof ---
	for entry in [
		["mat_l185_stone_string", Color(0.60, 0.57, 0.50), 0.78, 0.34, 0.0],
		["mat_l185_coping_stone", Color(0.72, 0.69, 0.63), 0.90, 0.26, 0.20],
	]:
		_shader(entry[0], "res://shaders/level185_dressed_stone.gdshader", {
			"stone_albedo": _tex("l185_york_stone_albedo"),
			"stone_normal": _tex("l185_york_stone_normal"),
			"stone_roughness": _tex("l185_york_stone_roughness"),
			"stone_tint": entry[1],
			"tile_m": entry[2],
			"weathering": entry[3],
			"base_soil": entry[4],
			"ground_weathering": true,
		})
	_shader("mat_l185_safety_line", "res://shaders/level185_safety_line.gdshader", {
		"paint_normal": _tex("l185_paint_normal"),
		"paint_roughness": _tex("l185_paint_roughness"),
		"stone_albedo": _tex("l185_york_stone_albedo"),
		"paint_tint": Color(0.80, 0.61, 0.21),
		"wear_amount": 0.52,
	})
	_std("mat_l185_roof_iron", {"color": Color(0.84, 0.83, 0.85), "albedo": "l185_cast_iron_albedo", "metallic": 0.0, "normal": "l185_cast_iron_normal", "normal_scale": 0.55, "rough_tex": "l185_cast_iron_roughness", "rough_mult": 0.92, "triplanar": true, "tri_scale": 1.45})
	_std("mat_l185_glazing_bar", {"color": Color(1.05, 1.03, 1.06), "albedo": "l185_cast_iron_albedo", "metallic": 0.0, "normal": "l185_cast_iron_normal", "normal_scale": 0.32, "rough_tex": "l185_cast_iron_roughness", "rough_mult": 0.82, "triplanar": true, "tri_scale": 1.8})
	_std("mat_l185_roof_slate", {"color": Color(0.91, 0.93, 0.98), "albedo": "l185_roof_slate_albedo", "normal": "l185_roof_slate_normal", "normal_scale": 0.95, "rough_tex": "l185_roof_slate_roughness", "rough_mult": 1.0, "uv_scale": 0.833333})
	_shader("mat_l185_window_glass", "res://shaders/level185_window_glass.gdshader", {
		"glass_tint": Color(0.64, 0.72, 0.75),
		"base_alpha": 0.16,
		"dust_amount": 0.20,
		"fresnel_power": 4.0,
	})
	_std("mat_l185_valley_lead", {"color": Color(0.78, 0.80, 0.84), "albedo": "l185_metal_albedo", "metallic": 0.76, "normal": "l185_metal_normal", "normal_scale": 0.42, "rough_tex": "l185_metal_roughness", "rough_mult": 0.94, "triplanar": true, "tri_scale": 1.15})
	_std("mat_l185_steel_polished", {"albedo": "l185_rail_steel_albedo", "metallic": 0.94, "normal": "l185_rail_steel_normal", "normal_scale": 0.48, "rough_tex": "l185_rail_steel_roughness", "rough_mult": 1.0, "triplanar": true, "tri_scale": 0.90})
	_std("mat_l185_rail_rust", {"albedo": "l185_rail_rust_albedo", "metallic": 0.12, "normal": "l185_rail_rust_normal", "normal_scale": 0.70, "rough_tex": "l185_rail_rust_roughness", "rough_mult": 1.0, "triplanar": true, "tri_scale": 1.45})
	_std("mat_l185_wood_dark", {"albedo": "l185_wood_dark_albedo", "normal": "l185_wood_dark_normal", "normal_scale": 0.72, "rough_tex": "l185_wood_dark_roughness", "rough_mult": 1.0, "triplanar": true, "tri_scale": 1.15})
	_std("mat_l185_wood_warm", {"albedo": "l185_wood_warm_albedo", "normal": "l185_wood_warm_normal", "normal_scale": 0.65, "rough_tex": "l185_wood_warm_roughness", "rough_mult": 1.0, "uv_scale": 0.72, "clearcoat": 0.10, "clearcoat_roughness": 0.30})

	# --- Split-flap ABS, vitreous enamel and station joinery ---
	_std("mat_l185_board_casing", {"color": Color(0.40, 0.41, 0.44), "albedo": "l185_cast_iron_albedo", "metallic": 0.0, "normal": "l185_cast_iron_normal", "normal_scale": 0.30, "rough_tex": "l185_cast_iron_roughness", "rough_mult": 0.76, "triplanar": true, "tri_scale": 1.8})
	_std("mat_l185_board_back", {"color": Color(0.04, 0.04, 0.045), "roughness": 0.92, "specular": 0.20})
	for side in ["pos", "neg"]:
		_std("mat_l185_splitflap_" + side, {"albedo": "l185_splitflap_%s_albedo" % side, "normal": "l185_splitflap_%s_normal" % side, "normal_scale": 0.42, "rough_tex": "l185_splitflap_%s_roughness" % side, "rough_mult": 1.0, "metallic": 0.0, "specular": 0.28})
	for k in ["p1", "p2", "p3", "p4", "n1", "n2", "n3", "n4"]:
		_std("mat_l185_sign_%s" % k, {"albedo": "l185_sign_num_%s_albedo" % k, "normal": "l185_sign_num_%s_normal" % k, "normal_scale": 0.55, "rough_tex": "l185_sign_num_%s_roughness" % k, "rough_mult": 1.0, "specular": 0.48, "clearcoat": 0.16, "clearcoat_roughness": 0.20})
	_std("mat_l185_sign_default", {"albedo": "l185_sign_num_p1_albedo", "normal": "l185_sign_num_p1_normal", "normal_scale": 0.55, "rough_tex": "l185_sign_num_p1_roughness", "rough_mult": 1.0, "specular": 0.48, "clearcoat": 0.16, "clearcoat_roughness": 0.20})
	for key in ["way_out", "entrance"]:
		_std("mat_l185_sign_" + key, {"albedo": "l185_sign_%s_albedo" % key, "normal": "l185_sign_%s_normal" % key, "normal_scale": 0.50, "rough_tex": "l185_sign_%s_roughness" % key, "rough_mult": 1.0, "specular": 0.48, "clearcoat": 0.16, "clearcoat_roughness": 0.20})
	_std("mat_l185_clock_face", {"albedo": "l185_clock_face_albedo", "normal": "l185_clock_face_normal", "normal_scale": 0.48, "rough_tex": "l185_clock_face_roughness", "rough_mult": 1.0, "specular": 0.46, "clearcoat": 0.12, "clearcoat_roughness": 0.22})
	_std("mat_l185_clock_case", {"color": Color(0.38, 0.39, 0.42), "albedo": "l185_cast_iron_albedo", "metallic": 0.0, "normal": "l185_cast_iron_normal", "normal_scale": 0.28, "rough_tex": "l185_cast_iron_roughness", "rough_mult": 0.70, "triplanar": true, "tri_scale": 1.6})
	_std("mat_l185_clock_hand", {"color": Color(0.03, 0.03, 0.035), "metallic": 0.0, "roughness": 0.34, "clearcoat": 0.15, "clearcoat_roughness": 0.18})
	_std("mat_l185_door_wood", {"color": Color(0.31, 0.45, 0.37), "albedo": "l185_wood_warm_albedo", "normal": "l185_wood_warm_normal", "normal_scale": 0.48, "rough_tex": "l185_wood_warm_roughness", "rough_mult": 0.94, "triplanar": true, "tri_scale": 0.80, "clearcoat": 0.10, "clearcoat_roughness": 0.28})
	_std("mat_l185_brass", {"color": Color(0.64, 0.50, 0.27), "albedo": "l185_metal_albedo", "metallic": 0.86, "normal": "l185_metal_normal", "normal_scale": 0.24, "rough_tex": "l185_metal_roughness", "rough_mult": 0.76, "triplanar": true, "tri_scale": 1.5})

	# --- Train exterior: calibrated dielectric enamel, never painted-metal metallic ---
	var liveries := {
		"mat_l185_br_blue": [Color(0.17, 0.30, 0.48), 0.39, 0.23, 0.58, 0.38, 0.0],
		"mat_l185_ic_grey": [Color(0.68, 0.66, 0.60), 0.40, 0.19, 0.52, 0.43, 0.0],
		"mat_l185_coach_white": [Color(0.78, 0.77, 0.72), 0.39, 0.18, 0.45, 0.35, 0.0],
		"mat_l185_train_yellow": [Color(0.88, 0.65, 0.16), 0.37, 0.24, 0.43, 0.26, 0.0],
		"mat_l185_train_roof": [Color(0.28, 0.27, 0.28), 0.57, 0.06, 0.45, 0.26, 0.70],
		"mat_l185_buffer_red": [Color(0.54, 0.14, 0.11), 0.44, 0.14, 0.48, 0.24, 0.0],
	}
	for key in liveries:
		var v: Array = liveries[key]
		_shader(key, "res://shaders/level185_train_livery.gdshader", {
			"paint_normal": _tex("l185_paint_normal"),
			"paint_roughness": _tex("l185_paint_roughness"),
			"base_tint": v[0], "tile_m": 0.82, "roughness_base": v[1],
			"clearcoat_weight": v[2], "grime_amount": v[3],
			"rain_amount": v[4], "soot_amount": v[5], "panel_strength": 0.32,
		})
	_std("mat_l185_underframe", {"color": Color(0.44, 0.42, 0.40), "albedo": "l185_cast_iron_albedo", "metallic": 0.30, "normal": "l185_cast_iron_normal", "normal_scale": 0.64, "rough_tex": "l185_cast_iron_roughness", "rough_mult": 1.0, "triplanar": true, "tri_scale": 1.45})
	_std("mat_l185_wheel_steel", {"color": Color(0.87, 0.88, 0.91), "albedo": "l185_rail_steel_albedo", "metallic": 0.92, "normal": "l185_rail_steel_normal", "normal_scale": 0.40, "rough_tex": "l185_rail_steel_roughness", "rough_mult": 0.95, "triplanar": true, "tri_scale": 1.1})
	_std("mat_l185_rubber", {"albedo": "l185_rubber_albedo", "normal": "l185_rubber_normal", "normal_scale": 0.40, "rough_tex": "l185_rubber_roughness", "rough_mult": 1.0, "triplanar": true, "tri_scale": 1.4, "specular": 0.30})
	_std("mat_l185_lamp_lens", {"color": Color(1.0, 0.96, 0.85), "roughness": 0.20, "emission": Color(1.0, 0.92, 0.75), "emission_energy": 3.5})
	_std("mat_l185_tail_lamp", {"color": Color(0.6, 0.05, 0.04), "roughness": 0.30, "emission": Color(0.9, 0.08, 0.05), "emission_energy": 2.2})

	# --- Enterable carriage close-range material set ---
	_std("mat_l185_coach_wall", {"albedo": "l185_coach_wall_albedo", "normal": "l185_coach_wall_normal", "normal_scale": 0.42, "rough_tex": "l185_coach_wall_roughness", "rough_mult": 1.0, "triplanar": true, "tri_scale": 1.0})
	_std("mat_l185_coach_wood", {"albedo": "l185_wood_warm_albedo", "normal": "l185_wood_warm_normal", "normal_scale": 0.52, "rough_tex": "l185_wood_warm_roughness", "rough_mult": 0.88, "triplanar": true, "tri_scale": 1.30, "clearcoat": 0.18, "clearcoat_roughness": 0.23})
	_shader("mat_l185_moquette", "res://shaders/level185_moquette.gdshader", {
		"fabric_albedo": _tex("l185_moquette_albedo"),
		"fabric_normal": _tex("l185_moquette_normal"),
		"fabric_roughness": _tex("l185_moquette_roughness"),
		"fabric_tint": Color(0.96, 0.97, 1.0),
		"uv_scale": 1.35,
		"normal_strength": 0.48,
		"pile_sheen": 0.16,
	})
	_std("mat_l185_lino", {"albedo": "l185_lino_albedo", "normal": "l185_lino_normal", "normal_scale": 0.48, "rough_tex": "l185_lino_roughness", "rough_mult": 1.0, "uv_scale": 1.0, "clearcoat": 0.08, "clearcoat_roughness": 0.28})
	_std("mat_l185_aluminum", {"color": Color(0.76, 0.78, 0.81), "albedo": "l185_metal_albedo", "metallic": 0.88, "normal": "l185_metal_normal", "normal_scale": 0.36, "rough_tex": "l185_metal_roughness", "rough_mult": 0.80, "triplanar": true, "tri_scale": 1.8})
	_std("mat_l185_carriage_lamp", {"color": Color(0.96, 0.94, 0.86), "roughness": 0.40, "emission": Color(1.0, 0.94, 0.82), "emission_energy": 1.8})
	_std("mat_l185_leather", {"albedo": "l185_leather_albedo", "normal": "l185_leather_normal", "normal_scale": 0.62, "rough_tex": "l185_leather_roughness", "rough_mult": 1.0, "triplanar": true, "tri_scale": 2.5, "clearcoat": 0.08, "clearcoat_roughness": 0.32})
	for i in range(6):
		_std("mat_l185_cdest_%d" % i, {"albedo": "l185_coach_dest_%d_albedo" % i, "normal": "l185_coach_dest_%d_normal" % i, "normal_scale": 0.50, "rough_tex": "l185_coach_dest_%d_roughness" % i, "rough_mult": 1.0, "specular": 0.48, "clearcoat": 0.15, "clearcoat_roughness": 0.20})

	print("Level 185 materials saved. bad_props=", _bad_props, " missing_tex_count=", _missing_tex.size())
	if not _missing_tex.is_empty():
		print("Missing textures sample: ", _missing_tex.slice(0, 10))
	quit(1 if (not _bad_props.is_empty() or not _missing_tex.is_empty()) else 0)
