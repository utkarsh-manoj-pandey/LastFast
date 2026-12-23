shader_type spatial;
render_mode ambient_light_disabled, specular_disabled;

#include "res://assets/shaders/shd_scenery.gdshaderinc"

uniform float glow = 0.0;              // 1 = COLOR is the lamp's own light
uniform float water = 0.0;

void vertex() {
	v_world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec3 light = unpack_light(COLOR.rgb);
	float dist = length(VERTEX);
	vec3 n_w = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
	vec3 alb = texture(tex_alb, UV).rgb * tint;
	float r = rough;
	if (nrm_depth > 0.0) {
		vec3 nm = texture(tex_nrm, UV).xyz * 2.0 - 1.0;
		n_w = normalize(n_w + (nm.x * vec3(1.0, 0.0, 0.0) + nm.y * vec3(0.0, 0.0, 1.0)) * nrm_depth * 0.6);
	}
	vec3 view_w = normalize((INV_VIEW_MATRIX * vec4(VIEW, 0.0)).xyz);
	float fres = pow(1.0 - max(dot(n_w, view_w), 0.0), 5.0);
	vec3 shine = vec3(0.0);
	if (wet > 0.0) {
		float w = smoothstep(0.42, 0.62, texture(tex_wet, UV * 0.23).r) * wet;
		alb *= 1.0 - 0.35 * w;
		r = mix(r, 0.08, w);
		shine = (haze_col * 1.6 + light * 0.22) * fres * w;
	}
	if (water > 0.0) {
		// Three ripple sizes at odd angles, so no repeat shows; far water is a smooth mirror.
		vec2 q = mat2(vec2(0.83, 0.56), vec2(-0.56, 0.83)) * UV;
		float a = texture(tex_wet, UV * 0.021 + vec2(TIME * 0.003, 0.0)).r * 0.9
			+ texture(tex_wet, q * 0.083 + vec2(TIME * 0.011, TIME * 0.007)).r * 0.7
			+ texture(tex_wet, q.yx * 0.31 - vec2(TIME * 0.023, 0.0)).r * 0.4 - 1.0;
		a *= exp(-dist * 0.018);
		vec3 wn = normalize(vec3(a * 0.35, 1.0, a * 0.22));
		fres = 0.03 + 0.97 * pow(1.0 - max(dot(wn, view_w), 0.0), 5.0);
		shine = haze_col * fres * (1.4 + a * 2.2);
	}
	vec3 lit = light * light_gain * paint_scale + sky_light * (0.6 + 0.4 * n_w.y);
	lit += train_col * train_light(n_w) * train_gain;
	if (paint_scale < 1.0) {
		// Baked paint: light and colour are already one, so the train's light needs a guess at the paint.
		lit = light * light_gain * paint_scale + (sky_light + train_col * train_light(n_w) * train_gain) * 0.12;
	}
	vec3 emi = texture(tex_emi, UV).rgb * emi_gain;
	ALBEDO = alb * (1.0 - glow);
	ROUGHNESS = r;
	EMISSION = glow > 0.5 ? light : alb * lit + emi + shine;
	// Lamps cut through the haze much further than walls do.
	FOG = vec4(haze_col, 1.0 - exp(-dist * haze * mix(1.0, 0.35, glow)));
}
