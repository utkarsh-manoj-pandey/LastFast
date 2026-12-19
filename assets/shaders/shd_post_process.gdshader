shader_type canvas_item;

// Single-pass Monsoon PSX+ post-process shader (specs §9.5) + cheap halation glow.
// Runs over the low-res SubViewportContainer with zero extra render targets / VRAM.

uniform sampler2D lut_tex : filter_linear, repeat_disable;
uniform float lut_strength : hint_range(0.0, 1.0) = 0.85;
uniform float grain_strength : hint_range(0.0, 0.2) = 0.04;
uniform float dither_strength : hint_range(0.0, 1.0) = 0.35;
uniform float dither_levels : hint_range(8.0, 64.0) = 40.0;
uniform float vignette_strength : hint_range(0.0, 1.0) = 0.42;
uniform float chromatic_aberration : hint_range(0.0, 0.01) = 0.0012;
uniform float bloom_strength : hint_range(0.0, 1.5) = 0.55;
uniform float blink_amount : hint_range(0.0, 1.0) = 0.0;
uniform float lens_rain : hint_range(0.0, 1.0) = 0.0;
uniform float neend_blur : hint_range(0.0, 1.0) = 0.0;
uniform float coach13_tint : hint_range(0.0, 1.0) = 0.0;
uniform bool enable_full_fx = true;
uniform float time_sec = 0.0;

