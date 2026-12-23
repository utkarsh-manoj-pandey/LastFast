shader_type spatial;
render_mode ambient_light_disabled;

// Surfaces of the coach and stations: Cycles-baked light in UV2, parallax-corrected reflections of
// the baked room, and normal dynamic lights (phone torch, passing lamps) on top.
// `power` and `light_tint` dim and colour the baked light for flicker, blackout and Coach 13.

uniform sampler2D tex_alb : source_color, filter_linear_mipmap_anisotropic, repeat_enable, hint_default_white;
uniform sampler2D tex_nrm : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D tex_orm : filter_linear_mipmap, repeat_enable, hint_default_white;
uniform sampler2D tex_light : filter_linear, repeat_disable, hint_default_black;
uniform sampler2D tex_env : filter_linear_mipmap, repeat_enable, hint_default_black;
uniform vec3 tint = vec3(1.0);
uniform float rough_const = -1.0;      // ≥ 0 replaces the ORM map
uniform float metal_const = 0.0;
uniform float nrm_depth = 1.0;
uniform float use_lightmap = 1.0;      // 0 = lit by `fill` (small moving parts without UV2)
uniform vec3 fill = vec3(0.55);
uniform float power = 1.0;
uniform float row_power[10];           // each row of fittings, already spread onto its neighbours
uniform vec3 light_tint = vec3(1.0);
uniform vec3 night_fill = vec3(0.0);   // what is left when the fittings are off
uniform float env_gain = 1.0;
uniform vec3 room_min = vec3(-1.73, 0.0, -10.14);
uniform vec3 room_max = vec3(1.73, 2.42, 10.14);
uniform vec3 room_eye = vec3(0.0, 1.45, 0.0);
uniform float local_room = 0.0;        // 1 = the room moves and turns with its model (stations)
uniform sampler2D tex_openings : filter_linear, repeat_disable, hint_default_black; // along Z: R = windows, G = doorways
uniform vec3 lamp_pos = vec3(4.0, 3.2, 100.0);   // the street lamp passing outside
uniform vec3 lamp_col = vec3(0.0);
uniform sampler2D tex_wet : filter_linear_mipmap, repeat_enable, hint_default_black;
uniform float wet = 0.0;               // rain water standing on floors (0…1)
uniform vec2 sway = vec2(0.0);         // hanging parts: pendulum angles (roll, pitch), rad

varying vec3 v_world;
varying vec3 v_room;                   // position in the space the reflection picture was taken in
varying flat vec2 v_turn;              // half-turned kits: x and z of a direction change sign

void vertex() {
	if (sway != vec2(0.0)) {
		float ph = float(INSTANCE_ID) * 1.37;
		float a = sway.x * sin(TIME * 2.9 + ph) + sway.y * 0.35 * cos(TIME * 1.7 + ph * 0.6);
		float b = sway.y + sway.x * 0.35 * cos(TIME * 2.3 + ph);
		mat2 ra = mat2(vec2(cos(a), sin(a)), vec2(-sin(a), cos(a)));
		VERTEX.xy = ra * VERTEX.xy;
		mat2 rb = mat2(vec2(cos(b), sin(b)), vec2(-sin(b), cos(b)));
		VERTEX.zy = rb * VERTEX.zy;
	}
	v_world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_room = local_room > 0.5 ? VERTEX : v_world;
	v_turn = vec2(local_room > 0.5 ? sign(MODEL_MATRIX[0][0]) : 1.0, 0.0);
}

vec3 room_reflection(vec3 dir_w, float rough) {
	vec3 dir = dir_w * vec3(v_turn.x, 1.0, v_turn.x);
	vec3 inv = 1.0 / (dir + vec3(1e-5));
	vec3 t = max((room_max - v_room) * inv, (room_min - v_room) * inv);
	float d = max(0.0, min(min(t.x, t.y), t.z));
	vec3 r = normalize(v_room + dir * d - room_eye);
	vec2 uv = vec2(0.5 + atan(r.x, -r.z) / TAU, 0.5 - asin(clamp(r.y, -1.0, 1.0)) / PI);
	return textureLod(tex_env, uv, rough * 6.5).rgb;
}

