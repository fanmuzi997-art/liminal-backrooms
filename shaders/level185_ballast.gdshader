shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

#include "res://shaders/level185_surface.gdshaderinc"

// Layered angular granite ballast with baked crevice AO and restrained track grime.
uniform sampler2D gravel_albedo : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D gravel_normal : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D gravel_roughness : hint_roughness_r, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D gravel_ao : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 tint : source_color = vec3(0.94, 0.91, 0.87);
uniform float uv_scale = 0.62;
uniform float normal_strength : hint_range(0.0, 2.0) = 0.72;

varying vec3 v_wp;


void vertex() {
	v_wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}


float l185_track_center(float x) {
	float best = 1000.0;
	best = min(best, abs(x + 23.1));
	best = min(best, abs(x + 15.0));
	best = min(best, abs(x + 6.9));
	best = min(best, abs(x - 6.9));
	best = min(best, abs(x - 15.0));
	best = min(best, abs(x - 23.1));
	return best;
}


void fragment() {
	vec2 p = v_wp.xz * uv_scale;
	mat2 rot = mat2(vec2(0.8, -0.6), vec2(0.6, 0.8));
	vec2 p2 = (rot * v_wp.xz) * (uv_scale * 1.37) + vec2(3.7, 9.1);
	float blend_w = l185_noise2(v_wp.xz * 0.21);
	float bw = smoothstep(0.30, 0.70, blend_w);
	vec2 dx1 = dFdx(p);
	vec2 dy1 = dFdy(p);
	vec2 dx2 = dFdx(p2);
	vec2 dy2 = dFdy(p2);
	vec3 g = mix(textureGrad(gravel_albedo, p, dx1, dy1).rgb,
		textureGrad(gravel_albedo, p2, dx2, dy2).rgb, bw);
	float r = mix(textureGrad(gravel_roughness, p, dx1, dy1).r,
		textureGrad(gravel_roughness, p2, dx2, dy2).r, bw);
	float ao1 = mix(textureGrad(gravel_ao, p, dx1, dy1).r,
		textureGrad(gravel_ao, p2, dx2, dy2).r, bw);
	vec3 n1 = l185_sampled_view_normal(gravel_normal, p, VERTEX, NORMAL, normal_strength, 1.0);
	vec3 n2 = l185_sampled_view_normal(gravel_normal, p2, VERTEX, NORMAL, normal_strength, 1.0);
	vec3 nn = mix(n1, n2, bw);
	NORMAL = dot(nn, nn) > 1e-16 ? normalize(nn) : NORMAL;

	float xc = l185_track_center(v_wp.x);
	float centre_dust = (1.0 - smoothstep(0.10, 0.58, xc))
		* (0.48 + 0.52 * l185_noise2(vec2(v_wp.z * 0.26, v_wp.x * 1.7)));
	float chair = 1.0 - smoothstep(0.035, 0.24, abs(xc - 0.7525));
	float chair_z = abs(fract((v_wp.z - 0.35) / 0.65 + 0.5) - 0.5) * 0.65;
	chair *= 1.0 - smoothstep(0.07, 0.22, chair_z);
	vec3 col = g * tint * 1.12;
	col = mix(col, col * vec3(0.63, 0.61, 0.58), centre_dust * 0.38);
	col = mix(col, col * vec3(1.05, 0.86, 0.72), chair * 0.22);
	float footprint = max(length(dx1), length(dx2));
	float rough = r + centre_dust * 0.025 + clamp(footprint * 0.8, 0.0, 0.07);
	ALBEDO = clamp(col, vec3(0.025), vec3(0.82));
	ROUGHNESS = clamp(rough, 0.66, 0.98);
	SPECULAR = 0.31;
	AO = clamp(ao1 * (1.0 - centre_dust * 0.06), 0.28, 1.0);
	AO_LIGHT_AFFECT = 0.42;
}
