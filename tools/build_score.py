#!/usr/bin/env python3
"""Performs the original LAST FAST score with sampled real instruments (specs §11.6).

    python3 tools/build_score.py [menu|coach13|prologue …]

Instruments: VSCO 2 Community Edition (CC0 1.0), one real recording per note, fetched on demand.
The music is written here as notes; timing and touch are humanised with a fixed seed.
Main theme: D minor with a flat second, 52 bpm. A tanpura-like harp figure and a low double beat
(a train that never quite leaves) carry a five-note piano motif that a flute answers.
"""
from __future__ import annotations

import sys
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache

import numpy as np

import lf_audio as A
from lf_audio import HALL, SR, TUNNEL, band, bell, db, fade, instrument, reverb, room, speed

PC = {"C": 0, "C#": 1, "Db": 1, "D": 2, "Eb": 3, "D#": 3, "E": 4, "F": 5, "F#": 6, "G": 7, "G#": 8, "Ab": 8, "A": 9, "Bb": 10, "A#": 10, "B": 11}
# name: (path pattern, sampled roots as written in the library, octave shift to concert pitch)
BANK = {
    "piano": ("Keys/Upright Piano/Player_dyn1_rr1_{:03d}.wav", None, 0),
    "cello": ("Strings/Cello Section/susvib/susvib_{}_v1_1.wav", "C1 E1 G1 B1 D2 F2 A2 C3 E3 G3 B3 D4 F4", 2),
    "cello_trem": ("Strings/Cello Section/trem/trem_{}_v1_1.wav", "E1 G1 B1 D2 F2 A2 C3 E3 G3 B3 D4 F4", 2),
    "bass": ("Strings/Solo Contrabass/SusNV/BKCtbss_SusNV_{}_v1_rr1.wav", "E0 F#0 G0 A#0 C1 D1 E1 F#1 G#1 A1 C#2 E2 G#2 B2", 2),
    "bass_trem": ("Strings/Solo Contrabass/Trem/BKCtbss_Trem_{}_v1_rr1.wav", "E0 G0 C1 E1 G#1 B2", 2),
    "violins": ("Strings/Violin Section/susVib/VlnEns_susVib_{}_v1.wav", "G2 A2 B2 D3 F#3 A3 C4 E4 G4 B4 D5", 2),
    "violins_trem": ("Strings/Violin Section/Trem/VlnEns_Trem_{}_v1.wav", "G2 A2 B2 D3 F#3 A3 C4 E4 G4 B4 D5", 2),
    "flute": ("Woodwinds/Flute/expvib/LDFlute_expvib_{}_v1_1.wav", "C3 E3 A3 C4 E4 A4 C5 E5", 2),
    "harp": ("Strings/Harp/KSHarp_{}_mf.wav", "B1 D2 F2 A2 C3 E3 G3 B3 D4 F4 A4 C5 E5 G5", 1),
}


def midi(name: str, shift: int = 1) -> int:
    return 12 * (int(name[-1]) + shift) + PC[name[:-1]]


@lru_cache(maxsize=None)
def _sample(inst: str, key: str) -> A.Array:
    x = instrument(BANK[inst][0].format(int(key) if inst == "piano" else key))
    start = np.nonzero(A.envelope(x, 5.0) > np.abs(x).max() * db(-34))[0][0]
    return A.to_peak(x[:, max(0, start - 200):], -6.0)


def note(inst: str, name: str, seconds: float, attack: float = 0.0, release: float = 0.4) -> A.Array:
    """One note at concert pitch, from the nearest recorded note; long ones are sustained by looping."""
    want = midi(name)
    if inst == "piano":
        k = min(44, max(0, 2 * round((want - 21) / 4)))      # every other key pair was recorded
        root, key = 21 + 2 * k, str(k)
    else:
        roots = {r: midi(r, BANK[inst][2]) for r in BANK[inst][1].split()}
        key = min(roots, key=lambda r: abs(roots[r] - want))
        root = roots[key]
    x = speed(_sample(inst, key), 2.0 ** ((want - root) / 12.0))
    n = int((seconds + release) * SR)
    if inst not in ("piano", "harp") and x.shape[1] < n:
        a, b, c = int(0.35 * x.shape[1]), int(0.72 * x.shape[1]), int(0.6 * SR)
        t = np.linspace(0, np.pi / 2, c)
        out = x[:, :b].copy()
        while out.shape[1] < n:
            seg = x[:, a:b].copy()
            out[:, -c:] = out[:, -c:] * np.cos(t) + seg[:, :c] * np.sin(t)
            out = np.concatenate([out, seg[:, c:]], 1)
        x = out
    return fade(x[:, :n], max(attack, 0.002), release)


