#!/usr/bin/env python3
"""Pure-stdlib generator for LAST FAST low-RAM, high-atmosphere visual & audio assets.

Produces:
- 18 biome 16^3 colour grading LUT strips (256x16 PNG)
- Low-res PSX+ tileable textures (coach walls, steel floor, bench wood, concrete platform,
  corrugated roof, light halo sprite, rain streak)
- 48 kHz mono 16-bit placeholder WAV audio (rail joints, chime, horn, heartbeat, rain, motor, drone)
"""
import math
import random
import struct
import wave
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LUT_DIR = ROOT / "assets/textures/lut"
TEX_TRAIN = ROOT / "assets/textures/train"
TEX_ENV = ROOT / "assets/textures/env"
SFX_DIR = ROOT / "assets/audio/sfx"
AMB_DIR = ROOT / "assets/audio/amb"


def _png_chunk(tag: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


def save_png_rgb(path: Path, width: int, height: int, pixels: bytearray) -> None:
    raw = bytearray()
    stride = width * 3
    for y in range(height):
        raw.append(0)
        raw.extend(pixels[y * stride : (y + 1) * stride])
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + _png_chunk(b"IHDR", ihdr) + _png_chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + _png_chunk(b"IEND", b"")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)


def save_png_rgba(path: Path, width: int, height: int, pixels: bytearray) -> None:
    raw = bytearray()
    stride = width * 4
    for y in range(height):
        raw.append(0)
        raw.extend(pixels[y * stride : (y + 1) * stride])
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + _png_chunk(b"IHDR", ihdr) + _png_chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + _png_chunk(b"IEND", b"")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)


def clamp8(v: float) -> int:
    return max(0, min(255, int(round(v))))


def make_lut(path: Path, shadow_tint, mid_tint, high_tint, contrast=1.18, sat=0.92):
    w, h = 256, 16
    px = bytearray(w * h * 3)
    for b_i in range(16):
        b = b_i / 15.0
        for g_i in range(16):
            g = g_i / 15.0
            for r_i in range(16):
                r = r_i / 15.0
                # Contrast curve
                rr = 0.5 + (r - 0.5) * contrast
                gg = 0.5 + (g - 0.5) * contrast
                bb = 0.5 + (b - 0.5) * contrast
                luma = max(0.0, min(1.0, 0.299 * rr + 0.587 * gg + 0.114 * bb))
                # Desaturate slightly for filmic monsoon mood
                rr = luma + (rr - luma) * sat
                gg = luma + (gg - luma) * sat
                bb = luma + (bb - luma) * sat
                # 3-way colour grade (shadow -> mid -> highlight)
                if luma < 0.5:
                    t = luma * 2.0
                    tint = [shadow_tint[k] * (1.0 - t) + mid_tint[k] * t for k in range(3)]
                else:
                    t = (luma - 0.5) * 2.0
                    tint = [mid_tint[k] * (1.0 - t) + high_tint[k] * t for k in range(3)]
                idx = (g_i * w + b_i * 16 + r_i) * 3
                px[idx] = clamp8((rr + tint[0]) * 255.0)
                px[idx + 1] = clamp8((gg + tint[1]) * 255.0)
                px[idx + 2] = clamp8((bb + tint[2]) * 255.0)
    save_png_rgb(path, w, h, px)


