#!/usr/bin/env python3
"""Builds the ambience beds and sound effects from public-domain field recordings (specs §11).

    python3 tools/build_audio.py [name …]        # all, or only the recipes whose name contains a word

Each recipe cuts, cleans, layers and places real recordings (BigSoundBank, CC0/WTFPL; percussion from
VSCO 2 Community Edition, CC0). Loops are seamless Ogg Vorbis; one-shots are 16-bit WAV. Levels:
beds are matched in loudness, one-shots in peak, and data/balance.json → audio mixes them.
"""
from __future__ import annotations

import sys
from concurrent.futures import ProcessPoolExecutor
from typing import Callable

import numpy as np

import lf_audio as A
from lf_audio import COACH, HALL, PLATFORM, SR, TUNNEL, band, bell, calm, cut, db, decay, fade, instrument, layer, loop, mono, onsets, pad, pan, recording, reverb, room, speed

BED_LUFS = -24.0
RECIPES: list[Callable[[], None]] = []


def recipe(fn: Callable[[], None]) -> Callable[[], None]:
    RECIPES.append(fn)
    return fn


def bed(name: str, x: A.Array, cross: float = 4.0, lufs: float = BED_LUFS) -> None:
    A.write_ogg(f"amb/{name}_loop.ogg", A.to_loudness(loop(x, cross), lufs, -3.0))


def shot(name: str, x: A.Array, peak_db: float = -3.0) -> None:
    A.write_wav(f"sfx/{name}.wav", A.to_peak(A.trim_tail(x), peak_db))


def in_coach(x: A.Array, wet_db: float = -9.0) -> A.Array:
    return reverb(x, room(**COACH), wet_db)


# --- beds: the train ---------------------------------------------------------------------------

@recipe
def amb_coach_motor() -> None:
    """The coach standing still: ventilation, transformer hum, distant wheels."""
    x = calm(recording("2727", 66.0, 46.0), 2.0)
    bed("amb_coach_motor", band(x, 45, 5200))


@recipe
def amb_rail_roar() -> None:
    """Rolling at speed inside an old metal coach."""
    old, new = recording("3040", 53.0, 32.0), recording("2727", 2.0, 32.0)
    x = layer((calm(old, 5.0), 0, 0), (new, 0, 2.0))
    x = bell(bell(band(x, 38, 6000), 2800, 0.7, -5.0), 110, 0.8, 2.5)     # weight, no hiss
    bed("amb_rail_roar", x)


@recipe
def amb_coach_fan() -> None:
    """Ceiling fans: moving air with a slow beat between them."""
    x = band(recording("1233", 0.2, 17.4), 110, 1700)
    x = np.concatenate([x, x[:, ::-1]], 1)
    t = np.arange(x.shape[-1]) / SR
    x = x * (1.0 + 0.10 * np.sin(2 * np.pi * 3.1 * t) + 0.05 * np.sin(2 * np.pi * 0.23 * t))
    bed("amb_coach_fan", x, 2.0)


@recipe
def amb_door_wind() -> None:
    """Air rushing past an open door."""
    x = layer((band(recording("1714", 40.0, 38.0), 60, 3600), 0, 0), (band(recording("0155", 3.0, 38.0), 70, 2400), 0, -9))
    bed("amb_door_wind", bell(x, 420, 0.9, 3.0))


# --- beds: the monsoon and the night -----------------------------------------------------------

@recipe
def amb_monsoon_rain() -> None:
    x = layer((band(recording("0740", 24.0, 30.0), 140, 9500), 0, 0), (band(recording("1290", 8.0, 30.0), 200, 9000), 0, -5))
    bed("amb_monsoon_rain", bell(calm(x, 3.0), 3800, 0.9, -3.0))


@recipe
def amb_rain_roof() -> None:
    bed("amb_rain_roof", bell(band(calm(recording("1293", 12.0, 40.0), 3.0), 90, 5200), 260, 1.0, 3.0))


@recipe
def amb_platform_night() -> None:
    """An almost empty platform after midnight: insects, a wet city far off, a drip."""
    x = layer((band(recording("0621", 14.0, 46.0), 55, 2600), 0, 0), (band(recording("1469", 20.0, 46.0), 350, 9000), 0, -7),
              (band(recording("1290", 20.0, 46.0), 500, 7000), 0, -17))
    bed("amb_platform_night", calm(x, 4.0))


