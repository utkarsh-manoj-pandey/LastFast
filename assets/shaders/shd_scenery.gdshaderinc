// Shared by shd_scenery and shd_scenery_leaf: land outside the train. Light of the street lamps is
// baked into COLOR (square-root packed); the train's own windows and doors throw their light on
// whatever slides past; distance fades into the glow of the low cloud.

const float LIGHT_RANGE = 8.0;

uniform sampler2D tex_alb : source_color, filter_linear_mipmap_anisotropic, repeat_enable, hint_default_white;
uniform sampler2D tex_emi : source_color, filter_linear_mipmap_anisotropic, repeat_enable, hint_default_black;
uniform sampler2D tex_nrm : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D tex_wet : filter_linear_mipmap, repeat_enable, hint_default_black;
uniform sampler2D tex_openings : filter_linear_mipmap, repeat_enable, hint_default_black; // one coach along Z: R windows, G doors
uniform vec3 tint = vec3(1.0);
uniform float rough = 0.8;
uniform float nrm_depth = 0.0;
uniform float wet = 0.0;
uniform float emi_gain = 1.0;
uniform float light_gain = 1.0;
uniform float sodium_colour : hint_range(0.0, 1.0) = 0.74;
uniform float paint_scale = 1.0;       // plain paints are stored ×4
uniform vec3 sky_light = vec3(0.050, 0.046, 0.044);
uniform vec3 haze_col = vec3(0.034, 0.029, 0.026);
uniform float haze = 0.010;            // per metre
uniform vec3 train_col = vec3(0.92, 1.0, 0.93);
uniform float train_gain = 1.0;        // 0 while the coach is dark
uniform float coach_len = 21.0;

varying vec3 v_world;

vec3 unpack_light(vec3 c) {
	vec3 l = c * c * LIGHT_RANGE;
	return mix(vec3(dot(l, vec3(0.30, 0.59, 0.11))), l, sodium_colour); // the eye adapts to sodium light
}

// The tubes in the coach shine through the real window and door openings: slanted patches that run
// along with the train over ballast, walls and the next track.
float train_light(vec3 n_w) {
	float side = sign(v_world.x);
	float ax = abs(v_world.x);
	if (ax < 1.9) {
		return 0.0;
	}
	vec3 lamp = vec3(side * 0.45, 2.25, v_world.z);
	float t = (1.83 - 0.45) / (ax - 0.45);
	float h = mix(lamp.y, v_world.y, t);
	float soft = 0.05 + 0.10 / max(t, 0.02) * 0.10;
	float lod = clamp(log2(1.0 / max(t, 0.02)), 0.0, 6.0);
	vec2 op = textureLod(tex_openings, vec2(v_world.z / coach_len + 0.5, 0.5), lod).rg;
	float win = op.r * smoothstep(0.89 - soft, 0.89 + soft, h) * (1.0 - smoothstep(1.60 - soft, 1.60 + soft, h));
	float door = op.g * smoothstep(-0.02 - soft, soft, h) * (1.0 - smoothstep(1.94 - soft, 1.94 + soft, h));
	vec3 d = lamp - v_world;
	float d2 = dot(d, d);
	float facing = max(dot(n_w, d / sqrt(d2)), 0.0) * 0.8 + 0.2;
	return max(win, door) * facing * 9.0 / (4.0 + d2);
}
