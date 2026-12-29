@tool
extends EditorScenePostImport

## Unified Godot 4.8 + Blender 5.x glTF (.glb) Post-Import Script.
## Automatically maps any glTF material slot named "mat_*" to res://materials/<name>.tres
## (preserving all custom world-space shaders on re-export from Blender!), sets GI_MODE_STATIC,
## and applies shadow-casting conventions for ceiling T-bars and luminous diffusers.
## Note: alpha-transparent glass materials (L185 skylight / train windows) never cast shadows via Forward+ alpha pipeline.

const MATERIALS_DIR := "res://materials/"


func _post_import(scene: Node) -> Object:
	_process_node(scene)
	return scene


func _process_node(node: Node) -> void:
	if node is MeshInstance3D:
		var mi := node as MeshInstance3D
		mi.gi_mode = GeometryInstance3D.GI_MODE_STATIC

		var lname := mi.name.to_lower()
		if "ceiling_tbar" in lname or "troffer_diffuser" in lname or "ceiling_hvac" in lname or "floor_ao_" in lname or "skylight_glass" in lname or "window_glass" in lname:
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		if "floor_ao_" in lname:
			mi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED

		if mi.mesh:
			for surf_idx in range(mi.mesh.get_surface_count()):
				var surf_mat: Material = mi.mesh.surface_get_material(surf_idx)
				if surf_mat == null:
					continue
				# Strip Blender ".001" numeric suffixes if any accidentally sneak in
				var mat_name := surf_mat.resource_name.split(".")[0]
				var ext_path := MATERIALS_DIR + mat_name + ".tres"
				if ResourceLoader.exists(ext_path):
					var ext_mat: Material = load(ext_path)
					if ext_mat:
						mi.mesh.surface_set_material(surf_idx, ext_mat)

	for child in node.get_children():
		_process_node(child)
