shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

#include "res://shaders/level185_surface.gdshaderinc"

// Victorian London yellow stock brick: original 215 x 65 mm running bond,
// calibrated clay maps, continuous projected UVs and explicit per-brick gradients.

group_uniforms maps;
uniform sampler2D clay_albedo : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D clay_normal : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D clay_roughness : hint_roughness_r, filter_linear_mipmap_anisotropic, repeat_enable;

group_uniforms bond;
uniform bool geometry_bond = false;
uniform float brick_width = 0.225;
uniform float brick_height = 0.075;
uniform float mortar_width = 0.010;
uniform float clay_tile_m = 0.30;

group_uniforms palette;
uniform vec3 tint_buff : source_color = vec3(0.70, 0.56, 0.40);
uniform vec3 tint_warm : source_color = vec3(0.62, 0.45, 0.31);
uniform vec3 tint_burnt : source_color = vec3(0.38, 0.29, 0.23);
uniform vec3 mortar_tint : source_color = vec3(0.46, 0.43, 0.37);

group_uniforms weathering;
uniform float soot_strength : hint_range(0.0, 1.0) = 0.28;
uniform float base_damp_strength : hint_range(0.0, 1.0) = 0.38;
uniform float damp_base_y = 0.0;
uniform float overhang_shadow_y = -1000.0;
uniform float bump_scale : hint_range(0.0, 2.0) = 0.85;
uniform float clay_normal_strength : hint_range(0.0, 2.0) = 0.65;

varying vec3 v_wp;
varying vec3 v_wn;
varying vec3 v_lp;


void vertex() {
	v_wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_wn = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
	v_lp = VERTEX;
}