def generate_luts():
    biomes = {
        "harbour_docks": ((-0.04, -0.01, 0.05), (-0.02, 0.01, 0.03), (0.06, 0.02, -0.03), 1.22, 0.88),
        "city_dense": ((-0.03, -0.01, 0.05), (0.0, 0.01, 0.02), (0.07, 0.03, -0.02), 1.2, 0.9),
        "sea_front": ((-0.05, 0.0, 0.08), (-0.02, 0.02, 0.05), (0.03, 0.03, 0.01), 1.18, 0.86),
        "creek_bridge": ((-0.04, 0.01, 0.07), (-0.03, 0.02, 0.04), (0.04, 0.03, -0.01), 1.24, 0.84),
        "victorian_terminus": ((-0.03, -0.02, 0.04), (0.02, 0.0, -0.01), (0.09, 0.04, -0.04), 1.25, 0.88),
        "mill_district": ((-0.02, -0.02, 0.03), (0.02, -0.01, -0.02), (0.08, 0.02, -0.04), 1.26, 0.82),
        "tunnel_hills": ((-0.04, -0.01, 0.03), (-0.02, 0.01, 0.01), (0.05, 0.03, -0.03), 1.28, 0.8),
        "ghats_forest": ((-0.05, 0.02, 0.02), (-0.03, 0.03, 0.01), (0.03, 0.04, -0.02), 1.22, 0.82),
        "rural_karjat": ((-0.04, 0.01, 0.04), (-0.01, 0.02, 0.01), (0.05, 0.03, -0.02), 1.16, 0.88),
        "far_north_fields": ((-0.05, -0.01, 0.06), (-0.02, 0.01, 0.03), (0.04, 0.02, -0.02), 1.25, 0.78),
        "mangrove_saltpan": ((-0.04, 0.01, 0.05), (-0.02, 0.02, 0.02), (0.04, 0.03, -0.03), 1.2, 0.82),
        "navi_mumbai": ((-0.04, 0.0, 0.07), (-0.02, 0.02, 0.04), (0.05, 0.04, 0.0), 1.18, 0.92),
        "midc_industrial": ((-0.02, -0.01, 0.04), (0.03, 0.0, -0.03), (0.09, 0.03, -0.05), 1.26, 0.85),
        "half_built": ((-0.04, -0.02, 0.05), (-0.02, -0.01, 0.02), (0.03, 0.02, 0.0), 1.24, 0.72),
        "freight_corridor": ((-0.03, -0.02, 0.03), (0.01, 0.0, -0.02), (0.08, 0.02, -0.04), 1.3, 0.76),
        "metro_elevated": ((-0.02, 0.01, 0.05), (0.01, 0.03, 0.03), (0.05, 0.05, 0.02), 1.12, 0.94),
        "mono_elevated": ((-0.03, -0.01, 0.05), (0.02, 0.01, 0.01), (0.08, 0.03, -0.03), 1.18, 0.9),
        "coach_13": ((0.08, -0.05, -0.05), (0.14, -0.06, -0.06), (0.2, -0.08, -0.08), 1.32, 0.78),
    }
    for name, params in biomes.items():
        make_lut(LUT_DIR / f"lut_{name}.png", *params)


