shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_disabled, diffuse_burley, specular_schlick_ggx;

#include "res://shaders/level185_surface.gdshaderinc"

// Dusty Victorian glazing: accumulated lap dirt, Fresnel reflection and a
// restrained warm forward-scatter lobe. Mesh shadow casting remains OFF.
uniform vec3 glass_tint : source_color = vec3(0.86, 0.85, 0.78);
uniform float base_alpha : hint_range(0.0, 1.0) = 0.11;
uniform float dirt_alpha : hint_range(0.0, 1.0) = 0.24;
uniform vec3 sun_direction = vec3(0.34, -0.86, -0.37);
uniform vec3 scatter_tint : source_color = vec3(1.0, 0.84, 0.60);

varying vec3 v_wp;


void vertex() {
	v_wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}


void fragment() {
	vec2 p = v_wp.xz * 0.42 + vec2(v_wp.y * 0.31, -v_wp.y * 0.19);
	float grime = l185_fbm(p * 2.2);
	float streak = l185_noise2(vec2(p.x * 13.0, p.y * 0.55));
	float lap = fract((v_wp.z + 114.0) / 1.5);
	float lap_seam = 1.0 - smoothstep(0.015, 0.11, min(lap, 1.0 - lap));
	float run_below_lap = (1.0 - smoothstep(0.02, 0.36, lap)) * smoothstep(0.0, 0.045, lap);
	float dirt = clamp(smoothstep(0.39, 0.78, grime) * 0.72
		+ smoothstep(0.68, 0.94, streak) * 0.18
		+ lap_seam * 0.38 + run_below_lap * 0.12, 0.0, 1.0);
	float ndv = clamp(abs(dot(NORMAL, VIEW)), 0.001, 1.0);
	float fres = pow(max(1.0 - ndv, 0.0001), 4.0);
	float a = base_alpha + dirt_alpha * dirt + fres * 0.18;
	vec3 to_camera = normalize(CAMERA_POSITION_WORLD - v_wp);
	vec3 sun_to_surface = normalize(sun_direction);
	float forward = max(dot(-to_camera, sun_to_surface), 0.0);
	float scatter = pow(forward, 14.0);
	ALBEDO = glass_tint * mix(vec3(1.0), vec3(0.78, 0.75, 0.67), dirt * 0.55);
	ROUGHNESS = clamp(0.13 + dirt * 0.34 + lap_seam * 0.08, 0.10, 0.62);
	SPECULAR = 0.50;
	ALPHA = clamp(a, 0.055, 0.69);
	EMISSION = scatter_tint * scatter * (0.035 + dirt * 0.08)
		+ vec3(0.055, 0.052, 0.045) * dirt;
}
