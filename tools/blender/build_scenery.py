"""Build everything that passes outside the train: twelve kinds of land, two or three 24 m segments
each, with the lamps baked into vertex colours (no lightmaps, almost no draw calls).

COLOR_0 holds sqrt(light / LIGHT_RANGE); parts with a plain paint are joined into `m_scn_plain`
(light × paint) and lamps into `m_scn_glow` (their own light). Shader: assets/shaders/shd_scenery.
  blender -b --factory-startup -P tools/blender/build_scenery.py -- [kit …] [--previews DIR]
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy
import numpy as np

import scenery_parts as P
from lf_common import ROOT, _enable_gpu_cycles, add_camera, get_or_create_collection, render_preview, reset_scene, set_world_night
from lf_geo import box, cyl, tube
from lf_mats import SPECS, Kit, export_slim, mat
from scenery_parts import BULB, CLEAR, GROUND, HALF, SEG, SODIUM, TUBE, Scene

LIGHT_RANGE = 8.0
SAMPLES = 64
G = GROUND


# --- recipes: one function per kind of land; v is the variant -------------------------------------

def _line(sc: Scene, v: int, portal: bool = True) -> None:
    P.tracks(sc)
    P.wires(sc)
    if portal and v == 0:
        P.portal(sc)
    for s in (-1, 1):
        P.ground(sc, "m_mud", s * 8.4, s * 11.0, G, 2.0)
        P.weeds(sc, s * 8.7, s * 10.7, 7, tall=0.7)


def city(sc: Scene, v: int) -> None:
    """Dense suburb: painted wall, shanties or a road, five-storey flats, chawls, towers behind."""
    _line(sc, v)
    for s in (-1, 1):
        look = (v + (1 if s > 0 else 0)) % 3
        P.boundary_wall(sc, s, ads=look != 1)
        if look == 0:
            P.ground(sc, "m_mud", s * 11.2, s * 17.5, G, 2.0)
            P.shanties(sc, s, 11.9)
            P.street(sc, s, 17.5, 23.5, lamps=(-1.0,))
            P.building(sc, s, 26.0, 9.0, -11.5, -1.0, 6, "flat_old", 0.38, shops=True)
            P.building(sc, s, 27.0, 9.0, 1.5, 11.5, 5, "flat", 0.42, shops=True)
        elif look == 1:
            P.street(sc, s, 11.3, 17.6, lamps=(-5.0, 7.0))
            P.building(sc, s, 20.5, 9.0, -11.8, -0.6, 4, "chawl", 0.55, shops=True)
            P.building(sc, s, 21.0, 9.0, 1.8, 11.8, 7, "flat", 0.36, shops=True)
            P.tree(sc, s * 19.0, -0.2, 7.5, "fine")
        else:
            P.ground(sc, "m_mud", s * 11.2, s * 19.0, G, 2.0)
            for y in (-8.0, 1.5, 9.5):
                P.tree(sc, s * sc.rng.uniform(13.6, 15.5), y, sc.rng.uniform(7.0, 10.0), "broad" if y < 0 else "fine")
            P.weeds(sc, s * 11.6, s * 17.0, 10, tall=1.0)
            P.building(sc, s, 19.0, 10.0, -11.0, 2.0, 7, "flat_old", 0.34)
            P.building(sc, s, 20.5, 8.0, 4.0, 11.6, 4, "chawl", 0.5)
            P.street_lamp(sc, s, 18.3, 3.0, watts=420.0)
        P.ground(sc, "m_mud", s * 23.5, s * 75.0, G - 0.03, 6.0)
        P.skyline(sc, s, 44.0, (11, 24), 0.30)


def harbour(sc: Scene, v: int) -> None:
    """Port trust land: containers under yard floodlights, cranes, godowns, a truck road."""
    _line(sc, v)
    P.boundary_wall(sc, -1, ads=False)
    P.ground(sc, "m_asphalt", -11.3, -60.0, G, 3.0)
    P.containers(sc, -1, 14.5, 3, 4)
    if v == 0:
        P.gantry_crane(sc, -42.0, 0.0, 22.0)
    else:
        P.containers(sc, -1, 30.0, 4, 5)
        for z in (24.0,):
            tube(sc.k.bm("m_mast"), [(-26.0, 4.0, G), (-26.0, 4.0, G + z)], 0.22, 8)
            for i in range(6):
                a = math.tau * i / 6
                box(sc.k.bm("m_sodium"), (-26.0 + 1.1 * math.cos(a) - 0.25, 4.0 + 1.1 * math.sin(a) - 0.25, G + z - 0.2), (-26.0 + 1.1 * math.cos(a) + 0.25, 4.0 + 1.1 * math.sin(a) + 0.25, G + z))
            sc.lamp((-26.0, 4.0, G + z - 0.7), SODIUM, 6500.0, 5.0, 1.2)
    P.boundary_wall(sc, 1, ads=True)
    P.street(sc, 1, 11.3, 18.0, lamps=(0.0,))
    P.shed(sc, 1, 21.0, 16.0, 6.0, teeth=0 if v == 0 else 3, lit=0.18)
    P.ground(sc, "m_mud", 18.0, 75.0, G - 0.03, 6.0)
    P.skyline(sc, 1, 50.0, (7, 14), 0.30, kind="flat")


def sea(sc: Scene, v: int) -> None:
    """The western line at the bay: promenade and water on one side, old sea-facing flats on the other."""
    _line(sc, v)
    P.boundary_wall(sc, -1, h=1.1, ads=False)
    P.street(sc, -1, 11.3, 24.0, lamps=(-6.0, 6.0), traffic=False)
    box(sc.k.bm("m_concrete"), (-27.5, -HALF, G - 2.5), (-26.6, HALF, G + 0.75))
    for i in range(12):                                                    # tetrapods along the wall
        y = -HALF + 1.0 + i * 2.0
        for a in range(3):
            t = a * 2.1 + i
            tube(sc.k.bm("m_concrete"), [(-28.6, y, G - 1.4), (-28.6 + 1.0 * math.cos(t), y + 1.0 * math.sin(t), G - 0.7 + 0.5 * (a % 2))], 0.32, 6)
    P.ground(sc, "m_water", -27.5, -160.0, G - 2.2, 8.0)
    for i in range(4):                                                     # the far shore's string of lamps
        o = bpy.data.objects.new(f"Halo_Na_far{i}_160", None)
        o.location = (-150.0, -9.0 + i * 6.0, G + 5.0 + (i % 2) * 0.6)
        sc.col.objects.link(o)
    P.boundary_wall(sc, 1, ads=False, h=1.6)
    P.ground(sc, "m_mud", 11.2, 20.0, G, 2.0)
    for y in (-9.0, -1.0, 7.0):
        P.palm(sc, 13.8, y + sc.rng.uniform(-1.0, 1.0), sc.rng.uniform(8.0, 11.0))
    P.building(sc, 1, 20.0, 11.0, -11.6, 0.0, 6 + v, "flat", 0.42)
    P.building(sc, 1, 20.8, 11.0, 1.6, 11.6, 5, "tower", 0.45)
    P.street_lamp(sc, 1, 18.4, 0.8, watts=480.0)
    P.ground(sc, "m_mud", 20.0, 75.0, G - 0.03, 6.0)
    P.skyline(sc, 1, 46.0, (12, 26), 0.32)


def creek(sc: Scene, v: int) -> None:
    """The long bridge: steel walkway, black water, mangroves and a power line, the city far away."""
    P.tracks(sc)
    P.wires(sc)
    if v == 0:
        P.portal(sc, half=9.6)
    con, st = sc.k.bm("m_concrete"), sc.k.bm("m_mast")
    for s in (-1, 1):
        a, b = sorted((s * 8.3, s * 10.4))
        box(con, (a, -HALF, G - 0.5), (b, HALF, G))
        for z in (0.45, 0.95):
            tube(st, [(s * 10.3, -HALF, G + z), (s * 10.3, HALF, G + z)], 0.028, 5, caps=False)
        for i in range(12):
            box(st, (s * 10.3 - 0.03, -HALF + i * 2.0, G), (s * 10.3 + 0.03, -HALF + i * 2.0 + 0.06, G + 1.0))
        P.ground(sc, "m_water", s * 10.4, s * 62.0, G - 5.0, 5.0)
        P.ground(sc, "m_mud", s * 58.0, s * 95.0, G - 4.7, 5.0, 0.3)
        for _ in range(16):
            h = sc.rng.uniform(2.4, 4.2)
            x, y, a = s * sc.rng.uniform(58.0, 70.0), sc.rng.uniform(-HALF, HALF), sc.rng.uniform(0, 3.0)
            for t in (0.0, 1.57):
                P.card(sc, "bush", (x, y, G - 5.0), h * 1.6, h, a + t)
        P.skyline(sc, s, 84.0, (10, 24), 0.32, gap=8.0, z0=G - 5.0)
    for y in (-6.0, 6.0):
        for s in (-1, 1):
            cyl(con, 1.1, 5.0, (s * 6.0, y, G - 3.2), segs=14)
    if v == 0:
        P.pylon(sc, -36.0, 2.0, 30.0, G - 5.0)
    P.street_lamp(sc, 1, 10.0, 0.0, 6.0, TUBE, 260.0)


def marsh(sc: Scene, v: int) -> None:
    """Salt pans and mangroves, one lonely road."""
    _line(sc, v)
    for s in (-1, 1):
        P.ground(sc, "m_mud", s * 11.0, s * 19.0, G - 0.1, 2.0, 0.12)
        P.ground(sc, "m_water", s * 18.5, s * 50.0, G - 0.35, 4.0)
        P.ground(sc, "m_mud", s * 50.0, s * 90.0, G - 0.2, 5.0, 0.3)
        for i in range(4):
            box(sc.k.bm("m_mud"), (min(s * 19.0, s * 50.0), -HALF + 6.0 * i, G - 0.5), (max(s * 19.0, s * 50.0), -HALF + 6.0 * i + 0.45, G - 0.12))
        for _ in range(26):
            h = sc.rng.uniform(1.4, 3.4)
            near = sc.rng.random() < 0.5
            x = s * (sc.rng.uniform(12.0, 18.0) if near else sc.rng.uniform(50.0, 64.0))
            y, a = sc.rng.uniform(-HALF, HALF), sc.rng.uniform(0, 3.0)
            for t in (0.0, 1.57):
                P.card(sc, "bush", (x, y, G - 0.3), h * 1.5, h, a + t)
        P.skyline(sc, s, 95.0, (8, 20), 0.3, gap=9.0)
    P.pylon(sc, 30.0 if v == 0 else -34.0, -3.0, 32.0)
    P.street_lamp(sc, -1, 17.0, 2.0, 6.5, SODIUM, 380.0)


def mills(sc: Scene, v: int) -> None:
    """Dead cotton mills under new glass towers."""
    _line(sc, v)
    for s in (-1, 1):
        P.boundary_wall(sc, s, h=3.0, ads=(v == 0) == (s > 0))
        P.ground(sc, "m_mud", s * 11.2, s * 75.0, G, 4.0)
        if (v == 0) == (s > 0):
            P.shed(sc, s, 15.0, 17.0, 9.0, teeth=3, lit=0.10)
            P.chimney(sc, s * 38.0, 4.0, 42.0)
            P.street_lamp(sc, s, 13.8, -3.0, watts=420.0)
        else:
            P.building(sc, s, 15.5, 9.0, -11.5, 0.5, 4, "chawl", 0.6)
            P.building(sc, s, 16.0, 9.0, 2.5, 11.5, 5, "flat_old", 0.4)
            P.tree(sc, s * 13.4, 1.4, 6.5, "broad")
            P.street_lamp(sc, s, 14.0, -5.5, watts=420.0)
        P.weeds(sc, s * 11.6, s * 14.6, 7, tall=1.2)
        P.skyline(sc, s, 44.0, (20, 38), 0.32)


def navi(sc: Scene, v: int) -> None:
    """The planned city over the creek: wide verges, palms, spaced white towers, cold LED lamps."""
    _line(sc, v)
    for s in (-1, 1):
        P.boundary_wall(sc, s, h=1.5, ads=False)
        P.ground(sc, "m_field", s * 11.2, s * 17.0, G, 2.0)
        for y in (-9.0, -3.0, 3.0, 9.0):
            P.palm(sc, s * 14.0, y, sc.rng.uniform(6.5, 8.0))
        P.street(sc, s, 17.0, 27.0, lamps=(-6.0, 6.0) if s < 0 else (0.0,), traffic=v == 1)
        P.ground(sc, "m_field", s * 28.6, s * 80.0, G - 0.03, 6.0)
        P.building(sc, s, 33.0, 13.0, -10.0 + v * 4, 5.0 + v * 4, 14 + 3 * v, "tower", 0.34, ledges=True)
        P.skyline(sc, s, 60.0, (14, 26), 0.32, gap=9.0)


def industry(sc: Scene, v: int) -> None:
    """MIDC estate: steel sheds, tanks, a pipe rack, stacks with red lights."""
    _line(sc, v)
    for s in (-1, 1):
        P.boundary_wall(sc, s, ads=False)
        P.ground(sc, "m_asphalt", s * 11.3, s * 80.0, G, 3.0)
        if (v == 0) == (s > 0):
            P.shed(sc, s, 19.0, 18.0, 8.0, teeth=0, lit=0.35)
            P.street_lamp(sc, s, 17.0, 0.0, 8.0, SODIUM, 900.0)
        else:
            for i, y in enumerate((-7.0, 5.0)):
                cyl(sc.k.bm("m_dish"), 4.6, 9.0 + i * 2, (s * 24.0, y, G + 4.5 + i), segs=22)
                for z in (3.0, 6.0, 9.0):
                    cyl(sc.k.bm("m_mast"), 4.66, 0.12, (s * 24.0, y, G + z), segs=22)
            for z in (4.6, 5.1, 5.6):
                tube(sc.k.bm("m_dish"), [(s * 15.0, -HALF, G + z), (s * 15.0, HALF, G + z)], 0.16, 8, caps=False)
            for y in (-9.0, -3.0, 3.0, 9.0):
                box(sc.k.bm("m_mast"), (s * 15.0 - 0.5, y - 0.12, G), (s * 15.0 - 0.3, y + 0.12, G + 5.8))
                box(sc.k.bm("m_mast"), (s * 15.0 + 0.3, y - 0.12, G), (s * 15.0 + 0.5, y + 0.12, G + 5.8))
            P.street_lamp(sc, s, 18.0, -1.0, 9.0, TUBE, 900.0)
            P.chimney(sc, s * 42.0, 0.0, 48.0)
        P.weeds(sc, s * 11.5, s * 13.5, 5)
    P.pylon(sc, 48.0, -4.0, 30.0)


def freight(sc: Scene, v: int) -> None:
    """Goods yard: rakes standing on five more roads under high masts."""
    _line(sc, v)
    for s in (-1, 1):
        P.ground(sc, "m_ballast", s * 11.0, s * 33.0, G + 0.02, 3.0)
        for x in (13.4, 18.0, 22.6, 27.2):
            P.track(sc, s * x)
        rake = 13.4 if (v == 0) == (s > 0) else 18.0
        P.wagons(sc, s * rake, "open" if s > 0 else "tank")
        if v == 1:
            P.wagons(sc, s * 27.2, "open")
        P.ground(sc, "m_mud", s * 33.0, s * 85.0, G - 0.03, 6.0)
        P.boundary_wall(sc, s, x=32.0, ads=False)
        P.skyline(sc, s, 55.0, (5, 12), 0.32, kind="flat")
    x = -24.9 if v == 0 else 24.9
    tube(sc.k.bm("m_mast"), [(x, 0.0, G), (x, 0.0, G + 22.0)], 0.20, 8)
    for i in range(4):
        box(sc.k.bm("m_sodium"), (x - 1.6 + i * 0.9, -0.3, G + 21.6), (x - 1.0 + i * 0.9, 0.3, G + 22.0))
    sc.lamp((x, 0.0, G + 21.2), SODIUM, 6000.0, 5.0, 1.2)
    P.signal(sc, 7.4, 3.0, v == 1)


def building_site(sc: Scene, v: int) -> None:
    """Half-built towers in bamboo and net."""
    _line(sc, v)
    for s in (-1, 1):
        P.boundary_wall(sc, s, h=2.6, ads=False)
        P.ground(sc, "m_mud", s * 11.2, s * 80.0, G, 3.0, 0.15)
        if (v == 0) == (s > 0):
            P.skeleton(sc, s, 17.0, 12.0, -9.5, 3.5, 9)
            for i in range(4):
                box(sc.k.bm("m_brick"), (min(s * 13.0, s * 14.4), 5.0 + i * 1.7, G), (max(s * 13.0, s * 14.4), 6.3 + i * 1.7, G + 0.9))
        else:
            P.skeleton(sc, s, 20.0, 11.0, -2.0, 10.0, 14)
            P.shanties(sc, s, 12.2, lit=0.35)
        P.weeds(sc, s * 11.5, s * 15.0, 6, tall=1.0)
        P.skyline(sc, s, 58.0, (12, 24), 0.30, gap=6.0)
    P.street_lamp(sc, 1, 15.0, 6.0, 7.0, TUBE, 520.0)


def ghats(sc: Scene, v: int) -> None:
    """Rock cutting on one side, the valley and one far village on the other. Almost no light."""
    P.tracks(sc)
    P.wires(sc)
    if v == 0:
        P.portal(sc)
    P.ground(sc, "m_mud", 8.4, 12.0, G, 2.0)
    P.ground(sc, "m_mud", -8.4, -14.0, G, 2.0)
    P.cutting(sc, 1, 11.6, 9.0, 30.0, 31 + v)
    P.cutting(sc, -1, 24.0, 3.0, 60.0, 41 + v, "m_field")
    P.ground(sc, "m_field", -14.0, -24.5, G - 0.05, 2.0, 0.25)
    for _ in range(7):
        s = 1 if sc.rng.random() < 0.6 else -1
        x = sc.rng.uniform(15.5, 30.0) if s > 0 else sc.rng.uniform(15.0, 40.0)
        z = G + (9.0 + (x - 14.0) * 0.32 if s > 0 else 0.0 if x < 24 else 3.0 + (x - 25.0) * 0.32)
        P.tree(sc, s * x, sc.rng.uniform(-10.0, 10.0), sc.rng.uniform(7.0, 12.0), sc.rng.choice(("broad", "fine")), z)
    for _ in range(6):
        P.card(sc, "creeper", (11.4, sc.rng.uniform(-11, 11), G + 5.6), 3.2, 3.2, 0.0, facing_x=True)
    P.weeds(sc, -12.0, -8.8, 14, tall=1.1)
    P.weeds(sc, 8.8, 11.4, 8, tall=0.9)
    P.weeds(sc, -23.0, -13.0, 16, tall=1.8, kinds=("bush", "banana", "grass"))
    if v == 1:
        P.street_lamp(sc, 1, 11.2, -4.0, 5.5, SODIUM, 160.0)


def hills(sc: Scene, v: int) -> None:
    """The deep cutting before the tunnels: dressed stone, drains, sodium lamps on brackets."""
    P.tracks(sc)
    P.wires(sc)
    if v == 0:
        P.portal(sc)
    for s in (-1, 1):
        P.ground(sc, "m_mud", s * 8.4, s * 11.6, G, 2.0)
        a, b = sorted((s * 11.4, s * 12.2))
        box(sc.k.bm("m_brick"), (a, -HALF, G - 0.1), (b, HALF, G + 5.5))
        for i in range(8):
            box(sc.k.bm("m_concrete"), (a - 0.12, -HALF + i * 3.0 - 0.3, G - 0.1), (b + 0.12, -HALF + i * 3.0 + 0.3, G + 5.8))
        P.cutting(sc, s, 12.2, 15.0, 30.0, 51 + v + (7 if s > 0 else 0))
        for _ in range(4):
            P.card(sc, "creeper", (s * 11.2, sc.rng.uniform(-10, 10), G + 3.6), 2.6, 2.4, 0.0 if s < 0 else math.pi, facing_x=True)
        for _ in range(3):
            x = sc.rng.uniform(18.0, 34.0)
            P.tree(sc, s * x, sc.rng.uniform(-10, 10), sc.rng.uniform(7, 11), "broad", G + 15.0 + (x - 16.4) * 0.3)
        P.weeds(sc, s * 8.8, s * 11.0, 6)
    P.street_lamp(sc, 1 if v else -1, 11.1, 0.0, 5.2, SODIUM, 380.0)


def rural(sc: Scene, v: int) -> None:
    """Paddy, coconut palms, a farmhouse bulb, the high-tension line to the city."""
    P.tracks(sc, xs=(-5.0, 0.0, 5.0))
    P.wires(sc)
    if v == 0:
        P.portal(sc)
    for s in (-1, 1):
        P.ground(sc, "m_field", s * 8.4, s * 90.0, G, 3.0, 0.14)
        P.weeds(sc, s * 8.8, s * 14.0, 22, tall=1.1)
        for _ in range(3):
            P.palm(sc, s * sc.rng.uniform(16.0, 34.0), sc.rng.uniform(-10, 10), sc.rng.uniform(8, 12))
        for _ in range(3):
            P.tree(sc, s * sc.rng.uniform(26.0, 60.0), sc.rng.uniform(-10, 10), sc.rng.uniform(7, 11), sc.rng.choice(("broad", "fine")))
    s = 1 if v == 0 else -1
    P.facade(sc, (s * 21.0, 5.0 if s > 0 else -1.0), (-s, 0), 6.0, G, 1, "shanty", 0.9)
    box(sc.k.bm("m_roof"), (min(s * 20.4, s * 27.0), -1.4, G + 2.9), (max(s * 20.4, s * 27.0), 5.4, G + 3.0))
    box(sc.k.bm("m_brick"), (min(s * 21.1, s * 26.6), -1.0, G), (max(s * 21.1, s * 26.6), 5.0, G + 2.9))
    sc.lamp((s * 20.4, 2.0, G + 2.6), BULB, 120.0, 1.4)
    for i in range(3):
        P.card(sc, "banana", (s * 19.0, 6.0 + i * 1.1, G), 2.6, 2.6, i * 0.9)
    P.ground(sc, "m_water", -s * 18.0, -s * 34.0, G + 0.10, 4.0)
    P.pylon(sc, -s * 46.0, 0.0, 30.0)


def viaduct(sc: Scene, v: int) -> None:
    """The elevated lines: concrete parapets, roofs at eye level, headlamps and shops far below."""
    P.tracks(sc)
    P.wires(sc)
    low = G - 9.0
    for s in (-1, 1):
        a, b = sorted((s * 8.4, s * 10.9))
        box(sc.k.bm("m_concrete"), (a, -HALF, G - 1.6), (b, HALF, G))
        a, b = sorted((s * 10.9, s * 11.15))
        box(sc.k.bm("m_concrete"), (a, -HALF, G - 1.8), (b, HALF, G + 1.25))
        for i in range(8):
            box(sc.k.bm("m_concrete"), (a - 0.02, -HALF + i * 3.0, G - 1.8), (b + 0.02, -HALF + i * 3.0 + 0.08, G + 1.3))
        P.ground(sc, "m_asphalt", s * 11.0, s * 24.0, low, 2.0)
        P.ground(sc, "m_mud", s * 24.0, s * 80.0, low - 0.03, 6.0)
        P.street_lamp(sc, s, 23.0, -3.0 if s > 0 else 5.0, 7.5, SODIUM if s > 0 else TUBE, 800.0, low)
        P.building(sc, s, 26.0, 9.0, -11.6, -1.2, 5 + v, "flat_old", 0.4, low, shops=True)
        P.building(sc, s, 25.0, 9.0, 1.0, 11.6, 4, "chawl" if s > 0 else "flat", 0.5, low, shops=True)
        P.skyline(sc, s, 46.0, (14, 28), 0.32, z0=low)
        for y in (-8.0, 2.0):
            P.rickshaw(sc, s * 20.5, y, 0.0, low)


def heritage(sc: Scene, v: int) -> None:
    """The great terminus yard: stone arcades, turrets and a clock, more platforms alongside."""
    _line(sc, v)
    for s in (-1, 1):
        P.ground(sc, "m_ballast", s * 11.0, s * 22.0, G + 0.02, 3.0)
        for x in (13.4, 18.0):
            P.track(sc, s * x)
        P.ground(sc, "m_asphalt", s * 22.0, s * 70.0, G, 4.0)
        P.building(sc, s, 25.0, 14.0, -12.0, 12.0, 4, "mill", 0.55, storey=4.2, clutter=False)
        top = G + 4 * 4.2
        for y in (-12.0, 0.0):
            box(sc.k.bm("m_rock"), (s * 26.0 - 1.6, y - 1.6, G), (s * 26.0 + 1.6, y + 1.6, top + 4.0))
            cyl(sc.k.bm("m_mast"), 1.9, 6.5, (s * 26.0, y, top + 7.2), segs=8, r_top=0.02)
        P.street_lamp(sc, s, 22.6, 5.0, 6.5, SODIUM, 700.0)
        P.skyline(sc, s, 55.0, (8, 16), 0.32)
    if v == 0:
        box(sc.k.bm("m_rock"), (30.0, -3.0, G), (36.0, 3.0, top + 15.0))
        cyl(sc.k.bm("m_bulb"), 1.3, 0.12, (29.95, 0.0, top + 12.0), "X", 24)
        cyl(sc.k.bm("m_mast"), 4.2, 9.0, (33.0, 0.0, top + 19.4), segs=8, r_top=0.05)


KITS = {"city": (city, 3, True), "harbour": (harbour, 2, True), "sea": (sea, 2, False), "creek": (creek, 2, True), "marsh": (marsh, 2, True), "mills": (mills, 2, True),
        "navi": (navi, 2, True), "industry": (industry, 2, True), "freight": (freight, 2, True), "site": (building_site, 2, True), "ghats": (ghats, 2, False),
        "hills": (hills, 2, True), "rural": (rural, 2, True), "viaduct": (viaduct, 2, True), "heritage": (heritage, 2, True)}


# --- light into vertices ---------------------------------------------------------------------------

def bake(objs: list[bpy.types.Object], sc: Scene) -> None:
    scene = bpy.context.scene
    rig = get_or_create_collection("_bake_lights")
    for at, colour, watts, size in sc.lamps:
        d = bpy.data.lights.new("lamp", "POINT")
        d.color, d.energy, d.shadow_soft_size = colour, watts, size
        o = bpy.data.objects.new("lamp", d)
        o.location = at
        rig.objects.link(o)
    _enable_gpu_cycles(scene)
    scene.cycles.samples, scene.cycles.use_denoising, scene.cycles.max_bounces, scene.cycles.diffuse_bounces = SAMPLES, False, 4, 3
    scene.cycles.sample_clamp_indirect = 4.0
    for m in bpy.data.materials:
        n = m.node_tree.nodes.get("Principled BSDF") if m.node_tree else None
        if n is not None and n.inputs["Metallic"].is_linked:
            m.node_tree.links.remove(n.inputs["Metallic"].links[0])
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        a = o.data.color_attributes.new("Light", "FLOAT_COLOR", "CORNER")
        o.data.color_attributes.active_color = a
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bk = scene.render.bake
    bk.use_pass_direct, bk.use_pass_indirect, bk.use_pass_color, bk.target = True, True, False, "VERTEX_COLORS"
    bpy.ops.object.bake(type="DIFFUSE")


def encode(o: bpy.types.Object) -> None:
    """sqrt-packs the light; plain paints are multiplied in, lamps store their own glow."""
    name = o.data.materials[0].name
    spec = SPECS[name]
    a = o.data.color_attributes.get("Light") or o.data.color_attributes.new("Light", "FLOAT_COLOR", "CORNER")
    n = len(a.data) * 4
    buf = np.empty(n, dtype=np.float32)
    a.data.foreach_get("color", buf)
    c = buf.reshape(-1, 4)
    glow = "emission" in spec and not spec.get("emission_map") and not spec.get("emission_tex")
    if glow:
        c[:, :3] = np.array(spec["emission"]) * spec.get("emission_energy", 1.0) * 0.5
    elif "color" in spec and not spec.get("water"):
        c[:, :3] *= np.array(spec["color"])[None] * 4.0            # ×4: dark paints keep their steps
    c[:, :3] = np.sqrt(np.clip(c[:, :3], 0.0, LIGHT_RANGE) / LIGHT_RANGE)
    c[:, 3] = 1.0
    a.data.foreach_set("color", buf)
    o.data.color_attributes.active_color = a
    kind = "m_scn_glow" if glow else ("m_scn_plain" if "color" in spec and not spec.get("water") else name)
    if kind != name:
        o.data.materials[0] = mat(kind)


def join(objs: list[bpy.types.Object]) -> list[bpy.types.Object]:
    by: dict[str, list[bpy.types.Object]] = {}
    for o in objs:
        by.setdefault(o.data.materials[0].name, []).append(o)
    out = []
    for name, group in by.items():
        bpy.ops.object.select_all(action="DESELECT")
        for o in group:
            o.select_set(True)
        bpy.context.view_layer.objects.active = group[0]
        if len(group) > 1:
            bpy.ops.object.join()
        group[0].name = f"Scn_{name}"
        out.append(group[0])
    return out


def build(kit: str, v: int, previews: Path | None) -> dict:
    fn = KITS[kit][0]
    scene = reset_scene(f"LastFast_{kit}_{v}")
    set_world_night(scene, (0.034, 0.030, 0.028), 1.0)
    for n in ("m_scn_glow", "m_scn_plain"):
        SPECS.setdefault(n, {"color": [1.0, 1.0, 1.0], "rough": 0.6})
    name = f"scn_{kit}_{'abc'[v]}"
    col = get_or_create_collection(name)
    k = Kit("S", col, sheets_face="in", eye_z=60.0)
    sc = Scene(k, col, sum(map(ord, kit)) * 31 + v)
    fn(sc, v)
    parts = k.build()
    lit = [o for m, o in parts.items() if not ("emission" in SPECS[m] and not SPECS[m].get("emission_map"))]
    bake(lit, sc)
    if previews is not None:
        scene.cycles.samples, scene.cycles.use_denoising = 24, True
        cams = get_or_create_collection("_cams")
        render_preview(scene, add_camera("c", cams, (0.0, -11.0, 1.6), (13.0, 4.0, 1.2), 18.0), previews / f"{name}.png", 640, 360, 24)
    for o in parts.values():
        encode(o)
    join(list(parts.values()))
    return export_slim(col, f"scn/{name}.glb", colours=True)


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    pdir = Path(argv[argv.index("--previews") + 1]) if "--previews" in argv else None
    want = [a for a in argv if a.split(":")[0] in KITS] or list(KITS)
    for w in want:
        kit, _, one = w.partition(":")
        for v in ([int(one)] if one else range(KITS[kit][1])):
            print("[build_scenery]", build(kit, v, pdir))
