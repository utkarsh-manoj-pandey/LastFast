"""Where each station sign sits in tex_station_signs (pixels, 1024²). Shared by the painter and Blender."""
S = 1024
RECTS: dict[str, tuple[int, int, int, int]] = {
    "canteen": (0, 0, 1024, 160),
    "news": (0, 160, 1024, 288),
    "master": (0, 288, 512, 416),
    "tickets": (512, 288, 1024, 416),
    "water": (0, 416, 512, 544),
    "bridge": (512, 416, 1024, 544),
    "nocross": (0, 544, 512, 800),
    "gap": (512, 544, 1024, 800),
    "platform": (0, 800, 224, 1024),
    "first": (224, 800, 336, 1024),
    "second": (336, 800, 448, 1024),
    "weigh": (448, 800, 672, 1024),
    "ladies": (672, 800, 784, 1024),
    "screen": (784, 800, 1024, 1024),
}


def sign_uv(name: str, inset: float = 1.0) -> tuple[float, float, float, float]:
    x0, y0, x1, y1 = RECTS[name]
    return ((x0 + inset) / S, 1.0 - (y1 - inset) / S, (x1 - inset) / S, 1.0 - (y0 + inset) / S)
