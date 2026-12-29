extends SceneTree

## Assembles res://scenes/main/level185_pilot.tscn  - Level 185 pilot area (2 barrel vaults, 4+4 platforms).
## Run AFTER mod_l185_*.tscn prefabs are built:
##   godot --headless --path . --script res://tools/assemble_level185_pilot.gd

const MOD_DIR := "res://scenes/level185/modules"
const SF = preload("res://scripts/level185_splitflap.gd")

const R_SPAN := 14.4
const Y_SPRING := 6.0
const Z_TRACK_SOUTH := 12.0
const Z_NORTH := -114.0
const Z_SCREEN_SOUTH := 18.0

var _manifest: Dictionary = {}
var _mats: Dictionary = {}
var _prefabs: Dictionary = {}


func _mat(key: String) -> Material:
	if not _mats.has(key):
		_mats[key] = load("res://materials/%s.tres" % key)
	return _mats[key]


func _prefab(stem: String) -> PackedScene:
	if not _prefabs.has(stem):
		var p := "%s/%s.tscn" % [MOD_DIR, stem]
		var ps: PackedScene = load(p)
		assert(ps != null, "Missing prefab: " + p)
		_prefabs[stem] = ps
	return _prefabs[stem]


func _place(parent: Node, prefab_stem: String, node_name: String, pos: Vector3, yaw_deg: float = 0.0) -> Node3D:
	var n := _prefab(prefab_stem).instantiate() as Node3D
	n.name = node_name
	n.position = pos
	n.rotation_degrees = Vector3(0, yaw_deg, 0)
	parent.add_child(n)
	return n


func _group(parent: Node, name_str: String) -> Node3D:
	var g := Node3D.new()
	g.name = name_str
	parent.add_child(g)
	return g


func _box_mesh(parent: Node, name_str: String, center: Vector3, size: Vector3, mat: Material,
			  cast_shadow: bool = true, with_collider: bool = false, body: StaticBody3D = null) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	mi.name = name_str
	var bm := BoxMesh.new()
	bm.size = size
	mi.mesh = bm
	mi.material_override = mat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if cast_shadow else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.position = center
	parent.add_child(mi)
	if with_collider and body != null:
		_box_col(body, center, size)
	return mi


func _box_col(body: StaticBody3D, center: Vector3, size: Vector3) -> void:
	var cs := CollisionShape3D.new()
	var bs := BoxShape3D.new()
	bs.size = size
	cs.shape = bs
	cs.position = center
	body.add_child(cs)


func _rod(parent: Node, name_str: String, a: Vector3, b: Vector3, radius: float, mat: Material) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	mi.name = name_str
	var cm := CylinderMesh.new()
	cm.top_radius = radius
	cm.bottom_radius = radius
	cm.height = a.distance_to(b)
	cm.radial_segments = 8
	mi.mesh = cm
	mi.material_override = mat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var y_dir := (b - a).normalized()
	var ref := Vector3.FORWARD if absf(y_dir.dot(Vector3.UP)) > 0.95 else Vector3.UP
	var x_dir := y_dir.cross(ref).normalized()
	var z_dir := x_dir.cross(y_dir).normalized()
	mi.basis = Basis(x_dir, y_dir, z_dir)
	mi.position = (a + b) * 0.5
	parent.add_child(mi)
	return mi


func _chord_y(x_world: float, vault_xc: float) -> float:
	var dx := x_world - vault_xc
	return Y_SPRING + sqrt(maxf(0.25, R_SPAN * R_SPAN - dx * dx))


func _vault_of(x: float) -> float:
	return -15.0 if x < 0.0 else 15.0


func _add_ramp_wedge_col(body: StaticBody3D, xa: float, ya: float, xb: float, yb: float,
						 zc: float, zw: float, y_bottom: float) -> void:
	var z0 := zc - zw * 0.5
	var z1 := zc + zw * 0.5
	var pts := PackedVector3Array([
		Vector3(xa, ya, z0), Vector3(xb, yb, z0), Vector3(xb, yb, z1), Vector3(xa, ya, z1),
		Vector3(xa, y_bottom, z0), Vector3(xb, y_bottom, z0), Vector3(xb, y_bottom, z1), Vector3(xa, y_bottom, z1),
	])
	var cs := CollisionShape3D.new()
	var sh := ConvexPolygonShape3D.new()
	sh.points = pts
	cs.shape = sh
	body.add_child(cs)