@recipe
def amb_tube_buzz() -> None:
    """A dying tube light, very close."""
    x = band(recording("2119", 0.2, 9.4), 90, 3200)
    bed("amb_tube_buzz", bell(np.concatenate([x, x[:, ::-1]], 1), 2200, 0.5, -8.0), 1.0, -28.0)


# --- the train, as events ----------------------------------------------------------------------

@recipe
def sfx_rail_joint() -> None:
    """A wheel crossing a rail joint, heard through the floor: steel, then the coach body."""
    hits = [recording(i, 0.0, 1.2, 1) for i in ("3061", "3062", "3063")]
    rng = np.random.default_rng(11)
    for k in range(6):
        steel = decay(band(speed(hits[k % 3], 0.50 + 0.05 * (k % 4)), 90, 1500 + 150 * (k % 3)), 0.32)
        n = int(0.35 * SR)
        t = np.arange(n) / SR
        f = 58.0 + 3.0 * (k % 3)
        body = (np.sin(2 * np.pi * (f * t + 9.0 * np.exp(-t / 0.03) * 0.05)) * np.exp(-t / 0.075))[None, :]
        rattle = decay(band(rng.standard_normal((1, n)), 700, 2200), 0.07)
        x = layer((A.to_peak(steel, 0), 0, -4), (body, 0, -1), (A.to_peak(rattle, 0), 0.004, -24))
        shot(f"sfx_rail_joint_{k + 1:02d}", in_coach(fade(x, 0.001, 0.05), -13), -4)


@recipe
def sfx_brakes() -> None:
    x = band(recording("2723", 17.0, 6.2), 420, 3400)
    x = bell(calm(x, 3.0), 2600, 0.5, -7.0)
    shot("sfx_brake_squeal", fade(x, 1.2, 2.4), -7)
    air = decay(band(recording("1486", 2.0, 2.4), 260, 4800), 2.1, 0.18)
    click = band(recording("1490", 0.12, 0.4), 60, 2600)
    shot("sfx_brake_air_release", in_coach(fade(layer((A.to_peak(click, 0), 0, -8), (A.to_peak(air, 0), 0.06, -2)), 0.002, 0.5), -14), -5)


@recipe
def sfx_horn() -> None:
    x = band(recording("2846", 0.0, 6.4), 130, 5200)
    shot("sfx_horn_long", reverb(x, room(**PLATFORM), -15), -3)


@recipe
def sfx_doors() -> None:
    """The connecting door: a latch, a heavy leaf on its rail, a stop."""
    slide, latch, stop = recording("0336"), recording("3063", 0, 0.5), recording("3061", 0, 1.0)
    go = band(speed(cut(slide, 0.30, 1.32, 0.08, 0.20), 1.2), 80, 4200)
    back = band(speed(cut(slide, 2.85, 3.87, 0.08, 0.15), 1.2), 80, 4200)
    soft, thud = band(latch, 150, 3000), band(speed(stop, 0.72), 50, 1800)
    shot("sfx_door_slide_open", in_coach(layer((A.to_peak(soft, 0), 0, -10), (A.to_peak(go, 0), 0.07, -4), (A.to_peak(thud, 0), 0.78, -9))), -5)
    shot("sfx_door_slide_close", in_coach(layer((A.to_peak(back, 0), 0, -4), (A.to_peak(thud, 0), 0.74, -2), (A.to_peak(soft, 0), 0.80, -9))), -4)
    chain = band(cut(recording("0359"), 2.15, 3.75), 200, 5200)
    tug = [(A.to_peak(speed(thud, k), 0), at, g) for k, at, g in ((1.25, 0.0, -4), (1.35, 0.17, -7), (1.2, 0.42, -5))]
    shot("sfx_door_locked", in_coach(layer(*tug, (A.to_peak(chain, 0), 0.04, -9))), -5)


