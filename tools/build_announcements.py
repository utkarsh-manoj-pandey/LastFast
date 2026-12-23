#!/usr/bin/env python3
"""Speaks the on-board announcements for every station: Marathi, Hindi, Indian English (specs §11.7).

    python3 tools/build_announcements.py [mr hi en] [--only=CLA,CSMT]

PLACEHOLDER VOICES, disclosed in CREDITS.md: synthetic speech by Piper with the mr_IN "google" voice
(trained on OpenSLR 64, CC BY-SA 4.0). They are not recordings of any railway. The Marathi voice also
reads the Hindi and the English lines, written in Devanagari, which gives them a local accent.
Recordings by real speakers can replace the files one to one.
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

import lf_audio as A
from lf_audio import COACH, SR, band, bell, decode, fetch, reverb, room

VOICE = "https://huggingface.co/rhasspy/piper-voices/resolve/main/mr/mr_IN/google/medium/mr_IN-google-medium.onnx"
NEXT = {"mr": "पुढील स्थानक, {}.", "hi": "अगला स्टेशन, {}.", "en": "नेक्स्ट स्टेशन, {}."}
SPEAKER = {"mr": 1, "hi": 4, "en": 8}
SIDES = {
    "left": {"mr": "दरवाजे डाव्या बाजूला उघडतील.", "hi": "दरवाज़े बाईं ओर खुलेंगे.", "en": "डोअर्स विल ओपन ऑन द लेफ्ट साइड."},
    "right": {"mr": "दरवाजे उजव्या बाजूला उघडतील.", "hi": "दरवाज़े दाईं ओर खुलेंगे.", "en": "डोअर्स विल ओपन ऑन द राइट साइड."},
    "both": {"mr": "दरवाजे दोन्ही बाजूंना उघडतील.", "hi": "दरवाज़े दोनों ओर खुलेंगे.", "en": "डोअर्स विल ओपन ऑन बोथ साइड्स."},
    "none": {"mr": "या स्थानकावर दरवाजे उघडणार नाहीत.", "hi": "इस स्टेशन पर दरवाज़े नहीं खुलेंगे.", "en": "डोअर्स विल नॉट ओपन अ‍ॅट धिस स्टेशन."},
}
GHOST = "शून्य रोड"          # the station that is not on the map
_voice = None


def _model() -> Path:
    d = A.CACHE / "voices"
    fetch(VOICE + ".json", d / (Path(VOICE).name + ".json"))
    return fetch(VOICE, d / Path(VOICE).name)


def _say(job: tuple[str, str, str]) -> str:
    """One line, spoken and sent through a small ceiling loudspeaker."""
    global _voice
    from piper import PiperVoice, SynthesisConfig
    if _voice is None:
        _voice = PiperVoice.load(str(_model()))
    name, lang, text = job
    chunks = _voice.synthesize(text, SynthesisConfig(speaker_id=SPEAKER[lang], length_scale=1.12, noise_scale=0.45, noise_w_scale=0.35))
    x = np.concatenate([c.audio_float_array for c in chunks]).astype(np.float64)[None, :]
    x = A.speed(x, _voice.config.sample_rate / SR)
    x = bell(band(x, 230, 4200, 3), 1700, 0.8, 4.0)
    x = np.tanh(A.to_peak(x, 0) * 1.9) / 1.9
    x = A.trim_tail(reverb(A.fade(x, 0.01, 0.06), room(**COACH), -11))
    A.write_ogg(f"vo/{name}_{lang}.ogg", A.to_loudness(A.mono(x), -18.0, -2.0), 2.0)
    return name


def main(args: list[str]) -> int:
    langs = [a for a in args if a in NEXT] or list(NEXT)
    only = next((a.split("=", 1)[1].split(",") for a in args if a.startswith("--only=")), None)
    stations = json.loads((A.ROOT / "data/stations.json").read_text())["stations"]
    jobs = [(f"vo_doors_{s}", lang, t[lang]) for s, t in SIDES.items() for lang in langs]
    jobs += [("vo_next_GHOST", lang, NEXT[lang].format(GHOST)) for lang in langs]
    for st in stations:
        for lang in langs:
            jobs.append((f"vo_next_{st['code']}", lang, NEXT[lang].format(st["name"]["hi" if lang == "hi" else "mr"])))
    if only:
        jobs = [j for j in jobs if j[0].rsplit("_", 1)[1] in only]
    _model()
    with ProcessPoolExecutor(max_workers=3) as pool:
        done = sum(1 for _ in pool.map(_say, jobs, chunksize=8))
    print(f"{done} announcements spoken")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