func _place_barrow_ramp(parent: Node, body: StaticBody3D, name_str: String,
						xa: float, ya: float, xb: float, yb: float, zc: float, zw: float) -> void:
	# Visual rotated box whose top surface coincides exactly with ramp line (xa,ya)-(xb,yb)
	var dx := xb - xa
	var dy := yb - ya
	var length_r := sqrt(dx * dx + dy * dy)
	var ang := atan2(dy, dx)
	var thick := 0.08
	var norm_up := Vector3(-sin(ang), cos(ang), 0.0)
	var top_mid := Vector3((xa + xb) * 0.5, (ya + yb) * 0.5, zc)
	var mi := MeshInstance3D.new()
	mi.name = name_str
	var bm := BoxMesh.new()
	bm.size = Vector3(length_r + 0.04, thick, zw)
	mi.mesh = bm
	mi.material_override = _mat("mat_l185_wood_dark")
	mi.basis = Basis(Vector3.RIGHT, Vector3.UP, Vector3.BACK).rotated(Vector3.BACK, ang)
	mi.position = top_mid - norm_up * (thick * 0.5)
	parent.add_child(mi)
	# Matching convex wedge collider (top plane exact)
	_add_ramp_wedge_col(body, xa, ya, xb, yb, zc, zw, minf(ya, yb) - 0.22)


func _make_board_with_hangers(parent: Node, prefab_stem: String, name_str: String, bx: float,
							  z_rib: float, yaw_deg: float) -> Node3D:
	# Offset board along its facing normal from rib plane so casing clears rib chords
	var face_dir := Vector3(sin(deg_to_rad(yaw_deg)), 0.0, cos(deg_to_rad(yaw_deg)))  # local +Z in world
	var board_pos := Vector3(bx, 5.35, z_rib) + face_dir * 0.45
	var b := _place(parent, prefab_stem, name_str, board_pos, yaw_deg)
	# Hanger steel frame in rib plane (z = z_rib) + arms connecting to board top (scale-aware)
	var sc_y := b.scale.y
	var top_y: float = b.position.y + 1.88 * sc_y
	var iron := _mat("mat_l185_roof_iron")
	for sx in [-2.6, 2.6]:
		var hx: float = bx + float(sx)
		var vc := _vault_of(hx)
		var y_top_c := _chord_y(hx, vc) - 0.06
		_rod(parent, name_str + "_Rod", Vector3(hx, top_y + 0.04, z_rib), Vector3(hx, y_top_c, z_rib), 0.03, iron)
		_box_mesh(parent, name_str + "_Arm", Vector3(hx, top_y + 0.03, (z_rib + board_pos.z) * 0.5),
				  Vector3(0.06, 0.06, absf(board_pos.z - z_rib) + 0.16), iron, false)
	_box_mesh(parent, name_str + "_CrossTie", Vector3(bx, top_y + 0.85, z_rib), Vector3(5.3, 0.08, 0.08), iron, false)
	_box_mesh(parent, name_str + "_MidBeam", Vector3(bx, top_y + 3.2, z_rib), Vector3(5.3, 0.13, 0.13), iron, false)
	return b


func _place_number_sign(parent: Node, key: String, x: float, z_rib: float, idx: int) -> void:
	_place(parent, "mod_l185_sign_" + key, "Sign_%s_%d" % [key, idx], Vector3(x, 3.35, z_rib), 0.0)
	var iron := _mat("mat_l185_roof_iron")
	var vc := _vault_of(x)
	for dx in [-0.32, 0.32]:
		var hx: float = x + float(dx)
		_rod(parent, "SignRod", Vector3(hx, 3.60, z_rib), Vector3(hx, _chord_y(hx, vc) - 0.05, z_rib), 0.014, iron)


