"""Everything that stands on the Mumbai suburban platform: tea and book stalls, benches, ticket machines,
taps, the weighing machine, the foot-over-bridge stair. Used by build_station.py (same local space)."""
from __future__ import annotations

import math

import bpy

from lf_geo import ball, bent_tube, box, cyl, quad, tube
from lf_mats import Kit
from poster_layout import poster_uv
from sign_layout import sign_uv

V3 = tuple[float, float, float]
WALL_X = -6.2                 # face of the back wall


def face(k: Kit, material: str, c: V3, w: float, h: float, facing: str, uv: tuple[float, float, float, float]) -> None:
    """A flat picture centred on c, seen from the `facing` side ("+x", "-x", "+y", "-y")."""
    rx, ry = {"+x": (0, 1), "-x": (0, -1), "+y": (-1, 0), "-y": (1, 0)}[facing]
    a, b = w / 2, h / 2
    p = [(c[0] + rx * s * a, c[1] + ry * s * a, c[2] + t * b) for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    k.manual_uv.add(material)
    quad(k.bm(material), p, uv)


def sign(k: Kit, name: str, c: V3, w: float, h: float, facing: str, frame: str = "m_grey", depth: float = 0.03) -> None:
    """A printed board with a thin backing and frame."""
    ax = 0 if facing[1] == "x" else 1
    s = 1.0 if facing[0] == "+" else -1.0
    lo, hi = [c[0], c[1], c[2] - h / 2 - 0.02], [c[0], c[1], c[2] + h / 2 + 0.02]
    lo[1 - ax] -= w / 2 + 0.02
    hi[1 - ax] += w / 2 + 0.02
    lo[ax], hi[ax] = sorted((c[ax], c[ax] - s * depth))
    box(k.bm(frame), tuple(lo), tuple(hi), 0.006)
    q = list(c)
    q[ax] += s * 0.003
    face(k, "m_signs", tuple(q), w, h, facing, sign_uv(name))


def poster(k: Kit, name: str, y: float, z: float, h: float) -> None:
    """An advertisement in a steel frame on the back wall."""
    x0, y0, x1, y1 = poster_uv(name)
    w = h * (x1 - x0) / (y1 - y0)
    box(k.bm("m_grey"), (WALL_X, y - w / 2 - 0.03, z - h / 2 - 0.03), (WALL_X + 0.025, y + w / 2 + 0.03, z + h / 2 + 0.03), 0.006)
    face(k, "m_stationposters", (WALL_X + 0.028, y, z), w, h, "+x", (x0, y0, x1, y1))


def marker(col: bpy.types.Collection, name: str, at: V3, yaw_deg: float = 0.0) -> None:
    """An empty the game reads: where people sit, boards write their text, lamps shine."""
    o = bpy.data.objects.new(name, None)
    o.location = at
    o.rotation_euler = (0.0, 0.0, math.radians(yaw_deg))
    o.empty_display_size = 0.2
    col.objects.link(o)


def bench(k: Kit, col: bpy.types.Collection, x: float, y: float, i: int) -> None:
    """Slatted wooden platform bench on cast legs, facing the train, three seats."""
    wood, iron = k.bm("m_seat"), k.bm("m_benchgreen")
    half = 0.92
    for j in range(5):
        sx = x + 0.02 - j * 0.092
        box(wood, (sx - 0.038, y - half, 0.425), (sx + 0.038, y + half, 0.452), 0.006)
    for j in range(4):
        z = 0.56 + j * 0.105
        bx = x - 0.45 - j * 0.028
        box(wood, (bx - 0.013, y - half, z - 0.04), (bx + 0.013, y + half, z + 0.04), 0.006)
    for s in (-0.78, 0.0, 0.78):
        yy = y + s
        bent_tube(iron, [(x + 0.03, yy, 0.0), (x + 0.03, yy, 0.408), (x - 0.42, yy, 0.408), (x - 0.57, yy, 0.94)], 0.019, 0.05, 6, 3)
        tube(iron, [(x - 0.40, yy, 0.40), (x - 0.47, yy, 0.0)], 0.017, 6)
        for fx in (x + 0.03, x - 0.47):
            cyl(iron, 0.036, 0.012, (fx, yy, 0.006), segs=8)
    for s, tag in ((-0.60, "a"), (0.02, "b"), (0.62, "c")):
        marker(col, f"Seat_{i}{tag}", (x - 0.16, y + s, 0.0))


def tea_stall(k: Kit, col: bpy.types.Collection, y0: float) -> None:
    """Licensed platform canteen: steel counter, glass case, jars, urn and stove, open towards the train."""
    blue, steel, white, dark = k.bm("m_stallblue"), k.bm("m_steel"), k.bm("m_tiles"), k.bm("m_dark")
    y1, x0, x1 = y0 + 3.0, WALL_X + 0.02, WALL_X + 1.75
    box(blue, (x1 - 0.06, y0, 0.0), (x1, y1, 0.92), 0.008)                       # counter front
    for i in range(1, 5):
        yy = y0 + i * 0.6
        box(steel, (x1 - 0.004, yy - 0.006, 0.03), (x1 + 0.006, yy + 0.006, 0.90))
    box(steel, (x1 - 0.55, y0 - 0.03, 0.92), (x1 + 0.10, y1 + 0.03, 0.955), 0.010, 2)
    for yy in (y0, y1):
        s = 1 if yy == y0 else -1
        box(blue, (x0, min(yy, yy + s * 0.05), 0.0), (x1 - 0.5, max(yy, yy + s * 0.05), 2.75), 0.006)
        box(blue, (x1 - 0.5, min(yy, yy + s * 0.05), 0.0), (x1, max(yy, yy + s * 0.05), 0.92), 0.006)
        tube(steel, [(x1 - 0.03, yy + s * 0.03, 0.95), (x1 - 0.03, yy + s * 0.03, 2.45)], 0.018, 8)
    box(white, (x0, y0 + 0.05, 0.0), (x0 + 0.08, y1 - 0.05, 2.45))              # tiled back
    box(blue, (x0, y0, 2.45), (x1 + 0.22, y1, 2.53), 0.006)                       # canopy
    sign(k, "canteen", (x1 + 0.25, (y0 + y1) / 2, 2.72), 2.92, 0.456, "+x")
    box(blue, (x0 + 0.3, y0 + 0.02, 2.53), (x1 + 0.20, y1 - 0.02, 2.92), 0.006)
    # shelves: jars of biscuits, packets, stacked cups
    glassy, lids, cups = k.bm("m_jar"), k.bm("m_red"), k.bm("m_cup")
    wraps = [k.bm(m) for m in ("m_signyellow", "m_red", "m_stallgreen", "m_signblue")]
    for z in (1.15, 1.52, 1.89):
        box(steel, (x0 + 0.08, y0 + 0.1, z - 0.02), (x0 + 0.34, y1 - 0.1, z), 0.003)
        n = 11
        for i in range(n):
            yy = y0 + 0.25 + i * (3.0 - 0.5) / (n - 1)
            kind = (i * 7 + int(z * 10)) % 5
            if kind in (0, 1):                                                              # a jar: body, shoulder, neck, lid
                cyl(glassy, 0.066, 0.135, (x0 + 0.21, yy, z + 0.0675), segs=16)
                cyl(glassy, 0.066, 0.025, (x0 + 0.21, yy, z + 0.1475), segs=16, r_top=0.052)
                cyl(lids, 0.057, 0.026, (x0 + 0.21, yy, z + 0.173), segs=16, r_top=0.054)
            elif kind == 2:                                                                 # biscuit packets, stood up and leaning
                for c in range(4):
                    lean = 0.006 * ((i + c) % 3)
                    box(wraps[(i + c // 2) % 4], (x0 + 0.13, yy - 0.085 + c * 0.044 + lean, z), (x0 + 0.27, yy - 0.047 + c * 0.044 + lean, z + 0.17 + 0.012 * (c % 2)), 0.010)
            elif kind == 3:                                                                 # nested glasses
                for c in range(3):
                    for h in range(1 + (i + c) % 3):
                        cyl(cups, 0.029, 0.085, (x0 + 0.20, yy - 0.08 + c * 0.08, z + 0.043 + h * 0.022), segs=12, r_top=0.037)
            else:                                                                           # packets lying in a pile
                for c in range(5):
                    dx = 0.008 * math.sin(c * 2.1 + i)
                    box(wraps[(i * 3 + c // 2) % 4], (x0 + 0.12 + dx, yy - 0.075 - dx, z + c * 0.030), (x0 + 0.28 + dx, yy + 0.075 - dx, z + c * 0.030 + 0.028), 0.008)
    # glass case on the counter
    cx0, cx1, cy0, cy1 = x1 - 0.36, x1 + 0.04, y0 + 0.18, y0 + 1.08
    for a in (cx0, cx1):
        for b in (cy0, cy1):
            box(steel, (a - 0.009, b - 0.009, 0.955), (a + 0.009, b + 0.009, 1.36))
    for z in (0.965, 1.16, 1.36):
        box(steel, (cx0 - 0.01, cy0 - 0.01, z - 0.006), (cx1 + 0.01, cy1 + 0.01, z + 0.004), 0.002)
    fry, bread = k.bm("m_snack"), k.bm("m_bread")
    for i in range(3):                                                                      # batata vada below, a second layer on top
        for j in range(6):
            q = i * 6 + j
            ball(fry, (cx0 + 0.085 + i * 0.112 + 0.008 * math.sin(q * 3.1), cy0 + 0.10 + j * 0.138 + 0.010 * math.cos(q * 1.9), 1.004), (0.047, 0.047, 0.035), 10, 6, 0.05, q)
            if i < 2 and j < 4:
                ball(fry, (cx0 + 0.14 + i * 0.112 + 0.010 * math.sin(q * 2.3), cy0 + 0.17 + j * 0.138, 1.056), (0.045, 0.047, 0.034), 10, 6, 0.05, q + 40)
    for i in range(3):                                                                      # slabs of pav above, still joined
        for j in range(7):
            ball(bread, (cx0 + 0.080 + i * 0.080, cy0 + 0.09 + j * 0.080, 1.196), (0.044, 0.044, 0.034), 10, 6, 0.03, i * 9 + j)
    for j in range(4):
        box(k.bm("m_paper"), (cx0 + 0.29, cy0 + 0.66 + 0.004 * (j % 2), 1.172 + j * 0.010), (cx0 + 0.39, cy0 + 0.84 + 0.004 * (j % 2), 1.181 + j * 0.010), 0.002)
    # urn, stove, kettle, the pan and a row of small glasses
    cyl(steel, 0.150, 0.40, (x1 - 0.30, y1 - 0.42, 1.155), segs=28)
    for z, r in ((0.965, 0.156), (1.30, 0.154), (1.36, 0.158)):
        cyl(steel, r, 0.014, (x1 - 0.30, y1 - 0.42, z), segs=28)
    cyl(steel, 0.150, 0.045, (x1 - 0.30, y1 - 0.42, 1.389), segs=28, r_top=0.045)
    ball(dark, (x1 - 0.30, y1 - 0.42, 1.425), (0.020, 0.020, 0.016), 10, 6)
    tube(steel, [(x1 - 0.16, y1 - 0.42, 1.02), (x1 - 0.07, y1 - 0.42, 1.02), (x1 - 0.07, y1 - 0.42, 0.985)], 0.011, 6)
    box(dark, (x1 - 0.46, y1 - 1.22, 0.955), (x1 - 0.06, y1 - 0.74, 1.03), 0.01)
    cyl(steel, 0.12, 0.13, (x1 - 0.26, y1 - 0.98, 1.10), segs=28, r_top=0.14)
    cyl(steel, 0.146, 0.008, (x1 - 0.26, y1 - 0.98, 1.163), segs=28)
    tube(steel, [(x1 - 0.12, y1 - 0.98, 1.14), (x1 + 0.10, y1 - 0.92, 1.19)], 0.008, 6)
    for i in range(9):
        cyl(cups, 0.023, 0.072, (x1 + 0.03 - (i % 3) * 0.066, y0 + 1.26 + (i // 3) * 0.068, 0.992), segs=14, r_top=0.030)
    # strings of small packets
    pk = (k.bm("m_red"), k.bm("m_signyellow"), k.bm("m_green"), k.bm("m_signblue"))
    for i in range(9):
        yy = y0 + 1.35 + i * 0.17
        for j in range(5):
            t = 0.10 * math.sin(i * 2.3 + j)
            box(pk[(i * 3) % 4], (x1 + 0.10, yy - 0.055, 2.34 - j * 0.115 - 0.10), (x1 + 0.116 + t * 0.05, yy + 0.055, 2.34 - j * 0.115), 0.004)
    # bulb
    cyl(k.bm("m_bulb"), 0.032, 0.075, (x1 - 0.55, y0 + 1.6, 2.30), segs=10, r_top=0.02)
    tube(dark, [(x1 - 0.55, y0 + 1.6, 2.34), (x1 - 0.55, y0 + 1.6, 2.46)], 0.005, 5)
    marker(col, "Chai_0", (x1 - 0.95, y0 + 1.75, 0.0))


def shut_stall(k: Kit, y0: float) -> None:
    """The book stall, long closed: rolled shutter with a padlock, bundles of unsold papers."""
    wood, shut, steel = k.bm("m_stallgreen"), k.bm("m_shutter"), k.bm("m_steel")
    y1, x0, x1 = y0 + 2.6, WALL_X + 0.02, WALL_X + 1.35
    for yy in (y0, y1 - 0.08):
        box(wood, (x0, yy, 0.0), (x1, yy + 0.08, 2.45), 0.008)
    box(wood, (x0, y0, 2.40), (x1 + 0.12, y1, 2.52), 0.008)
    box(wood, (x1 - 0.06, y0 + 0.08, 0.0), (x1, y1 - 0.08, 0.72), 0.008)
    n = 19
    for i in range(n):                                                                     # slats, slightly buckled
        z = 0.72 + i * 1.64 / n
        dent = 0.012 * math.sin(i * 0.9) if 5 < i < 12 else 0.0
        box(shut, (x1 - 0.045 + dent, y0 + 0.09, z + 0.004), (x1 - 0.022 + dent, y1 - 0.09, z + 1.64 / n), 0.009)
    box(steel, (x1 - 0.05, y0 + 0.09, 0.72), (x1 + 0.004, y1 - 0.09, 0.765), 0.004)
    box(k.bm("m_signyellow"), (x1, (y0 + y1) / 2 - 0.028, 0.66), (x1 + 0.03, (y0 + y1) / 2 + 0.028, 0.715), 0.006)
    sign(k, "news", (x1 + 0.15, (y0 + y1) / 2, 2.70), 2.56, 0.32, "+x")
    paper = k.bm("m_paper")
    for i, (dy, h) in enumerate(((0.0, 0.34), (0.42, 0.22), (0.80, 0.12))):
        for j in range(int(h / 0.045)):
            t = 0.012 * math.sin(i * 5 + j * 2.1)
            box(paper, (x1 + 0.10 + t, y0 + 0.3 + dy + t, j * 0.045), (x1 + 0.38 + t, y0 + 0.66 + dy + t, j * 0.045 + 0.041), 0.006)


def ticket_machines(k: Kit, y: float) -> None:
    """Two touch-screen ticket machines (one is out of order) below their sign."""
    body, dark = k.bm("m_signblue"), k.bm("m_dark")
    for i in range(2):
        yy = y + i * 0.92
        x = WALL_X + 0.02
        box(body, (x, yy - 0.34, 0.0), (x + 0.42, yy + 0.34, 1.02), 0.02, 2)
        box(body, (x, yy - 0.34, 1.02), (x + 0.30, yy + 0.34, 1.72), 0.02, 2)
        box(dark, (x + 0.298, yy - 0.235, 1.12), (x + 0.306, yy + 0.235, 1.56), 0.004)
        face(k, "m_screen" if i == 0 else "m_signs", (x + 0.309, yy, 1.34), 0.42, 0.392, "+x", sign_uv("screen"))
        steel, f = k.bm("m_steel"), x + 0.42
        for lo, hi in (((yy - 0.300, 0.075), (yy + 0.300, 0.080)), ((yy - 0.300, 0.965), (yy + 0.300, 0.970)), ((yy - 0.300, 0.075), (yy - 0.295, 0.970)), ((yy + 0.295, 0.075), (yy + 0.300, 0.970))):
            box(dark, (f - 0.002, lo[0], lo[1]), (f + 0.0015, hi[0], hi[1]))               # the gap round the service door
        box(steel, (f, yy - 0.125, 0.665), (f + 0.012, yy + 0.125, 0.835), 0.004)           # ticket tray: plate, slot, lip, cheeks
        box(dark, (f, yy - 0.085, 0.735), (f + 0.0135, yy + 0.085, 0.790))
        box(steel, (f + 0.010, yy - 0.095, 0.690), (f + 0.050, yy + 0.095, 0.700), 0.003)
        box(steel, (f + 0.043, yy - 0.095, 0.690), (f + 0.050, yy + 0.095, 0.722), 0.003)
        for s in (-1, 1):
            box(steel, (f + 0.010, yy + s * 0.095 - 0.004, 0.690), (f + 0.050, yy + s * 0.095 + 0.004, 0.755), 0.002)
            for z in (0.680, 0.820):
                cyl(dark, 0.0045, 0.004, (f + 0.013, yy + s * 0.113, z), "X", 8)            # screws
        box(steel, (f, yy + 0.13, 0.885), (f + 0.008, yy + 0.25, 0.945), 0.003)             # card and note readers
        box(dark, (f, yy + 0.145, 0.910), (f + 0.010, yy + 0.235, 0.918))
        box(dark, (f, yy - 0.25, 0.880), (f + 0.022, yy - 0.10, 0.950), 0.008, 2)
        box(steel, (f + 0.020, yy - 0.235, 0.912), (f + 0.0235, yy - 0.115, 0.917))
        cyl(steel, 0.014, 0.008, (f + 0.002, yy + 0.262, 0.520), "X", 14)                   # lock
        for j in range(7):                                                                  # speaker
            box(dark, (f - 0.001, yy - 0.055, 0.545 - j * 0.013), (f + 0.0012, yy + 0.055, 0.551 - j * 0.013))
    sign(k, "tickets", (WALL_X + 0.05, y + 0.46, 2.25), 1.5, 0.375, "+x")


def water_taps(k: Kit, y: float) -> None:
    tile, steel = k.bm("m_tiles"), k.bm("m_steel")
    x = WALL_X + 0.01
    box(tile, (x, y - 1.0, 0.0), (x + 0.52, y + 1.0, 0.62), 0.01)
    box(tile, (x, y - 1.0, 0.62), (x + 0.03, y + 1.0, 1.75), 0.006)
    box(k.bm("m_dark"), (x + 0.10, y - 0.9, 0.60), (x + 0.42, y + 0.9, 0.624))
    tube(steel, [(x + 0.07, y - 0.92, 1.12), (x + 0.07, y + 0.92, 1.12)], 0.016, 8)
    for i in range(4):
        yy = y - 0.66 + i * 0.44
        bent_tube(steel, [(x + 0.07, yy, 1.12), (x + 0.21, yy, 1.12), (x + 0.21, yy, 1.03)], 0.013, 0.03, 8, 3)
        tube(steel, [(x + 0.16, yy - 0.03, 1.155), (x + 0.16, yy + 0.03, 1.155)], 0.007, 6)
    sign(k, "water", (WALL_X + 0.05, y, 2.05), 1.5, 0.375, "+x")


def bins(k: Kit, x: float, y: float) -> None:
    """The green and blue pair on a tilting frame."""
    iron = k.bm("m_grey")
    for i, m in enumerate(("m_stallgreen", "m_stallblue")):
        yy = y + i * 0.50
        cyl(k.bm(m), 0.165, 0.50, (x, yy, 0.44), segs=18, r_top=0.19)
        cyl(k.bm("m_dark"), 0.17, 0.006, (x, yy, 0.690), segs=18)
        for s in (-0.225, 0.225):
            tube(iron, [(x, yy + s, 0.0), (x, yy + s, 0.60)], 0.013, 6)
        tube(iron, [(x, yy - 0.225, 0.56), (x, yy + 0.225, 0.56)], 0.009, 6)


def weighing_machine(k: Kit, x: float, y: float) -> None:
    """The coin machine that prints your weight and your fortune."""
    red, steel = k.bm("m_red"), k.bm("m_steel")
    box(red, (x - 0.24, y - 0.27, 0.0), (x + 0.22, y + 0.27, 0.13), 0.02, 2)
    box(steel, (x - 0.10, y - 0.21, 0.13), (x + 0.20, y + 0.21, 0.145), 0.004)
    box(red, (x - 0.24, y - 0.20, 0.13), (x - 0.10, y + 0.20, 1.25), 0.02, 2)
    box(red, (x - 0.26, y - 0.27, 1.25), (x - 0.06, y + 0.27, 1.92), 0.05, 3)
    face(k, "m_signs", (x - 0.056, y, 1.58), 0.44, 0.44, "+x", sign_uv("weigh"))
    for i in range(6):
        cyl(k.bm("m_bulb"), 0.016, 0.02, (x - 0.052, y - 0.225 + i * 0.09, 1.86), "X", 8)


def fire_buckets(k: Kit, y: float) -> None:
    red, iron = k.bm("m_red"), k.bm("m_grey")
    tube(iron, [(WALL_X + 0.16, y - 0.72, 1.52), (WALL_X + 0.16, y + 0.72, 1.52)], 0.014, 6)
    for s in (-0.72, 0.72):
        tube(iron, [(WALL_X, y + s, 1.52), (WALL_X + 0.16, y + s, 1.52)], 0.014, 6)
    for i in range(4):
        yy = y - 0.54 + i * 0.36
        cyl(red, 0.095, 0.23, (WALL_X + 0.16, yy, 1.23), segs=14, r_top=0.135)
        bent_tube(iron, [(WALL_X + 0.16, yy - 0.13, 1.34), (WALL_X + 0.16, yy, 1.54), (WALL_X + 0.16, yy + 0.13, 1.34)], 0.005, 0.03, 5, 3)


def bridge_stair(k: Kit, y0: float, flip_y: float, deck_z: float) -> None:
    """Concrete stair along the back of the platform up to the foot-over-bridge that crosses the tracks."""
    con, steel, yel, grey, roof = k.bm("m_concrete"), k.bm("m_steel"), k.bm("m_yellow"), k.bm("m_grey"), k.bm("m_roof")
    x0, x1 = WALL_X + 0.35, WALL_X + 2.65
    n = 30
    rise, going = deck_z / n, 0.30
    mid = n // 2
    land = 1.4
    y = y0
    for i in range(n):
        if i == mid:
            box(con, (x0, y, rise * i - 0.16), (x1, y + land, rise * i), 0.0)
            y += land
        z = rise * (i + 1)
        box(con, (x0, y, z - rise - 0.10), (x1, y + going + 0.02, z), 0.0)
        box(yel, (x0 + 0.02, y - 0.001, z - 0.012), (x1 - 0.02, y + 0.045, z + 0.003))
        y += going
    y1 = y
    slope = [(y0 - 0.05, 0.0), (y0 + mid * going, rise * mid), (y0 + mid * going + land, rise * mid), (y1, deck_z)]
    for x in (x0 + 0.05, (x0 + x1) / 2, x1 - 0.05):
        tube(steel, [(x, a, b + 0.92) for a, b in slope], 0.024, 8)
        if x != (x0 + x1) / 2:
            tube(steel, [(x, a, b + 0.50) for a, b in slope], 0.014, 6)
        for t in range(11):
            yy = y0 + (y1 - y0) * t / 10
            zz = next(b0 + (b1 - b0) * (yy - a0) / (a1 - a0) for (a0, b0), (a1, b1) in zip(slope, slope[1:]) if a0 - 1e-4 <= yy <= a1 + 1e-4)
            tube(steel, [(x, yy, zz), (x, yy, zz + 0.92)], 0.017, 6)
    for x in (x0, x1):                                                                       # stringer walls down to the deck
        for t in range(3):
            a, b = slope[t], slope[t + 1]
            box(con, (x - 0.06, a[0], 0.0 if t == 0 else max(0.0, a[1] - 0.5)), (x + 0.06, a[0] + 0.24, max(0.05, a[1])), 0.0)
    # the bridge itself: deck, girders, mesh sides, its own roof and tubes
    by0, by1, bx0, bx1 = y1, y1 + 3.6, WALL_X - 1.2, 15.0
    box(con, (bx0, by0, deck_z - 0.18), (bx1, by1, deck_z), 0.0)
    for yy in (by0, by1):
        box(grey, (bx0, yy - 0.07, deck_z - 0.62), (bx1, yy + 0.07, deck_z - 0.02), 0.0)
        for i in range(12):
            xx = bx0 + (bx1 - bx0) * i / 11
            box(grey, (xx - 0.04, yy - 0.04, deck_z), (xx + 0.04, yy + 0.04, deck_z + 2.5))
        for z in (0.15, 0.55, 0.95, 1.35, 1.75):
            tube(steel, [(bx0, yy, deck_z + z), (bx1, yy, deck_z + z)], 0.016, 6)
        box(k.bm("m_signyellow"), (bx0, yy - 0.075, deck_z - 0.10), (bx1, yy + 0.075, deck_z - 0.02))
    box(roof, (bx0, by0 - 0.3, deck_z + 2.5), (bx1, by1 + 0.3, deck_z + 2.54))
    for i in range(6):
        xx = bx0 + 1.6 + i * 3.4
        box(k.bm("m_tube"), (xx - 0.6, (by0 + by1) / 2 - 0.02, deck_z + 2.36), (xx + 0.6, (by0 + by1) / 2 + 0.02, deck_z + 2.40), 0.008)
    for xx in (WALL_X + 0.5, WALL_X + 2.9, 14.6):
        for yy in (by0 + 0.2, by1 - 0.2):
            box(con, (xx - 0.2, yy - 0.2, 0.0 if xx < 2.0 else -1.2), (xx + 0.2, yy + 0.2, deck_z - 0.18), 0.02)
    sign(k, "bridge", ((x0 + x1) / 2, y0 - 0.12, 2.62), 1.9, 0.475, "-y")
    for xx in (x0, x1):
        tube(grey, [(xx, y0 - 0.10, 0.0), (xx, y0 - 0.10, 2.9)], 0.03, 8)
