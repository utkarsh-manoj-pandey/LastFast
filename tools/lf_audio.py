"""Signal tools shared by build_audio.py, build_score.py and build_announcements.py (specs §11).

Everything is float64 numpy at 48 kHz, shaped (channels, samples). Filters and reverbs run in the
frequency domain. Loops are made with an equal-power crossfade, so they have no seam.
Sources are cached in source_assets/audio_src/ (git-ignored) and fetched on demand.
"""
from __future__ import annotations

import re
import subprocess
import urllib.parse
import urllib.request
import wave
from pathlib import Path

import numpy as np

SR = 48000
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets/audio"
CACHE = ROOT / "source_assets/audio_src"
AGENT = {"User-Agent": "asset-fetch/1.0"}
BSB = "https://bigsoundbank.com/UPLOAD/{ext}/{id}.{ext}"                                    # CC0 / WTFPL
VSCO = "https://raw.githubusercontent.com/sgossner/VSCO-2-CE/master/"                       # CC0 1.0
Array = np.ndarray


# --- sources -----------------------------------------------------------------------------------

def fetch(url: str, dest: Path) -> Path:
    if not dest.exists() or dest.stat().st_size == 0:
        dest.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=90) as r:
            data = r.read()
        part = dest.with_suffix(dest.suffix + ".part")
        part.write_bytes(data)
        part.replace(dest)
    return dest


def decode(path: Path, start: float = 0.0, dur: float = 0.0, channels: int = 2) -> Array:
    cmd = ["ffmpeg", "-v", "error"] + (["-ss", f"{start}"] if start else []) + ["-i", str(path)]
    cmd += (["-t", f"{dur}"] if dur else []) + ["-ac", str(channels), "-ar", str(SR), "-f", "f32le", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).astype(np.float64).reshape(-1, channels).T.copy()


def recording(sound_id: str, start: float = 0.0, dur: float = 0.0, channels: int = 2) -> Array:
    """A BigSoundBank field recording, by its number on the site."""
    d = CACHE / "bigsoundbank"
    have = [d / f"{sound_id}.{e}" for e in ("ogg", "mp3") if (d / f"{sound_id}.{e}").exists()]
    if have:
        return decode(have[0], start, dur, channels)
    try:
        p = fetch(BSB.format(ext="ogg", id=sound_id), d / f"{sound_id}.ogg")
    except OSError:
        p = fetch(BSB.format(ext="mp3", id=sound_id), d / f"{sound_id}.mp3")
    return decode(p, start, dur, channels)


def instrument(path: str) -> Array:
    """One note or hit of the VSCO 2 Community Edition sample library."""
    return decode(fetch(VSCO + urllib.parse.quote(path), CACHE / "vsco2" / path))


# --- shaping -----------------------------------------------------------------------------------

def db(x: float) -> float:
    return 10.0 ** (x / 20.0)


def mono(x: Array) -> Array:
    return x.mean(0, keepdims=True)