// Light of the lamp outside, let in only through the real window and door openings.
vec3 passing_lamp(vec3 n_w) {
	vec3 ld = lamp_pos - v_world;
	float wall = sign(lamp_pos.x) * room_max.x;
	float t = (wall - v_world.x) / ld.x;
	if (t < 0.0 || t > 1.0) {
		return vec3(0.0);
	}
	vec3 h = v_world + ld * t;
	vec2 op = texture(tex_openings, vec2(h.z / 20.6 + 0.5, 0.5)).rg;
	float win = op.r * smoothstep(0.86, 0.92, h.y) * (1.0 - smoothstep(1.58, 1.64, h.y));
	win *= 0.72 + 0.28 * smoothstep(0.10, 0.22, abs(fract((h.y - 0.915) / 0.127) - 0.5) * 2.0);
	float door = op.g * (1.0 - smoothstep(1.90, 1.98, h.y));
	float d2 = dot(ld, ld);
	return lamp_col * max(win, door) * max(dot(n_w, ld / sqrt(d2)), 0.0) * 14.0 / (6.0 + d2);
}

float rows_at(float z) {
	float t = clamp((9.0 - z) * 0.5, 0.0, 9.0);
	int i = int(floor(t));
	return mix(row_power[i], row_power[min(i + 1, 9)], smoothstep(0.0, 1.0, fract(t)));
}

void fragment() {
	vec3 alb = texture(tex_alb, UV).rgb * tint;
	vec3 orm = rough_const >= 0.0 ? vec3(1.0, rough_const, metal_const) : texture(tex_orm, UV).rgb;
	vec3 geo_w = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
	vec3 nm = texture(tex_nrm, UV).xyz * 2.0 - 1.0;
	nm.xy *= nrm_depth;
	if (wet > 0.0) {
		float w = texture(tex_wet, v_room.xz * 0.103).r * 0.62 + texture(tex_wet, v_room.zx * 0.271 + 0.37).r * 0.38;
		w = smoothstep(0.52, 0.58, w) * wet;
		alb *= 1.0 - 0.52 * w;
		orm.g = mix(orm.g, 0.05, w);
		nm.xy *= 1.0 - 0.92 * w;
	}
	nm.z = sqrt(max(0.0, 1.0 - dot(nm.xy, nm.xy)));
	vec3 n = normalize(TANGENT * nm.x + BINORMAL * nm.y + NORMAL * nm.z);
	vec3 n_w = normalize((INV_VIEW_MATRIX * vec4(n, 0.0)).xyz);

	vec3 baked = mix(fill, texture(tex_light, UV2).rgb, use_lightmap);
	float here = power * rows_at(v_world.z);
	vec3 lit = baked * here * light_tint + night_fill;
	lit *= clamp(1.0 + (n_w.y - geo_w.y) * 0.9 + (n_w.z - geo_w.z) * 0.25, 0.35, 1.7);

	if (lamp_col.r > 0.001) {
		lit += passing_lamp(n_w);
	}

	vec3 view_w = normalize((INV_VIEW_MATRIX * vec4(VIEW, 0.0)).xyz);
	float nv = max(dot(n_w, view_w), 0.0);
	vec3 f0 = mix(vec3(0.04), alb, orm.b);
	vec3 fres = f0 + (max(vec3(1.0 - orm.g), f0) - f0) * pow(1.0 - nv, 5.0);
	float occ = clamp(dot(baked, vec3(0.333)) * 1.5, 0.12, 1.0);
	vec3 env = room_reflection(reflect(-view_w, n_w), orm.g) * here * light_tint;
	// A rough surface mirrors its surroundings rather than the far wall: use the light that falls here.
	env = mix(env, baked * here * light_tint * 0.8, smoothstep(0.25, 0.75, orm.g)) * env_gain + night_fill;

	ALBEDO = alb;
	METALLIC = orm.b;
	ROUGHNESS = orm.g;
	SPECULAR = 0.4;
	NORMAL = n;
	EMISSION = alb * (1.0 - orm.b) * lit * orm.r + env * fres * occ;
}