def generate_textures():
    rng = random.Random(42)

    # 1. Coach inner wall (256x256): classic worn cream upper, slate-teal lower wainscot, grime & rivets
    s = 256
    px = bytearray(s * s * 3)
    for y in range(s):
        v = y / float(s)
        for x in range(s):
            grain = rng.uniform(-7.0, 7.0)
            streak = math.sin(x * 0.21) * 5.0 * (v * v)
            grime = max(0.0, (v - 0.72) * 120.0) + max(0.0, (0.08 - v) * 180.0)
            if v < 0.56:
                r, g, b = 176, 184, 178  # cool tubelight cream-grey
            elif v < 0.59:
                r, g, b = 96, 112, 114   # trim moulding strip
            else:
                r, g, b = 66, 86, 88     # scuffed Mumbai local lower panel
            # Vertical panel seam + rivets
            if x % 64 < 2:
                r -= 28
                g -= 28
                b -= 26
            elif x % 64 in (6, 58) and y % 28 in (12, 13):
                r -= 20
                g -= 20
                b -= 20
            idx = (y * s + x) * 3
            px[idx] = clamp8(r + grain - grime - streak)
            px[idx + 1] = clamp8(g + grain - grime - streak)
            px[idx + 2] = clamp8(b + grain - grime * 0.85 - streak)
    save_png_rgb(TEX_TRAIN / "tex_coach_wall_alb.png", s, s, px)

    # 2. Coach floor (256x256): damp diamond-plate dark steel with subtle puddle sheen
    px = bytearray(s * s * 3)
    for y in range(s):
        for x in range(s):
            grain = rng.uniform(-5.0, 5.0)
            gx = (x % 16) - 8
            gy = (y % 16) - 8
            diamond = 1.0 if abs(gx) + abs(gy) < 4 else 0.0
            puddle = max(0.0, math.sin(x * 0.045) * math.cos(y * 0.038))
            base = 42.0 + diamond * 18.0 + puddle * 14.0 + grain
            idx = (y * s + x) * 3
            px[idx] = clamp8(base * 0.92)
            px[idx + 1] = clamp8(base * 1.0)
            px[idx + 2] = clamp8(base * 1.08 + puddle * 8.0)
    save_png_rgb(TEX_TRAIN / "tex_coach_floor_alb.png", s, s, px)

    # 3. Coach wooden slatted bench (128x128)
    s2 = 128
    px = bytearray(s2 * s2 * 3)
    for y in range(s2):
        gap = (y % 22) < 3
        for x in range(s2):
            if gap:
                r, g, b = 22, 18, 16
            else:
                wood = math.sin(y * 0.9 + math.sin(x * 0.09) * 2.5) * 11.0 + rng.uniform(-5.0, 5.0)
                r, g, b = 104 + wood, 70 + wood * 0.72, 46 + wood * 0.5
            idx = (y * s2 + x) * 3
            px[idx] = clamp8(r)
            px[idx + 1] = clamp8(g)
            px[idx + 2] = clamp8(b)
    save_png_rgb(TEX_TRAIN / "tex_coach_bench_alb.png", s2, s2, px)

    # 4. Concrete platform surface with wet streaks + yellow tactile warning edge (256x256)
    px = bytearray(s * s * 3)
    for y in range(s):
        v = y / float(s)
        for x in range(s):
            grain = rng.uniform(-8.0, 8.0)
            joint = (x % 64 < 2) or (y % 64 < 2)
            wet = max(0.0, math.sin(x * 0.06 + y * 0.02)) * 12.0
            if v > 0.86:
                bump = 16.0 if (x % 12 < 6) else -10.0
                r, g, b = 205 + bump + grain, 165 + bump * 0.8 + grain, 32 + grain
            else:
                base = 76.0 - (20.0 if joint else 0.0) - wet + grain
                r, g, b = base * 1.02, base * 0.98, base * 0.95
            idx = (y * s + x) * 3
            px[idx] = clamp8(r)
            px[idx + 1] = clamp8(g)
            px[idx + 2] = clamp8(b)
    save_png_rgb(TEX_ENV / "tex_platform_alb.png", s, s, px)

    # 5. Soft radial additive light halo sprite (128x128 RGBA) — cheap fake glow!
    hs = 128
    px = bytearray(hs * hs * 4)
    for y in range(hs):
        dy = (y - hs * 0.5) / (hs * 0.5)
        for x in range(hs):
            dx = (x - hs * 0.5) / (hs * 0.5)
            d = math.sqrt(dx * dx + dy * dy)
            falloff = max(0.0, 1.0 - d)
            core = math.pow(falloff, 2.6)
            alpha = clamp8(core * 255.0)
            idx = (y * hs + x) * 4
            px[idx] = 255
            px[idx + 1] = 255
            px[idx + 2] = 255
            px[idx + 3] = alpha
    save_png_rgba(TEX_ENV / "tex_light_halo.png", hs, hs, px)

    # 6. Fake volumetric light cone gradient (128x128 RGBA) — zero shadow cost!
    px = bytearray(hs * hs * 4)
    for y in range(hs):
        v = y / float(hs - 1)  # 0 = top lamp, 1 = floor
        vert = math.pow(max(0.0, 1.0 - v), 1.65)
        half_w = 0.14 + v * 0.36
        for x in range(hs):
            dx = abs((x / float(hs - 1)) - 0.5)
            horiz = max(0.0, 1.0 - dx / half_w)
            alpha = clamp8(vert * math.pow(horiz, 1.8) * 145.0)
            idx = (y * hs + x) * 4
            px[idx] = 255
            px[idx + 1] = 255
            px[idx + 2] = 255
            px[idx + 3] = alpha
    save_png_rgba(TEX_ENV / "tex_light_cone.png", hs, hs, px)

    # 7. Distant Mumbai building facade with sparse warm apartment windows (256x256)
    px = bytearray(s * s * 3)
    for y in range(s):
        row = y // 16
        ry = y % 16
        for x in range(s):
            col = x // 16
            rx = x % 16
            base = 13.0 + rng.uniform(-2.5, 2.5)
            r, g, b = base * 0.9, base * 1.0, base * 1.25
            # Window grid
            if 3 <= rx <= 11 and 4 <= ry <= 11:
                h_seed = (row * 73856093 ^ col * 19349663) & 0xFF
                if h_seed > 224:
                    # Warm tungsten room
                    r, g, b = 235, 178, 92
                elif h_seed > 210:
                    # Cool fluorescent tube room
                    r, g, b = 152, 206, 218
                elif h_seed > 205:
                    # Faint TV blue flicker
                    r, g, b = 88, 134, 198
                else:
                    r, g, b = 9, 12, 18
            idx = (y * s + x) * 3
            px[idx] = clamp8(r)
            px[idx + 1] = clamp8(g)
            px[idx + 2] = clamp8(b)
    save_png_rgb(TEX_ENV / "tex_mumbai_facade_emi.png", s, s, px)

    # 8. Corrugated rusted tin roof (128x128)
    px = bytearray(s2 * s2 * 3)
    for y in range(s2):
        for x in range(s2):
            rib = math.sin(x * 0.58) * 18.0
            rust = max(0.0, math.sin(x * 0.08 + y * 0.09)) * 22.0
            gnoise = rng.uniform(-6.0, 6.0)
            idx = (y * s2 + x) * 3
            px[idx] = clamp8(58 + rib + rust * 0.9 + gnoise)
            px[idx + 1] = clamp8(62 + rib + rust * 0.35 + gnoise)
            px[idx + 2] = clamp8(66 + rib - rust * 0.15 + gnoise)
    save_png_rgb(TEX_ENV / "tex_roof_corrugated_alb.png", s2, s2, px)

    # 9. Grimy concrete wall / platform back wall (256x256)
    px = bytearray(s * s * 3)
    for y in range(s):
        v = y / float(s)
        for x in range(s):
            damp = max(0.0, (v - 0.55) * 65.0) + max(0.0, math.sin(x * 0.09) * 12.0 * v)
            gnoise = rng.uniform(-9.0, 9.0)
            base = 82.0 - damp + gnoise
            idx = (y * s + x) * 3
            px[idx] = clamp8(base * 0.98)
            px[idx + 1] = clamp8(base * 0.96)
            px[idx + 2] = clamp8(base * 0.93)
    save_png_rgb(TEX_ENV / "tex_concrete_wall_alb.png", s, s, px)

    # 10. Normal + Roughness helpers (real tangent-space PBR relief with tiny VRAM!)
    def make_normal_from_height(h_grid, w, h, strength=2.6):
        out = bytearray(w * h * 3)
        for y in range(h):
            ym = (y - 1) % h
            yp = (y + 1) % h
            for x in range(w):
                xm = (x - 1) % w
                xp = (x + 1) % w
                dx = (h_grid[y * w + xp] - h_grid[y * w + xm]) * strength
                dy = (h_grid[yp * w + x] - h_grid[ym * w + x]) * strength
                nx, ny, nz = -dx, -dy, 1.0
                inv = 1.0 / math.sqrt(nx * nx + ny * ny + nz * nz)
                idx = (y * w + x) * 3
                out[idx] = clamp8((nx * inv * 0.5 + 0.5) * 255.0)
                out[idx + 1] = clamp8((ny * inv * 0.5 + 0.5) * 255.0)
                out[idx + 2] = clamp8((nz * inv * 0.5 + 0.5) * 255.0)
        return out

    # Diamond-plate floor height -> normal + wet puddle roughness
    fl_h = [0.0] * (s * s)
    fl_r = bytearray(s * s * 3)
    for y in range(s):
        for x in range(s):
            gx = (x % 16) - 8
            gy = (y % 16) - 8
            diamond = 1.0 if abs(gx) + abs(gy) < 4 else 0.0
            puddle = max(0.0, math.sin(x * 0.045) * math.cos(y * 0.038))
            fl_h[y * s + x] = diamond * 0.75 + rng.uniform(-0.08, 0.08)
            rough = clamp8((0.68 - puddle * 0.52 - diamond * 0.14) * 255.0)
            idx = (y * s + x) * 3
            fl_r[idx] = rough
            fl_r[idx + 1] = rough
            fl_r[idx + 2] = rough
    save_png_rgb(TEX_TRAIN / "tex_coach_floor_nrm.png", s, s, make_normal_from_height(fl_h, s, s, 2.8))
    save_png_rgb(TEX_TRAIN / "tex_coach_floor_orm.png", s, s, fl_r)

    # Riveted coach wall normal map
    wl_h = [0.0] * (s * s)
    for y in range(s):
        for x in range(s):
            h_val = rng.uniform(-0.04, 0.04)
            if x % 64 < 2:
                h_val -= 0.7
            elif x % 64 in (6, 58) and y % 28 in (12, 13):
                h_val += 0.55
            if 0.56 <= (y / float(s)) < 0.59:
                h_val += 0.45
            wl_h[y * s + x] = h_val
    save_png_rgb(TEX_TRAIN / "tex_coach_wall_nrm.png", s, s, make_normal_from_height(wl_h, s, s, 2.6))

    # Concrete platform normal map (expansion joints + tactile warning bumps!)
    pl_h = [0.0] * (s * s)
    for y in range(s):
        v = y / float(s)
        for x in range(s):
            h_val = rng.uniform(-0.12, 0.12)
            if x % 64 < 2 or y % 64 < 2:
                h_val -= 0.8
            if v > 0.86 and (x % 12 < 6):
                h_val += 0.65
            pl_h[y * s + x] = h_val
    save_png_rgb(TEX_ENV / "tex_platform_nrm.png", s, s, make_normal_from_height(pl_h, s, s, 2.5))

    # Corrugated tin roof normal map
    rf_h = [math.sin(x * 0.58) * 0.9 for y in range(s2) for x in range(s2)]
    save_png_rgb(TEX_ENV / "tex_roof_corrugated_nrm.png", s2, s2, make_normal_from_height(rf_h, s2, s2, 3.0))

    # Wooden bench slats normal map
    bn_h = [(-0.8 if (y % 22) < 3 else math.sin(y * 0.9) * 0.18 + rng.uniform(-0.06, 0.06)) for y in range(s2) for x in range(s2)]
    save_png_rgb(TEX_TRAIN / "tex_coach_bench_nrm.png", s2, s2, make_normal_from_height(bn_h, s2, s2, 2.6))


