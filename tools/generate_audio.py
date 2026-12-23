#!/usr/bin/env python3
"""Synthesises every LAST FAST sound effect, ambience bed and music loop (specs §11).

All audio is original, procedurally generated here (numpy only) — no recordings, no samples.
Run from the repo root:  python3 tools/generate_audio.py [--only name,name]

Design notes
- Loops are built entirely with *circular* processing: FFT filtering, FFT reverb and event
  placement all wrap around the loop length, so every loop is seamless by construction.
- Loops are long (30–64 s) so repetition is not noticeable; one-shots have ≥3 variants when
  heard repeatedly (specs §11.3).
- Metallic sounds (rail joints, floor, fan cage) use modal synthesis: a bank of damped
  sinusoids at inharmonic partials, excited by short noise bursts.
- Output: loops → Ogg Vorbis q5 stereo 48 kHz; one-shots → WAV 16-bit mono 48 kHz (specs §11.1).
"""
from __future__ import annotations

import sys

import argparse
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path
from typing import Callable

import numpy as np

SR = 48000
ROOT = Path(__file__).resolve().parent.parent
SFX_DIR = ROOT / "assets" / "audio" / "sfx"
AMB_DIR = ROOT / "assets" / "audio" / "amb"
MUS_DIR = ROOT / "assets" / "audio" / "mus"

Array = np.ndarray


# --------------------------------------------------------------------------- helpers
def t_axis(n: int) -> Array:
    return np.arange(n, dtype=np.float64) / SR


def white(rng: np.random.Generator, n: int) -> Array:
    return rng.standard_normal(n)


def spectral_shape(x: Array, gain_fn: Callable[[Array], Array]) -> Array:
    """Circular FFT filter: multiplies the spectrum by gain_fn(freq_hz)."""
    spec = np.fft.rfft(x)
    f = np.fft.rfftfreq(x.shape[-1], 1.0 / SR)
    f[0] = 1e-3
    return np.fft.irfft(spec * gain_fn(f), n=x.shape[-1])


def band(lo: float | None, hi: float | None, order: int = 2) -> Callable[[Array], Array]:
    def g(f: Array) -> Array:
        out = np.ones_like(f)
        if lo:
            out /= np.sqrt(1.0 + (lo / f) ** (2 * order))
        if hi:
            out /= np.sqrt(1.0 + (f / hi) ** (2 * order))
        return out
    return g


def bp(x: Array, lo: float | None, hi: float | None, order: int = 2) -> Array:
    return spectral_shape(x, band(lo, hi, order))


def pink(rng: np.random.Generator, n: int) -> Array:
    return spectral_shape(white(rng, n), lambda f: 1.0 / np.sqrt(np.maximum(f, 20.0)))


def brown(rng: np.random.Generator, n: int) -> Array:
    return spectral_shape(white(rng, n), lambda f: 1.0 / np.maximum(f, 15.0))


def peak(x: Array, centre: float, width_oct: float, gain_db: float) -> Array:
    """Adds a resonant bump (Gaussian in log-frequency)."""
    k = 10 ** (gain_db / 20.0) - 1.0
    return spectral_shape(x, lambda f: 1.0 + k * np.exp(-0.5 * (np.log2(f / centre) / width_oct) ** 2))


def norm(x: Array, level: float = 1.0) -> Array:
    m = float(np.max(np.abs(x)))
    return x * (level / m) if m > 0 else x


def rms_db(x: Array) -> float:
    return 20.0 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-12)


def to_rms(x: Array, target_db: float, ceiling: float = 0.89) -> Array:
    """Normalises to a target RMS (≈ LUFS for broadband beds) without exceeding the ceiling."""
    x = x * 10 ** ((target_db - rms_db(x)) / 20.0)
    m = float(np.max(np.abs(x)))
    if m > ceiling:
        x = soft_clip(x / m * ceiling * 1.15) * ceiling / np.tanh(1.15)
    return x


def soft_clip(x: Array) -> Array:
    return np.tanh(x)


def env_ad(n: int, attack_s: float, decay_s: float) -> Array:
    t = t_axis(n)
    a = np.clip(t / max(attack_s, 1e-4), 0.0, 1.0)
    return a * np.exp(-np.maximum(t - attack_s, 0.0) / max(decay_s, 1e-4))


def fade(x: Array, fin_s: float = 0.003, fout_s: float = 0.02) -> Array:
    n = x.shape[-1]
    e = np.ones(n)
    a, b = int(fin_s * SR), int(fout_s * SR)
    if a > 0:
        e[:a] = np.linspace(0, 1, a)
    if b > 0:
        e[-b:] *= np.linspace(1, 0, b) ** 2
    return x * e


def periodic_lfo(n: int, cycles: int, phase: float = 0.0) -> Array:
    """Sine LFO with an integer number of cycles over the loop (stays seamless)."""
    return np.sin(2 * np.pi * cycles * np.arange(n) / n + phase)


def smooth_random(rng: np.random.Generator, n: int, max_cycles: int, depth: float = 1.0) -> Array:
    """Seamless band-limited random modulation in [-depth, depth]."""
    x = np.zeros(n)
    for c in range(1, max_cycles + 1):
        x += rng.standard_normal() / c * periodic_lfo(n, c, rng.uniform(0, 2 * np.pi))
    return norm(x, depth)


def add_wrapped(buf: Array, ev: Array, start: int) -> None:
    """Adds an event into a loop buffer, wrapping past the end (seamless)."""
    n = buf.shape[-1]
    idx = (start + np.arange(ev.shape[-1])) % n
    np.add.at(buf, idx, ev)


def modal(rng: np.random.Generator, n: int, partials: list[tuple[float, float, float]], detune: float = 0.0) -> Array:
    """Sum of damped sines: (freq_hz, amp, decay_s)."""
    t = t_axis(n)
    out = np.zeros(n)
    for f, a, d in partials:
        ff = f * (1.0 + rng.uniform(-detune, detune))
        out += a * np.sin(2 * np.pi * ff * t + rng.uniform(0, 2 * np.pi)) * np.exp(-t / d)
    return out


