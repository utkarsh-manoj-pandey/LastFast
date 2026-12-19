shader_type canvas_item;

// Subtle dot-matrix scanline glow for station indicator boards.
uniform float scan_density = 180.0;
uniform float flicker_strength = 0.06;
uniform float time_sec = 0.0;

void fragment() {
	vec4 base = COLOR;
	float row = sin(UV.y * scan_density * 3.14159) * 0.5 + 0.5;
	float col = sin(UV.x * scan_density * 4.2) * 0.5 + 0.5;
	float dot_mask = mix(0.72, 1.0, row * col);
	float flick = 1.0 - flicker_strength * (0.5 + 0.5 * sin(time_sec * 37.0) * sin(time_sec * 11.3));
	COLOR = vec4(base.rgb * dot_mask * flick, base.a);
}
