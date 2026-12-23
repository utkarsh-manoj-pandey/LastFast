"""Cells of tex_facades (8 × 8 bays, each 3 × 3 m). Shared by the renderer and the scenery builder.
Row 0 is the top row of the picture. The first half of a row is dark, the second half has someone in."""
CELLS = 8
ROWS = {"flat": 0, "flat_old": 1, "chawl": 2, "tower": 3, "shanty": 4, "mill": 5, "shop": 6, "wall": 7}
BAY_M = 3.0


def cell_uv(kind: str, column: int, inset: float = 0.004) -> tuple[float, float, float, float]:
    r, c = ROWS[kind], column % CELLS
    w = 1.0 / CELLS
    e = inset * w
    return (c * w + e, 1.0 - (r + 1) * w + e, (c + 1) * w - e, 1.0 - r * w - e)