@recipe
def sfx_alarm_chain() -> None:
    pull = band(cut(recording("0359"), 1.95, 3.8), 180, 6000)
    lever = band(speed(recording("3062", 0, 1.6), 0.8), 60, 3000)
    x = layer((A.to_peak(pull, 0), 0, -5), (A.to_peak(lever, 0), 0.62, -1), (sfx_hiss(3.2), 0.70, -6))
    shot("sfx_alarm_chain", in_coach(x, -11), -3)


def sfx_hiss(seconds: float) -> A.Array:
    return A.to_peak(fade(decay(band(recording("1486", 6.0, seconds), 200, 5200), seconds * 1.2, 0.5), 0.01, 0.6), 0)


@recipe
def sfx_power() -> None:
    """Every light in the coach going out, and coming back; one tube failing."""
    relay, relay2 = recording("3061", 0, 2.2), recording("3062", 0, 2.0)
    hum = band(recording("2119", 1.0, 2.6), 70, 1500)
    n = hum.shape[-1]
    at = np.cumsum(np.linspace(1.0, 0.30, n))
    down = fade(np.stack([np.interp(at, np.arange(n), c) for c in hum]) * np.linspace(1, 0, n) ** 1.6, 0.01, 0.4)
    shot("sfx_power_cut", in_coach(layer((A.to_peak(band(speed(relay, 0.8), 45, 3600), 0), 0, -1), (A.to_peak(down, 0), 0.02, -13)), -10), -3)
    ticks = [(A.to_peak(band(recording("2146"), 300, 6000), 0), 0.10 + d, g) for d, g in ((0.0, -15), (0.38, -18), (0.55, -14))]
    shot("sfx_power_on", in_coach(layer((A.to_peak(band(relay2, 60, 3600), 0), 0, -3), *ticks), -10), -5)
    for k, (i, d) in enumerate((("2144", 0.8), ("2146", 1.3), ("2143", 0.5))):
        buzz = fade(band(recording("2119", 0.5 + k, d), 100, 2600), 0.01, 0.1)
        x = layer((A.to_peak(band(recording(i), 250, 5200), 0), 0, -6), (A.to_peak(buzz, 0), 0, -20))
        shot(f"sfx_light_flicker_{k + 1:02d}", in_coach(x, -12), -14)


# --- the platform ------------------------------------------------------------------------------

@recipe
def sfx_guard_whistle() -> None:
    long, short = cut(recording("1017"), 0.27, 0.95), cut(recording("1017"), 5.30, 5.85)
    x = band(layer((short, 0, -2), (long, 0.48, 0)), 900, 4600, 3)
    shot("sfx_guard_whistle", reverb(x, room(**PLATFORM), -7), -9)


@recipe
def sfx_announce_chime() -> None:
    """The line's own four notes, on a struck bell, out of a tired loudspeaker."""
    src = recording("2531", 0.0, 6.0, 1)
    f0 = 2093.0
    spec = np.abs(np.fft.rfft(src[0, : 4 * SR] * np.hanning(4 * SR)))
    f0 = float(np.argmax(spec[1200:12000]) + 1200) / 4.0
    notes = []
    for k, (hz, at) in enumerate(((587.33, 0.0), (440.0, 0.42), (493.88, 0.84), (369.99, 1.26))):
        n = int(2.6 * SR)
        t = np.arange(n) / SR
        tone = sum(g * np.sin(2 * np.pi * hz * m * t) * np.exp(-t / d) for m, g, d in ((1.0, 1.0, 0.85), (2.0, 0.34, 0.45), (3.01, 0.10, 0.22), (4.2, 0.05, 0.09)))
        strike = band(speed(src, hz * 2.0 / f0), 300, 4200)[:, : n]
        notes += [(fade(tone[None, :] * 0.5, 0.004, 0.3), at, -1.5 * (k == 3)), (A.to_peak(fade(strike, 0.001, 0.4), 0), at, -22)]
    x = band(layer(*notes), 260, 3600, 3)
    shot("sfx_announce_chime", in_coach(np.tanh(x * 1.3) / 1.3, -8), -6)


# --- the body and the hands --------------------------------------------------------------------