def reverb_ir(rng: np.random.Generator, seconds: float, damping_hz: float, predelay_s: float = 0.01,
              stereo: bool = True) -> Array:
    n = int(seconds * SR)
    ch = 2 if stereo else 1
    t = t_axis(n)
    irs = []
    for _ in range(ch):
        tail = white(rng, n) * np.exp(-6.9 * t / seconds)  # −60 dB at `seconds`
        tail = bp(tail, 120.0, damping_hz, 1)
        # higher frequencies decay faster: blend in a darker copy towards the end
        dark = bp(tail, None, damping_hz * 0.35, 1)
        mix = np.clip(t / seconds * 1.6, 0, 1)
        tail = tail * (1 - mix) + dark * mix
        pre = int(predelay_s * SR)
        tail = np.concatenate([np.zeros(pre), tail])[:n]
        irs.append(tail / (np.sqrt(np.sum(tail ** 2)) + 1e-9))
    return np.array(irs)


def convolve_circular(x: Array, ir: Array) -> Array:
    n = x.shape[-1]
    h = np.zeros(n)
    h[: min(n, ir.shape[-1])] = ir[: min(n, ir.shape[-1])]
    return np.fft.irfft(np.fft.rfft(x) * np.fft.rfft(h), n=n)


def convolve_linear(x: Array, ir: Array) -> Array:
    n = x.shape[-1] + ir.shape[-1]
    return np.fft.irfft(np.fft.rfft(x, n) * np.fft.rfft(ir, n), n=n)


def reverb_loop(st: Array, ir: Array, wet: float) -> Array:
    out = np.empty_like(st)
    for c in range(2):
        out[c] = st[c] * (1 - wet * 0.5) + convolve_circular(st[c], ir[c % ir.shape[0]]) * wet * 3.0
    return out


def reverb_oneshot(x: Array, ir: Array, wet: float) -> Array:
    y = convolve_linear(x, ir[0])
    dry = np.concatenate([x, np.zeros(y.shape[-1] - x.shape[-1])])
    return dry * (1 - wet * 0.5) + y * wet * 3.0


def stereo(rng: np.random.Generator, mono_fn: Callable[[np.random.Generator], Array]) -> Array:
    """Decorrelated stereo from two independent renders of the same generator."""
    return np.array([mono_fn(np.random.default_rng(rng.integers(1 << 30))) for _ in range(2)])


def midi_hz(m: float) -> float:
    return 440.0 * 2 ** ((m - 69) / 12.0)


# --------------------------------------------------------------------------- writers
def write_wav(path: Path, x: Array) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    x = np.atleast_2d(x)
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2").T.copy()
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(x.shape[0])
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def measure_lufs(path: Path) -> float:
    """Integrated loudness (EBU R128) via ffmpeg — the meter specs §11.2 targets are defined on."""
    res = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128", "-f", "null", "-"],
                         capture_output=True, text=True, check=True)
    lines = [ln for ln in res.stderr.splitlines() if ln.strip().startswith("I:")]
    return float(lines[-1].split()[1])


def write_ogg(path: Path, x: Array, lufs: float, quality: int = 5) -> None:
    """Encodes a loop at a static gain that lands on the target integrated loudness."""
    path.parent.mkdir(parents=True, exist_ok=True)
    x = norm(x, 0.5)
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td) / "src.wav"
        write_wav(tmp, x)
        gain = 10 ** ((lufs - measure_lufs(tmp)) / 20.0)
        x = x * gain
        m = float(np.max(np.abs(x)))
        if m > 0.7:  # keep ≥ 3 dB of true-peak headroom
            x = np.tanh(x / m * 1.2) * 0.7 / np.tanh(1.2)
        write_wav(tmp, x)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp), "-c:a", "libvorbis",
                        "-q:a", str(quality), "-ar", str(SR), str(path)], check=True)


def oneshot(path: Path, x: Array, peak_dbfs: float = -3.0) -> None:
    write_wav(path, fade(norm(x, 10 ** (peak_dbfs / 20.0)), 0.0, 0.03))


# --------------------------------------------------------------------------- one-shots
def sfx_rail_joints() -> None:
    """Wheel over a rail joint: low thump + inharmonic steel ring + contact crack (specs §11.5)."""
    for i in range(4):
        rng = np.random.default_rng(100 + i)
        n = int(0.75 * SR)
        t = t_axis(n)
        f0 = rng.uniform(52, 68)
        thump = np.sin(2 * np.pi * (f0 * t + 18 * (1 - np.exp(-t / 0.03)) * 0.03)) * np.exp(-t / 0.07)
        thump += 0.5 * bp(white(rng, n), 40, 220) * np.exp(-t / 0.035)
        ring = modal(rng, n, [(430, 0.5, 0.09), (980, 0.45, 0.07), (1610, 0.35, 0.05),
                              (2490, 0.22, 0.035), (3870, 0.12, 0.02), (5300, 0.06, 0.012)], detune=0.06)
        crack = bp(white(rng, n), 1500, 7000) * np.exp(-t / 0.006)
        rattle = bp(white(rng, n), 600, 3000) * np.exp(-t / 0.12) * (rng.random(n) < 0.02)
        x = 1.0 * thump + 0.32 * ring + 0.45 * crack + 0.6 * bp(rattle, 500, 3500)
        x = bp(x, 35, 9000)
        oneshot(SFX_DIR / f"sfx_rail_joint_{i + 1:02d}.wav", x, -2.0)


