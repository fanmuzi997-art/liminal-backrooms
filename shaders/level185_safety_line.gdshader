shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

#include "res://shaders/level185_surface.gdshaderinc"

// Worn BR safety-line traffic paint, registered to the same metric flagstone bed.
uniform sampler2D paint_normal : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D paint_roughness : hint_roughness_r, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D stone_albedo : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 paint_tint : source_color = vec3(0.80, 0.61, 0.21);
uniform float paint_tile_m = 0.45;
uniform float wear_amount : hint_range(0.0, 1.0) = 0.52;

varying vec3 v_wp;
varying vec3 v_wn;


void vertex() {
	v_wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_wn = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}


void fragment() {
	vec2 uv = l185_project_uv(v_wp, v_wn, paint_tile_m);
	float lane_coord = abs(mod(v_wp.x + 2.25, 4.5) - 2.25);
	float traffic = (1.0 - smoothstep(0.45, 1.15, lane_coord)) * 0.32 + 0.68;
	float scratches = l185_noise2(vec2(v_wp.x * 120.0, v_wp.z * 2.6));
	float chips = l185_fbm(v_wp.xz * 34.0 + vec2(9.0, 4.0));
	float wear = smoothstep(0.52, 0.76, chips + scratches * 0.10) * wear_amount * traffic;
	float fine_edge = (l185_noise2(v_wp.xz * 210.0) - 0.5) * 0.035;
	wear = clamp(wear + fine_edge, 0.0, 0.72);
	vec3 stone = l185_tex_grad(stone_albedo, v_wp.xz / 0.78).rgb * vec3(0.75, 0.72, 0.66);
	vec3 paint = paint_tint * (0.94 + chips * 0.10 + scratches * 0.035);
	vec3 col = mix(paint, stone, wear);
	float detail = l185_detail_fade(uv, clamp(abs(dot(NORMAL, VIEW)), 0.0, 1.0));
	NORMAL = l185_sampled_view_normal(paint_normal, uv, VERTEX, NORMAL, 0.30, detail);
	float pr = l185_tex_grad(paint_roughness, uv).r;
	ALBEDO = clamp(col, vec3(0.04), vec3(0.88));
	ROUGHNESS = clamp(pr * 1.24 + wear * 0.28, 0.48, 0.94);
	SPECULAR = mix(0.36, 0.30, wear);
	AO = 1.0;
	AO_LIGHT_AFFECT = 0.2;
}
