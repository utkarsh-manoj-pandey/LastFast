shader_type spatial;
render_mode ambient_light_disabled, specular_disabled, cull_disabled, depth_prepass_alpha;

#include "res://assets/shaders/shd_scenery.gdshaderinc"

uniform float cut = 0.45;
uniform float wind = 0.05;

void vertex() {
	vec3 w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	float far_end = 1.0 - UV.y;
	VERTEX.x += sin(TIME * 1.6 + w.z * 0.7 + w.y * 0.4) * wind * (0.3 + far_end);
	VERTEX.z += cos(TIME * 1.1 + w.x * 0.8) * wind * 0.6 * (0.3 + far_end);
	v_world = w;
}

void fragment() {
	vec4 t = texture(tex_alb, UV);
	vec3 alb = t.rgb * tint;
	vec3 n_w = normalize(vec3(-sign(v_world.x) * 0.6, 0.8, 0.0));
	vec3 lit = unpack_light(COLOR.rgb) * light_gain + sky_light + train_col * train_light(n_w) * train_gain;
	ALBEDO = alb;
	ROUGHNESS = rough;
	EMISSION = alb * lit;
	ALPHA = t.a;
	ALPHA_SCISSOR_THRESHOLD = cut;
	FOG = vec4(haze_col, 1.0 - exp(-length(VERTEX) * haze));
}
