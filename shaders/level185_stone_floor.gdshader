shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

#include "res://shaders/level185_surface.gdshaderinc"

// York stone platform flags. Slab IDs may jump, but sampling gradients are
// derived from continuous world XZ; no joint mip bleed or normal-map omissions.

uniform sampler2D stone_albedo : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D stone_normal : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D stone_roughness : hint_roughness_r, filter_linear_mipmap_anisotropic, repeat_enable;
uniform float slab_h = 0.60;
uniform float joint_w = 0.007;
uniform float stone_tile_m = 0.78;
uniform vec3 tint_light : source_color = vec3(0.62, 0.58, 0.52);
uniform vec3 tint_dark : source_color = vec3(0.49, 0.45, 0.40);
uniform vec3 joint_tint : source_color = vec3(0.22, 0.20, 0.18);
uniform float damp_amount : hint_range(0.0, 1.0) = 0.42;
uniform float normal_strength : hint_range(0.0, 2.0) = 0.58;

varying vec3 v_wp;
varying vec3 v_wn;


void vertex() {
	v_wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_wn = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}


void fragment() {
	vec2 p = v_wp.xz;
	float row = floor(p.y / slab_h);
	float fy = fract(p.y / slab_h);
	float row_shift = l185_hash21(vec2(row, 8.13)) * 0.72;
	float u = p.x + row_shift;
	// Fixed nominal 0.90m coursing with staggered rows; per-slab texture offset,
	// colour and micro-tilt provide natural variation without cumulative layout error.
	float base_id = floor(u / 0.90);
	float width = 0.90;
	float start = float(base_id) * 0.90;
	vec2 sid = vec2(base_id, row);
	float lx = u - start;
	float edge_x = min(lx, width - lx);
	float edge_y = min(fy, 1.0 - fy) * slab_h;
	float edge_d = min(edge_x, edge_y);
	float joint = 1.0 - smoothstep(joint_w * 0.40, joint_w * 0.88, edge_d);
	float bevel = smoothstep(joint_w * 0.8, joint_w * 3.8, edge_d);
	float h1 = l185_hash21(sid + vec2(3.7, 9.1));
	float h2 = l185_hash21(sid + vec2(21.3, 5.7));
	float h3 = l185_hash21(sid + vec2(55.1, 2.3));

	vec2 uv_cont = p / stone_tile_m;
	vec2 uv = uv_cont + vec2(h1 * 5.7, h2 * 6.3);
	vec2 dx = dFdx(uv_cont);
	vec2 dy = dFdy(uv_cont);
	vec3 st = textureGrad(stone_albedo, uv, dx, dy).rgb;
	float sr = textureGrad(stone_roughness, uv, dx, dy).r;
	vec3 mineral = clamp(st / vec3(0.70), vec3(0.74), vec3(1.28));
	vec3 base_col = mix(tint_dark, tint_light, 0.25 + h3 * 0.72) * mineral;
	base_col *= 0.93 + h1 * 0.13;
	base_col *= mix(vec3(0.93, 0.925, 0.90), vec3(1.025, 1.01, 0.98), h2);

	float macro = l185_fbm(p * 0.18 + vec2(7.0, 3.0));
	float fine_damp = l185_noise2(p * 0.53 - vec2(2.0, 5.0));
	float damp = smoothstep(0.49, 0.73, macro * 0.82 + fine_damp * 0.18) * damp_amount;
	float lane_coord = abs(mod(p.x + 2.25, 4.5) - 2.25);
	float foot_wear = (1.0 - smoothstep(0.32, 1.02, lane_coord)) * (0.64 + 0.36 * macro);
	base_col *= mix(vec3(1.0), vec3(0.78, 0.775, 0.745), damp);
	base_col *= 1.0 + foot_wear * 0.035;
	base_col = mix(base_col, joint_tint * (0.86 + st.r * 0.22), joint);

	float detail = l185_detail_fade(uv_cont, clamp(abs(dot(NORMAL, VIEW)), 0.0, 1.0));
	vec3 tex_n = l185_sampled_view_normal(stone_normal, uv, VERTEX, NORMAL,
		normal_strength, detail);
	vec2 tilt = vec2(h1 - 0.5, h2 - 0.5) * 0.010 * (1.0 - joint);
	float relief_h = bevel * 0.0019 + st.r * 0.00020 + dot(p, tilt) * 0.00008;
	vec3 relief_n = l185_height_normal(relief_h, VERTEX, NORMAL, 0.64 * detail);
	vec3 n_out = relief_n + (tex_n - NORMAL) * 0.68;
	NORMAL = dot(n_out, n_out) > 1e-16 ? normalize(n_out) : NORMAL;

	float footprint = max(length(dx), length(dy));
	float spec_aa = clamp(footprint * 0.75, 0.0, 0.09);
	float rough = 0.77 + (sr - 0.78) * 0.48 - damp * 0.23 - foot_wear * 0.12;
	rough = mix(rough, 0.94, joint) + spec_aa;
	ALBEDO = clamp(base_col, vec3(0.03), vec3(0.87));
	ROUGHNESS = clamp(rough, 0.40, 0.98);
	SPECULAR = mix(0.35, 0.43, clamp(damp + foot_wear * 0.35, 0.0, 1.0));
	AO = mix(1.0, 0.78, joint);
	AO_LIGHT_AFFECT = 0.34;
}
