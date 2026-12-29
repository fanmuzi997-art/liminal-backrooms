shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

#include "res://shaders/level185_surface.gdshaderinc"

// Non-metallic British Rail coach enamel. Local Y anchors weathering to the
// vehicle irrespective of consist placement or 180-degree locomotive rotation.
uniform sampler2D paint_normal : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D paint_roughness : hint_roughness_r, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 base_tint : source_color = vec3(0.17, 0.30, 0.48);
uniform float tile_m = 0.82;
uniform float normal_strength : hint_range(0.0, 2.0) = 0.38;
uniform float roughness_base = 0.39;
uniform float clearcoat_weight : hint_range(0.0, 1.0) = 0.20;
uniform float grime_amount : hint_range(0.0, 1.0) = 0.55;
uniform float rain_amount : hint_range(0.0, 1.0) = 0.38;
uniform float soot_amount : hint_range(0.0, 1.0) = 0.0;
uniform float panel_strength : hint_range(0.0, 1.0) = 0.35;
uniform float local_height_offset = 0.0;

varying vec3 v_wp;
varying vec3 v_wn;
varying vec3 v_lp;
varying vec3 v_ln;


void vertex() {
	v_wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_wn = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
	v_lp = VERTEX;
	v_ln = NORMAL;
}


void fragment() {
	vec2 uv = l185_project_uv(v_lp, v_ln, tile_m);
	vec2 world_uv = l185_project_uv(v_wp, v_wn, 1.0);
	float pr = l185_tex_grad(paint_roughness, uv).r;
	float seed = l185_hash21(floor(v_wp.xz / 7.0));
	float macro = l185_fbm(world_uv * 0.37 + vec2(seed * 5.7, seed * 2.9));
	float local_y = v_lp.y + local_height_offset;
	float side = 1.0 - smoothstep(0.38, 0.76, abs(v_ln.y));
	float skirt = (1.0 - smoothstep(1.08, 1.62 + macro * 0.18, local_y)) * side;
	float sill_run = exp(-abs(local_y - 1.79) * 4.8);
	float cant_run = exp(-abs(local_y - 2.80) * 4.0);
	float streak_n = l185_noise2(vec2((v_lp.x + v_lp.z) * 5.6 + seed * 9.0,
		local_y * 0.13 + macro * 0.28));
	float streak = smoothstep(0.59, 0.89, streak_n) * side;
	float runs = streak * clamp(sill_run + cant_run * 0.55, 0.0, 1.0);
	float roof = smoothstep(0.40, 0.86, v_ln.y) * smoothstep(2.70, 3.35, local_y);
	float grime = clamp(skirt * grime_amount + runs * rain_amount * 0.52, 0.0, 0.76);
	float soot = roof * soot_amount * (0.60 + macro * 0.40);

	vec3 col = base_tint * (0.965 + (macro - 0.5) * 0.065);
	col = mix(col, col * vec3(0.64, 0.615, 0.57), grime * 0.64);
	col = mix(col, vec3(0.145, 0.14, 0.135), soot * 0.53);
	float panel_z = abs(fract((v_lp.z + 0.15) / 2.85 + 0.5) - 0.5) * 2.85;
	float panel_line = (1.0 - smoothstep(0.006, 0.022, panel_z)) * side;
	float lower_seam = exp(-abs(local_y - 1.18) * 80.0) * side;
	float cavity = clamp(panel_line * 0.055 + lower_seam * 0.035, 0.0, 0.10) * panel_strength;
	col *= 1.0 - cavity;

	float detail = l185_detail_fade(uv, clamp(abs(dot(NORMAL, VIEW)), 0.0, 1.0));
	vec3 tex_n = l185_sampled_view_normal(paint_normal, uv, VERTEX, NORMAL, normal_strength, detail);
	float oil_can = sin(v_lp.z * 1.15 + seed * 3.0) * sin(v_lp.y * 2.3) * 0.00018 * panel_strength;
	vec3 panel_n = l185_height_normal(oil_can, VERTEX, NORMAL, detail);
	vec3 nn = panel_n + (tex_n - NORMAL) * 0.78;
	NORMAL = dot(nn, nn) > 1e-16 ? normalize(nn) : NORMAL;
	float rough = roughness_base + (pr - 0.39) * 0.58 + grime * 0.22 + soot * 0.30 + cavity * 0.6;
	ALBEDO = clamp(col, vec3(0.018), vec3(0.90));
	METALLIC = 0.0;
	ROUGHNESS = clamp(rough, 0.24, 0.93);
	SPECULAR = 0.46;
	CLEARCOAT = clearcoat_weight * (1.0 - grime * 0.75) * (1.0 - soot * 0.85);
	CLEARCOAT_ROUGHNESS = clamp(0.16 + grime * 0.26 + soot * 0.30, 0.12, 0.68);
	AO = 1.0 - cavity * 0.40;
	AO_LIGHT_AFFECT = 0.28;
}
