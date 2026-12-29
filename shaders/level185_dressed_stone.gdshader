shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

#include "res://shaders/level185_surface.gdshaderinc"

// Fine-grained dressed York/Portland stone for coping, sills and string courses.
uniform sampler2D stone_albedo : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D stone_normal : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D stone_roughness : hint_roughness_r, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 stone_tint : source_color = vec3(0.74, 0.70, 0.62);
uniform float tile_m = 0.78;
uniform float normal_strength : hint_range(0.0, 2.0) = 0.58;
uniform float weathering : hint_range(0.0, 1.0) = 0.30;
uniform float base_soil = 0.0;
uniform bool ground_weathering = false;

varying vec3 v_wp;
varying vec3 v_wn;


void vertex() {
	v_wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_wn = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}


void fragment() {
	vec2 uv = l185_project_uv(v_wp, v_wn, tile_m);
	vec3 st = l185_tex_grad(stone_albedo, uv).rgb;
	float sr = l185_tex_grad(stone_roughness, uv).r;
	float up = smoothstep(0.35, 0.88, v_wn.y);
	float rain = l185_noise2(vec2((v_wp.x + v_wp.z) * 6.0, v_wp.y * 0.18));
	float rain_mask = smoothstep(0.62, 0.92, rain) * (1.0 - up) * weathering;
	float macro = l185_fbm(v_wp.xz * 0.43 + vec2(v_wp.y * 0.13, 2.7));
	float ground = ground_weathering ? (1.0 - smoothstep(0.0, 0.25, v_wp.y)) : 0.0;
	vec3 col = stone_tint * clamp(st / vec3(0.70), vec3(0.77), vec3(1.25));
	col *= 0.97 + (macro - 0.5) * 0.11;
	col = mix(col, col * vec3(0.72, 0.71, 0.67), rain_mask * 0.40);
	col = mix(col, col * vec3(0.76, 0.74, 0.69), ground * base_soil);
	float detail = l185_detail_fade(uv, clamp(abs(dot(NORMAL, VIEW)), 0.0, 1.0));
	NORMAL = l185_sampled_view_normal(stone_normal, uv, VERTEX, NORMAL, normal_strength, detail);
	float rough = 0.76 + (sr - 0.78) * 0.50 + rain_mask * 0.07 + ground * base_soil * 0.08;
	ALBEDO = clamp(col, vec3(0.035), vec3(0.90));
	ROUGHNESS = clamp(rough, 0.48, 0.96);
	SPECULAR = 0.35;
	AO = 1.0;
	AO_LIGHT_AFFECT = 0.25;
}
