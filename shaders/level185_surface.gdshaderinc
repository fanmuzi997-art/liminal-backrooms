// Shared, NaN-safe surface utilities for Level 185 materials.
// Texture coordinates remain continuous in world/object space; discontinuous
// per-block texture offsets always use explicit gradients.

float l185_hash21(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

float l185_noise2(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
	float a = l185_hash21(i);
	float b = l185_hash21(i + vec2(1.0, 0.0));
	float c = l185_hash21(i + vec2(0.0, 1.0));
	float d = l185_hash21(i + vec2(1.0, 1.0));
	return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
}

float l185_fbm(vec2 p) {
	float f = 0.0;
	float a = 0.5;
	for (int i = 0; i < 4; i++) {
		f += a * l185_noise2(p);
		p = mat2(vec2(1.62, 1.18), vec2(-1.18, 1.62)) * p + vec2(7.3, 3.1);
		a *= 0.5;
	}
	return f;
}

vec3 l185_project(vec3 p, vec3 n) {
	vec3 an = abs(n);
	if (an.y >= max(an.x, an.z)) {
		return vec3(p.x, p.z, 2.0);
	}
	if (an.x >= an.z) {
		return vec3(p.z, p.y, 0.0);
	}
	return vec3(p.x, p.y, 1.0);
}

vec2 l185_project_uv(vec3 p, vec3 n, float tile_m) {
	return l185_project(p, n).xy / max(tile_m, 0.001);
}

vec4 l185_tex_grad(sampler2D tex, vec2 uv) {
	return textureGrad(tex, uv, dFdx(uv), dFdy(uv));
}

vec3 l185_sampled_view_normal(sampler2D tex, vec2 uv, vec3 view_pos,
		vec3 view_n, float strength, float detail_weight) {
	vec2 dx = dFdx(uv);
	vec2 dy = dFdy(uv);
	vec3 tn = textureGrad(tex, uv, dx, dy).xyz * 2.0 - 1.0;
	tn.xy *= strength * detail_weight;
	vec3 dpdx = dFdx(view_pos);
	vec3 dpdy = dFdy(view_pos);
	vec3 r1 = cross(dpdy, view_n);
	vec3 r2 = cross(view_n, dpdx);
	float det = dot(dpdx, r1);
	if (abs(det) < 1e-12) {
		return view_n;
	}
	// Standard cotangent-frame surface gradient (Mikkelsen 2010).
	// r1/r2 already encode the inverse UV-to-world mapping; no extra 1/det.
	vec3 grad = sign(det) * (tn.x * r1 + tn.y * r2);
	vec3 result = abs(det) * view_n - grad;
	return dot(result, result) > 1e-16 ? normalize(result) : view_n;
}

vec3 l185_height_normal(float height, vec3 view_pos, vec3 view_n, float scale) {
	vec3 dpdx = dFdx(view_pos);
	vec3 dpdy = dFdy(view_pos);
	vec3 r1 = cross(dpdy, view_n);
	vec3 r2 = cross(view_n, dpdx);
	float det = dot(dpdx, r1);
	if (abs(det) < 1e-12) {
		return view_n;
	}
	vec3 grad = sign(det) * (dFdx(height) * r1 + dFdy(height) * r2);
	vec3 result = abs(det) * view_n - scale * grad;
	return dot(result, result) > 1e-16 ? normalize(result) : view_n;
}

float l185_detail_fade(vec2 uv, float ndv) {
	float footprint = max(length(dFdx(uv)), length(dFdy(uv)));
	float grazing = smoothstep(0.12, 0.50, ndv);
	float distance_detail = 1.0 - smoothstep(0.08, 0.65, footprint);
	return clamp(distance_detail * grazing, 0.12, 1.0);
}
