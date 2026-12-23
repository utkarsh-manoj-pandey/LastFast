#!/usr/bin/env python3
"""Cuts, grades and scores the intro film → assets/video/intro_cinematic.ogv (Theora + Vorbis).

    python3 tools/build_film_cut.py [--timeline] [--sound-only] [--frames DIR] [--out PATH]

Picture: the frames of tools/blender/build_film.py, hard cuts except where DISSOLVE says otherwise,
one light grade (halation, vignette, grain). Sound: the game's own recordings (tools/build_audio.py)
placed by hand against the picture, a score played on the same sampled instruments as the main theme
(tools/build_score.py), and one line on the station loudspeaker (placeholder voice, see CREDITS.md).
`--timeline` prints the start of every shot; data/lore/prologue.json → video_cues is timed on it.
"""
from __future__ import annotations

import argparse
import ast
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

import lf_audio as A
from build_score import Part, note
from lf_audio import HALL, SR, TUNNEL, band, bell, db, decode, fade, reverb, room, speed

ROOT = Path(__file__).resolve().parent.parent
SHOTS_PY = ROOT / "tools/blender/build_film.py"
FRAMES = ROOT / "source_assets/video/film"
OUT = ROOT / "assets/video/intro_cinematic.ogv"
FPS = 24
DISSOLVE = {"street": 0.5, "missed": 0.0, "stove": 0.0}      # seconds of overlap into this shot
BLACK_S = 1.6                                                 # the cut to black after the last frame
PLATFORM_ZERO = "प्लॅटफॉर्म क्रमांक शून्य वर येणारी गाडी, सर्व स्थानकांवर थांबेल."


def shots() -> list[tuple[str, int]]:
    for node in ast.parse(SHOTS_PY.read_text()).body:
        if isinstance(node, ast.AnnAssign) and getattr(node.target, "id", "") == "SHOTS":
            return [tuple(e) for e in ast.literal_eval(node.value)]
    raise SystemExit("SHOTS not found in build_film.py")


def timeline() -> tuple[dict[str, float], float]:
    starts, t = {}, 0.0
    for name, n in shots():
        t -= DISSOLVE.get(name, 0.0) if starts else 0.0
        starts[name] = t
        t += n / FPS
    return starts, t


# --- sound -------------------------------------------------------------------------------------

class Mix:
    def __init__(self, seconds: float) -> None:
        self.buf = np.zeros((2, int(seconds * SR) + SR))
        self.cache: dict[str, A.Array] = {}

    def src(self, rel: str) -> A.Array:
        if rel not in self.cache:
            x = decode(ROOT / "assets/audio" / rel)
            self.cache[rel] = x if x.shape[0] == 2 else np.repeat(x, 2, 0)
        return self.cache[rel]

    def add(self, x: A.Array, t: float, gain: float = 0.0, side: float = 0.0) -> None:
        i = max(0, int(t * SR))
        x = x[:, : max(0, self.buf.shape[1] - i)]
        self.buf[:, i:i + x.shape[1]] += x * db(gain) * np.array([[1.0 - max(0.0, side)], [1.0 + min(0.0, side)]])

    def bed(self, rel: str, t0: float, t1: float, gain: float, fin: float = 0.4, fout: float = 0.4, lp: float = 0.0, ramp: list[tuple[float, float]] | None = None, skip: float = 0.0) -> None:
        """A loop from t0 to t1. ramp: (film time, dB) points added to the gain."""
        x, n = self.src(rel), int((t1 - t0) * SR)
        x = x[:, (np.arange(n) + int(skip * SR)) % x.shape[1]]
        if lp:
            x = band(x, 0, lp)
        x = fade(x, fin, fout)
        if ramp:
            at = t0 + np.arange(n) / SR
            x = x * db(np.interp(at, [p[0] for p in ramp], [p[1] for p in ramp]))
        self.add(x, t0, gain)

    def hit(self, rel: str, t: float, gain: float = 0.0, pitch: float = 1.0, lp: float = 0.0, side: float = 0.0) -> None:
        x = self.src(rel)
        x = speed(x, pitch) if pitch != 1.0 else x
        self.add(band(x, 0, lp) if lp else x, t, gain, side)