class Part:
    """A stave: notes are dropped on it by beat, and everything is mixed into one buffer."""

    def __init__(self, bpm: float, seconds: float, seed: int) -> None:
        self.beat = 60.0 / bpm
        self.buf = np.zeros((2, int((seconds + 9.0) * SR)))
        self.rng = np.random.default_rng(seed)

    def put(self, x: A.Array, beat: float, gain_db: float, side: float = 0.0, loose: float = 0.0) -> None:
        at = max(0, int((beat * self.beat + self.rng.normal(0.0, loose)) * SR))
        x = x[:, : max(0, self.buf.shape[1] - at)]
        self.buf[:, at:at + x.shape[1]] += x * db(gain_db + self.rng.normal(0.0, 0.8 if loose else 0.0)) * np.array([[1.0 - max(0.0, side)], [1.0 + min(0.0, side)]])

    def play(self, inst: str, line: list[tuple[str, float, float]], gain_db: float, side: float = 0.0, attack: float = 0.0, release: float = 0.5, loose: float = 0.012) -> None:
        for names, beat, beats in line:
            for nm in names.split("+"):
                self.put(note(inst, nm, beats * self.beat, attack, release), beat, gain_db, side, loose)


def _chords(line: str, bar: float = 4.0) -> list[tuple[str, float, float]]:
    return [(c, i * bar, bar) for i, c in enumerate(line.split())]


def _pulse(p: Part, bars: int, gain: float, first: int = 0) -> None:
    """Two soft beats, a gap, two more: wheels over a joint, slowed to a heartbeat."""
    drum = band(speed(instrument("VSCO 1 Percussion/drums/bass/bdrum_pp_1.wav"), 0.8), 28, 420)
    drum = A.to_peak(drum, -6)
    for b in range(first, bars):
        for k, (at, g) in enumerate(((0.0, 0.0), (0.42, -4.0), (2.0, -3.0), (2.42, -7.0))):
            p.put(drum, b * 4 + at, gain + g, 0.0, 0.006)


THEME = [("A4", 0, 2.6), ("F4", 2, 2), ("E4", 4, 1.4), ("D4", 5.5, 3.2),
         ("Bb3", 8, 2), ("D4", 10, 1.5), ("C#4", 12, 4),
         ("A4", 16, 2.6), ("F4", 18, 2), ("G4", 20, 1.4), ("Eb4", 21.5, 3.0),
         ("D4", 24, 2), ("Bb3", 26, 1.5), ("A3", 28, 4.5)]
ANSWER = [("D5", 32, 3.2), ("C5", 35.5, 0.6), ("Bb4", 36.2, 3.4), ("A4", 40, 5.0), ("G4", 45.5, 0.7), ("A4", 46.3, 2.2),
          ("F4", 48.7, 3.0), ("Eb4", 52, 2.4), ("D4", 54.6, 5.0)]


