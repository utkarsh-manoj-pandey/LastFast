shader_type spatial;
render_mode unshaded, fog_disabled;

// The diffusers of the coach light fittings. Each row along the coach has its own power, so single
// tubes can be dead, buzz, or go out one after another (see CoachLighting).

uniform float row_raw[10];
uniform vec3 light_tint = vec3(0.93, 1.0, 0.93);
uniform float energy = 5.0;

varying float v_z;
varying float v_y;

void vertex() {
	v_z = (MODEL_MATRIX * vec4(VERTEX, 1.0)).z;
	v_y = NORMAL.y;
}

void fragment() {
	int i = clamp(int(round((9.0 - v_z) * 0.5)), 0, 9);
	float along = abs(fract((9.0 - v_z) * 0.5 + 0.5) - 0.5) * 2.0; // 0 middle of the fitting … 1 between rows
	float ends = 1.0 - 0.45 * smoothstep(0.42, 0.60, along);       // tubes darken at their caps
	ALBEDO = light_tint * (energy * row_raw[i] * ends + 0.05);
}
