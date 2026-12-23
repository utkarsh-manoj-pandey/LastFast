"""Draws the coach & station print atlas: fictional small ads, notices and stickers (2048², aged).

Layout (pixels): four 1024×512 landscape cove ads on top, then three 512×1024 portrait notices,
then a column of four 512×256 plates. poster_uv() gives the Blender UV rectangle of each piece.
No real brands, helplines or railway insignia (CLAUDE.md, specs §20).
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from poster_layout import RECTS, S

ROOT = Path(__file__).resolve().parent.parent.parent
FONTS = ROOT / "assets/fonts"
OUT = ROOT / "assets/textures/train/tex_coach_posters_alb.png"
def font(size: int, bold: bool = True, deva: bool = False) -> ImageFont.FreeTypeFont:
    fam = "NotoSansDevanagari" if deva else "NotoSans"
    return ImageFont.truetype(str(FONTS / f"{fam}-{'Bold' if bold else 'Regular'}.ttf"), size)


class Card:
    """One piece of print, drawn at 2× and reduced so type stays crisp."""

    def __init__(self, name: str, bg: tuple[int, int, int], rects: dict[str, tuple[int, int, int, int]] = RECTS) -> None:
        x0, y0, x1, y1 = rects[name]
        self.box = (x0, y0)
        self.w, self.h = x1 - x0, y1 - y0
        self.im = Image.new("RGB", (self.w * 2, self.h * 2), bg)
        self.d = ImageDraw.Draw(self.im)

    def text(self, x: float, y: float, s: str, size: int, fill, bold: bool = True, anchor: str = "la", fit: float = 0.0) -> None:
        deva = any("\u0900" <= c <= "\u097f" for c in s)
        f = font(size * 2, bold, deva)
        while fit > 0.0 and self.d.textlength(s, font=f) > fit * 2 and size > 8:
            size -= 1
            f = font(size * 2, bold, deva)
        self.d.text((x * 2, y * 2), s, font=f, fill=fill, anchor=anchor)

    def rect(self, x0, y0, x1, y1, fill=None, outline=None, width=0, r=0) -> None:
        self.d.rounded_rectangle((x0 * 2, y0 * 2, x1 * 2, y1 * 2), r * 2, fill=fill, outline=outline, width=width * 2)

    def oval(self, x0, y0, x1, y1, fill=None, outline=None, width=0) -> None:
        self.d.ellipse((x0 * 2, y0 * 2, x1 * 2, y1 * 2), fill=fill, outline=outline, width=width * 2)

    def poly(self, pts, fill) -> None:
        self.d.polygon([(x * 2, y * 2) for x, y in pts], fill=fill)

    def line(self, pts, fill, width) -> None:
        self.d.line([(x * 2, y * 2) for x, y in pts], fill=fill, width=int(width * 2), joint="curve")

    def paste(self, atlas: Image.Image) -> None:
        atlas.paste(self.im.resize((self.w, self.h), Image.LANCZOS), self.box)


def chai() -> Card:
    c = Card("chai", (196, 52, 30))
    c.poly([(560, 0), (1024, 0), (1024, 512), (430, 512)], (244, 190, 66))
    for i in range(24):
        c.poly([(780, 270), (780 + 900 * np.cos(i * 0.2618), 270 + 900 * np.sin(i * 0.2618)), (780 + 900 * np.cos(i * 0.2618 + 0.13), 270 + 900 * np.sin(i * 0.2618 + 0.13))], (248, 204, 96) if i % 24 < 24 else None)
    c.poly([(0, 0), (560, 0), (430, 512), (0, 512)], (196, 52, 30))
    c.poly([(690, 130), (870, 130), (842, 430), (718, 430)], (226, 236, 232))
    c.poly([(700, 200), (860, 200), (840, 420), (720, 420)], (156, 84, 34))
    c.poly([(700, 200), (860, 200), (858, 226), (702, 226)], (214, 150, 86))
    for k in range(3):
        c.line([(730 + k * 50, 112), (742 + k * 50, 84), (726 + k * 50, 58), (740 + k * 50, 30)], (255, 246, 226), 6)
    c.text(44, 40, "रात्रीचा", 58, (255, 232, 190))
    c.text(40, 118, "कडक चहा", 122, (255, 255, 255), fit=450)
    c.text(44, 288, "KADAK CHAI", 62, (255, 214, 92), fit=420)
    c.text(44, 372, "Cutting ₹10  ·  Open all night", 29, (255, 240, 220), False)
    c.text(44, 432, "जागे रहो.", 42, (255, 232, 190))
    return c


def mattress() -> Card:
    c = Card("mattress", (28, 44, 92))
    for i in range(60):
        x, y = (i * 397) % 1024, (i * 211) % 300
        c.oval(x, y, x + 3 + i % 3, y + 3 + i % 3, (226, 226, 198))
    c.oval(800, 40, 920, 160, (246, 236, 190))
    c.oval(764, 26, 884, 146, (28, 44, 92))
    c.rect(560, 330, 984, 430, (236, 238, 244), r=26)
    c.rect(560, 380, 984, 452, (150, 176, 224), r=16)
    c.rect(588, 286, 716, 346, (255, 255, 255), r=22)
    c.oval(640, 252, 700, 312, (150, 104, 72))
    c.rect(690, 290, 960, 380, (196, 92, 104), r=40)
    c.text(46, 48, "NIDRA", 118, (255, 255, 255))
    c.text(52, 186, "mattress", 52, (164, 192, 240), False)
    c.text(50, 286, "गाढ झोप.", 76, (250, 226, 142))
    c.text(52, 396, "Sleep. Your stop will find you.", 30, (222, 230, 246), False)
    return c


def tuition() -> Card:
    c = Card("tuition", (250, 246, 232))
    c.rect(0, 0, 1024, 128, (18, 104, 66))
    c.text(512, 64, "SAPNA TUTORIALS", 80, (255, 255, 255), anchor="mm", fit=960)
    c.text(40, 152, "10वी, 12वी आणि इंग्रजी", 56, (178, 32, 30), fit=940)
    for i, s in enumerate(("Maths, Science, Accounts", "Small batches, home tuition also", "Results guaranteed*")):
        c.oval(44, 262 + i * 56, 60, 278 + i * 56, (18, 104, 66))
        c.text(80, 246 + i * 56, s, 36, (32, 32, 36), False)
    c.rect(700, 250, 984, 420, (246, 206, 60), r=14)
    c.text(842, 300, "नवीन बॅच", 46, (120, 20, 20), anchor="mm")
    c.text(842, 366, "1 तारखेपासून", 40, (40, 30, 20), anchor="mm")
    c.text(40, 446, "Opp. station, above the watch repair, 2nd floor", 30, (70, 70, 74), False)
    return c


def rooms() -> Card:
    c = Card("rooms", (246, 222, 70))
    c.rect(14, 14, 1010, 498, None, (190, 24, 24), 8)
    c.text(512, 86, "ROOM ON RENT", 104, (190, 24, 24), anchor="mm", fit=940)
    c.text(512, 200, "भाड्याने खोली", 78, (26, 26, 30), anchor="mm")
    c.text(512, 296, "1 RK / 1 BHK  —  5 min from station", 46, (26, 26, 30), anchor="mm", fit=940)
    c.text(512, 368, "Bachelors allowed. Last tenant left suddenly.", 34, (60, 50, 20), False, "mm", 940)
    c.rect(272, 412, 752, 480, (190, 24, 24), r=8)
    c.text(512, 446, "ASK FOR JOSHI UNCLE", 38, (255, 255, 255), anchor="mm")
    return c


def missing() -> Card:
    c = Card("missing", (236, 232, 220))
    c.rect(0, 0, 512, 150, (178, 28, 26))
    c.text(256, 52, "हरवले आहे", 58, (255, 255, 255), anchor="mm")
    c.text(256, 114, "MISSING", 52, (255, 255, 255), anchor="mm")
    c.rect(106, 180, 406, 550, (128, 126, 120))
    c.oval(186, 236, 326, 416, (72, 68, 64))
    c.poly([(126, 550), (150, 452), (214, 418), (298, 418), (362, 452), (386, 550)], (84, 80, 78))
    c.rect(186, 236, 326, 296, (52, 48, 46), r=50)
    c.text(256, 588, "Name withheld", 30, (30, 30, 30), anchor="mm")
    for i, s in enumerate(("Age 26, wearing office clothes.", "Boarded the last local, 00:34.", "Phone found switched on.", "If you see this person asleep,", "do NOT wake them.")):
        c.text(256, 640 + i * 46, s, 27, (30, 30, 30), i > 2, "mm", 470)
    c.rect(40, 890, 472, 978, (30, 30, 30), r=6)
    c.text(256, 934, "COACH 07 · SEAT 3", 34, (240, 236, 220), anchor="mm")
    return c


def chain() -> Card:
    c = Card("chain", (246, 246, 242))
    c.rect(0, 0, 512, 96, (190, 24, 22))
    c.text(256, 48, "ALARM CHAIN", 54, (255, 255, 255), anchor="mm")
    c.rect(150, 132, 362, 330, (190, 24, 22), r=10)
    c.line([(256, 150), (256, 238)], (240, 240, 240), 8)
    c.rect(196, 238, 316, 296, (250, 250, 246), r=8)
    rows = (("गाडी थांबविण्यासाठी साखळी ओढा", 34), ("गाड़ी रोकने के लिए ज़ंजीर खींचिए", 34), ("TO STOP TRAIN PULL CHAIN", 34))
    for i, (s, z) in enumerate(rows):
        c.text(256, 380 + i * 60, s, z, (22, 22, 24), anchor="mm", fit=470)
    c.line([(40, 560), (472, 560)], (190, 24, 22), 3)
    for i, s in enumerate(("Use only in real danger.", "Every pull costs the whole train", "six minutes of night.", "", "विनाकारण ओढल्यास दंड")):
        c.text(256, 606 + i * 50, s, 29, (40, 40, 42), i == 4, "mm", 470)
    c.rect(56, 880, 456, 976, (246, 200, 40), r=8)
    c.text(256, 928, "00:34 – 04:00", 48, (30, 26, 12), anchor="mm")
    return c


def clinic() -> Card:
    c = Card("clinic", (224, 240, 240))
    c.rect(0, 0, 512, 210, (12, 96, 116))
    c.rect(222, 26, 290, 156, (255, 255, 255))
    c.rect(192, 57, 320, 125, (255, 255, 255))
    c.text(256, 182, "NIGHT CLINIC", 36, (224, 240, 240), anchor="mm")
    c.text(256, 286, "झोप येत नाही?", 60, (12, 96, 116), anchor="mm", fit=470)
    c.text(256, 370, "Can't sleep?", 52, (20, 40, 48), anchor="mm")
    c.text(256, 436, "Good.", 64, (178, 28, 26), anchor="mm")
    for i, s in enumerate(("Insomnia   Night shift fatigue", "Micro-sleep   Missed stations", "Dr. (Mrs.) K. Joshi, M.D.", "Daily 00:00 to 04:00")):
        c.text(256, 540 + i * 58, s, 29, (20, 40, 48), i >= 2, "mm", 470)
    c.rect(40, 860, 472, 970, (12, 96, 116), r=12)
    c.text(256, 915, "Exit west, blue shutter", 32, (255, 255, 255), anchor="mm")
    return c


def plates() -> list[Card]:
    a = Card("nosmoking", (246, 246, 242))
    a.oval(26, 28, 226, 228, None, (190, 24, 22), 20)
    a.rect(70, 118, 170, 138, (30, 30, 30))
    a.rect(172, 118, 184, 138, (210, 90, 30))
    a.line([(56, 58), (196, 198)], (190, 24, 22), 18)
    a.text(250, 46, "धूम्रपान निषेध", 38, (190, 24, 22), fit=250)
    a.text(250, 112, "NO SMOKING", 36, (26, 26, 28), fit=250)
    a.text(250, 172, "Fine ₹200", 32, (26, 26, 28), False)
    b = Card("second", (16, 62, 58))
    b.text(256, 84, "SECOND CLASS", 54, (246, 206, 72), anchor="mm")
    b.text(256, 168, "द्वितीय श्रेणी", 60, (246, 206, 72), anchor="mm")
    d = Card("gap", (246, 200, 40))
    d.text(256, 78, "MIND THE GAP", 58, (24, 22, 16), anchor="mm")
    d.text(256, 168, "अंतराकडे लक्ष द्या", 48, (24, 22, 16), anchor="mm", fit=470)
    e = Card("footboard", (190, 24, 22))
    e.text(256, 72, "DO NOT LEAN OUT", 48, (255, 255, 255), anchor="mm", fit=470)
    e.text(256, 134, "बाहेर झुकू नका", 50, (255, 255, 255), anchor="mm")
    e.text(256, 200, "Something may lean in", 28, (255, 214, 200), False, "mm")
    return [a, b, d, e]


def age(im: Image.Image, rects: dict[str, tuple[int, int, int, int]] = RECTS) -> Image.Image:
    """Sun-fade, damp foxing and rubbed edges per piece, so print looks pasted up for years."""
    S = im.width
    a = np.asarray(im, dtype=np.float32) / 255.0
    rng = np.random.default_rng(7)
    lo = Image.fromarray((rng.random((64, 64)) * 255).astype(np.uint8)).resize((S, S), Image.BICUBIC).filter(ImageFilter.GaussianBlur(18))
    m = (np.asarray(lo, dtype=np.float32) / 255.0 - 0.5) * 2.0
    fine = rng.normal(0.0, 0.012, (S, S, 1)).astype(np.float32)
    g = a.mean(axis=2, keepdims=True)
    a = g + (a - g) * 0.86
    a = a * 0.90 + np.array([0.075, 0.068, 0.050], dtype=np.float32)
    a = a * (1.0 - 0.13 * np.clip(m, 0, 1)[..., None]) + fine
    edge = np.ones((S, S), dtype=np.float32)
    for x0, y0, x1, y1 in rects.values():
        yy, xx = np.mgrid[y0:y1, x0:x1]
        dist = np.minimum(np.minimum(xx - x0, x1 - 1 - xx), np.minimum(yy - y0, y1 - 1 - yy)).astype(np.float32)
        edge[y0:y1, x0:x1] = 0.80 + 0.20 * np.clip(dist / 22.0, 0.0, 1.0) ** 0.6
    a *= edge[..., None]
    return Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))


if __name__ == "__main__":
    atlas = Image.new("RGB", (S, S), (200, 200, 200))
    for card in [chai(), mattress(), tuition(), rooms(), missing(), chain(), clinic(), *plates()]:
        card.paste(atlas)
    age(atlas).save(OUT, optimize=True)
    imp = OUT.with_name(OUT.name + ".import")
    if not imp.exists():
        imp.write_text('[remap]\n\nimporter="texture"\ntype="CompressedTexture2D"\n\n[params]\n\ncompress/mode=2\nmipmaps/generate=true\ndetect_3d/compress_to=0\n')
    print(OUT, OUT.stat().st_size // 1024, "KB")
