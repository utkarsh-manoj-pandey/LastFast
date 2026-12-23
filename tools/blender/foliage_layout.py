"""Cells of tex_foliage (4 × 2). Shared by the renderer and the scenery builder."""
COLS, ROWS = 4, 2
CELLS = {"broad": (0, 0), "fine": (1, 0), "palm": (2, 0), "bush": (3, 0), "grass": (0, 1), "creeper": (1, 1), "banana": (2, 1), "twigs": (3, 1)}


def leaf_uv(name: str, inset: float = 0.01) -> tuple[float, float, float, float]:
    c, r = CELLS[name]
    w, h = 1.0 / COLS, 1.0 / ROWS
    return ((c + inset) * w, 1.0 - (r + 1 - inset) * h, (c + 1 - inset) * w, 1.0 - (r + inset) * h)