void fragment() {
	vec2 planar = l185_project_uv(v_wp, v_wn, 1.0);
	float top_face = smoothstep(0.68, 0.90, abs(v_wn.y));
	float row_f = planar.y / brick_height;
	float row = floor(row_f);
	float fy = fract(row_f);
	float shift = 0.5 * mod(row, 2.0);
	float col_f = planar.x / brick_width + shift;
	float col = floor(col_f);
	float fx = fract(col_f);
	vec2 bid = vec2(col, row);
	float mx = min(fx, 1.0 - fx) * brick_width;
	float my = min(fy, 1.0 - fy) * brick_height;
	float edge_d = min(mx, my);
	float mortar = 1.0 - smoothstep(mortar_width * 0.34, mortar_width * 0.69, edge_d);
	float use_uv = geometry_bond ? 1.0 : 0.0;
	mortar *= 1.0 - use_uv;

	float h1 = l185_hash21(bid + vec2(1.7, 3.1));
	float h2 = l185_hash21(bid + vec2(17.3, 9.2));
	float h3 = l185_hash21(bid + vec2(41.1, 7.7));
	// Physical voussoirs have their own world-bucket identity despite repeated UVs.
	vec3 vb = floor(v_wp * vec3(3.2, 4.0, 3.2));
	float vh1 = l185_hash21(vb.xz + vb.y * 7.31);
	float vh2 = l185_hash21(vb.zy + vb.x * 3.17);
	h1 = mix(h1, vh1, use_uv);
	h2 = mix(h2, vh2, use_uv);

	vec2 brick_uv = vec2(fx, fy) * vec2(0.70, 0.25) + vec2(h1 * 5.13, h2 * 7.71);
	vec2 voussoir_uv = UV * 0.65 + vec2(h1 * 3.17, h2 * 4.31);
	vec2 sample_uv = mix(brick_uv, voussoir_uv, use_uv);
	vec2 uv_cont = planar / clay_tile_m;
	// Bounded derivatives retain fine clay near joints instead of mip-collapse halos.
	vec2 sample_dx = clamp(dFdx(sample_uv), vec2(-0.025), vec2(0.025));
	vec2 sample_dy = clamp(dFdy(sample_uv), vec2(-0.025), vec2(0.025));
	vec3 clay_c = textureGrad(clay_albedo, sample_uv, sample_dx, sample_dy).rgb;
	float clay_r = textureGrad(clay_roughness, sample_uv, sample_dx, sample_dy).r;
	vec3 clay_detail = clamp(clay_c / vec3(0.575), vec3(0.70), vec3(1.32));

	vec3 brick_col = mix(tint_buff, tint_warm, h1 * 0.78);
	float burnt_mask = smoothstep(0.14, 0.055, h2);
	brick_col = mix(brick_col, tint_burnt, burnt_mask * 0.64);
	brick_col *= (0.90 + 0.20 * h3) * mix(clay_detail, clay_c * 1.48, use_uv);
	brick_col = mix(brick_col, brick_col * vec3(1.04, 1.015, 0.97), use_uv * 0.65);
	vec3 mortar_col = mortar_tint * (0.87 + 0.23 * clay_detail.r);
	vec3 col_out = mix(brick_col, mortar_col, mortar);

	float soot_noise = l185_fbm(planar * 0.33 + vec2(4.1, 8.7));
	float rain = l185_noise2(vec2(planar.x * 4.5 + soot_noise, planar.y * 0.16));
	float soot_mask = smoothstep(0.47, 0.80, soot_noise) * soot_strength * 0.62;
	soot_mask += smoothstep(0.67, 0.94, rain) * soot_strength * 0.17;
	soot_mask += smoothstep(4.1, 6.2, v_wp.y) * soot_strength * 0.24;
	col_out = mix(col_out, vec3(0.105, 0.092, 0.087), clamp(soot_mask, 0.0, 0.40));

	float damp_n = l185_fbm(planar * 0.72 + vec2(19.0, 2.0));
	float local_y = v_wp.y - damp_base_y;
	float damp_line = 0.22 + 0.55 * damp_n;
	float base_damp = (1.0 - smoothstep(-0.01, damp_line, local_y)) * base_damp_strength;
	base_damp *= 1.0 - top_face;
	col_out *= mix(vec3(1.0), vec3(0.66, 0.64, 0.59), clamp(base_damp, 0.0, 0.58));
	float coping_shadow = exp(-max(local_y - overhang_shadow_y, 0.0) * 14.0)
		* step(overhang_shadow_y - 0.02, local_y) * (1.0 - top_face);
	col_out *= 1.0 - coping_shadow * 0.22;
	float foot_crease = (1.0 - smoothstep(0.0, 0.065, local_y)) * step(-0.01, local_y);
	col_out *= 1.0 - foot_crease * 0.17 * (1.0 - top_face);

	float detail = l185_detail_fade(uv_cont, clamp(abs(dot(NORMAL, VIEW)), 0.0, 1.0));
	vec3 tex_n = l185_sampled_view_normal(clay_normal, sample_uv, VERTEX, NORMAL,
		clay_normal_strength, detail);
	float bevel_h = smoothstep(mortar_width * 0.55, mortar_width * 1.65, edge_d);
	float micro_h = dot(clay_c, vec3(0.299, 0.587, 0.114)) * 0.00045;
	float relief_h = mix(bevel_h * 0.0028 + micro_h, micro_h, use_uv);
	vec3 relief_n = l185_height_normal(relief_h, VERTEX, NORMAL, bump_scale * detail);
	vec3 n_out = relief_n + (tex_n - NORMAL) * 0.72;
	NORMAL = dot(n_out, n_out) > 1e-16 ? normalize(n_out) : NORMAL;

	float rough = mix(0.76 + (clay_r - 0.80) * 0.46 + h3 * 0.035, 0.95, mortar);
	rough += soot_mask * 0.08 - base_damp * 0.10;
	ROUGHNESS = clamp(rough, 0.54, 0.98);
	ALBEDO = clamp(col_out, vec3(0.025), vec3(0.88));
	SPECULAR = mix(0.32, 0.39, clamp(base_damp, 0.0, 1.0));
	AO = mix(1.0, 0.76, mortar) * (1.0 - foot_crease * 0.10) * (1.0 - coping_shadow * 0.10);
	AO_LIGHT_AFFECT = 0.34;
}
