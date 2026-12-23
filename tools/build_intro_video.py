#!/usr/bin/env python3
"""Cuts, grades and scores the intro cinematic → assets/video/intro_cinematic.ogv (Theora + Vorbis).

Run after the frames exist (tools/blender/build_intro_cinematic.py):
    python3 tools/build_intro_video.py [--frames DIR] [--out PATH] [--timeline-only]

- Picture: the nine shots joined by DISSOLVE_S dissolves, fade up from / down to black, then one
  grading pass (bloom on highlights, vignette, fine animated grain, 2.35:1 letterbox).
- Sound: a timeline mix (numpy) of the game's own synthesised beds and one-shots (tools/generate_audio.py),
  timed to the picture, e.g. the rain stops on the exact frame it stops on screen (s06 RAIN_STOP_FRAME),
  brakes and air release as the train comes to rest (s07 TRAIN_STOP_FRAME). No voices, no music samples.
- Prints the shot timeline (seconds) that data/lore/prologue.json → video_cues is timed against.
"""
from __future__ import annotations

import sys

import argparse
import ast
import json
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
CINE = ROOT / "tools/blender/build_intro_cinematic.py"
FRAMES = ROOT / "source_assets/video/intro_frames"
OUT = ROOT / "assets/video/intro_cinematic.ogv"
AUDIO = ROOT / "assets/audio"
SR = 48000
FPS = 24
DISSOLVE_S = 0.5
RAIN_STOP_FRAME = 52      # build_intro_cinematic.s06_rain_stops: stop
TRAIN_STOP_FRAME = 230    # build_intro_cinematic.s07_train: stop_frame
WALK_MPS = 1.1


def shots() -> list[tuple[str, int]]:
    tree = ast.parse(CINE.read_text())
    for node in tree.body:
        if isinstance(node, ast.AnnAssign) and getattr(node.target, "id", "") == "SHOTS":
            return [tuple(e) for e in ast.literal_eval(node.value)]
    raise SystemExit("SHOTS not found in build_intro_cinematic.py")


def timeline() -> tuple[dict[str, float], float]:
    starts: dict[str, float] = {}
    t = 0.0
    for name, frames in shots():
        starts[name] = t
        t += frames / FPS - DISSOLVE_S
    return starts, t + DISSOLVE_S