func _init() -> void:
	var raw := FileAccess.get_file_as_string("res://tools/level185_kit_manifest.json")
	_manifest = JSON.parse_string(raw)
	assert(_manifest != null)

	var root := Node3D.new()
	root.name = "Level185Pilot"
	root.set_script(load("res://scripts/level185_pilot.gd"))

	# ------------------------------------------------------------------
	# 1. Environment & Skylight lighting (100% real-time, SDFGI off)
	# ------------------------------------------------------------------
	var sky_mat := ProceduralSkyMaterial.new()
	sky_mat.sky_top_color = Color(0.62, 0.64, 0.68)
	sky_mat.sky_horizon_color = Color(0.95, 0.85, 0.68)
	sky_mat.sky_curve = 0.18
	sky_mat.sky_energy_multiplier = 1.05
	sky_mat.ground_bottom_color = Color(0.14, 0.13, 0.14)
	sky_mat.ground_horizon_color = Color(0.72, 0.66, 0.56)
	sky_mat.sun_angle_max = 30.0

	var sky := Sky.new()
	sky.sky_material = sky_mat

	var env := Environment.new()
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.62, 0.56, 0.48)
	env.ambient_light_energy = 0.13
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.tonemap_exposure = 1.06
	env.tonemap_agx_white = 8.0
	env.tonemap_agx_contrast = 1.18
	env.sdfgi_enabled = false

	env.ssil_enabled = true
	env.ssil_radius = 8.5
	env.ssil_intensity = 1.45
	env.ssil_sharpness = 0.88
	env.ssil_normal_rejection = 0.92

	env.ssao_enabled = true
	env.ssao_radius = 1.0
	env.ssao_intensity = 1.35
	env.ssao_power = 1.5
	env.ssao_light_affect = 0.22
	env.ssao_sharpness = 0.95

	env.ssr_enabled = true
	env.ssr_max_steps = 64
	env.ssr_fade_in = 0.12
	env.ssr_depth_tolerance = 0.20

	env.volumetric_fog_enabled = true
	env.volumetric_fog_density = 0.0052
	env.volumetric_fog_albedo = Color(0.95, 0.86, 0.68)
	env.volumetric_fog_emission_energy = 0.0
	env.volumetric_fog_gi_inject = 0.45
	env.volumetric_fog_anisotropy = 0.62
	env.volumetric_fog_length = 100.0
	env.volumetric_fog_detail_spread = 1.35
	env.volumetric_fog_sky_affect = 0.04
	env.volumetric_fog_temporal_reprojection_amount = 0.90

	env.glow_enabled = true
	env.glow_intensity = 0.32
	env.glow_strength = 0.85
	env.glow_bloom = 0.04
	env.glow_hdr_threshold = 1.35
	env.glow_normalized = true

	env.adjustment_enabled = true
	env.adjustment_contrast = 1.03
	env.adjustment_saturation = 0.95

	var we := WorldEnvironment.new()
	we.name = "WorldEnvironment"
	we.environment = env
	root.add_child(we)

	# Primary skylight sun (warm cream afternoon sun through dirty skylights; glass has cast_shadow OFF)
	var sun := DirectionalLight3D.new()
	sun.name = "SkylightSun"
	var ray_dir := Vector3(0.34, -0.86, -0.37).normalized()  # rays travelling down-west-north
	var z_axis := -ray_dir
	var x_axis := Vector3.UP.cross(z_axis).normalized()
	var y_axis := z_axis.cross(x_axis).normalized()
	sun.basis = Basis(x_axis, y_axis, z_axis)
	sun.position = Vector3(0, 25, -20)
	sun.light_color = Color(1.0, 0.86, 0.68)
	sun.light_energy = 2.55
	sun.light_volumetric_fog_energy = 0.85
	sun.shadow_enabled = true
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS
	sun.directional_shadow_max_distance = 125.0
	sun.directional_shadow_blend_splits = true
	sun.directional_shadow_split_1 = 0.08
	sun.directional_shadow_split_2 = 0.24
	sun.directional_shadow_split_3 = 0.56
	sun.shadow_bias = 0.03
	sun.shadow_normal_bias = 0.85
	sun.shadow_blur = 1.15
	sun.shadow_opacity = 0.94
	root.add_child(sun)

	# Cool diffuse sky-dome fill through skylights (no shadow cost)
	var fill := DirectionalLight3D.new()
	fill.name = "SkylightDiffuseFill"
	fill.rotation_degrees = Vector3(-74.0, 145.0, 0.0)
	fill.light_color = Color(0.88, 0.84, 0.92)
	fill.light_energy = 0.36
	fill.shadow_enabled = false
	fill.light_volumetric_fog_energy = 0.2
	root.add_child(fill)

	# Local box-projected reflection probes (AMBIENT_DISABLED: specular only, preserves deep shadows)
	var probes := _group(root, "ReflectionProbes")
	var pz := [-2.0, -36.0, -70.0, -100.0]
	for i in range(pz.size()):
		var rp := ReflectionProbe.new()
		rp.name = "VaultProbe_%d" % i
		rp.position = Vector3(0.0, 8.0, pz[i])
		rp.size = Vector3(61.0, 23.0, 40.0)
		rp.interior = true
		rp.box_projection = true
		rp.enable_shadows = true
		rp.intensity = 0.42
		rp.ambient_mode = ReflectionProbe.AMBIENT_DISABLED
		rp.update_mode = ReflectionProbe.UPDATE_ONCE
		probes.add_child(rp)

	# ------------------------------------------------------------------
	# 2. Architecture: roof skins, iron truss ribs, outer walls, central brick arcade, screens
	# ------------------------------------------------------------------
	var arch := _group(root, "Architecture")
	var roof_grp := _group(arch, "VaultRoofs")
	for vi in range(2):
		var vc: float = [-15.0, 15.0][vi]
		_place(roof_grp, "mod_l185_roof_glass", "GlassSkin_%d" % vi, Vector3(vc, Y_SPRING, 0.0))
		_place(roof_grp, "mod_l185_roof_slate", "SlateSkin_%d" % vi, Vector3(vc, Y_SPRING, 0.0))
		_place(roof_grp, "mod_l185_roof_bars", "GlazingBars_%d" % vi, Vector3(vc, Y_SPRING, 0.0))

	var rib_grp := _group(arch, "ArchRibs")
	for i in range(21):
		var rz := 12.0 - 6.0 * float(i)  # 12, 6, 0 ... -108 (clear of both end screens)
		var is_primary := (int(round(rz)) % 12 == 0)
		var stem := "mod_l185_arch_rib_primary" if is_primary else "mod_l185_arch_rib_secondary"
		for vi in range(2):
			var vc: float = [-15.0, 15.0][vi]
			_place(rib_grp, stem, "Rib_%s_%d" % ["P" if is_primary else "S", vi * 100 + i], Vector3(vc, Y_SPRING, rz))

	# Valley parapet & lead gutter cap between vaults (full roof length z in [-114, +18])
	_box_mesh(arch, "ValleyBrickParapet", Vector3(0, 6.65, -48.0), Vector3(1.2, 1.3, 132.0), _mat("mat_l185_brick_wall"))
	_box_mesh(arch, "ValleyLeadGutterCap", Vector3(0, 7.32, -48.0), Vector3(1.5, 0.06, 132.0), _mat("mat_l185_valley_lead"), true)
	for i in range(21):
		var rz := 12.0 - 6.0 * float(i)
		_box_mesh(arch, "ValleyTie", Vector3(0, 6.06, rz), Vector3(2.8, 0.16, 0.16), _mat("mat_l185_roof_iron"), true)

	# Outer yellow brick walls (11 modules x 12m covering z in [-114, +18])
	var wall_grp := _group(arch, "OuterWalls")
	for k in range(11):
		var wz := 12.0 - 12.0 * float(k)
		_place(wall_grp, "mod_l185_outer_wall_bay", "OuterWallW_%d" % k, Vector3(-29.4, 0.0, wz), 0.0)
		_place(wall_grp, "mod_l185_outer_wall_bay", "OuterWallE_%d" % k, Vector3(29.4, 0.0, wz), 180.0)

	# Central brick arcade dividing wall (10 modules covering z in [-114, +6])
	var arc_grp := _group(arch, "CentralArcade")
	for m in _manifest["arcade_modules"]:
		var kind: String = m["kind"]
		_place(arc_grp, "mod_l185_arcade_" + kind, "Arcade_%s_%d" % [kind, int(round(float(m["z"])))],
			   Vector3(0.0, 0.0, float(m["z"])), 0.0)

	# Finished end pilaster collar at south end of central arcade (z = +6)
	_box_mesh(arc_grp, "ArcadeEndPilaster", Vector3(0.0, 2.75, 6.0), Vector3(1.52, 6.5, 0.76), _mat("mat_l185_brick_wall"), true, true)
	# Collider for collar
	var arcade_col_body := StaticBody3D.new()
	arcade_col_body.name = "ArcadeEndPilasterCollider"
	arc_grp.add_child(arcade_col_body)
	_box_col(arcade_col_body, Vector3(0.0, 2.75, 6.0), Vector3(1.52, 6.5, 0.76))
	_box_mesh(arc_grp, "ArcadeEndCapital", Vector3(0.0, 6.08, 6.0), Vector3(1.74, 0.20, 0.94), _mat("mat_l185_stone_string"))

	# South main entrance terminus screen & north throat screen
	_place(arch, "mod_l185_terminus_screen", "TerminusScreen", Vector3(0.0, 0.0, Z_SCREEN_SOUTH), 0.0)
	_place(arch, "mod_l185_north_screen", "NorthThroatScreen", Vector3(0.0, 0.0, Z_NORTH), 0.0)

	# ------------------------------------------------------------------
	# 3. Floors, platforms, tracks, buffers, barrow ramps, end barriers
	# ------------------------------------------------------------------
	var floor_grp := _group(root, "FloorsTracksPlatforms")
	for p in _manifest["platforms"]:
		_place(floor_grp, "mod_l185_platform_strip", "Platform_" + str(p["key"]), Vector3(float(p["x"]), 0.0, Z_TRACK_SOUTH))

	for tx in _manifest["track_centers_x"]:
		_place(floor_grp, "mod_l185_track_corridor", "Track_%s" % str(tx), Vector3(float(tx), 0.0, Z_TRACK_SOUTH))

	var floor_body := StaticBody3D.new()
	floor_body.name = "ConcourseFloorCollider"
	floor_grp.add_child(floor_body)

	# South cross-concourse floor slab z in [12, 18] full width at Y = 0
	_box_mesh(floor_grp, "ConcourseSlab", Vector3(0.0, -0.5, 15.0), Vector3(58.8, 1.0, 6.0), _mat("mat_l185_york_stone"), false, true, floor_body)
	# Central floor strip directly beneath central arcade wall footprint X in [-0.6,+0.6], z in [-114,+12], flush Y=0
	# Edge-to-edge with Platform 1 (ends at -0.6), Platform -1 (starts at +0.6) and ConcourseSlab (starts at +12).
	_box_mesh(floor_grp, "CentralArcadeFloorStrip", Vector3(0.0, -0.5, -51.0), Vector3(1.2, 1.0, 126.0), _mat("mat_l185_york_stone"), false, true, floor_body)
	# Deep foundation seal & safety floor far below (never visible)
	_box_mesh(floor_grp, "FoundationSeal", Vector3(0.0, -1.75, -48.0), Vector3(64.0, 0.5, 145.0), _mat("mat_plenum_black"), false, true, floor_body)

	# Buffer stops at concourse edge on all 6 tracks
	for tx in _manifest["track_centers_x"]:
		_place(floor_grp, "mod_l185_buffer_stop", "BufferStop_%s" % str(tx), Vector3(float(tx), -0.915, 11.35))

	# Track & ballast continuation inside north dark portal tunnels (z from -114 to -128) so rails never cliff
	for tx in _manifest["track_centers_x"]:
		var txx := float(tx)
		_box_mesh(floor_grp, "TunnelBallast", Vector3(txx, -1.32, -121.0), Vector3(3.56, 0.25, 14.0), _mat("mat_plenum_black"), false)
		for sgn in [-1.0, 1.0]:
			_box_mesh(floor_grp, "TunnelRail", Vector3(txx + sgn * 0.7525, -0.99, -121.0), Vector3(0.065, 0.14, 14.0), _mat("mat_l185_steel_polished"), false)

	# North continuous end-of-pilot safety barrier at z = -112.6 (spans full width, blocks platforms & track corridors)
	var barrier_body := StaticBody3D.new()
	barrier_body.name = "NorthBoundaryCollider"
	floor_grp.add_child(barrier_body)
	_box_col(barrier_body, Vector3(0.0, 0.15, -112.6), Vector3(58.8, 2.7, 0.16))
	var iron := _mat("mat_l185_roof_iron")
	for ybar in [0.50, 0.80, 1.10]:
		_rod(floor_grp, "NorthRail", Vector3(-29.4, ybar, -112.6), Vector3(29.4, ybar, -112.6), 0.025, iron)
	# Lower rails at track level so track walkers see a continuous fence too
	_rod(floor_grp, "NorthLowRail", Vector3(-29.4, -0.55, -112.6), Vector3(29.4, -0.55, -112.6), 0.022, iron)
	for k in range(25):
		var px := -28.8 + 2.4 * float(k)
		if px > 29.4:
			break
		_rod(floor_grp, "NorthPost", Vector3(px, -1.1, -112.6), Vector3(px, 1.15, -112.6), 0.028, iron)

	# Barrow ramps on EMPTY west outer Track X = -23.1 (two separated Z positions for round-trip loop)
	var ramp_grp := _group(floor_grp, "BarrowRamps")
	var ramp_body := StaticBody3D.new()
	ramp_body.name = "BarrowRampColliders"
	ramp_grp.add_child(ramp_body)
	# Ramp 1: from Platform 4 face (x = -24.9, y = 0) down to track floor (x = -22.6, y = -1.06) at z = -104.0
	_place_barrow_ramp(ramp_grp, ramp_body, "Ramp_P4_to_Track", -24.9, 0.0, -22.6, -1.06, -104.0, 2.2)
	# Ramp 2: from track floor (x = -23.2, y = -1.06) up to Platform 3 face (x = -21.3, y = 0.0) at z = -110.0
	_place_barrow_ramp(ramp_grp, ramp_body, "Ramp_Track_to_P3", -23.2, -1.06, -21.3, 0.0, -110.0, 2.2)

	# ------------------------------------------------------------------
	# 4. Trains: static parked consists (no cross-level travel; locked cabs; enterable coaches)
	# ------------------------------------------------------------------
	var train_grp := _group(root, "Trains")
	var rail_y := -0.915

	# Consist A on Track X = -6.9 (between Platform 1 and Platform 2): BR blue Deltic '55018' + Mk1 blue/grey coaches
	var track_a := -6.9
	_place(train_grp, "mod_l185_deltic_power", "ConsistA_Deltic55018", Vector3(track_a, rail_y, -0.94))
	# 2 enterable full-interior Mk1 coaches coupled behind Deltic + 1 exterior Mk1 coach
	_place(train_grp, "mod_l185_mk1_coach_full", "ConsistA_Coach1_Full", Vector3(track_a, rail_y, -23.20))
	_place(train_grp, "mod_l185_mk1_coach_full", "ConsistA_Coach2_Full", Vector3(track_a, rail_y, -46.50))
	_place(train_grp, "mod_l185_mk1_coach_ext", "ConsistA_Coach3_Ext", Vector3(track_a, rail_y, -69.80))

	# Consist C on Track X = +6.9 (between Platform -1 and -2): HST power + 3 exterior Mk3 coaches (yellow nose near concourse)
	var track_c := 6.9
	_place(train_grp, "mod_l185_hst_power", "ConsistC_HST_Power", Vector3(track_c, rail_y, 0.58))
	_place(train_grp, "mod_l185_mk3_coach_ext", "ConsistC_Coach1", Vector3(track_c, rail_y, -20.18))
	_place(train_grp, "mod_l185_mk3_coach_ext", "ConsistC_Coach2", Vector3(track_c, rail_y, -43.48))
	_place(train_grp, "mod_l185_mk3_coach_ext", "ConsistC_Coach3", Vector3(track_c, rail_y, -66.78))

	# Consist B on Track X = +15.0 (under right vault crown): HST power + 1 enterable Mk3 + 4 exterior coaches vanishing into dark north tunnel
	# Nose front ~z=+9.5, coach1 full (-20.18), then exterior coaches to z=-113.38 so last coach disappears inside dark continuation tunnel (-114..-128.5)
	var track_b := 15.0
	_place(train_grp, "mod_l185_hst_power", "ConsistB_HST_Power", Vector3(track_b, rail_y, 0.58))
	_place(train_grp, "mod_l185_mk3_coach_full", "ConsistB_Coach1_Full", Vector3(track_b, rail_y, -20.18))
	var ext_centers_b := [-43.48, -66.78, -90.08, -113.38]
	for i in range(ext_centers_b.size()):
		_place(train_grp, "mod_l185_mk3_coach_ext", "ConsistB_CoachExt_%d" % (i + 2), Vector3(track_b, rail_y, float(ext_centers_b[i])))

	# Lone locomotive deep down outer east Track X = +23.1 (homage to 207alone.jpg: lone loco at far end of platforms)
	_place(train_grp, "mod_l185_deltic_power", "FarLoneLoco", Vector3(23.1, rail_y, -96.0), 180.0)

	# ------------------------------------------------------------------
	# 5. Signage: split-flap boards, platform numbers, clocks, wayfinding
	# ------------------------------------------------------------------
	var sign_grp := _group(root, "SignageAndClocks")

	# Hero split-flap pair on primary rib z = 0 facing south (+Z, toward spawn/concourse)
	_make_board_with_hangers(sign_grp, "mod_l185_splitflap_pos", "BoardPos_Main", -9.6, 0.0, 0.0)
	_make_board_with_hangers(sign_grp, "mod_l185_splitflap_neg", "BoardNeg_Main", 9.6, 0.0, 0.0)
	# Second pair further down vaults on primary rib z = -36 facing +Z
	_make_board_with_hangers(sign_grp, "mod_l185_splitflap_pos", "BoardPos_Mid", -19.05, -36.0, 0.0)
	_make_board_with_hangers(sign_grp, "mod_l185_splitflap_neg", "BoardNeg_Mid", 19.05, -36.0, 0.0)
	# Third pair on primary rib z = -60 facing +Z (rhythmic down-platform information boards)
	_make_board_with_hangers(sign_grp, "mod_l185_splitflap_pos", "BoardPos_Far", -9.6, -60.0, 0.0)
	_make_board_with_hangers(sign_grp, "mod_l185_splitflap_neg", "BoardNeg_Far", 9.6, -60.0, 0.0)

	# Platform number hanging signs along all 8 platforms (labels 1..4 west, -1..-4 east)
	var sign_zs := [12.0, -12.0, -36.0, -60.0, -84.0, -108.0]
	for p in _manifest["platforms"]:
		var key := str(p["key"])
		for i in range(sign_zs.size()):
			_place_number_sign(sign_grp, key, float(p["x"]), float(sign_zs[i]), i)

	# Large Roman dial clock on south brick screen centred above main entrance doors
	_place(sign_grp, "mod_l185_station_clock", "EntranceWallClock", Vector3(0.0, 9.6, 17.88), 180.0)
	# Hanging double-sided platform clock pair (two instances back-to-back) over Platform 1 on rib z = -12
	_place(sign_grp, "mod_l185_station_clock", "PlatClock_SouthFace", Vector3(-2.85, 4.75, -11.87), 0.0)
	_place(sign_grp, "mod_l185_station_clock", "PlatClock_NorthFace", Vector3(-2.85, 4.75, -12.13), 180.0)
	_rod(sign_grp, "PlatClockRod", Vector3(-2.85, 5.49, -12.0), Vector3(-2.85, _chord_y(-2.85, -15.0) - 0.05, -12.0), 0.022, iron)

	# Wall-mounted wayfinding enamel signs on central brick arcade piers
	var wy_pos := [4.0, -4.0, -16.0, -40.0, -52.0]
	for i in range(wy_pos.size()):
		var wz: float = wy_pos[i]
		var use_wayout := (i % 2 == 0)
		var stem := "mod_l185_way_out_sign" if use_wayout else "mod_l185_entrance_sign"
		# East face of central wall (x = +0.6 -> sign at x = +0.624 facing +X)
		_place(sign_grp, stem, "WallSignE_%d" % i, Vector3(0.624, 2.55, wz), 90.0)
		# West face (x = -0.6 -> sign at x = -0.624 facing -X)
		_place(sign_grp, stem, "WallSignW_%d" % i, Vector3(-0.624, 2.55, wz), -90.0)

	# Entrance sign on south brick screen beside main door
	_place(sign_grp, "mod_l185_entrance_sign", "MainEntranceSign", Vector3(4.6, 2.9, 17.976), 180.0)

	# ------------------------------------------------------------------
	# 6. Restrained platform benches & concourse pendant lamps (warm near entranceway only)
	# ------------------------------------------------------------------
	var props_grp := _group(root, "StationProps")
	for p in _manifest["platforms"]:
		var px := float(p["x"])
		for bz in [-14.0, -42.0, -70.0]:
			_place(props_grp, "mod_l185_platform_bench", "Bench", Vector3(px, 0.0, bz), 90.0)
	# Wall-side benches on outer side platforms (facing tracks)
	for bz in [-6.0, -30.0, -54.0, -78.0]:
		_place(props_grp, "mod_l185_platform_bench", "WallBenchW", Vector3(-28.62, 0.0, bz), 90.0)
		_place(props_grp, "mod_l185_platform_bench", "WallBenchE", Vector3(28.62, 0.0, bz), 90.0)

	# Entranceway pendant industrial lamps (skylight is sole light farther from entranceway)
	var lamp_group := _group(props_grp, "EntrancePendantLamps")
	var lamp_defs := [
		Vector3(-2.85, 5.0, 14.0), Vector3(2.85, 5.0, 14.0),
		Vector3(-10.95, 5.0, 11.0), Vector3(10.95, 5.0, 11.0),
		Vector3(-2.85, 5.0, 8.0), Vector3(2.85, 5.0, 8.0),
	]
	for i in range(lamp_defs.size()):
		var lp: Vector3 = lamp_defs[i]
		# Lamp shade cone + rod up to roof chord
		var shade := MeshInstance3D.new()
		shade.name = "LampShade_%d" % i
		var cm := CylinderMesh.new()
		cm.top_radius = 0.10
		cm.bottom_radius = 0.42
		cm.height = 0.28
		cm.radial_segments = 20
		shade.mesh = cm
		shade.material_override = _mat("mat_l185_roof_iron")
		shade.position = lp + Vector3(0, 0.12, 0)
		lamp_group.add_child(shade)
		var bulb := MeshInstance3D.new()
		var bm_b := CylinderMesh.new()
		bm_b.top_radius = 0.16
		bm_b.bottom_radius = 0.16
		bm_b.height = 0.03
		bulb.mesh = bm_b
		bulb.material_override = _mat("mat_l185_carriage_lamp")
		bulb.position = lp - Vector3(0, 0.02, 0)
		lamp_group.add_child(bulb)
		_rod(lamp_group, "LampCord", lp + Vector3(0, 0.26, 0), Vector3(lp.x, _chord_y(lp.x, _vault_of(lp.x)), lp.z), 0.012, iron)

		var om := OmniLight3D.new()
		om.name = "EntranceWarmLamp_%d" % i
		om.position = lp - Vector3(0, 0.22, 0)
		om.omni_range = 12.5
		om.omni_attenuation = 1.5
		om.light_color = Color(1.0, 0.86, 0.66)
		om.light_energy = 1.15
		om.shadow_enabled = (i == 0 or i == 1)
		om.shadow_bias = 0.02
		om.shadow_normal_bias = 0.5
		om.distance_fade_enabled = true
		om.distance_fade_begin = 16.0
		om.distance_fade_shadow = 17.0
		om.distance_fade_length = 4.0
		lamp_group.add_child(om)

	# ------------------------------------------------------------------
	# 7. Subtle atmospheric dust motes (7mm billboards, keep_scale=true)
	# ------------------------------------------------------------------
	for i in range(3):
		var dust := GPUParticles3D.new()
		dust.name = "AtmosphericDustMotes_%d" % i
		dust.amount = 200
		dust.lifetime = 16.0
		dust.preprocess = 10.0
		dust.position = Vector3(0.0, 7.5, -8.0 - 36.0 * i)
		dust.visibility_aabb = AABB(Vector3(-32, -8, -32), Vector3(64, 20, 64))

		var pmat := ParticleProcessMaterial.new()
		pmat.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
		pmat.emission_box_extents = Vector3(28.0, 7.0, 22.0)
		pmat.gravity = Vector3(0, -0.0015, 0)
		pmat.initial_velocity_min = 0.004
		pmat.initial_velocity_max = 0.016
		pmat.direction = Vector3(0.2, 0.05, -0.1)
		pmat.spread = 180.0
		pmat.turbulence_enabled = true
		pmat.turbulence_noise_strength = 0.03
		pmat.turbulence_noise_scale = 2.5
		pmat.scale_min = 0.55
		pmat.scale_max = 1.3

		var grad := Gradient.new()
		grad.offsets = PackedFloat32Array([0.0, 0.2, 0.8, 1.0])
		grad.colors = PackedColorArray([
			Color(0.95, 0.90, 0.72, 0.0), Color(0.95, 0.90, 0.72, 0.13),
			Color(0.95, 0.90, 0.72, 0.10), Color(0.95, 0.90, 0.72, 0.0),
		])
		var gt := GradientTexture1D.new()
		gt.gradient = grad
		pmat.color_ramp = gt
		dust.process_material = pmat

		var rad := GradientTexture2D.new()
		rad.fill = GradientTexture2D.FILL_RADIAL
		rad.fill_from = Vector2(0.5, 0.5)
		rad.fill_to = Vector2(0.5, 0.0)
		rad.width = 32
		rad.height = 32
		var rg := Gradient.new()
		rg.colors = PackedColorArray([Color(1, 1, 1, 1), Color(1, 1, 1, 0.45), Color(1, 1, 1, 0)])
		rad.gradient = rg

		var dmat := StandardMaterial3D.new()
		dmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		dmat.shading_mode = BaseMaterial3D.SHADING_MODE_PER_VERTEX
		dmat.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
		dmat.billboard_keep_scale = true
		dmat.vertex_color_use_as_albedo = true
		dmat.albedo_color = Color(1.0, 0.96, 0.82, 1.0)
		dmat.albedo_texture = rad

		var quad := QuadMesh.new()
		quad.size = Vector2(0.007, 0.007)
		quad.material = dmat
		dust.draw_pass_1 = quad
		root.add_child(dust)

	# ------------------------------------------------------------------
	# 8. Player at main entrance / concourse looking down Platform 1 into L185
	# ------------------------------------------------------------------
	var player_scn: PackedScene = load("res://scenes/player/player.tscn")
	var player := player_scn.instantiate() as CharacterBody3D
	player.name = "Player"
	# Platform 1 centreline X = -2.85, inside main entrance on south concourse (z = +15.4), clear sightline north
	player.position = Vector3(-2.85, 0.05, 15.4)
	player.rotation_degrees = Vector3(0.0, 4.0, 0.0)
	player.set("opening_fov", 0.0)
	player.set("opening_pitch_deg", 0.0)
	player.set("opening_roll_deg", 0.0)
	root.add_child(player)

	_set_owner_recursive(root, root)
	DirAccess.make_dir_recursive_absolute("res://scenes/main")
	var ps := PackedScene.new()
	var perr := ps.pack(root)
	assert(perr == OK, "Failed packing level185_pilot.tscn")
	var serr := ResourceSaver.save(ps, "res://scenes/main/level185_pilot.tscn")
	assert(serr == OK, "Failed saving level185_pilot.tscn")
	root.free()
	print("Successfully assembled res://scenes/main/level185_pilot.tscn")
	quit(0)


func _set_owner_recursive(node: Node, owner_root: Node) -> void:
	for child in node.get_children():
		child.owner = owner_root
		if child.scene_file_path.is_empty():
			_set_owner_recursive(child, owner_root)
