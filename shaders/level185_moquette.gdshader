shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

#include "res://shaders/level185_surface.gdshaderinc"

// Close-range BR wool moquette with grazing-angle pile sheen and mip-safe yarns.
uniform sampler2D fabric_albedo : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D fabric_normal : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D fabric_roughness : hint_roughness_r, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 fabric_tint : source_color = vec3(0.96, 0.97, 1.0);
uniform float uv_scale = 1.35;
uniform float normal_strength : hint_range(0.0, 2.0) = 0.48;
uniform float pile_sheen : hint_range(0.0, 1.0) = 0.16;


void fragment() {
	vec2 fabric_uv = UV * uv_scale;
	float footprint = max(length(dFdx(fabric_uv)), length(dFdy(fabric_uv)));
	float ndv = clamp(abs(dot(NORMAL, VIEW)), 0.0, 1.0);
	float grazing = 1.0 - smoothstep(0.10, 0.56, ndv);
	float bias = clamp(grazing * 0.48 + smoothstep(0.004, 0.035, footprint) * 0.65, 0.0, 1.2);
	float detail = clamp((1.0 - smoothstep(0.015, 0.12, footprint)) * (1.0 - grazing * 0.6), 0.12, 1.0);
	vec3 col = texture(fabric_albedo, fabric_uv, bias).rgb * fabric_tint;
	float rough = texture(fabric_roughness, fabric_uv, bias).r;
	float velvet = pow(max(1.0 - ndv, 0.0001), 3.0) * pile_sheen;
	NORMAL = l185_sampled_view_normal(fabric_normal, fabric_uv, VERTEX, NORMAL, normal_strength, detail);
	ALBEDO = clamp(col * (0.98 + velvet * 0.35), vec3(0.015), vec3(0.88));
	ROUGHNESS = clamp(rough - velvet * 0.10 + footprint * 0.22, 0.72, 0.98);
	SPECULAR = 0.26 + velvet * 0.14;
	// Velvet pile sheen is expressed through SPECULAR/ROUGHNESS grazing response;
	// Godot 4 custom spatial shaders do not expose SHEEN as a direct output.
	AO = 1.0;
	AO_LIGHT_AFFECT = 0.20;
}