# --------------------------------------------------------------------------- audio
def load(rel: str) -> np.ndarray:
    """Decodes any asset to float32 stereo 48 kHz."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(AUDIO / rel), "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"],
                         check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).copy()


def db(x: float) -> float:
    return 10.0 ** (x / 20.0)


def lowpass(x: np.ndarray, hz: float) -> np.ndarray:
    spec = np.fft.rfft(x, axis=0)
    f = np.fft.rfftfreq(x.shape[0], 1.0 / SR)
    spec *= (1.0 / np.sqrt(1.0 + (f / hz) ** 4))[:, None]
    return np.fft.irfft(spec, n=x.shape[0], axis=0).astype(np.float32)


class Mix:
    def __init__(self, seconds: float) -> None:
        self.buf = np.zeros((int(seconds * SR) + SR, 2), dtype=np.float32)
        self.cache: dict[str, np.ndarray] = {}

    def _src(self, rel: str) -> np.ndarray:
        if rel not in self.cache:
            self.cache[rel] = load(rel)
        return self.cache[rel]

    def bed(self, rel: str, t0: float, t1: float, gain_db: float, fin: float = 0.8, fout: float = 0.8,
            lp: float | None = None, ramp_db: tuple[float, float] | None = None, offset_s: float = 0.0) -> None:
        """Loops `rel` from t0 to t1 with fades; ramp_db=(start, end) for a level ramp; fout=0 → hard cut."""
        src = self._src(rel)
        n = int((t1 - t0) * SR)
        if n <= 0:
            return
        start = int(offset_s * SR) % src.shape[0]
        idx = (np.arange(n) + start) % src.shape[0]
        x = src[idx].copy()
        if lp:
            x = lowpass(x, lp)
        env = np.ones(n, dtype=np.float32)
        if fin > 0:
            k = min(n, int(fin * SR))
            env[:k] *= np.linspace(0, 1, k)
        if fout > 0:
            k = min(n, int(fout * SR))
            env[-k:] *= np.linspace(1, 0, k)
        g = np.full(n, db(gain_db), dtype=np.float32)
        if ramp_db:
            g = db(np.linspace(ramp_db[0], ramp_db[1], n)).astype(np.float32)
        x *= (env * g)[:, None]
        i0 = int(t0 * SR)
        self.buf[i0:i0 + n] += x[: self.buf.shape[0] - i0]

    def hit(self, rel: str, t: float, gain_db: float = 0.0, lp: float | None = None, pitch: float = 1.0) -> None:
        x = self._src(rel)
        if pitch != 1.0:
            idx = np.arange(0, x.shape[0] - 1, pitch)
            x = np.stack([np.interp(idx, np.arange(x.shape[0]), x[:, c]) for c in range(2)], axis=1).astype(np.float32)
        if lp:
            x = lowpass(x, lp)
        i0 = int(t * SR)
        m = min(x.shape[0], self.buf.shape[0] - i0)
        self.buf[i0:i0 + m] += x[:m] * db(gain_db)

    def raw(self, x: np.ndarray, t: float, gain_db: float = 0.0) -> None:
        i0 = int(t * SR)
        m = min(x.shape[0], self.buf.shape[0] - i0)
        self.buf[i0:i0 + m] += x[:m] * db(gain_db)


def synth_lamp_death(rng: np.random.Generator) -> np.ndarray:
    """A sodium lamp dying: ballast buzz, a tick, a soft thump."""
    n = int(0.9 * SR)
    t = np.arange(n) / SR
    buzz = np.sign(np.sin(2 * np.pi * 100 * t)) * 0.25 * np.exp(-t / 0.18) * (rng.random(n) < 0.6)
    tick = rng.standard_normal(n) * np.exp(-t / 0.004)
    thump = np.sin(2 * np.pi * 70 * t) * np.exp(-t / 0.06)
    x = (0.4 * buzz + 0.5 * tick + 0.6 * thump).astype(np.float32)
    return np.stack([x, x], axis=1)


def synth_crackle(rng: np.random.Generator, seconds: float) -> np.ndarray:
    """Kerosene stove: low roar + sparse crackles."""
    n = int(seconds * SR)
    roar = lowpass(np.repeat(rng.standard_normal((n, 1)).astype(np.float32), 2, axis=1), 400) * 0.25
    pops = np.zeros((n, 2), dtype=np.float32)
    for _ in range(int(seconds * 7)):
        i = rng.integers(0, n - 2000)
        k = np.arange(1500)
        pops[i:i + 1500] += (rng.standard_normal(1500) * np.exp(-k / 120.0) * rng.uniform(0.2, 0.7))[:, None]
    return roar + pops


def score(starts: dict[str, float], total: float) -> np.ndarray:
    rng = np.random.default_rng(1913)
    m = Mix(total)
    s = starts
    rain_stop = s["s06_rain_stops"] + RAIN_STOP_FRAME / FPS
    train_stop = s["s07_train"] + TRAIN_STOP_FRAME / FPS
    # s01 office: rain on the glass, a dying tubelight, phone pings for Aai's messages
    m.bed("amb/amb_rain_roof_loop.ogg", 0.0, s["s02_road"] + 0.6, -15, fin=1.5, lp=1400)
    m.bed("amb/amb_coach_fan_loop.ogg", 0.0, s["s02_road"] + 0.4, -30, fin=1.5, lp=700)
    m.bed("mus/mus_menu_theme_loop.ogg", 0.0, s["s03_gate"], -24, fin=2.5, fout=4.0)
    for t in (1.0, 2.6, 4.2):
        m.hit("sfx/sfx_phone_ping.wav", t, -12)
    # s02 road / s03 gate: full monsoon outside, wet footsteps (2 per second), thunder, a lamp dying
    m.bed("amb/amb_monsoon_rain_loop.ogg", s["s02_road"] - 0.4, s["s04_booking"] + 0.4, -7, fin=0.8, fout=0.5)
    m.hit("sfx/sfx_phone_ping.wav", s["s02_road"] + 2.0, -13)
    steps = [s["s02_road"] + 0.25 + k * 0.5 for k in range(int((s["s03_gate"] - s["s02_road"]) * 2))]
    steps += [s["s03_gate"] + 0.2 + k * 0.5 for k in range(int((s["s04_booking"] - s["s03_gate"] - 0.8) * 2))]
    for k, t in enumerate(steps):
        m.hit(f"sfx/sfx_footstep_metal_{k % 4 + 1:02d}.wav", t, -17, lp=2200, pitch=0.85)
    m.hit("sfx/sfx_thunder_01.wav", s["s02_road"] + 4.2, -5)
    start_y = 37.5
    for ly in range(-6, 80, 10):
        if start_y - 11.0 < ly - 1.5 < start_y:
            m.raw(synth_lamp_death(rng), s["s02_road"] + (start_y - (ly - 1.5)) / WALK_MPS, -8)
    # s04 booking: inside, rain muffled; the machine prints the ticket
    m.bed("amb/amb_monsoon_rain_loop.ogg", s["s04_booking"], s["s05_platform"] + 0.3, -20, lp=1100, offset_s=7.0)
    m.hit("sfx/sfx_ui_select.wav", s["s04_booking"] + 1.8, -10)
    for k in range(3):
        m.hit(f"sfx/sfx_ticket_punch_0{k + 1}.wav", s["s04_booking"] + 2.4 + k * 0.32, -9)
    # s05 platform → s06: rain and platform night until the rain stops — all at once
    m.bed("amb/amb_monsoon_rain_loop.ogg", s["s05_platform"] - 0.3, rain_stop, -8, fin=0.6, fout=0.0, offset_s=13.0)
    m.bed("amb/amb_rain_roof_loop.ogg", s["s05_platform"], rain_stop, -14, fin=0.6, fout=0.0)
    m.bed("amb/amb_platform_night_loop.ogg", s["s05_platform"], rain_stop, -16, fout=0.0)
    for k in range(int(5.4 * 2)):
        m.hit(f"sfx/sfx_footstep_metal_{k % 4 + 1:02d}.wav", s["s05_platform"] + 0.2 + k * 0.5, -18, lp=2600)
    m.hit("sfx/sfx_thunder_02.wav", s["s05_platform"] + 2.5, -11)
    m.hit("sfx/sfx_phone_ping.wav", s["s05_platform"] + 5.6, -13)
    # After: near-silence, the board's flicker, a drone
    m.bed("amb/amb_platform_night_loop.ogg", rain_stop, total, -30, fin=3.0, fout=2.0, lp=900)
    m.bed("mus/mus_drone_coach13_loop.ogg", rain_stop + 0.6, total, -19, fin=5.0, fout=3.0)
    m.hit("sfx/sfx_stinger_drop.wav", rain_stop + 0.05, -16)
    # s07 train: no horn. Rails sing, the motor hums closer, brakes, air.
    m.bed("amb/amb_rail_roar_loop.ogg", s["s07_train"], train_stop + 0.3, 0, fin=2.0, fout=1.2, lp=2400, ramp_db=(-34, -11))
    m.bed("amb/amb_coach_motor_loop.ogg", s["s07_train"] + 3.0, total, 0, fin=3.0, fout=2.5, ramp_db=(-30, -16))
    gap = 0.9
    t = s["s07_train"] + 3.5
    while t < train_stop - 0.4:
        m.hit(f"sfx/sfx_rail_joint_0{rng.integers(1, 5)}.wav", t, -14)
        m.hit(f"sfx/sfx_rail_joint_0{rng.integers(1, 5)}.wav", t + 0.12, -17)
        t += gap
        gap *= 1.09
    m.hit("sfx/sfx_brake_squeal.wav", train_stop - 3.6, -10)
    m.hit("sfx/sfx_brake_air_release.wav", train_stop + 0.15, -7)
    m.hit("sfx/sfx_announce_chime.wav", train_stop + 0.9, -6, pitch=0.84)  # almost the normal one
    # s08 stove / s09 door: the stove still burning; the coach fans; your heartbeat
    m.raw(synth_crackle(rng, s["s09_door"] - s["s08_stove"] + 0.5), s["s08_stove"], -14)
    m.bed("amb/amb_coach_fan_loop.ogg", s["s09_door"], total, -17, fin=1.0, fout=2.0)
    for k in range(5):
        m.hit("sfx/sfx_heartbeat.wav", s["s09_door"] + 2.0 + k * 0.95, -12 + k)
    out = m.buf[: int(total * SR)]
    return out


def write_wav(path: Path, x: np.ndarray) -> None:
    peak = float(np.max(np.abs(x))) or 1.0
    x = x / max(1.0, peak / 0.95)
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


# --------------------------------------------------------------------------- picture
def video_filter(starts: dict[str, float], total: float) -> str:
    names = [n for n, _ in shots()]
    parts = []
    prev = "[0:v]"
    for i in range(1, len(names)):
        out = f"[x{i}]"
        parts.append(f"{prev}[{i}:v]xfade=transition=fade:duration={DISSOLVE_S}:offset={starts[names[i]]:.3f}{out}")
        prev = out
    bars = int(round((720 - 1280 / 2.35) / 2))
    grade = (
        f"{prev}fade=t=in:st=0:d=1.2,fade=t=out:st={total - 1.8:.3f}:d=1.8,format=gbrp,split[a][b];"
        "[b]curves=all='0/0 0.62/0 1/1',gblur=sigma=14[g];"
        "[a][g]blend=all_mode=screen:all_opacity=0.55,format=yuv420p,"
        "vignette=angle=PI/4.6,noise=alls=7:allf=t+u,"
        f"drawbox=x=0:y=0:w=iw:h={bars}:color=black:t=fill,drawbox=x=0:y=ih-{bars}:w=iw:h={bars}:color=black:t=fill[v]"
    )
    return ";".join(parts + [grade])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", default=str(FRAMES))
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--timeline-only", action="store_true")
    a = ap.parse_args()
    starts, total = timeline()
    print(json.dumps({"starts_s": {k: round(v, 3) for k, v in starts.items()}, "total_s": round(total, 3),
                      "rain_stop_s": round(starts["s06_rain_stops"] + RAIN_STOP_FRAME / FPS, 3),
                      "train_stop_s": round(starts["s07_train"] + TRAIN_STOP_FRAME / FPS, 3)}, indent=1))
    if a.timeline_only:
        return
    frames = Path(a.frames)
    for name, n in shots():
        have = len(list((frames / name).glob("*.png")))
        if have < n:
            raise SystemExit(f"{name}: {have}/{n} frames rendered")
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        wav = Path(td) / "score.wav"
        write_wav(wav, score(starts, total))
        cmd = ["ffmpeg", "-y", "-v", "error"]
        for name, _ in shots():
            cmd += ["-framerate", str(FPS), "-i", str(frames / name / "%04d.png")]
        cmd += ["-i", str(wav), "-filter_complex", video_filter(starts, total),
                "-map", "[v]", "-map", f"{len(shots())}:a",
                "-af", "loudnorm=I=-18:TP=-1.5:LRA=14",
                "-c:v", "libtheora", "-q:v", "7", "-c:a", "libvorbis", "-q:a", "5", "-ar", str(SR),
                "-t", f"{total:.3f}", str(out)]
        subprocess.run(cmd, check=True)
    print(f"wrote {out.relative_to(ROOT)} ({out.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    # Kept for reference: it would write over the assets that tools/build_film_cut.py make now.
    if "--force" not in sys.argv:
        raise SystemExit("Superseded by tools/build_film_cut.py. Add --force to run it anyway.")
    sys.argv.remove("--force")
    main()