def sfx_footsteps() -> None:
    """Footstep on the chequered steel coach floor: heel thump, sole scuff, short floor-plate ring."""
    for i in range(4):
        rng = np.random.default_rng(200 + i)
        n = int(0.4 * SR)
        t = t_axis(n)
        heel = bp(white(rng, n), 60, 420) * env_ad(n, 0.002, 0.028)
        toe_delay = int(rng.uniform(0.05, 0.075) * SR)
        toe = np.zeros(n)
        toe[toe_delay:] = (bp(white(rng, n - toe_delay), 150, 1400) * env_ad(n - toe_delay, 0.002, 0.02))
        scuff = bp(white(rng, n), 1800, 7500) * env_ad(n, 0.01, 0.045) * 0.18
        plate = modal(rng, n, [(310, 0.3, 0.06), (742, 0.25, 0.04), (1290, 0.15, 0.025), (2210, 0.08, 0.015)], 0.08)
        x = heel + 0.6 * toe + scuff + 0.22 * plate
        oneshot(SFX_DIR / f"sfx_footstep_metal_{i + 1:02d}.wav", x, -4.0)


def sfx_heartbeat() -> None:
    rng = np.random.default_rng(300)
    n = int(0.75 * SR)
    t = t_axis(n)

    def beat(start: float, amp: float, f: float) -> Array:
        tt = np.maximum(t - start, 0.0)
        e = (t >= start) * (1 - np.exp(-tt / 0.006)) * np.exp(-tt / 0.075)
        return amp * np.sin(2 * np.pi * f * tt * (1 + 0.6 * np.exp(-tt / 0.03))) * e

    x = beat(0.0, 1.0, 46) + beat(0.255, 0.62, 58)
    x += 0.15 * bp(white(rng, n), 30, 160) * (beat(0.0, 1, 46) ** 2 + beat(0.255, 0.6, 58) ** 2)
    oneshot(SFX_DIR / "sfx_heartbeat.wav", bp(x, 25, 400), -2.0)


def sfx_horn() -> None:
    """EMU air horn: two reed tones a minor third apart, brassy harmonics, pitch scoop, outdoor tail."""
    rng = np.random.default_rng(400)
    dur = 2.3
    n = int(dur * SR)
    t = t_axis(n)
    x = np.zeros(n)
    for f0, a in ((311.0, 1.0), (370.0, 0.85)):
        scoop = 1.0 - 0.035 * np.exp(-t / 0.08)
        vib = 1.0 + 0.0025 * np.sin(2 * np.pi * 5.3 * t + rng.uniform(0, 6))
        phase = 2 * np.pi * np.cumsum(f0 * scoop * vib) / SR
        for h in range(1, 16):
            x += a * (1.0 / h ** 1.05) * np.sin(h * phase + rng.uniform(0, 0.4))
    x = peak(x, 1150, 0.5, 9)  # bell flare formant
    x = peak(x, 2600, 0.4, 4)
    env = np.clip(t / 0.07, 0, 1) * np.clip((dur - 0.25 - t) / 0.25, 0, 1) ** 0.5
    env *= 1 + 0.03 * smooth_random(rng, n, 30)
    x = bp(x * env + 0.04 * bp(white(rng, n), 800, 5000) * env, 120, 7000)
    ir = reverb_ir(rng, 2.6, 4500, 0.06, stereo=False)
    x = reverb_oneshot(x, ir, 0.35)
    oneshot(SFX_DIR / "sfx_horn_long.wav", x, -2.0)


def sfx_chime() -> None:
    """Three-note PA chime (fictional — not a real railway chime)."""
    rng = np.random.default_rng(500)
    n = int(3.2 * SR)
    t = t_axis(n)
    x = np.zeros(n)
    for k, (m, st) in enumerate(((76, 0.0), (72, 0.42), (79, 0.84))):
        f = midi_hz(m)
        tt = np.maximum(t - st, 0)
        on = t >= st
        for ratio, a, d in ((1.0, 1.0, 1.3), (2.0, 0.28, 0.6), (3.01, 0.09, 0.3), (4.17, 0.05, 0.18)):
            x += on * a * np.sin(2 * np.pi * f * ratio * tt) * np.exp(-tt / d) * (1 - np.exp(-tt / 0.004))
    ir = reverb_ir(rng, 1.6, 6000, 0.02, stereo=False)
    oneshot(SFX_DIR / "sfx_announce_chime.wav", reverb_oneshot(x, ir, 0.25)[:n], -3.0)


def sfx_brakes() -> None:
    rng = np.random.default_rng(600)
    # Squeal: narrow tonal band with roughness, rising then falling as the train stops.
    n = int(3.4 * SR)
    t = t_axis(n)
    f = 2350 + 380 * np.sin(np.pi * t / 3.4) + 35 * smooth_random(rng, n, 40)
    ph = 2 * np.pi * np.cumsum(f) / SR
    rough = 1 + 0.5 * smooth_random(rng, n, 120)
    tone = (np.sin(ph) + 0.3 * np.sin(2 * ph + 0.4)) * rough
    grind = bp(white(rng, n), 400, 2500) * 0.35
    env = np.clip(t / 0.4, 0, 1) * np.clip((3.4 - t) / 0.5, 0, 1)
    oneshot(SFX_DIR / "sfx_brake_squeal.wav", bp((0.5 * tone + grind) * env, 200, 9000), -6.0)
    # Pneumatic release: "pssshh" with a falling band.
    n = int(1.8 * SR)
    t = t_axis(n)
    x = white(rng, n)
    x = bp(x, 900, 9000) * np.exp(-t / 0.55) * np.clip(t / 0.015, 0, 1)
    oneshot(SFX_DIR / "sfx_brake_air_release.wav", x, -5.0)


