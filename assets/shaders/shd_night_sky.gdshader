shader_type sky;
render_mode use_quarter_res_pass;

// Low monsoon cloud over a big city: lit from below by sodium lamps, darker overhead, drifting.
// `flash` is lightning somewhere inside it.

uniform vec3 horizon : source_color = vec3(0.20, 0.155, 0.12);
uniform vec3 zenith : source_color = vec3(0.045, 0.045, 0.055);
uniform float energy = 0.30;
uniform float flash = 0.0;
uniform sampler2D tex_cloud : filter_linear_mipmap, repeat_enable;

void sky() {
	float up = max(EYEDIR.y, 0.0);
	vec3 c = mix(horizon, zenith, pow(up, 0.45));
	if (EYEDIR.y > 0.01) {
		vec2 uv = EYEDIR.xz / (EYEDIR.y + 0.18) * 0.11;
		float n = texture(tex_cloud, uv + vec2(TIME * 0.0012, 0.0)).r * 0.65 + texture(tex_cloud, uv * 2.7 - vec2(0.0, TIME * 0.002)).r * 0.35;
		c *= 0.62 + 0.85 * smoothstep(0.25, 0.85, n) * (1.0 - 0.5 * up);
		c += vec3(0.55, 0.62, 0.80) * flash * smoothstep(0.35, 0.9, n);
	}
	COLOR = c * energy;
}