def loudspeaker() -> A.Array:
    """The announcement, a shade too low, out of a horn at the far end of an empty platform."""
    import build_announcements as V
    from piper import PiperVoice, SynthesisConfig
    v = PiperVoice.load(str(V._model()))
    x = np.concatenate([c.audio_float_array for c in v.synthesize(PLATFORM_ZERO, SynthesisConfig(speaker_id=V.SPEAKER["mr"], length_scale=1.22, noise_scale=0.4, noise_w_scale=0.3))])
    x = speed(x.astype(np.float64)[None, :], v.config.sample_rate / SR * 0.93)
    x = np.tanh(A.to_peak(bell(band(x, 330, 3300, 3), 1500, 0.8, 5.0), 0) * 2.2) / 2.2
    return A.to_loudness(reverb(np.repeat(x, 2, 0), room(**HALL), -4), -20.0)


def score(s: dict[str, float], total: float) -> A.Array:
    """Seconds, not beats: the picture conducts."""
    near, far = Part(60.0, total, 21), Part(60.0, total, 22)
    # The theme's five notes on a piano in the next room, while a phone lights up.
    near.play("piano", [("A4", 1.4, 3), ("F4", 3.2, 3), ("E4", 5.0, 2), ("D4", 6.3, 5)], -15, 0.05, 0.0, 1.8)
    near.play("cello", [("D2", 0.4, 7.5), ("D2", s["street"], 8.2)], -25, 0.1, 2.0, 2.0)
    # The road: a low bow and a harp that drops one note for every lamp that dies.
    for f, nm in zip((52, 72, 92, 112, 134, 158), ("D4", "C#4", "A3", "G3", "F3", "Eb3")):
        far.play("harp", [(nm, s["street"] + f / FPS, 3.0)], -18, -0.2, 0.0, 1.5)
    far.play("violins", [("D4+A4", s["street"] + 2.0, 6.0)], -33, 0.2, 2.5, 1.5)
    # Running: eighth notes on the basses, then the theme's last fall when the tail lamps go.
    t = s["missed"] - 1.0
    while t < s["missed"] + 4.4:
        near.play("cello", [("D2", t, 0.16)], -17, 0.15, 0.0, 0.09)
        near.play("bass", [("D2", t, 0.16)], -19, -0.1, 0.0, 0.09)
        t += 0.27
    near.play("violins", [("D4+F4", s["missed"] - 0.6, 3.0), ("Eb4+G4", s["missed"] + 2.2, 2.6)], -25, 0.1, 0.8, 0.8)
    near.play("piano", [("Eb4", s["missed"] + 4.9, 2.0), ("D4", s["missed"] + 5.8, 4.5)], -13, 0.05, 0.0, 1.8)
    # The old man: a flute, alone.
    far.play("flute", [("A4", s["chai"] + 1.6, 1.7), ("Bb4", s["chai"] + 3.1, 0.5), ("A4", s["chai"] + 3.5, 2.0)], -23, 0.25, 0.12, 0.6)
    near.play("cello", [("D2", s["chai"] + 0.4, 8.0)], -27, 0.1, 1.5, 0.2)
    stop = s["rain"] + 66 / FPS
    # The rain stops, and so does everything. One harmonic is left, too high to be sure of.
    far.play("violins", [("D5", stop + 0.7, 5.6)], -35, -0.3, 2.0, 2.0)
    # The train: tremolo from the basses up, leaning on the flat second, cut off by the brakes.
    a = s["arrival"]
    near.play("bass_trem", [("D1", a - 2.4, 5.0), ("D1", a + 2.0, 5.2), ("Eb1", a + 6.4, 3.6)], -15, 0.0, 1.6, 1.0)
    near.play("cello_trem", [("D2", a + 1.0, 4.6), ("Eb2", a + 5.0, 4.6)], -20, 0.2, 1.8, 0.9)
    far.play("violins_trem", [("D4+Eb4", a + 4.4, 5.0)], -27, -0.2, 3.0, 0.8)
    # The door: the cluster tightens until the picture goes.
    d, back = s["door"], s["door"] + 141 / FPS
    near.play("bass", [("D1", d + 0.3, 5.0)], -20, 0.0, 2.0, 0.2)
    far.play("violins", [("D4+Eb4", d + 1.2, 4.4)], -31, 0.3, 2.5, 0.3)
    near.play("bass_trem", [("D1+Eb1", back, total - back)], -13, 0.0, 0.05, 0.05)
    near.play("cello_trem", [("Eb2+E2", back, total - back)], -17, 0.2, 0.10, 0.05)
    near.play("violins_trem", [("D5+Eb5+G#4", back, total - back)], -21, -0.1, 0.9, 0.05)
    n = near.buf.shape[1]
    mix = reverb(near.buf, room(**HALL), -12)[:, :n] + reverb(far.buf, room(**HALL), -3, -4)[:, :n]
    cut_at = int(total * SR)
    mix[:, cut_at:] *= np.exp(-np.arange(n - cut_at) / (0.22 * SR))
    hush = int(stop * SR)                                       # even the reverb tail stops with the rain
    mix[:, hush:hush + int(0.6 * SR)] *= np.linspace(0.05, 1.0, int(0.6 * SR)) ** 2
    return mix