def sfx_doors() -> None:
    """Connecting door: latch clunk + roller rumble + end thud (open/close), a locked-handle rattle,
    and the guard's two-tone departure whistle (all fictional, synthesised)."""
    def clunk(rng: np.random.Generator, n: int, f_scale: float = 1.0) -> Array:
        t = t_axis(n)
        body = modal(rng, n, [(180 * f_scale, 0.8, 0.06), (410 * f_scale, 0.5, 0.05), (930 * f_scale, 0.35, 0.03),
                              (1720 * f_scale, 0.2, 0.02), (2900 * f_scale, 0.1, 0.012)], detune=0.04)
        return body + 0.4 * bp(white(rng, n), 300, 4000) * np.exp(-t / 0.01)

    for name, seed, close in (("sfx_door_slide_open", 700, False), ("sfx_door_slide_close", 701, True)):
        rng = np.random.default_rng(seed)
        dur = 1.25
        n = int(dur * SR)
        t = t_axis(n)
        x = np.zeros(n)
        slide0, slide1 = (0.12, 0.85) if not close else (0.05, 0.82)
        # Roller rumble: low band noise with wheel-flat ticks, swelling over the slide.
        roll_env = np.clip((t - slide0) / 0.08, 0, 1) * np.clip((slide1 - t) / 0.12, 0, 1)
        rumble = bp(brown(rng, n), 60, 700) * (1 + 0.35 * np.sin(2 * np.pi * 23 * t))
        ticks = bp(white(rng, n) * (rng.random(n) < 0.004), 800, 5000)
        x += roll_env * (0.9 * rumble / (np.max(np.abs(rumble)) + 1e-9) + 0.5 * ticks)
        # Rubber seal squeak, faint and rising
        sq_f = 900 + 500 * np.clip((t - slide0) / (slide1 - slide0), 0, 1)
        x += 0.05 * roll_env * np.sin(2 * np.pi * np.cumsum(sq_f) / SR)
        if not close:
            x[: int(0.25 * SR)] += 0.9 * clunk(rng, int(0.25 * SR), 1.0)  # latch release
            i0 = int(slide1 * SR)
            x[i0:i0 + int(0.3 * SR)] += 0.45 * clunk(rng, int(0.3 * SR), 0.7)[: n - i0]  # soft stop in the pocket
        else:
            i0 = int(slide1 * SR)
            m = min(int(0.4 * SR), n - i0)
            x[i0:i0 + m] += 1.3 * clunk(rng, m, 0.62) + 0.6 * bp(white(rng, m), 50, 300) * np.exp(-t_axis(m) / 0.05)
        ir = reverb_ir(rng, 0.7, 5000, 0.01, stereo=False)
        oneshot(SFX_DIR / f"{name}.wav", bp(reverb_oneshot(x, ir, 0.18)[:n], 40, 10000), -3.0)

    rng = np.random.default_rng(702)
    n = int(0.9 * SR)
    x = np.zeros(n)
    for k, st in enumerate((0.0, 0.13, 0.24, 0.41, 0.52)):
        i0 = int(st * SR)
        m = n - i0
        x[i0:] += (0.9 - 0.12 * k) * clunk(rng, m, 1.25 + 0.1 * rng.uniform(-1, 1))
    oneshot(SFX_DIR / "sfx_door_locked.wav", bp(x, 80, 9000), -4.0)

    rng = np.random.default_rng(703)
    dur = 1.6
    n = int(dur * SR)
    t = t_axis(n)
    # Pea whistle: two short blasts, the pea makes a ~32 Hz trill (AM + FM)
    x = np.zeros(n)
    for st, ln, f0 in ((0.0, 0.32, 2850.0), (0.45, 0.95, 2650.0)):
        on = (t >= st) & (t < st + ln)
        tt = t - st
        trill = 0.55 + 0.45 * np.sin(2 * np.pi * 32 * tt)
        fm = f0 * (1 + 0.012 * np.sin(2 * np.pi * 32 * tt + 0.7))
        ph = 2 * np.pi * np.cumsum(fm) / SR
        env = np.clip(tt / 0.02, 0, 1) * np.clip((ln - tt) / 0.05, 0, 1)
        x += on * env * trill * (np.sin(ph) + 0.18 * np.sin(2 * ph) + 0.25 * bp(white(rng, n), 2000, 6000))
    ir = reverb_ir(rng, 1.8, 6000, 0.04, stereo=False)
    oneshot(SFX_DIR / "sfx_guard_whistle.wav", reverb_oneshot(x, ir, 0.3)[:n], -4.0)


def sfx_thunder() -> None:
    for i in range(2):
        rng = np.random.default_rng(700 + i)
        n = int(7.0 * SR)
        t = t_axis(n)
        rumble = brown(rng, n)
        crackle = np.zeros(n)
        for _ in range(60):
            s = int(abs(rng.normal(0.35, 0.5)) * SR)
            if s < n - 2000:
                k = int(rng.uniform(0.01, 0.12) * SR)
                crackle[s:s + k] += bp(white(rng, k), 200, 1800) * np.exp(-np.arange(k) / (k / 3)) * rng.uniform(0.2, 1)
        env = np.clip(t / 0.25, 0, 1) * np.exp(-t / 2.2) * (1 + 0.6 * np.abs(smooth_random(rng, n, 25)))
        x = bp(rumble * env + 0.3 * crackle * np.exp(-t / 1.0), 20, 900)
        ir = reverb_ir(rng, 3.5, 1200, 0.05, stereo=False)
        oneshot(SFX_DIR / f"sfx_thunder_{i + 1:02d}.wav", reverb_oneshot(x, ir, 0.5), -3.0)


def sfx_ui() -> None:
    rng = np.random.default_rng(800)
    # Hover: relay-tick + faint LED beep; Select: two-step beep; Back: lower descending.
    n = int(0.12 * SR)
    t = t_axis(n)
    tick = bp(white(rng, n), 2000, 9000) * np.exp(-t / 0.002)
    beep = np.sin(2 * np.pi * 1760 * t) * env_ad(n, 0.002, 0.03)
    oneshot(SFX_DIR / "sfx_ui_hover.wav", tick + 0.25 * beep, -9.0)
    n = int(0.32 * SR)
    t = t_axis(n)
    x = np.sin(2 * np.pi * 988 * t) * env_ad(n, 0.002, 0.05)
    t2 = np.maximum(t - 0.075, 0)
    x += (t > 0.075) * np.sin(2 * np.pi * 1480 * t2) * np.exp(-t2 / 0.09) * (1 - np.exp(-t2 / 0.002))
    x += 0.5 * bp(white(rng, n), 1500, 8000) * np.exp(-t / 0.003)
    oneshot(SFX_DIR / "sfx_ui_select.wav", x, -7.0)
    x = np.sin(2 * np.pi * 740 * t) * env_ad(n, 0.002, 0.05)
    x += (t > 0.07) * np.sin(2 * np.pi * 494 * np.maximum(t - 0.07, 0)) * np.exp(-np.maximum(t - 0.07, 0) / 0.08)
    oneshot(SFX_DIR / "sfx_ui_back.wav", x, -8.0)