float hash12(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

float bayer4x4(vec2 pos) {
	int x = int(mod(pos.x, 4.0));
	int y = int(mod(pos.y, 4.0));
	int index = x + y * 4;
	float m[16] = float[16](
		 0.0,  8.0,  2.0, 10.0,
		12.0,  4.0, 14.0,  6.0,
		 3.0, 11.0,  1.0,  9.0,
		15.0,  7.0, 13.0,  5.0
	);
	return (m[index] / 16.0) - 0.5;
}

vec3 sample_lut(vec3 col) {
	vec3 c = clamp(col, 0.0, 1.0);
	float blue = c.b * 15.0;
	float slice0 = floor(blue);
	float slice1 = min(15.0, slice0 + 1.0);
	float frac_b = blue - slice0;

	vec2 uv0 = vec2((slice0 * 16.0 + c.r * 15.0 + 0.5) / 256.0, (c.g * 15.0 + 0.5) / 16.0);
	vec2 uv1 = vec2((slice1 * 16.0 + c.r * 15.0 + 0.5) / 256.0, (c.g * 15.0 + 0.5) / 16.0);

	vec3 c0 = texture(lut_tex, uv0).rgb;
	vec3 c1 = texture(lut_tex, uv1).rgb;
	return mix(c0, c1, frac_b);
}

vec3 extract_bright(vec3 c) {
	float l = dot(c, vec3(0.299, 0.587, 0.114));
	return c * smoothstep(0.45, 0.95, l);
}

void fragment() {
	vec2 uv = UV;

	if (enable_full_fx && lens_rain > 0.02) {
		vec2 drop_grid = vec2(uv.x * 26.0, uv.y * 12.0 + time_sec * 1.9);
		vec2 cell = floor(drop_grid);
		vec2 f = fract(drop_grid) - vec2(0.5);
		float n = hash12(cell);
		if (n > 0.85) {
			float d = length(vec2(f.x, f.y * 0.45));
			float mask = smoothstep(0.32, 0.04, d) * lens_rain;
			uv += f * 0.03 * mask;
		}
	}

	vec3 col;
	if (!enable_full_fx) {
		col = texture(TEXTURE, uv).rgb;
	} else {
		vec2 centered = uv - vec2(0.5);
		float ca = chromatic_aberration * (0.4 + dot(centered, centered) * 2.2);
		col.r = texture(TEXTURE, clamp(uv + centered * ca, 0.0, 1.0)).r;
		col.g = texture(TEXTURE, clamp(uv, 0.0, 1.0)).g;
		col.b = texture(TEXTURE, clamp(uv - centered * ca, 0.0, 1.0)).b;

		if (bloom_strength > 0.01) {
			vec2 o1 = vec2(0.008, 0.012);
			vec2 o2 = vec2(0.020, 0.030);
			vec3 glow = vec3(0.0);
			glow += extract_bright(texture(TEXTURE, clamp(uv + vec2(o1.x, 0.0), 0.0, 1.0)).rgb);
			glow += extract_bright(texture(TEXTURE, clamp(uv - vec2(o1.x, 0.0), 0.0, 1.0)).rgb);
			glow += extract_bright(texture(TEXTURE, clamp(uv + vec2(0.0, o1.y), 0.0, 1.0)).rgb);
			glow += extract_bright(texture(TEXTURE, clamp(uv - vec2(0.0, o1.y), 0.0, 1.0)).rgb);
			glow += extract_bright(texture(TEXTURE, clamp(uv + vec2(o2.x, o2.y), 0.0, 1.0)).rgb) * 0.7;
			glow += extract_bright(texture(TEXTURE, clamp(uv + vec2(-o2.x, o2.y), 0.0, 1.0)).rgb) * 0.7;
			glow += extract_bright(texture(TEXTURE, clamp(uv + vec2(o2.x, -o2.y), 0.0, 1.0)).rgb) * 0.7;
			glow += extract_bright(texture(TEXTURE, clamp(uv + vec2(-o2.x, -o2.y), 0.0, 1.0)).rgb) * 0.7;
			col += (glow / 6.8) * bloom_strength;
		}

		if (neend_blur > 0.02) {
			vec2 off = vec2(0.0045 * neend_blur, 0.0032 * neend_blur);
			vec3 blur = col * 0.36;
			blur += texture(TEXTURE, clamp(uv + vec2(off.x, 0.0), 0.0, 1.0)).rgb * 0.16;
			blur += texture(TEXTURE, clamp(uv - vec2(off.x, 0.0), 0.0, 1.0)).rgb * 0.16;
			blur += texture(TEXTURE, clamp(uv + vec2(0.0, off.y), 0.0, 1.0)).rgb * 0.16;
			blur += texture(TEXTURE, clamp(uv - vec2(0.0, off.y), 0.0, 1.0)).rgb * 0.16;
			col = mix(col, blur, neend_blur * 0.78);
		}
	}

	// Filmic ACES-like tone curve for deep moody nights & bright glowing tubes
	col = col * 1.18;
	col = (col * (2.51 * col + 0.03)) / (col * (2.43 * col + 0.59) + 0.14);
	col = pow(max(col, vec3(0.0)), vec3(0.95));

	if (lut_strength > 0.01) {
		vec3 graded = sample_lut(col);
		col = mix(col, graded, lut_strength);
	}

	if (coach13_tint > 0.01) {
		float luma = dot(col, vec3(0.299, 0.587, 0.114));
		vec3 red_col = vec3(luma * 1.42 + 0.04, luma * 0.14, luma * 0.12);
		col = mix(col, red_col, coach13_tint * 0.84);
	}

	if (enable_full_fx && dither_strength > 0.01) {
		float d = bayer4x4(FRAGCOORD.xy) / dither_levels;
		col += vec3(d * dither_strength);
	}

	if (enable_full_fx && grain_strength > 0.001) {
		float g = (hash12(FRAGCOORD.xy + vec2(fract(time_sec * 17.3) * 191.0, fract(time_sec * 9.7) * 113.0)) - 0.5) * grain_strength;
		col += vec3(g);
	}

	float dist = length((uv - vec2(0.5)) * vec2(1.16, 1.0));
	float vig = smoothstep(0.30, 0.94, dist) * vignette_strength;
	col *= (1.0 - vig);

	if (blink_amount > 0.005) {
		float lid_dist = abs(uv.y - 0.5) * 2.0;
		float open_height = max(0.0, 1.0 - blink_amount * 1.18);
		float mask = smoothstep(open_height - 0.12, open_height + 0.06, lid_dist);
		col *= (1.0 - mask);
	}

	COLOR = vec4(clamp(col, 0.0, 1.0), 1.0);
}