def shape(x: Array, gain) -> Array:
    """Zero-phase filter: gain(frequency) multiplies the spectrum. Padded, so nothing wraps."""
    n = x.shape[-1]
    m = 1 << int(np.ceil(np.log2(n + SR // 2)))
    f = np.fft.rfftfreq(m, 1.0 / SR)
    f[0] = 1e-3
    return np.fft.irfft(np.fft.rfft(x, m) * gain(f), m)[..., :n]


def band(x: Array, lo: float = 0.0, hi: float = 0.0, order: int = 2) -> Array:
    def g(f: Array) -> Array:
        out = np.ones_like(f)
        if lo:
            out /= np.sqrt(1.0 + (lo / f) ** (2 * order))
        if hi:
            out /= np.sqrt(1.0 + (f / hi) ** (2 * order))
        return out
    return shape(x, g)


def bell(x: Array, centre: float, octaves: float, gain_db: float) -> Array:
    k = db(gain_db) - 1.0
    return shape(x, lambda f: 1.0 + k * np.exp(-0.5 * (np.log2(f / centre) / octaves) ** 2))


def fade(x: Array, fin: float = 0.004, fout: float = 0.03) -> Array:
    y = x.copy()
    a, b = min(int(fin * SR), y.shape[-1]), min(int(fout * SR), y.shape[-1])
    if a:
        y[..., :a] *= np.sin(np.linspace(0, np.pi / 2, a)) ** 2
    if b:
        y[..., -b:] *= np.cos(np.linspace(0, np.pi / 2, b)) ** 2
    return y


def decay(x: Array, seconds: float, hold: float = 0.0) -> Array:
    """Exponential fall to -60 dB in `seconds`, after `hold`."""
    t = np.maximum(np.arange(x.shape[-1]) / SR - hold, 0.0)
    return x * 10.0 ** (-3.0 * t / seconds)


def speed(x: Array, k: float) -> Array:
    """Tape speed: k > 1 is higher and shorter."""
    if k < 1.0 - 1e-6 or k == 1.0:
        src = x
    else:
        src = band(x, 0, 0.45 * SR / k, 8)      # keep what would fold back out of the way
    n = int(src.shape[-1] / k)
    at = np.arange(n) * k
    return np.stack([np.interp(at, np.arange(src.shape[-1]), c) for c in src])


def pad(x: Array, before: float = 0.0, after: float = 0.0) -> Array:
    return np.pad(x, ((0, 0), (int(before * SR), int(after * SR))))


def layer(*parts: tuple[Array, float, float]) -> Array:
    """Mixes (sound, start seconds, gain dB). Mono parts spread over both channels."""
    ch = max(p.shape[0] for p, _, _ in parts)
    n = max(int(at * SR) + p.shape[-1] for p, at, _ in parts)
    out = np.zeros((ch, n))
    for p, at, g in parts:
        i = int(at * SR)
        out[:, i:i + p.shape[-1]] += p * db(g)
    return out


def pan(x: Array, p: float) -> Array:
    """-1 left … +1 right, equal power."""
    m = mono(x)[0]
    a = (p + 1.0) * np.pi / 4.0
    return np.stack([m * np.cos(a), m * np.sin(a)]) * np.sqrt(2.0)


def envelope(x: Array, ms: float = 20.0) -> Array:
    n = max(1, int(ms * SR / 1000))
    p = np.concatenate([[0.0], np.cumsum((x ** 2).mean(0))])
    i = np.arange(x.shape[-1])
    a, b = np.maximum(i - n // 2, 0), np.minimum(i + n // 2, x.shape[-1])
    return np.sqrt(np.maximum((p[b] - p[a]) / np.maximum(b - a, 1), 1e-14))


def calm(x: Array, over_db: float = 4.0, ms: float = 30.0) -> Array:
    """Evens out a bed: level that jumps above the usual level by more than over_db is pulled back."""
    e = envelope(x, ms)
    usual = np.median(e)
    g = np.minimum(1.0, usual * db(over_db) / e)
    k = int(0.02 * SR)
    g = np.convolve(np.pad(g, k, mode="edge"), np.hanning(2 * k + 1) / k, mode="valid")
    return x * np.minimum(g[: x.shape[-1]], 1.0)


def gate(x: Array, floor_db: float, ratio: float = 2.5) -> Array:
    """Downward expander: pushes tape hiss between the sounds out of the way."""
    e = 20 * np.log10(envelope(x, 30.0))
    g = np.minimum(0.0, (e - floor_db) * (ratio - 1.0))
    return x * 10.0 ** (np.maximum(g, -50.0) / 20.0)


def onsets(x: Array, min_gap: float = 0.25, rel_db: float = -18.0) -> list[float]:
    e = envelope(x, 12.0)
    lim = e.max() * db(rel_db)
    out: list[float] = []
    for i in np.nonzero((e[1:] >= lim) & (e[:-1] < lim))[0]:
        if not out or i / SR - out[-1] > min_gap:
            out.append(i / SR)
    return out


def cut(x: Array, a: float, b: float, fin: float = 0.004, fout: float = 0.05) -> Array:
    return fade(x[:, max(0, int(a * SR)):int(b * SR)], fin, fout)


def loop(x: Array, cross: float = 3.0) -> Array:
    """Seamless loop: the last `cross` seconds are blended into the first ones."""
    c = int(cross * SR)
    body, tail = x[:, :-c].copy(), x[:, -c:]
    t = np.linspace(0, np.pi / 2, c)
    body[:, :c] = body[:, :c] * np.sin(t) + tail * np.cos(t)
    return body


def wrap(x: Array, seconds: float) -> Array:
    """Folds everything past the end back onto the start (reverb tails of a composed loop)."""
    n = int(seconds * SR)
    out = np.zeros((x.shape[0], n))
    for i in range(0, x.shape[-1], n):
        part = x[:, i:i + n]
        out[:, :part.shape[-1]] += part
    return out


# --- rooms -------------------------------------------------------------------------------------

def room(seconds: float, dark_hz: float, seed: int, predelay: float = 0.008, early: tuple[float, ...] = ()) -> Array:
    """A stereo room response: a few early echoes and a tail whose treble dies first."""
    rng = np.random.default_rng(seed)
    n = int(seconds * SR)
    t = np.arange(n) / SR
    tail = np.zeros((2, n))
    for lo, hi, k in ((60, 400, 1.15), (400, 1600, 1.0), (1600, dark_hz, 0.62), (dark_hz, 14000, 0.30)):
        if hi > lo:
            tail += band(rng.standard_normal((2, n)), lo, hi, 3) * 10.0 ** (-3.0 * t / (seconds * k))
    ir = np.zeros((2, n + int(predelay * SR)))
    ir[:, int(predelay * SR):] = tail / np.sqrt((tail ** 2).sum(1, keepdims=True))
    for i, d in enumerate(early):
        ir[i % 2, int(d * SR)] += 0.42 * 0.8 ** i
        ir[(i + 1) % 2, int(d * SR) + 37] += 0.28 * 0.8 ** i
    return ir


def reverb(x: Array, ir: Array, wet_db: float, dry_db: float = 0.0) -> Array:
    s = x if x.shape[0] == 2 else np.repeat(x, 2, 0)
    n = s.shape[-1] + ir.shape[-1]
    m = 1 << int(np.ceil(np.log2(n)))
    w = np.fft.irfft(np.fft.rfft(s, m) * np.fft.rfft(ir, m), m)[:, :n]
    w *= db(wet_db)
    w[:, :s.shape[-1]] += s * db(dry_db)
    return w


COACH = dict(seconds=0.42, dark_hz=3800, seed=5, predelay=0.004, early=(0.009, 0.013, 0.021))
PLATFORM = dict(seconds=1.7, dark_hz=2600, seed=6, predelay=0.022, early=(0.031, 0.047, 0.071))
HALL = dict(seconds=3.4, dark_hz=3000, seed=7, predelay=0.028, early=(0.023, 0.041))
TUNNEL = dict(seconds=5.0, dark_hz=1500, seed=8, predelay=0.040)


# --- output ------------------------------------------------------------------------------------

def loudness(x: Array) -> float:
    """Integrated loudness in LUFS (EBU R128, measured by ffmpeg)."""
    raw = np.asarray(x.T, np.float32).tobytes()
    r = subprocess.run(["ffmpeg", "-hide_banner", "-f", "f32le", "-ar", str(SR), "-ac", str(x.shape[0]), "-i", "-",
                        "-af", "ebur128=framelog=quiet", "-f", "null", "-"], input=raw, capture_output=True)
    m = re.findall(r"I:\s*(-?[\d.]+) LUFS", r.stderr.decode())
    return float(m[-1]) if m else -70.0


def limit(x: Array, ceiling_db: float = -1.5) -> Array:
    """Transparent peak limiter with 4 ms look-ahead."""
    c = db(ceiling_db)
    need = np.minimum(1.0, c / np.maximum(np.abs(x).max(0), 1e-9))
    if need.min() >= 1.0:
        return x
    k = int(0.004 * SR)
    wide = np.pad(need, k, constant_values=1.0)
    low = np.min(np.lib.stride_tricks.sliding_window_view(wide, 2 * k + 1), axis=1)
    g = np.convolve(np.pad(low, k, mode="edge"), np.hanning(2 * k + 3)[1:-1] / np.hanning(2 * k + 3).sum(), mode="valid")
    return x * np.minimum(g, need)


def to_loudness(x: Array, lufs: float, ceiling_db: float = -1.5) -> Array:
    return limit(x * db(lufs - loudness(x)), ceiling_db)


def to_peak(x: Array, peak_db: float) -> Array:
    return x * (db(peak_db) / max(np.abs(x).max(), 1e-9))


def trim_tail(x: Array, floor_db: float = -62.0) -> Array:
    e = envelope(x, 20.0)
    loud = np.nonzero(e > np.abs(x).max() * db(floor_db))[0]
    return fade(x[:, : min(x.shape[-1], loud[-1] + int(0.05 * SR))], 0.0, 0.05) if len(loud) else x


def write_wav(rel: str, x: Array) -> None:
    p = OUT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(1)
    pcm = np.clip(x * 32767.0 + rng.triangular(-1, 0, 1, x.shape), -32768, 32767).astype("<i2")
    with wave.open(str(p), "wb") as w:
        w.setnchannels(x.shape[0])
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.T.tobytes())


def write_ogg(rel: str, x: Array, quality: float = 6.0) -> None:
    p = OUT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", str(x.shape[0]), "-i", "-", "-map_metadata", "-1",
                    "-c:a", "libvorbis", "-q:a", str(quality), str(p)], input=np.asarray(x.T, np.float32).tobytes(), check=True)