@recipe
def sfx_footstep_metal() -> None:
    x = recording("1845", channels=1)
    for k, at in enumerate(onsets(x, 0.35, -24.0)[:8]):
        s = cut(x, at - 0.012, at + 0.36, 0.004, 0.12)
        s = bell(band(s, 60, 5200), 150, 0.7, 3.0)
        shot(f"sfx_footstep_metal_{k + 1:02d}", in_coach(s, -12), -6)


@recipe
def sfx_heartbeat() -> None:
    x = A.to_peak(bell(band(recording("0244", channels=1), 28, 260, 3), 62, 0.6, 3.0), 0)
    warm = band(np.tanh(x * 3.0), 90, 620)          # overtones, or laptop speakers play nothing at all
    shot("sfx_heartbeat", layer((x, 0, -2), (warm, 0, -9)), -3)


@recipe
def sfx_breath() -> None:
    x = recording("1405", channels=1)
    shot("sfx_breath_in", band(cut(x, 0.10, 1.80, 0.15, 0.10), 120, 4200), -9)
    shot("sfx_breath_out", band(cut(x, 1.90, 4.60, 0.02, 0.60), 120, 4200), -8)


@recipe
def sfx_cough() -> None:
    """Somebody a few seats away."""
    parts = [cut(recording("0488", channels=1), a, b) for a, b in ((0.30, 1.05), (4.75, 5.20))] + [cut(recording("0207", channels=1), 25.5, 26.4)]
    for k, p in enumerate(parts):
        shot(f"sfx_cough_{k + 1:02d}", reverb(band(p, 160, 3000), room(**COACH), -4, -3), -12)


@recipe
def sfx_chai() -> None:
    """Tea poured from a height into a small glass, and the glass put down on the steel counter."""
    pour = band(fade(recording("3312", 0.24, 1.7), 0.05, 0.25), 180, 7000)
    down = band(recording("1204", 3.30, 0.8), 200, 8000)
    x = layer((A.to_peak(pour, 0), 0, -7), (A.to_peak(fade(down, 0.004, 0.3), 0), 1.75, -3))
    shot("sfx_chai_glass", reverb(x, room(**PLATFORM), -20), -6)


@recipe
def sfx_paper() -> None:
    shot("sfx_paper_01", band(recording("0164", channels=1), 220, 7000), -10)
    x = recording("0785", channels=1)
    at = onsets(x, 0.7, -20.0)
    shot("sfx_paper_02", band(cut(x, at[2] - 0.03, at[2] + 0.75, 0.01, 0.2), 220, 7000), -12)


@recipe
def sfx_ticket_punch() -> None:
    x = recording("0009", channels=1)
    for k, (a, b) in enumerate(((0.36, 1.10), (1.66, 1.95), (2.98, 3.62))):
        shot(f"sfx_ticket_punch_{k + 1:02d}", in_coach(band(cut(x, a, b), 200, 5600), -14), -7)


@recipe
def sfx_phone() -> None:
    x = band(recording("1036", channels=1), 60, 1900)
    at = onsets(x, 0.8, -14.0)
    shot("sfx_phone_buzz", layer((cut(x, at[0], at[0] + 0.42, 0.01, 0.05), 0, 0), (cut(x, at[1], at[1] + 0.42, 0.01, 0.05), 0.62, 0)), -9)
    t = np.arange(int(1.3 * SR)) / SR
    ping = sum(np.where(t >= s, np.sin(2 * np.pi * f * (t - s)) * np.exp(-np.maximum(t - s, 0) / 0.22) * np.minimum(1, np.maximum(t - s, 0) / 0.004), 0) for f, s in ((880.0, 0.0), (1318.5, 0.13)))
    shot("sfx_phone_ping", band(ping[None, :], 300, 5000), -12)


# --- the interface: small, dry, quiet ----------------------------------------------------------

@recipe
def sfx_ui() -> None:
    tick, tock = recording("0026", channels=1), recording("0036", channels=1)
    a, b = onsets(tick, 0.5, -20.0), onsets(tock, 0.2, -20.0)
    shot("sfx_ui_hover", band(cut(tick, a[0] - 0.002, a[0] + 0.05, 0.001, 0.02), 400, 3800), -20)
    shot("sfx_ui_select", in_coach(band(cut(tick, a[1] - 0.002, a[1] + 0.11, 0.001, 0.05), 180, 4200), -16), -11)
    shot("sfx_ui_back", in_coach(band(cut(tock, b[0] - 0.002, b[0] + 0.16, 0.001, 0.06), 160, 3000), -16), -13)