def sfx_ticket_punch() -> None:
    for i in range(3):
        rng = np.random.default_rng(900 + i)
        n = int(0.3 * SR)
        t = t_axis(n)
        clack = bp(white(rng, n), 900, 6000) * np.exp(-t / 0.008)
        spring = modal(rng, n, [(1800, 0.3, 0.04), (3100, 0.2, 0.025), (4700, 0.1, 0.015)], 0.1)
        paper = bp(white(rng, n), 3000, 10000) * env_ad(n, 0.004, 0.02) * 0.3
        oneshot(SFX_DIR / f"sfx_ticket_punch_{i + 1:02d}.wav", clack + 0.4 * spring + paper, -5.0)


def sfx_phone() -> None:
    rng = np.random.default_rng(1000)
    n = int(1.1 * SR)
    t = t_axis(n)
    gate = ((t % 0.5) < 0.32).astype(float)
    gate = bp(gate, None, 60, 1)
    buzz = np.sign(np.sin(2 * np.pi * 168 * t)) * 0.5 + np.sin(2 * np.pi * 168 * t)
    x = bp(buzz * np.clip(gate, 0, None), 80, 2500) + 0.1 * bp(white(rng, n), 500, 3000) * gate
    oneshot(SFX_DIR / "sfx_phone_buzz.wav", x, -6.0)
    # Notification ping: soft two-tone.
    n = int(0.6 * SR)
    t = t_axis(n)
    x = np.sin(2 * np.pi * 1318.5 * t) * env_ad(n, 0.003, 0.12)
    x += (t > 0.11) * np.sin(2 * np.pi * 1975.5 * np.maximum(t - 0.11, 0)) * np.exp(-np.maximum(t - 0.11, 0) / 0.18)
    oneshot(SFX_DIR / "sfx_phone_ping.wav", x, -8.0)


def sfx_stingers() -> None:
    """Horror stingers: a metallic screech swell and a low sub drop."""
    rng = np.random.default_rng(1100)
    n = int(3.5 * SR)
    t = t_axis(n)
    x = np.zeros(n)
    for f in (233.0, 247.0, 329.6, 466.2, 698.0, 1046.0):
        ph = 2 * np.pi * np.cumsum(f * (1 + 0.012 * smooth_random(rng, n, 15))) / SR
        x += np.sin(ph) * (1 + 0.4 * smooth_random(rng, n, 60)) / (f / 233)
    bow = bp(white(rng, n), 900, 5000) * (1 + smooth_random(rng, n, 80))
    env = (t / 3.5) ** 2.2 * np.clip((3.5 - t) / 0.05, 0, 1)
    sub = np.sin(2 * np.pi * 38 * t) * np.exp(-np.maximum(t - 3.0, 0) / 0.3) * (t > 2.9)
    x = (0.6 * x + 0.3 * bow) * env + 0.5 * sub
    ir = reverb_ir(rng, 3.0, 5000, 0.02, stereo=False)
    oneshot(SFX_DIR / "sfx_stinger_screech.wav", reverb_oneshot(x, ir, 0.4), -3.0)
    n = int(4.0 * SR)
    t = t_axis(n)
    f = 70 * np.exp(-t / 1.2) + 28
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * env_ad(n, 0.01, 1.3)
    x += 0.4 * bp(white(rng, n), 30, 300) * env_ad(n, 0.002, 0.25)
    oneshot(SFX_DIR / "sfx_stinger_drop.wav", x, -2.0)


def sfx_whispers() -> None:
    """Unintelligible breathy whisper: shaped noise through moving vowel formants."""
    for i in range(3):
        rng = np.random.default_rng(1200 + i)
        n = int(2.4 * SR)
        t = t_axis(n)
        src = white(rng, n)
        out = np.zeros(n)
        seg = int(0.16 * SR)
        formants = [(700, 1220), (390, 2300), (300, 870), (640, 1190), (490, 1350), (250, 2200)]
        for s in range(0, n, seg):
            f1, f2 = formants[rng.integers(len(formants))]
            chunk = src[s:s + seg]
            m = chunk.shape[0]
            if m < 64:
                continue
            y = peak(peak(bp(chunk, 200, 7000), f1, 0.25, 14), f2, 0.25, 12)
            w = np.hanning(m) if rng.random() > 0.2 else np.zeros(m)
            out[s:s + m] += y * w
        env = np.clip(t / 0.3, 0, 1) * np.clip((2.4 - t) / 0.4, 0, 1)
        ir = reverb_ir(rng, 2.2, 3500, 0.03, stereo=False)
        oneshot(SFX_DIR / f"sfx_whisper_{i + 1:02d}.wav", reverb_oneshot(bp(out * env, 300, 8000), ir, 0.45), -6.0)


def sfx_breath() -> None:
    rng = np.random.default_rng(1300)
    for name, dur, f1, f2 in (("in", 1.4, 1100, 2600), ("out", 1.7, 600, 1500)):
        n = int(dur * SR)
        t = t_axis(n)
        x = peak(peak(bp(white(rng, n), 250, 6000), f1, 0.5, 9), f2, 0.4, 6)
        env = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** (1.6 if name == "in" else 1.2)
        oneshot(SFX_DIR / f"sfx_breath_{name}.wav", x * env, -10.0)


