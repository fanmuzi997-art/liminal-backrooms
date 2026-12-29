shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_disabled, diffuse_burley, specular_schlick_ggx;

#include "res://shaders/level185_surface.gdshaderinc"

// Real train-window reflection/transmission balance. All window meshes retain
// their post-import SHADOW_CASTING_SETTING_OFF state.
uniform vec3 glass_tint : source_color = vec3(0.64, 0.72, 0.75);
uniform float base_alpha : hint_range(0.0, 1.0) = 0.16;
uniform float dust_amount : hint_range(0.0, 1.0) = 0.20;
uniform float fresnel_power = 4.0;

varying vec3 v_wp;
varying vec3 v_wn;


void vertex() {
	v_wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_wn = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}


void fragment() {
	vec2 uv = l185_project_uv(v_wp, v_wn, 1.0);
	float grime = l185_fbm(uv * 2.7 + vec2(3.7, 8.1));
	float streak = l185_noise2(vec2(uv.x * 10.0, uv.y * 0.28));
	float dust = smoothstep(0.49, 0.77, grime) * 0.70 + smoothstep(0.70, 0.94, streak) * 0.30;
	dust *= dust_amount;
	float ndv = clamp(abs(dot(NORMAL, VIEW)), 0.001, 1.0);
	float fres = pow(max(1.0 - ndv, 0.0001), fresnel_power);
	float alpha = base_alpha + fres * 0.68 + dust * 0.17;
	ALBEDO = glass_tint * mix(vec3(1.0), vec3(0.80, 0.78, 0.72), dust);
	ROUGHNESS = clamp(0.065 + dust * 0.23, 0.05, 0.34);
	SPECULAR = 0.52;
	ALPHA = clamp(alpha, 0.12, 0.86);
	EMISSION = vec3(0.035, 0.040, 0.043) * fres;
}
