"""The late-city newspaper some commuters read (own work, fictional paper and stories). System Python."""
from __future__ import annotations

import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[2]
F = ROOT / "assets/fonts"
W, H = 700, 840
INK = (38, 36, 38)


def main() -> None:
    rng = random.Random(7)
    im = Image.new("RGB", (W, H), (198, 192, 176))
    d = ImageDraw.Draw(im)
    dv = lambda px: ImageFont.truetype(str(F / "NotoSansDevanagari-Bold.ttf"), px)
    d.text((W / 2, 44), "मुंबई रात्र", font=dv(66), fill=(120, 24, 20), anchor="mm")
    d.line((20, 92, W - 20, 92), fill=INK, width=3)
    d.text((W / 2, 140), "शेवटची लोकल पुन्हा उशिरा", font=dv(50), fill=INK, anchor="mm")
    d.text((W / 2, 194), "चार प्रवासी अद्याप बेपत्ता", font=dv(34), fill=INK, anchor="mm")
    d.rectangle((24, 226, 330, 430), fill=(92, 92, 92))          # a grey photo of an empty platform
    d.polygon([(24, 430), (150, 300), (200, 300), (330, 430)], fill=(140, 138, 134))
    d.rectangle((24, 226, 330, 290), fill=(60, 60, 62))
    for i in range(5):
        d.rectangle((60 + i * 52, 252, 84 + i * 52, 258), fill=(210, 210, 200))
    x = 24
    for col in range(4):
        y = 446 if col < 2 else 226
        while y < H - 24:
            if rng.random() < 0.045:
                d.rectangle((x, y, x + 130 + rng.random() * 20, y + 11), fill=INK)
                y += 20
            w = 154 if rng.random() > 0.14 else rng.randint(50, 120)
            px = x
            while px < x + w:
                k = rng.randint(6, 26)
                d.rectangle((px, y, min(px + k, x + w), y + 3), fill=(96, 93, 90))
                px += k + 4
            y += 9
        x += 168
    im.filter(ImageFilter.GaussianBlur(0.5)).save(ROOT / "source_assets/makehuman_src/derived/newspaper.png")


if __name__ == "__main__":
    main()