# --------------------------------------------------------------------------- loops
def amb_motor(seconds: float = 40.0) -> None:
    """Traction motor + gear whine + body rumble. Runtime pitch scales with speed (≈ 13 m/s here)."""
    rng = np.random.default_rng(2000)
    n = int(seconds * SR)

    def mono(r: np.random.Generator) -> Array:
        t = t_axis(n)
        wob = 1 + 0.004 * smooth_random(r, n, 12)
        ph = 2 * np.pi * np.cumsum(176.0 * wob) / SR
        whine = sum((1 / h ** 1.3) * np.sin(h * ph + r.uniform(0, 6)) for h in range(1, 9))
        gear = np.sin(2 * np.pi * np.cumsum(823.0 * wob) / SR) * 0.12
        rumble = bp(brown(r, n), 25, 220) * 2.2 * (1 + 0.35 * smooth_random(r, n, 18))
        bed = bp(pink(r, n), 120, 2200) * 0.6
        rattle_trig = (r.random(n) < 0.0009).astype(float) * r.uniform(0.2, 1.0, n)
        rattle = bp(spectral_shape(rattle_trig, lambda f: 1.0), 1400, 5500) * 4.0
        return norm(rumble, 1) + 0.18 * norm(whine, 1) + gear + 0.4 * norm(bed, 1) + 0.25 * rattle

    st = stereo(rng, mono)
    st = reverb_loop(st, reverb_ir(rng, 0.7, 3000), 0.15)
    write_ogg(AMB_DIR / "amb_coach_motor_loop.ogg", st, -25.0)


def amb_rail_roar(seconds: float = 32.0) -> None:
    """Continuous wheel–rail roar for high speeds (crossfaded in above ~15 m/s, specs §11.5)."""
    rng = np.random.default_rng(2100)
    n = int(seconds * SR)

    def mono(r: np.random.Generator) -> Array:
        x = bp(pink(r, n), 70, 3800)
        for c, g in ((180, 6), (420, 5), (960, 4), (2100, 3)):
            x = peak(x, c * r.uniform(0.95, 1.05), 0.18, g)
        x *= 1 + 0.3 * smooth_random(r, n, 40)
        sq_f = 2600 + 200 * smooth_random(r, n, 6)
        squeal = np.sin(2 * np.pi * np.cumsum(sq_f) / SR) * np.clip(smooth_random(r, n, 8), 0, 1) ** 4
        return norm(x, 1) + 0.04 * squeal

    write_ogg(AMB_DIR / "amb_rail_roar_loop.ogg", stereo(rng, mono), -24.0)


def amb_rain(seconds: float = 48.0) -> None:
    """Heavy monsoon rain: hiss bed, gusts, thousands of individual droplets, distant gutter splash."""
    rng = np.random.default_rng(2200)
    n = int(seconds * SR)

    def mono(r: np.random.Generator) -> Array:
        bed = bp(pink(r, n), 350, 9000) * (1 + 0.28 * smooth_random(r, n, 14))
        drops = np.zeros(n)
        k = int(0.004 * SR)
        tk = t_axis(k)
        for _ in range(int(seconds * 260)):
            f = r.uniform(1800, 7000)
            ev = np.sin(2 * np.pi * f * tk * (1 - 0.3 * tk / tk[-1])) * np.exp(-tk / 0.0012) * r.uniform(0.05, 1) ** 2
            add_wrapped(drops, ev, int(r.integers(n)))
        splash = bp(white(r, n), 150, 1500) * (1 + smooth_random(r, n, 30)) * 0.15
        low = bp(brown(r, n), 30, 180) * 0.5
        return norm(bed, 1) + 0.6 * norm(drops, 1) + norm(splash, 0.25) + norm(low, 0.3)

    write_ogg(AMB_DIR / "amb_monsoon_rain_loop.ogg", stereo(rng, mono), -25.0)


def amb_rain_roof(seconds: float = 40.0) -> None:
    """Rain drumming on the coach's steel roof, heard from inside: dull pings + low boom."""
    rng = np.random.default_rng(2300)
    n = int(seconds * SR)

    def mono(r: np.random.Generator) -> Array:
        hits = (r.random(n) < 0.0045) * r.uniform(0.1, 1.0, n) ** 2
        k = int(0.08 * SR)
        roof = modal(r, k, [(185, 1, 0.04), (412, 0.7, 0.03), (733, 0.5, 0.02), (1240, 0.3, 0.012), (2010, 0.15, 0.008)], 0.1)
        x = np.fft.irfft(np.fft.rfft(hits) * np.fft.rfft(np.pad(roof, (0, n - k))), n=n)
        x = bp(x, 90, 4000) * (1 + 0.25 * smooth_random(r, n, 10))
        hum = bp(pink(r, n), 80, 1200)
        return norm(x, 1) + 0.25 * norm(hum, 1)

    write_ogg(AMB_DIR / "amb_rain_roof_loop.ogg", stereo(rng, mono), -27.0)


def amb_fan(seconds: float = 30.0) -> None:
    """Caged ceiling fans: motor hum, blade-pass air chop, cage rattle once per revolution."""
    rng = np.random.default_rng(2400)
    n = int(seconds * SR)

    def mono(r: np.random.Generator) -> Array:
        t = t_axis(n)
        out = np.zeros(n)
        for fan in range(3):
            rev = r.uniform(13.5, 15.5)
            rev = round(rev * seconds) / seconds  # integer revolutions per loop → seamless
            hum = sum(np.sin(2 * np.pi * h * 100.0 * t + r.uniform(0, 6)) / h ** 1.5 for h in (1, 2, 3, 4))
            air = bp(pink(r, n), 200, 3000) * (1 + 0.45 * np.sin(2 * np.pi * 3 * rev * t))
            rattle = np.zeros(n)
            k = int(0.03 * SR)
            ev = bp(white(r, k), 1500, 6000) * np.exp(-t_axis(k) / 0.004)
            for j in range(int(rev * seconds)):
                if r.random() < 0.55:
                    add_wrapped(rattle, ev * r.uniform(0.2, 1), int(j / rev * SR + r.normal(0, 30)))
            out += (0.1 * hum + norm(air, 1) + 0.35 * rattle) * r.uniform(0.5, 1.0)
        return out

    st = reverb_loop(stereo(rng, mono), reverb_ir(rng, 0.8, 4000), 0.25)
    write_ogg(AMB_DIR / "amb_coach_fan_loop.ogg", st, -28.0)