def sound(s: dict[str, float], total: float) -> A.Array:
    m, r = Mix(total + BLACK_S), np.random.default_rng(34)
    rain, roof, night = "amb/amb_monsoon_rain_loop.ogg", "amb/amb_rain_roof_loop.ogg", "amb/amb_platform_night_loop.ogg"
    step = [f"sfx/sfx_footstep_metal_0{i}.wav" for i in range(1, 9)]

    def walk(t0: float, t1: float, gap: float, gain: float, lp: float) -> None:
        t = t0
        while t < t1:
            m.hit(step[r.integers(8)], t, gain + r.normal(0, 1.2), r.uniform(0.82, 0.95), lp, r.uniform(-0.2, 0.2))
            t += gap * r.uniform(0.94, 1.06)

    # desk: rain on glass, a tube light, a phone nobody answers
    m.bed(roof, 0.0, s["street"] + 0.5, -17, 1.2, 0.5, 1500)
    m.bed("amb/amb_tube_buzz_loop.ogg", 0.0, s["street"] + 0.3, -33, 1.0, 0.4)
    for f in (14, 52, 90):
        m.hit("sfx/sfx_phone_buzz.wav", f / FPS, -12)
        m.hit("sfx/sfx_phone_ping.wav", f / FPS + 0.05, -15)
    # street: the monsoon, wet steps, lamps dying nearer each time
    m.bed(rain, s["street"], s["ticket"], -13, 0.5, 0.06)
    m.bed(night, s["street"], s["ticket"], -24, 0.5, 0.06)
    walk(s["street"] + 0.3, s["ticket"] - 0.1, 0.53, -21, 1500)
    for k, f in enumerate((52, 72, 92, 112, 134, 158)):
        t = s["street"] + f / FPS
        m.hit(f"sfx/sfx_light_flicker_0{k % 3 + 1}.wav", t - 0.38, -30 + k * 2.6)
        m.hit("sfx/sfx_power_cut.wav", t - 0.04, -31 + k * 2.8, 1.12, 1800)
    m.hit("sfx/sfx_thunder_02.wav", s["street"] + 2.6, -15)
    # ticket: indoors; behind the wall the last train gives its horn
    m.bed(roof, s["ticket"], s["missed"], -20, 0.05, 0.05, 2200)
    m.hit("sfx/sfx_ui_select.wav", s["ticket"] + 0.85, -15)
    for k in range(3):
        m.hit(f"sfx/sfx_ticket_punch_0{k + 1}.wav", s["ticket"] + 1.68 + k * 0.30, -15)
    m.hit("sfx/sfx_paper_01.wav", s["ticket"] + 2.75, -15)
    m.hit("sfx/sfx_horn_long.wav", s["ticket"] + 2.1, -21, 1.0, 1300, 0.3)
    m.bed("amb/amb_coach_motor_loop.ogg", s["ticket"] + 1.9, s["missed"], -26, 1.4, 0.05, 700)
    # missed: running, breath, wheels gathering speed and going
    q = s["missed"]
    m.bed(rain, q, s["chai"], -15, 0.05, 0.3)
    m.bed(roof, q, s["chai"], -20, 0.05, 0.3)
    walk(q + 0.05, q + 3.4, 0.30, -15, 3200)
    walk(q + 3.5, q + 5.2, 0.62, -19, 2600)
    for k in range(5):
        m.hit(f"sfx/sfx_breath_{'in' if k % 2 == 0 else 'out'}.wav", q + 0.5 + k * 0.85, -20 + k * 0.6, 1.18)
    away = [(q, -13), (q + 2.5, -15), (q + 6.5, -36)]
    m.bed("amb/amb_coach_motor_loop.ogg", q, s["chai"] + 0.8, 0, 0.05, 1.2, 0.0, away)
    m.bed("amb/amb_rail_roar_loop.ogg", q, s["chai"] + 0.8, 0, 0.6, 1.2, 2600, [(q, -30), (q + 3.0, -19), (q + 6.5, -36)])
    t, gap = q + 0.3, 0.92
    while t < s["chai"]:
        for d in (0.0, 0.16 * gap):
            m.hit(f"sfx/sfx_rail_joint_0{r.integers(1, 7)}.wav", t + d, -17 - (t - q) * 2.6, 1.0, 6000 - (t - q) * 700)
        t, gap = t + gap, max(0.34, gap * 0.86)
    m.hit("sfx/sfx_guard_whistle.wav", q + 0.15, -25, 1.0, 3000, -0.4)
    # chai: a flame, rain on the roof, the canteen bulb
    c = s["chai"]
    m.bed(roof, c, s["rain"], -14, 0.2, 0.05)
    m.bed(rain, c, s["rain"], -18, 0.3, 0.05, 3000)
    m.bed(night, c, s["rain"], -26, 0.3, 0.05)
    flame = band(A.to_peak(np.random.default_rng(3).standard_normal((2, int(30 * SR))), -14), 90, 900)
    m.add(fade(flame[:, : int((s["rain"] - c) * SR)], 0.3, 0.05), c, -15)
    # rain: heavy, then the tape runs down in a quarter of a second, and nothing
    e, stop = s["rain"], s["rain"] + 62 / FPS
    m.bed(rain, e, stop, -11, 0.05, 0.0)
    m.bed(roof, e, stop, -15, 0.05, 0.0)
    tail = m.src(rain)[:, : int(1.0 * SR)]
    k = np.cumsum(np.linspace(1.0, 0.04, int(0.42 * SR)))
    down = np.stack([np.interp(k, np.arange(tail.shape[1]), ch) for ch in tail])
    m.add(fade(down, 0.0, 0.16), stop, -10)
    m.hit("sfx/sfx_stinger_drop.wav", stop + 0.22, -17, 0.8)
    m.bed("amb/amb_tube_buzz_loop.ogg", stop + 1.2, s["board"], -37, 1.2, 0.05)
    for j in range(2):
        m.hit("sfx/sfx_breath_in.wav" if j == 0 else "sfx/sfx_breath_out.wav", stop + 1.7 + j * 1.0, -27)
    fall = e + 164 / FPS                                          # every drop lands at once
    m.add(fade(m.src(rain)[:, : int(0.34 * SR)], 0.002, 0.30), fall, -3)
    m.hit("sfx/sfx_power_cut.wav", fall, -20, 0.7, 500)
    # board: relays in an empty hall
    b = s["board"]
    m.bed("amb/amb_tube_buzz_loop.ogg", b, s["arrival"], -25, 0.05, 0.3)
    for f in (14, 20, 28, 33, 42, 49):
        m.hit(f"sfx/sfx_light_flicker_0{r.integers(1, 4)}.wav", b + f / FPS, -16)
    # arrival: the rails sing before anything can be seen; no horn
    a, halt = s["arrival"], s["arrival"] + 226 / FPS
    m.bed("amb/amb_rail_roar_loop.ogg", a - 1.6, halt + 0.2, 0, 1.4, 0.7, 5200, [(a - 1.6, -40), (a + 3.0, -25), (a + 5.4, -12), (a + 7.5, -16), (halt, -34)])
    m.bed("amb/amb_coach_motor_loop.ogg", a + 1.0, total, 0, 1.5, 0.05, 0.0, [(a + 1.0, -38), (a + 5.4, -15), (halt, -20), (s["stove"], -30), (s["door"], -26), (total, -24)])
    t, gap = a + 2.2, 0.42
    while t < halt - 0.5:
        g = float(np.interp(t, [a + 2.2, a + 5.0, halt], [-30, -14, -19]))
        for d in (0.0, 0.17 * gap):
            m.hit(f"sfx/sfx_rail_joint_0{r.integers(1, 7)}.wav", t + d, g)
        t, gap = t + gap, gap * 1.13
    m.hit("sfx/sfx_brake_squeal.wav", halt - 4.4, -19)
    m.hit("sfx/sfx_brake_air_release.wav", halt + 0.05, -15)
    m.hit("sfx/sfx_announce_chime.wav", halt + 0.55, -19, 0.88)
    m.add(loudspeaker(), s["stove"] + 0.15, -10, -0.15)
    # stove: still burning
    m.add(fade(flame[:, : int((s["door"] - s["stove"]) * SR)], 0.05, 0.05), s["stove"], -15)
    # door: fans, straps, a heart; then dark; then all of them
    d, dark, back = s["door"], s["door"] + 118 / FPS, s["door"] + 141 / FPS
    m.bed("amb/amb_coach_fan_loop.ogg", d, dark + 0.3, -21, 0.05, 0.5, 0.0, [(d, -6), (d + 4, 0), (dark, 0)])
    walk(d + 0.5, d + 4.6, 0.86, -25, 2000)
    for j in range(6):
        m.hit("sfx/sfx_heartbeat.wav", d + 1.2 + j * 0.86, -21 + j * 1.5)
    m.hit("sfx/sfx_light_flicker_02.wav", dark, -19)
    m.hit("sfx/sfx_power_cut.wav", dark + 0.36, -11)
    m.hit("sfx/sfx_power_on.wav", back - 0.05, -13)
    m.hit("sfx/sfx_stinger_screech.wav", back + 0.02, -17)
    m.buf[:, int(total * SR):] *= np.exp(-np.arange(m.buf.shape[1] - int(total * SR)) / (0.05 * SR))
    music = score(s, total)
    n = min(music.shape[1], m.buf.shape[1])
    m.buf[:, :n] += music[:, :n]
    end = np.sin(2 * np.pi * 41.0 * np.arange(int(1.5 * SR)) / SR) * np.exp(-np.arange(int(1.5 * SR)) / (0.45 * SR))
    m.add(np.stack([end, end]), total, -9)                       # the door of the picture closing
    return A.to_loudness(m.buf[:, : int((total + BLACK_S) * SR)], -19.0, -1.5)