def _write_wav(path: Path, samples, rate=48000):
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        data = struct.pack("<" + "h" * len(samples), *[max(-32767, min(32767, int(s * 32767))) for s in samples])
        wf.writeframes(data)


def generate_audio():
    sr = 48000
    rng = random.Random(13)

    # 3 variants of rail joint click/clunk ("da-dum")
    for idx in range(1, 4):
        dur = 0.14
        n = int(sr * dur)
        freq = 105.0 + idx * 14.0
        s = []
        for i in range(n):
            t = i / sr
            env = math.exp(-t * 42.0)
            metal = math.sin(2.0 * math.pi * (freq + 480.0 * math.exp(-t * 60.0)) * t) * 0.55
            thud = math.sin(2.0 * math.pi * (58.0 + idx * 4.0) * t) * 0.55
            noise = rng.uniform(-1.0, 1.0) * 0.28 * math.exp(-t * 90.0)
            s.append((metal + thud + noise) * env * 0.72)
        _write_wav(SFX_DIR / f"sfx_rail_joint_{idx:02d}.wav", s, sr)

    # Station announcement PA chime (original two-note Mumbai-inspired ping)
    dur = 1.05
    n = int(sr * dur)
    s = []
    for i in range(n):
        t = i / sr
        val = 0.0
        if t < 0.55:
            val += (math.sin(2.0 * math.pi * 659.25 * t) * 0.4 + math.sin(2.0 * math.pi * 1318.5 * t) * 0.1) * math.exp(-t * 5.2)
        if t >= 0.36:
            t2 = t - 0.36
            val += (math.sin(2.0 * math.pi * 523.25 * t2) * 0.42 + math.sin(2.0 * math.pi * 1046.5 * t2) * 0.08) * math.exp(-t2 * 4.2)
        s.append(val * 0.6)
    _write_wav(SFX_DIR / "sfx_announce_chime.wav", s, sr)

    # Long distant EMU horn (two detuned warm brassy fundamentals)
    dur = 1.35
    n = int(sr * dur)
    s = []
    for i in range(n):
        t = i / sr
        env = min(1.0, t / 0.09) * min(1.0, (dur - t) / 0.22)
        v = (
            math.sin(2.0 * math.pi * 196.0 * t) * 0.38
            + math.sin(2.0 * math.pi * 246.94 * t) * 0.32
            + math.sin(2.0 * math.pi * 392.0 * t) * 0.12
            + math.sin(2.0 * math.pi * 493.88 * t) * 0.08
        )
        s.append(math.tanh(v * 1.4) * env * 0.52)
    _write_wav(SFX_DIR / "sfx_horn_long.wav", s, sr)

    # Heartbeat (lub-dub)
    dur = 0.48
    n = int(sr * dur)
    s = []
    for i in range(n):
        t = i / sr
        lub = math.sin(2.0 * math.pi * 56.0 * t) * math.exp(-t * 28.0) * 0.85
        dub = 0.0
        if t > 0.17:
            t2 = t - 0.17
            dub = math.sin(2.0 * math.pi * 48.0 * t2) * math.exp(-t2 * 32.0) * 0.62
        s.append(lub + dub)
    _write_wav(SFX_DIR / "sfx_heartbeat.wav", s, sr)

    # Rain loop (3.0 s seamless filtered noise)
    dur = 3.0
    n = int(sr * dur)
    lp = 0.0
    raw = [rng.uniform(-1.0, 1.0) for _ in range(n)]
    s = []
    for i in range(n):
        lp = lp * 0.84 + raw[i] * 0.16
        s.append(lp * 0.32)
    _write_wav(AMB_DIR / "amb_monsoon_rain_loop.wav", s, sr)

    # Electric EMU motor hum loop (2.0 s seamless integer-cycle harmonics)
    dur = 2.0
    n = int(sr * dur)
    s = []
    for i in range(n):
        t = i / sr
        v = (
            math.sin(2.0 * math.pi * 50.0 * t) * 0.25
            + math.sin(2.0 * math.pi * 100.0 * t) * 0.16
            + math.sin(2.0 * math.pi * 150.0 * t) * 0.08
            + math.sin(2.0 * math.pi * 240.0 * t) * 0.04
        )
        s.append(v * 0.45)
    _write_wav(AMB_DIR / "amb_coach_motor_loop.wav", s, sr)

    # Coach 13 eerie sub drone (4.0 s seamless tanpura-like dark fifth)
    dur = 4.0
    n = int(sr * dur)
    s = []
    for i in range(n):
        t = i / sr
        lfo = 0.72 + 0.28 * math.sin(2.0 * math.pi * 0.25 * t)
        v = (
            math.sin(2.0 * math.pi * 41.25 * t) * 0.38
            + math.sin(2.0 * math.pi * 61.75 * t) * 0.24
            + math.sin(2.0 * math.pi * 82.5 * t) * 0.11
        )
        s.append(v * lfo * 0.5)
    _write_wav(AMB_DIR / "mus_drone_coach13_loop.wav", s, sr)


def main():
    generate_luts()
    generate_textures()
    # Audio is owned by tools/generate_audio.py (specs §11); generate_audio() here is legacy.
    print("Generated 18 LUTs and 5 textures. Run tools/generate_audio.py for audio.")


if __name__ == "__main__":
    main()