def amb_door_wind(seconds: float = 30.0) -> None:
    """Open-door wind: turbulent low buffeting plus a faint edge whistle."""
    rng = np.random.default_rng(2500)
    n = int(seconds * SR)

    def mono(r: np.random.Generator) -> Array:
        gust = 0.55 + 0.45 * smooth_random(r, n, 25)
        buff = bp(brown(r, n), 30, 500) * (1 + 0.8 * smooth_random(r, n, 300)) * gust
        hiss = bp(pink(r, n), 400, 6000) * gust ** 2
        wf = 720 + 90 * smooth_random(r, n, 10)
        whistle = np.sin(2 * np.pi * np.cumsum(wf) / SR) * np.clip(smooth_random(r, n, 9), 0, 1) ** 3
        return norm(buff, 1) + 0.6 * norm(hiss, 1) + 0.05 * whistle

    write_ogg(AMB_DIR / "amb_door_wind_loop.ogg", stereo(rng, mono), -24.0)


def _car_horn(r: np.random.Generator, dur: float) -> Array:
    n = int(dur * SR)
    t = t_axis(n)
    ph = 2 * np.pi * t
    x = sum(np.sign(np.sin(ph * f)) * 0.5 for f in (r.uniform(400, 430), r.uniform(500, 530)))
    return bp(x, 300, 2200) * np.clip(t / 0.01, 0, 1) * np.clip((dur - t) / 0.03, 0, 1)


def _distant_bark(r: np.random.Generator) -> Array:
    n = int(0.22 * SR)
    t = t_axis(n)
    f = 520 * np.exp(-t / 0.15) + 260
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) + 0.5 * bp(white(r, n), 400, 2500)
    return peak(x, 900, 0.4, 8) * env_ad(n, 0.01, 0.06)


def amb_platform(seconds: float = 60.0) -> None:
    """Night platform: city hum, distant traffic and horns, a far dog, frogs, sodium-lamp buzz."""
    rng = np.random.default_rng(2600)
    n = int(seconds * SR)

    def mono(r: np.random.Generator) -> Array:
        t = t_axis(n)
        city = bp(brown(r, n), 40, 600) * (1 + 0.4 * smooth_random(r, n, 8))
        traffic = bp(pink(r, n), 200, 1800) * np.clip(smooth_random(r, n, 12), 0, 1) ** 2
        buzz = sum(np.sin(2 * np.pi * 50 * h * t) / h for h in (1, 3, 5, 7)) * 0.02
        frogs = np.zeros(n)
        for _ in range(int(seconds * 1.4)):
            k = int(0.09 * SR)
            tk = t_axis(k)
            f = r.uniform(900, 1500)
            ev = np.sin(2 * np.pi * f * tk) * (np.sin(2 * np.pi * 60 * tk) > 0) * env_ad(k, 0.01, 0.04)
            add_wrapped(frogs, ev * r.uniform(0.2, 1), int(r.integers(n)))
        events = np.zeros(n)
        for _ in range(4):
            add_wrapped(events, _car_horn(r, r.uniform(0.15, 0.5)) * r.uniform(0.2, 0.6), int(r.integers(n)))
        for _ in range(2):
            s = int(r.integers(n))
            for b in range(int(r.integers(2, 5))):
                add_wrapped(events, _distant_bark(r) * 0.5, s + int(b * r.uniform(0.35, 0.6) * SR))
        events = bp(events, 200, 2500)
        return norm(city, 1) + 0.4 * norm(traffic, 1) + buzz + 0.12 * frogs + 0.35 * norm(events, 1)

    st = reverb_loop(stereo(rng, mono), reverb_ir(rng, 2.4, 3000, 0.03), 0.4)
    write_ogg(AMB_DIR / "amb_platform_night_loop.ogg", st, -27.0)


def mus_coach13(seconds: float = 64.0) -> None:
    """Coach 13 drone: detuned low cluster, slow filter breathing, bowed metal, sub pulse."""
    rng = np.random.default_rng(2700)
    n = int(seconds * SR)

    def mono(r: np.random.Generator) -> Array:
        t = t_axis(n)
        x = np.zeros(n)
        for f0 in (55.0, 55.0 * 2 ** (6 / 12), 55.0 * 2 ** (1 / 12) * 2, 110.0 * 1.003):
            ph = 2 * np.pi * np.cumsum(f0 * (1 + 0.004 * smooth_random(r, n, 6))) / SR
            x += sum(np.sin(h * ph) / h for h in range(1, 12))
        sweep = 300 + 900 * (0.5 + 0.5 * periodic_lfo(n, 4, r.uniform(0, 6)))
        x = spectral_shape(x, band(30, 2000))
        # Time-varying low-pass approximated by crossfading two filtered copies.
        dark, bright = bp(x, None, 260), bp(x, None, 1400)
        m = (sweep - 300) / 900
        x = dark * (1 - m) + bright * m
        bowed = bp(white(r, n), 1200, 1300, 4) * (0.5 + 0.5 * periodic_lfo(n, 7, r.uniform(0, 6))) ** 3
        pulse = np.sin(2 * np.pi * 36 * t) * (0.5 + 0.5 * np.cos(2 * np.pi * t / 2.0)) ** 16
        air = bp(pink(r, n), 2000, 9000) * 0.05 * (1 + smooth_random(r, n, 20))
        return norm(x, 1) + 0.25 * norm(bowed, 1) + 0.35 * pulse + air

    st = reverb_loop(stereo(rng, mono), reverb_ir(rng, 4.5, 2500, 0.05), 0.55)
    write_ogg(MUS_DIR / "mus_drone_coach13_loop.ogg", st, -26.0)