# --- picture -------------------------------------------------------------------------------------

def picture(s: dict[str, float], total: float) -> str:
    names = [n for n, _ in shots()]
    parts, prev = [f"[{i}:v]settb=AVTB,fps={FPS}[p{i}]" for i in range(len(names))], "[p0]"
    for i in range(1, len(names)):
        d = DISSOLVE.get(names[i], 0.0)
        # xfade needs frames of both shots at once: on a straight cut there are none and it would end the film there
        join = f"xfade=transition=fade:duration={d:.4f}:offset={s[names[i]]:.4f}" if d > 0.0 else "concat=n=2:v=1:a=0"
        parts.append(f"{prev}[p{i}]{join},settb=AVTB,fps={FPS}[x{i}]")
        prev = f"[x{i}]"
    parts.append(f"{prev}tpad=stop_mode=add:stop_duration={BLACK_S}:color=black,fade=t=in:st=0:d=1.4,format=gbrp,split[a][b];"
                 "[b]curves=all='0/0 0.60/0 1/0.9',gblur=sigma=22,colorchannelmixer=rr=1.0:gg=0.82:bb=0.72[g];"
                 "[a][g]blend=all_mode=screen:all_opacity=0.40,curves=all='0/0 0.12/0.10 0.5/0.51 1/0.985',format=yuv420p,"
                 "vignette=angle=PI/5.2,noise=alls=5:allf=t+u[v]")
    return ";".join(parts)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", default=str(FRAMES))
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--timeline", action="store_true")
    ap.add_argument("--sound-only", action="store_true")
    a = ap.parse_args()
    s, total = timeline()
    for k, v in s.items():
        print(f"{v:7.2f}  {k}")
    print(f"{total:7.2f}  end of picture, then {BLACK_S} s of black")
    if a.timeline:
        return
    if not a.sound_only:
        for name, n in shots():
            have = len(list((Path(a.frames) / name).glob("*.png")))
            if have < n:
                raise SystemExit(f"{name}: {have}/{n} frames rendered")
    x = sound(s, total)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        wav = Path(td) / "sound.f32"
        np.asarray(x.T, np.float32).tofile(wav)
        pcm = ["-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", str(wav)]
        if a.sound_only:
            subprocess.run(["ffmpeg", "-y", "-v", "error", *pcm, str(out)], check=True)
            return
        cmd = ["ffmpeg", "-y", "-v", "error"]
        for name, _ in shots():
            cmd += ["-framerate", str(FPS), "-i", str(Path(a.frames) / name / "%04d.png")]
        cmd += [*pcm, "-filter_complex", picture(s, total), "-map", "[v]", "-map", f"{len(shots())}:a", "-map_metadata", "-1",
                "-c:v", "libtheora", "-q:v", "7", "-g", "24", "-c:a", "libvorbis", "-q:a", "6", "-t", f"{total + BLACK_S:.3f}", str(out)]
        subprocess.run(cmd, check=True)
    probe = ["ffprobe", "-v", "error", "-select_streams", "v", "-count_packets", "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", str(out)]
    got = int(subprocess.run(probe, check=True, capture_output=True, text=True).stdout.strip().strip(","))
    want = round((total + BLACK_S) * FPS)
    if got < want - 1:
        raise SystemExit(f"{out}: only {got} of {want} frames of picture were written")
    print(f"wrote {out} ({out.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    sys.exit(main())