def menu() -> None:
    bpm, bars = 52.0, 18
    secs = bars * 4 * 60.0 / bpm
    dry, wet, low = Part(bpm, secs, 3), Part(bpm, secs, 4), Part(bpm, secs, 5)
    # the drone: basses and cellos in long overlapping bows
    for b in range(0, bars, 2):
        low.play("bass", [("D2", b * 4, 9.0)], -17, 0.0, 1.6, 2.4)
        low.play("cello", [("D2" if b % 4 else "A2", b * 4 + 1, 8.0)], -21, 0.25, 1.8, 2.4)
    # tanpura figure on the harp
    for b in range(bars):
        for at, nm, g in ((0.0, "A2", -25), (1.0, "D3", -27), (2.0, "D3", -28), (3.0, "D2", -24)):
            wet.play("harp", [(nm, b * 4 + at, 5.0)], g, -0.35, 0.004, 1.2, 0.02)
    dry.play("piano", THEME, -9, 0.08, 0.0, 1.6, 0.03)
    dry.play("piano", [("D3", 0, 7), ("Bb2", 8, 4), ("A2", 12, 4), ("D3", 16, 7), ("G2", 24, 4), ("A2", 28, 5), ("D3", 56, 6), ("A3", 58, 5), ("D4", 60, 7), ("Eb4", 64, 3), ("D4", 67, 5)], -16, -0.1, 0.0, 1.6, 0.03)
    wet.play("flute", ANSWER, -15, 0.2, 0.10, 0.45, 0.03)
    pads = _chords("D4+F4+A4 D4+F4+Bb4 D4+G4+Bb4 C#4+E4+A4 D4+F4+Bb4 D4+F4+A4")
    wet.play("violins", [(c, 32 + s, d) for c, s, d in pads], -27, 0.1, 1.5, 1.8)
    _pulse(low, bars, -15)
    mix = reverb(dry.buf, room(**HALL), -9) [:, : low.buf.shape[1]] + reverb(wet.buf, room(**HALL), -5)[:, : low.buf.shape[1]] + reverb(low.buf, room(**HALL), -13)[:, : low.buf.shape[1]]
    mix = bell(band(mix, 30, 9000), 2600, 0.9, -2.0)
    A.write_ogg("mus/mus_menu_theme_loop.ogg", A.to_loudness(A.wrap(mix, secs), -20.0, -2.0))


def coach13() -> None:
    """Coach 13: nothing plays a tune. A huge low bow, a cluster that leans, metal far down the tunnel."""
    secs = 64.0
    p, far = Part(60.0, secs, 9), Part(60.0, secs, 10)
    for k in range(5):
        x = speed(note("bass_trem", "E1", 7.4, 1.2, 1.4), 0.5)
        p.put(band(x, 26, 700), k * 12.8, -11)
    for k, (nm, at) in enumerate((("C2", 4), ("B1", 17), ("C2", 30), ("Bb1", 43), ("C#2", 55))):
        p.put(band(speed(note("cello_trem", nm, 5.0, 1.5, 2.0), 0.63), 40, 900), at, -17, 0.4 * (-1) ** k)
    gong = instrument("VSCO 1 Percussion/varMetal/Gong/gong_roll_long_f.wav")
    slow = fade(band(speed(gong, 0.40)[:, ::-1], 40, 1100), 4.0, 3.0)
    far.put(A.to_peak(slow, -6), 8.0, -16)
    scrape = instrument("VSCO 1 Percussion/varMetal/Cymbals/susp/susp_FX_scrape_continuous.wav")
    far.put(A.to_peak(fade(band(speed(scrape, 0.30), 90, 1500), 2.0, 3.0), -6), 34.0, -21, 0.5)
    for at, nm in ((13.0, "Eb5"), (39.0, "D5")):
        far.put(band(note("violins_trem", nm, 6.0, 3.0, 3.5), 300, 2600), at, -33, -0.6)
    mix = p.buf + reverb(p.buf, room(**TUNNEL), -7, -60)[:, : p.buf.shape[1]] + reverb(far.buf, room(**TUNNEL), -3, -8)[:, : p.buf.shape[1]]
    warm = band(np.tanh(A.to_peak(mix, 0) * 2.2), 110, 900)     # so that small speakers carry the low bow too
    A.write_ogg("mus/mus_drone_coach13_loop.ogg", A.to_loudness(A.wrap(A.to_peak(mix, 0) + warm * db(-10), secs), -23.0, -3.0))


PIECES = {"menu": menu, "coach13": coach13}


def _run(name: str) -> str:
    PIECES[name]()
    return name


def main(names: list[str]) -> int:
    with ProcessPoolExecutor(max_workers=3) as pool:
        for n in pool.map(_run, names or list(PIECES)):
            print("performed", n, flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
