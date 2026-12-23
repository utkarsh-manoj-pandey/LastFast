shader_type spatial;
render_mode unshaded, cull_back;

// Turns a small text viewport into a dot-matrix LED sign.
uniform sampler2D src : filter_nearest, repeat_disable;
uniform vec2 cells = vec2(192.0, 24.0);
uniform vec3 lit = vec3(1.0, 0.24, 0.05);
uniform vec3 unlit = vec3(0.028, 0.012, 0.008);
uniform float energy = 2.6;
uniform float glitch = 0.0;

float hash(vec2 p) {
	return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453);
}

void fragment() {
	vec2 g = UV * cells;
	vec2 c = floor(g);
	vec2 f = fract(g) - 0.5;
	float on = step(0.45, texture(src, (c + 0.5) / cells).r);
	if (glitch > 0.0) {
		on = abs(on - step(1.0 - glitch * 0.35, hash(c + floor(TIME * 9.0))));
	}
	// Dots melt into an even glow when each cell is smaller than a pixel (no shimmer at distance).
	float px = max(length(dFdx(g)), length(dFdy(g)));
	float dot_m = mix(1.0 - smoothstep(0.30, 0.46, length(f)), 0.55, smoothstep(0.35, 0.9, px));
	ALBEDO = mix(unlit, lit * energy, on * dot_m);
}