def _pluck(r: np.random.Generator, f: float, dur: float, bright: float = 1.0) -> Array:
    """Plucked string (modal, slightly inharmonic, high partials decay faster)."""
    n = int(dur * SR)
    t = t_axis(n)
    x = np.zeros(n)
    for h in range(1, 18):
        fh = f * h * (1 + 0.0004 * h * h)
        if fh > 12000:
            break
        a = (1 / h) * np.exp(-h / (6 * bright)) * (1 + 0.3 * r.standard_normal())
        x += a * np.sin(2 * np.pi * fh * t + r.uniform(0, 6)) * np.exp(-t / (dur * 0.5 / (1 + 0.35 * h)))
    return x * (1 - np.exp(-t / 0.002))


def _tanpura(r: np.random.Generator, f: float, dur: float) -> Array:
    """Tanpura-like note: rich harmonics with the jawari formant sweeping up through the decay."""
    n = int(dur * SR)
    t = t_axis(n)
    x = np.zeros(n)
    sweep = 2.0 + 14.0 * (1 - np.exp(-t / (dur * 0.5)))
    for h in range(1, 40):
        if f * h > 9000:
            break
        g = np.exp(-0.5 * ((h - sweep) / 2.2) ** 2) + 0.25 / h
        x += g * np.sin(2 * np.pi * f * h * (1 + 0.0001 * h) * t + r.uniform(0, 6))
    return x * np.exp(-t / (dur * 0.6)) * (1 - np.exp(-t / 0.004))


def mus_menu(seconds: float = 64.0) -> None:
    """Menu theme: tanpura drone on D, slow minor pad, sparse plucked melody, soft rain underneath."""
    rng = np.random.default_rng(2800)
    n = int(seconds * SR)
    out = np.zeros((2, n))
    t = t_axis(n)
    D2 = midi_hz(38)
    # Tanpura cycle Pa–Sa–Sa–sa (A2, D3, D3, D2), 12 cycles in the loop.
    cycle = seconds / 12
    for c in range(12):
        for k, m in enumerate((45, 50, 50, 38)):
            ev = _tanpura(rng, midi_hz(m), cycle * 1.6) * (0.8 if k < 3 else 1.0)
            pan = (0.35, 0.55, 0.45, 0.5)[k]
            s = int((c * cycle + k * cycle / 4) * SR)
            add_wrapped(out[0], ev * (1 - pan), s)
            add_wrapped(out[1], ev * pan, s)
    # Pad: Dm – B♭ – F – C, 16 s each, slow swells.
    chords = ((50, 53, 57), (46, 50, 53), (53, 57, 60), (48, 52, 55))
    seg = n // 4
    for i, ch in enumerate(chords):
        tt = t_axis(seg)
        sw = np.sin(np.pi * tt / tt[-1]) ** 1.5
        for m in ch:
            for det in (-0.07, 0.0, 0.06):
                f = midi_hz(m + det)
                tone = np.sin(2 * np.pi * f * tt + rng.uniform(0, 6)) + 0.25 * np.sin(4 * np.pi * f * tt)
                for c in range(2):
                    add_wrapped(out[c], tone * sw * 0.05 * (0.8 + 0.4 * rng.random()), i * seg + int(rng.uniform(-0.3, 0.3) * SR))
    # Sparse melody from D Kafi-ish notes, phrases that breathe.
    scale = (62, 64, 65, 67, 69, 72, 74)
    beat = seconds / 64
    pos = 2
    while pos < 62:
        phrase = int(rng.integers(2, 5))
        idx = int(rng.integers(len(scale)))
        for _ in range(phrase):
            idx = int(np.clip(idx + rng.integers(-2, 3), 0, len(scale) - 1))
            ev = _pluck(rng, midi_hz(scale[idx]), 3.0, 0.8) * 0.22
            pan = rng.uniform(0.3, 0.7)
            s = int(pos * beat * SR)
            add_wrapped(out[0], ev * (1 - pan), s)
            add_wrapped(out[1], ev * pan, s)
            pos += float(rng.choice((1, 1, 2, 1.5)))
        pos += float(rng.uniform(3, 7))
    out = reverb_loop(out, reverb_ir(rng, 3.8, 5000, 0.04), 0.45)
    rain = np.array([bp(pink(rng, n), 600, 7000) for _ in range(2)])
    out += rain / np.std(rain) * np.std(out) * 0.12
    write_ogg(MUS_DIR / "mus_menu_theme_loop.ogg", bp(out, 35, 12000), -26.0)


GENERATORS: dict[str, Callable[[], None]] = {
    "rail": sfx_rail_joints, "footsteps": sfx_footsteps, "heartbeat": sfx_heartbeat, "horn": sfx_horn,
    "chime": sfx_chime, "brakes": sfx_brakes, "thunder": sfx_thunder, "ui": sfx_ui,
    "ticket": sfx_ticket_punch, "phone": sfx_phone, "stingers": sfx_stingers, "whispers": sfx_whispers,
    "breath": sfx_breath, "motor": amb_motor, "roar": amb_rail_roar, "rain": amb_rain,
    "roof": amb_rain_roof, "fan": amb_fan, "wind": amb_door_wind, "platform": amb_platform,
    "coach13": mus_coach13, "menu": mus_menu, "doors": sfx_doors,
}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--only", default="", help="comma-separated generator names: " + ",".join(GENERATORS))
    args = ap.parse_args()
    if shutil.which("ffmpeg") is None:
        raise SystemExit("ffmpeg (with libvorbis) is required for Ogg loops")
    names = [s for s in args.only.split(",") if s] or list(GENERATORS)
    for name in names:
        print(f"[audio] {name}")
        GENERATORS[name]()


if __name__ == "__main__":
    # Kept for reference: it would write over the assets that tools/build_audio.py and tools/build_score.py make now.
    if "--force" not in sys.argv:
        raise SystemExit("Superseded by tools/build_audio.py and tools/build_score.py. Add --force to run it anyway.")
    sys.argv.remove("--force")
    main()