# --- the weather -------------------------------------------------------------------------------

@recipe
def sfx_thunder() -> None:
    for k, (i, a, d) in enumerate((("3116", 0.0, 13.0), ("3115", 0.6, 13.0), ("3180", 0.0, 12.0), ("3179", 0.0, 12.0))):
        x = band(recording(i, a, d), 28, 2400 if k % 2 else 1500)
        shot(f"sfx_thunder_{k + 1:02d}", fade(x, 0.25, 3.0), -5)


# --- things that should not be there -----------------------------------------------------------

@recipe
def sfx_whisper() -> None:
    """Breath shaped like words. Reversed and doubled, so that nothing can be made out."""
    hall = room(**HALL)
    for k, (i, a) in enumerate((("3255", 7.0), ("3256", 2.0), ("3255", 17.0))):
        x = A.gate(band(recording(i, a, 3.6, 1), 260, 6500), -52.0)
        near, far = fade(x[:, ::-1], 0.3, 0.5), fade(speed(x, 0.86)[:, ::-1], 0.4, 0.6)
        side = -0.75 if k % 2 else 0.75
        y = layer((pan(A.to_peak(near, 0), side), 0, -2), (pan(A.to_peak(far, 0), -side * 0.6), 0.23, -8))
        shot(f"sfx_whisper_{k + 1:02d}", reverb(y, hall, -8), -9)


@recipe
def sfx_stinger() -> None:
    """Two shocks: something has changed; something has you. Low and wide instead of shrill."""
    metal = "VSCO 1 Percussion/varMetal/"
    drum, big = instrument("VSCO 1 Percussion/drums/bass/bdrum_f_1.wav"), instrument("VSCO 1 Percussion/drums/bass/bdrum_fff_2.wav")
    scrape = instrument(metal + "Gong/gong_scrape_3.wav")
    swell = band(speed(instrument(metal + "Cymbals/susp/susp_hit_softmall_roll2_cresc.wav"), 0.6), 60, 2600)
    cluster = [band(speed(instrument(f"Strings/Cello Section/trem/trem_{n}_v1_1.wav"), k), 50, 2000) for n, k in (("E1", 0.5), ("G1", 0.63), ("B1", 0.47))]
    tun = room(**TUNNEL)
    rise = A.to_peak(fade(swell[:, : int(1.5 * SR)], 0.9, 0.05), 0)
    beds = [(A.to_peak(fade(c[:, : int(3.6 * SR)], 0.35, 2.4), 0), 0.75, -12) for c in cluster]
    x = layer((rise, 0, -13), (A.to_peak(band(speed(scrape, 0.42), 60, 1700), 0), 0.2, -14), (A.to_peak(speed(drum, 0.75), 0), 1.0, -3), *beds)
    shot("sfx_stinger_screech", reverb(x, tun, -8), -5)
    n = int(2.8 * SR)
    t = np.arange(n) / SR
    sub = (np.sin(2 * np.pi * np.cumsum(28 + 46 * np.exp(-t / 0.45)) / SR) * np.exp(-t / 0.95))[None, :]
    smack = band(speed(instrument(metal + "Gong/gong_smack_low_1.wav"), 0.55), 35, 1800)
    y = layer((A.to_peak(speed(big, 0.62), 0), 0, -1), (sub, 0, -5), (A.to_peak(smack, 0), 0.0, -8), *[(b, at - 0.6, g - 3) for b, at, g in beds])
    shot("sfx_stinger_drop", reverb(y, tun, -7), -3)


def _run(k: int) -> str:
    RECIPES[k]()
    return RECIPES[k].__name__


def main(words: list[str]) -> int:
    pick = [k for k, r in enumerate(RECIPES) if not words or any(w in r.__name__ for w in words)]
    with ProcessPoolExecutor(max_workers=4) as pool:
        for name in pool.map(_run, pick):
            print("built", name, flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
