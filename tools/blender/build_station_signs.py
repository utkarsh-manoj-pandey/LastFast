"""Paints the station sign atlas: enamel plates and shop fascias in Marathi, Hindi and English.

    python3 tools/blender/build_station_signs.py

Fictional and generic: no railway emblem, no brand, no helpline (CLAUDE.md, specs §20).
"""
from __future__ import annotations

import math

from PIL import Image

from build_posters import ROOT, Card, age
from sign_layout import RECTS, S

OUT = ROOT / "assets/textures/env/tex_station_signs_alb.png"
WHITE, BLACK, YELLOW, BLUE, RED, GREEN = (238, 236, 228), (18, 18, 18), (246, 190, 20), (18, 52, 120), (176, 28, 22), (14, 92, 60)


def _card(name: str, bg) -> Card:
    return Card(name, bg, RECTS)


def plate(name: str, bg, fg, deva: str, latin: str) -> Card:
    c = _card(name, bg)
    c.rect(8, 8, c.w - 8, c.h - 8, outline=fg, width=3, r=8)
    c.text(c.w / 2, c.h * 0.33, deva, 40, fg, anchor="mm", fit=c.w - 56)
    c.text(c.w / 2, c.h * 0.71, latin, 32, fg, anchor="mm", fit=c.w - 56)
    return c


def canteen() -> Card:
    c = _card("canteen", (150, 22, 20))
    c.rect(0, 0, 1024, 16, fill=YELLOW)
    c.rect(0, 144, 1024, 160, fill=YELLOW)
    c.text(40, 80, "चहा   नाश्ता", 76, WHITE, anchor="lm")
    c.text(984, 62, "TEA & SNACKS", 50, YELLOW, anchor="rm")
    c.text(984, 114, "चाय   बिस्किट   वडा पाव", 28, WHITE, anchor="rm")
    return c


def news() -> Card:
    c = _card("news", (20, 58, 112))
    c.text(40, 64, "वर्तमानपत्रे", 60, YELLOW, anchor="lm")
    c.text(984, 64, "BOOKS & NEWSPAPERS", 46, WHITE, anchor="rm")
    return c


def warning(name: str, deva: str, hindi: str, latin: str) -> Card:
    c = _card(name, YELLOW)
    c.rect(6, 6, 506, 250, outline=BLACK, width=8, r=10)
    c.poly([(84, 56), (150, 186), (18, 186)], BLACK)
    c.poly([(84, 82), (132, 176), (36, 176)], YELLOW)
    c.rect(78, 112, 90, 150, fill=BLACK)
    c.oval(77, 156, 91, 170, fill=BLACK)
    for y, s, z in ((66, deva, 34), (122, hindi, 32), (184, latin, 30)):
        c.text(164, y, s, z, BLACK, anchor="lm", fit=326)
    return c


def platform() -> Card:
    c = _card("platform", BLUE)
    c.oval(12, 12, 212, 212, fill=WHITE)
    c.text(112, 46, "फलाट", 26, BLUE, anchor="mm")
    c.text(112, 116, "1", 116, BLUE, anchor="mm")
    c.text(112, 184, "PLATFORM", 17, BLUE, anchor="mm")
    return c


def coach_mark(name: str, bg, fg, deva: str, latin: str) -> Card:
    c = _card(name, bg)
    for k in range(-3, 6):
        c.poly([(k * 40, 0), (k * 40 + 18, 0), (k * 40 + 58, 40), (k * 40 + 40, 40)], fg)
        c.poly([(k * 40, 184), (k * 40 + 18, 184), (k * 40 + 58, 224), (k * 40 + 40, 224)], fg)
    c.rect(0, 40, 112, 184, fill=bg)
    for y, s, z in ((76, deva.split()[0], 28), (106, deva.split()[1], 28), (140, latin.split()[0], 21), (164, latin.split()[1], 21)):
        c.text(56, y, s, z, fg, anchor="mm", fit=104)
    return c


def weigh() -> Card:
    c = _card("weigh", (170, 26, 28))
    c.oval(27, 20, 197, 190, fill=(28, 28, 30))
    c.oval(37, 30, 187, 180, fill=(232, 226, 206))
    for k in range(12):
        a = math.radians(-210 + k * 22)
        c.line([(112 + 60 * math.cos(a), 105 + 60 * math.sin(a)), (112 + 70 * math.cos(a), 105 + 70 * math.sin(a))], BLACK, 3)
    c.line([(112, 105), (76, 66)], RED, 4)
    c.text(112, 146, "वजन", 24, BLACK, anchor="mm")
    c.text(112, 207, "YOUR WEIGHT", 20, YELLOW, anchor="mm")
    return c


def screen() -> Card:
    c = _card("screen", (12, 48, 92))
    c.rect(0, 0, 240, 36, fill=(26, 112, 170))
    c.text(120, 18, "तिकीट   टिकट", 18, WHITE, anchor="mm")
    for i, s in enumerate(("SINGLE", "RETURN", "PLATFORM", "RECHARGE")):
        x, y = 14 + (i % 2) * 110, 54 + (i // 2) * 62
        c.rect(x, y, x + 100, y + 50, fill=(230, 160, 30) if i == 0 else (54, 128, 178), r=6)
        c.text(x + 50, y + 25, s, 15, WHITE, anchor="mm", fit=90)
    c.text(120, 200, "TOUCH TO START", 16, (170, 214, 236), anchor="mm")
    return c


def main() -> None:
    atlas = Image.new("RGB", (S, S), (90, 90, 88))
    cards = [canteen(), news(), plate("master", BLUE, WHITE, "स्टेशन मास्तर   स्टेशन मास्टर", "STATION MASTER"),
             plate("tickets", GREEN, WHITE, "तिकीट घर   टिकट घर", "TICKETS"), plate("water", (34, 104, 160), WHITE, "पिण्याचे पाणी   पीने का पानी", "DRINKING WATER"),
             plate("bridge", YELLOW, BLACK, "पादचारी पूल   पैदल पुल", "FOOT OVER BRIDGE  »"),
             warning("nocross", "रूळ ओलांडू नका", "पटरी पार न करें", "DO NOT CROSS THE TRACKS"),
             warning("gap", "चालत्या गाडीत चढू नका", "चलती ट्रेन में न चढ़ें", "DO NOT BOARD A MOVING TRAIN"),
             platform(), coach_mark("first", YELLOW, RED, "प्रथम श्रेणी", "FIRST CLASS"), coach_mark("second", WHITE, GREEN, "द्वितीय श्रेणी", "SECOND CLASS"),
             coach_mark("ladies", WHITE, (200, 40, 110), "महिला डबा", "LADIES COACH"), weigh(), screen()]
    for c in cards:
        c.paste(atlas)
    age(atlas, RECTS).save(OUT, optimize=True)
    print("[signs]", OUT.relative_to(ROOT))


if __name__ == "__main__":
    main()
