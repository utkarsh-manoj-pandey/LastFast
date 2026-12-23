"""The intro film of LAST FAST (README §2, scenes 1–5): ten shots through the player's own eyes.

    blender -b -P tools/blender/build_film.py -- [--shots desk,street] [--stills] [--scale 50]
                                                 [--frames DIR] [--every N] [--save]

Everything on screen is the game's own station, train, land and people (film_kit.py). Frames go to
source_assets/video/film/<shot>/; tools/build_film_cut.py joins them, plays the score, mixes the sound and writes
assets/video/intro_cinematic.ogv. Story text is not burned in: the game lays it over the picture
(data/lore/prologue.json → video_cues), so it stays translatable and names the player's own stations.
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy
from mathutils import Matrix, Vector

import film_kit as K
import scenery_parts as P
from film_kit import BULB, SODIUM, TUBE, camera, drops, fog, key, light, person, place, scene
from lf_common import BLEND_DIR, ROOT, reset_scene
from lf_geo import ball, box, cyl, extrude_profile, tube
from lf_mats import Kit, mat

FRAMES = ROOT / "source_assets/video/film"
TRACK = 4.25
PITCH = 21.75                   # coach to coach
LAYOUT = json.loads((ROOT / "data/coach_layout.json").read_text())
SEATED = ("chr_pax_clerk", "chr_pax_nurse", "chr_pax_grandfather", "chr_pax_manager", "chr_pax_student", "chr_pax_cook")

# name, frames. Order is the cut (tools/build_film_cut.py reads this list).
SHOTS: list[tuple[str, int]] = [
    ("desk", 168),
    ("street", 192),
    ("ticket", 84),
    ("missed", 156),
    ("chai", 156),
    ("rain", 192),
    ("board", 84),
    ("arrival", 252),
    ("stove", 84),
    ("door", 204),
]


# --- shared sets ----------------------------------------------------------------------------------

def platform(frames: int, name: str, rain: bool = True, haze: float = 0.010, kit: str = "city", exposure: float = -0.55) -> bpy.types.Scene:
    """The station at night with its tubes lighting people and air (the building carries baked light)."""
    sc = scene(name, frames, exposure=exposure)
    K.station()
    K.scenery(kit, -3, 5)
    for i in range(12):
        y = -30.0 + i * 5.2
        light("AREA", (-0.35, y, 3.10), 42.0, TUBE, 0.7, to=(-0.35, y, 0.0), reach=14.0, volume=1.6)
    for y in (-33.0, 33.0):
        light("POINT", (0.83, y, 4.9), 240.0, SODIUM, 0.2, volume=2.0)
    fog(haze, (-6.0, -60.0, -1.7), (22.0, 95.0, 8.0))
    if rain:
        drops((2.3, 7.5, -30.0, 40.0), (-1.7, 7.0), 5200, [(0, 9.0), (frames, 9.0)])
    return sc


def rake(coaches: int, yaw: float, front: bool, people: bool = True, seed: int = 4) -> bpy.types.Object:
    """A train on an empty: origin at the centre of the leading coach, cab in front."""
    root = K.link(bpy.data.objects.new("Rake", None))
    root.location, root.rotation_euler = (TRACK, 0.0, 0.0), (0.0, 0.0, math.radians(yaw))
    cab = K.model("train/trn_cab_front.glb", drop=("Cab_m_taillight",) if front else ("Cab_m_headlight",))
    place(cab, (0.0, 10.3, 0.0), 0.0, root)
    r = random.Random(seed)
    for c in range(coaches):
        y = -PITCH * c
        place(K.model("train/trn_coach_exterior.glb"), (0.0, y, 0.0), 0.0, root)
        place(K.model("train/trn_coach_interior.glb", "coach", gain=0.62), (0.0, y, 0.0), 0.0, root)
        if people:
            for s in r.sample(LAYOUT["seats"], 24):
                x, z, gy = s["p"][0], s["p"][1], -s["p"][2]
                place(K.frozen(r.choice(SEATED), "sit", 0.3), (x, y + gy, z), math.degrees(s["yaw"]), root)
        for ly in (-7.0, 0.0, 7.0):                               # light that falls out of the doors
            o = light("AREA", (0.0, 0.0, 0.0), 60.0, TUBE, 1.6, reach=11.0, volume=1.4)
            o.parent, o.location, o.data.use_shadow = root, (0.0, y + ly, 2.2), False
    return root


def heads(root: bpy.types.Object, watts: float) -> None:
    """Beams in the wet air. They fade before the cab passes the lens: up close the haze would hang behind the lamps."""
    for x in (-1.12, 1.12):                                                          # between the two lenses of each side
        o = light("SPOT", (0.0, 0.0, 0.0), watts, (1.0, 0.95, 0.86), 0.06, angle=46.0, volume=2.6)
        o.parent, o.location, o.rotation_euler = root, (x, 12.44, 0.40), (math.radians(86.0), 0.0, 0.0)
        key(o.data, "energy", [(1, watts), (80, watts * 0.5), (106, watts * 0.08), (118, 0.0)])


def led(at, face: str, texts: list[tuple[int, int, str]], size: float = 0.20) -> None:
    """Indicator text, shown between two frames each."""
    m = bpy.data.materials.get("film_led") or K.glow_mat("film_led", (1.0, 0.22, 0.01), 3.2)
    for f0, f1, body in texts:
        o = K.text(body, at, size, m, face)
        for f, off in ((0, True), (f0, False), (f1, True)):
            o.hide_render = off
            o.keyframe_insert("hide_render", frame=f)
        for fc in K.curves(o):
            for p in fc.keyframe_points:
                p.interpolation = "CONSTANT"


# --- shots ------------------------------------------------------------------------------------------

def desk(n: int) -> None:
    """23:41 … 00:21. Overtime: a phone on a desk, rain on the glass, the city behind it."""
    scene("desk", n, (0.02, 0.018, 0.018))
    K.scenery("city", -2, 4, 16.0)
    for e in [o for o in bpy.context.scene.objects if o.instance_collection]:
        e.rotation_euler.z, e.location = math.radians(90.0), (e.location.y, 26.0, -9.0)
    k = Kit("Desk", bpy.context.scene.collection)
    box(k.bm("m_dado"), (-1.4, -0.2, -0.045), (1.4, 0.78, 0.0), 0.006)                       # desk top
    frame, glass = k.bm("m_grey"), k.bm("m_dark")
    for x in (-1.9, -0.62, 0.62, 1.9):
        box(frame, (x - 0.035, 0.98, -0.2), (x + 0.035, 1.05, 1.9), 0.004)
    for z in (-0.02, 1.15):
        box(frame, (-1.9, 0.98, z - 0.03), (1.9, 1.05, z + 0.03), 0.004)
    box(glass, (0.42, 0.30, 0.0), (0.62, 0.50, 0.012), 0.004)                                # monitor foot, back, screen
    box(glass, (0.49, 0.42, 0.0), (0.55, 0.46, 0.18))
    box(glass, (0.18, 0.39, 0.13), (0.86, 0.43, 0.54), 0.008)
    for r in range(4):                                                                       # keyboard
        for c in range(13):
            box(glass, (0.22 + c * 0.031, 0.08 + r * 0.031, 0.0), (0.248 + c * 0.031, 0.108 + r * 0.031, 0.014), 0.002)
    steel = k.bm("m_steel")
    cyl(steel, 0.030, 0.095, (-0.27, 0.20, 0.0475), segs=28, r_top=0.037)                    # cutting-chai glass gone cold
    paper = k.bm("m_paper")
    for i in range(6):
        box(paper, (-0.92 + i * 0.004, 0.22 - i * 0.003, i * 0.004), (-0.62 + i * 0.004, 0.62 - i * 0.003, 0.0035 + i * 0.004))
    for i, m in enumerate(("m_red", "m_dado", "m_signblue", "m_paper")):                     # files the phone leans on
        box(k.bm(m), (-0.20 + i * 0.012, 0.165 + i * 0.006, i * 0.030), (0.10 + i * 0.010, 0.40, 0.029 + i * 0.030), 0.002)
    k.build()
    phone_bits(n)
    light("AREA", (-0.9, -0.4, 1.9), 3.2, TUBE, 1.0, to=(0.0, 0.3, 0.0))
    light("AREA", (0.52, 0.36, 0.36), 0.9, (0.55, 0.72, 1.0), 0.4, to=(0.5, -0.4, 0.05))
    drops((-3.0, 3.0, 1.3, 6.0), (-1.0, 3.0), 2600, [(0, 7.0), (n, 7.0)], size=0.8)
    pane = bpy.data.objects.new("Pane", bpy.data.meshes.new("Pane"))                          # drops sitting on the window
    K.link(pane)
    v, f, r = [], [], random.Random(9)
    for _ in range(900):
        x, z, s = r.uniform(-1.8, 1.8), r.uniform(0.0, 1.8), r.uniform(0.0015, 0.006) ** 1.0
        i0 = len(v)
        v += [(x + math.cos(a * math.tau / 8) * s, 1.0, z + math.sin(a * math.tau / 8) * s * 1.25) for a in range(8)] + [(x, 1.0 - s * 0.6, z)]
        f += [(i0 + a, i0 + (a + 1) % 8, i0 + 8) for a in range(8)]
    pane.data.from_pydata(v, [], f)
    pane.data.polygons.foreach_set("use_smooth", [True] * len(f))
    pane.data.materials.append(K.water())
    camera([(1, (-0.26, -0.56, 0.17), (0.05, 0.12, 0.135)), (n, (-0.17, -0.30, 0.135), (0.02, 0.12, 0.112))], 33.0, 2.0, focus=[(1, 0.735), (n, 0.458)], shake=0.12)


def phone_bits(n: int) -> None:
    """The phone: a lock screen whose clock runs from 23:41 to 00:21, lighting up with each message.
    Aai writes the way she always does; the game lays the translation over the picture."""
    k = Kit("Phone", bpy.context.scene.collection)
    box(k.bm("m_dark"), (-0.036, -0.076, 0.0), (0.036, 0.076, 0.0080), 0.0035, 4)
    parts = k.build()
    white, soft = K.glow_mat("phone_white", (0.88, 0.93, 1.0), 1.9), K.glow_mat("phone_soft", (0.52, 0.60, 0.72), 1.1)
    card, green = K.glow_mat("phone_card", (0.060, 0.080, 0.125), 1.0), K.glow_mat("phone_green", (0.10, 0.62, 0.36), 1.3)
    red = K.glow_mat("phone_red", (1.0, 0.16, 0.08), 1.7)
    root = K.link(bpy.data.objects.new("Phone", None))
    root.location, root.rotation_euler = (-0.05, 0.12, 0.0735), (math.radians(66.0), 0.0, math.radians(-13.0))   # leaning on the files
    objs = list(parts.values())

    def slab(x0: float, y0: float, x1: float, y1: float, z: float, mt: bpy.types.Material, r: float = 0.0) -> bpy.types.Object:
        """A flat plate with round corners."""
        ring = [(cx + r * math.cos(t), cy + r * math.sin(t), z) for cx, cy, q in ((x1 - r, y1 - r, 0), (x0 + r, y1 - r, 1), (x0 + r, y0 + r, 2), (x1 - r, y0 + r, 3))
                for t in ([(q + j / 5.0) * math.pi / 2 for j in range(6)] if r > 0.0 else [q * math.pi / 2])]
        me = bpy.data.meshes.new("Slab")
        me.from_pydata(ring, [], [tuple(range(len(ring)))])
        me.materials.append(mt)
        objs.append(K.link(bpy.data.objects.new("Slab", me)))
        return objs[-1]

    def write(body: str, x: float, y: float, size: float, mt: bpy.types.Material, font: str = "NotoSans-Medium.ttf", left: bool = False) -> bpy.types.Object:
        t = K.text(body, (x, y, 0.0090), size, mt, "+z", font)
        t.data.align_x = "LEFT" if left else "CENTER"
        objs.append(t)
        return t

    def shown(o: bpy.types.Object, a: int, b: int) -> None:
        for f, off in ((-1, a > 0), (a, False), (b, True)):
            o.hide_render = off
            o.keyframe_insert("hide_render", frame=f)

    slab(-0.0335, -0.0735, 0.0335, 0.0735, 0.0083, wallpaper(), 0.0045)
    slab(-0.0035, 0.0668, 0.0035, 0.0688, 0.0085, bpy.data.materials["m_dark"], 0.0009)       # camera
    write("PUDHIL MOBILE", -0.0300, 0.0668, 0.0026, soft, left=True)
    write("9%", 0.0235, 0.0668, 0.0028, red)
    slab(0.0272, 0.0656, 0.0310, 0.0676, 0.0086, soft, 0.0004)
    slab(0.0274, 0.0658, 0.0280, 0.0674, 0.0088, red)
    for a, b, clock, day in ((0, 52, "23:41", "Thursday, 16 July"), (52, 90, "23:46", "Thursday, 16 July"), (90, 138, "23:48", "Thursday, 16 July"), (138, n + 9, "00:21", "Friday, 17 July")):
        shown(write(clock, 0.0, 0.0480, 0.0175, white), a, b)
        shown(write(day, 0.0, 0.0350, 0.0036, white), a, b)
    beats = (14, 52, 90)
    said = (("23:41", ("Jevlas ka?",)), ("23:46", ("Late ho raha hai.", "Last train mil jayegi na?")), ("23:48", ("Ghar pahunch ke message karna.",)))
    y = 0.0265
    for f0, (at, lines) in zip(beats, said):
        h = 0.0118 + 0.0044 * len(lines)
        things = [slab(-0.0312, y - h, 0.0312, y, 0.0086, card, 0.0028), slab(-0.0290, y - 0.0082, -0.0232, y - 0.0024, 0.0088, green, 0.00289)]
        things += [write("A", -0.0261, y - 0.0053, 0.0040, white, "NotoSans-Bold.ttf"), write("Aai", -0.0212, y - 0.0042, 0.0036, white, "NotoSans-Bold.ttf", True), write(at, 0.0262, y - 0.0042, 0.0026, soft)]
        things += [write(body, -0.0212, y - 0.0090 - 0.0044 * i, 0.0032, white, left=True) for i, body in enumerate(lines)]
        for o in things:
            shown(o, f0, n + 9)
        y -= h + 0.0020
    slab(-0.0110, -0.0708, 0.0110, -0.0702, 0.0086, white, 0.0003)
    for o in objs:
        for fc in K.curves(o):
            for p in fc.keyframe_points:
                p.interpolation = "CONSTANT"
        o.parent = root
    glow = light("AREA", (-0.06, 0.085, 0.085), 0.05, (0.75, 0.86, 1.0), 0.07, to=(-0.14, -0.4, 0.10))
    key(glow.data, "energy", [(1, 0.05)] + [q for f0 in beats for q in ((f0 - 1, 0.05), (f0 + 1, 0.55), (f0 + 26, 0.16))])


def wallpaper() -> bpy.types.Material:
    """Dusk over the sea: a gradient that lights the phone's glass."""
    m = K.glow_mat("phone_face", (0.0, 0.0, 0.0), 1.0)
    nt = m.node_tree
    tc, sep, ramp = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeSeparateXYZ"), nt.nodes.new("ShaderNodeValToRGB")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Y"], ramp.inputs[0])
    e = ramp.color_ramp.elements
    e[0].position, e[0].color = 0.0, (0.006, 0.010, 0.026, 1.0)
    e[1].position, e[1].color = 1.0, (0.016, 0.030, 0.085, 1.0)
    for at, c in ((0.24, (0.010, 0.018, 0.045, 1.0)), (0.262, (0.34, 0.115, 0.045, 1.0)), (0.36, (0.17, 0.060, 0.070, 1.0)), (0.58, (0.045, 0.038, 0.095, 1.0))):
        q = e.new(at)
        q.color = c
    nt.links.new(ramp.outputs[0], nt.nodes["Principled BSDF"].inputs["Emission Color"])
    return m


def street(n: int) -> None:
    """The road to the station. Behind you the lamps go out, one by one, and a dog follows."""
    scene("street", n, (0.011, 0.015, 0.024), 0.15)
    k = Kit("Street", bpy.context.scene.collection)
    s = P.Scene(k, bpy.context.scene.collection, 21)
    r = random.Random(3)
    for i in range(-3, 9):
        road = k.bm("m_asphalt")
        road.faces.new([road.verts.new((x, i * 12.0 + y, 0.0)) for x, y in ((-4.6, 0.0), (4.6, 0.0), (4.6, 12.0), (-4.6, 12.0))])
    for i in range(-3, 9):
        y0 = i * 12.0
        for side in (-1, 1):
            kind = ("chawl", "flat_old", "flat", "chawl")[(i * 3 + side) % 4]
            P.building(s, side, 6.4, 9.0, y0 + 0.2, y0 + 11.8, r.choice((3, 4, 4, 5)), kind, 0.20, z0=0.14, clutter=False)
            kerb = k.bm("m_concrete")
            box(kerb, (min(side * 4.6, side * 6.5), y0, 0.0), (max(side * 4.6, side * 6.5), y0 + 12.0, 0.14), 0.01)
            for j in range(4):                                                               # every shop is shut
                a = y0 + 0.4 + j * 2.9
                x = side * 6.36
                box(k.bm("m_shutter"), (min(x, x - side * 0.05), a, 0.2), (max(x, x - side * 0.05), a + 2.5, 2.55))
                box(k.bm(r.choice(("m_signblue", "m_red", "m_stallgreen", "m_signyellow"))), (min(x, x - side * 0.16), a - 0.05, 2.62), (max(x, x - side * 0.16), a + 2.6, 3.2), 0.01)
                if r.random() < 0.6:                                                          # a tin awning
                    v = [k.bm("m_roof").verts.new(p) for p in ((x, a - 0.1, 3.25), (x, a + 2.6, 3.25), (x - side * 1.1, a + 2.6, 2.85), (x - side * 1.1, a - 0.1, 2.85))]
                    k.bm("m_roof").faces.new(v)
    for x, y, yaw in ((-3.75, 13.2, 180.0), (-3.70, 16.6, 178.0), (3.7, 24.0, 2.0)):
        rickshaw(x, y, math.radians(yaw))
    lamps = []
    for i, y in enumerate((4.0, 16.0, 28.0, 40.0, 52.0, 64.0, 76.0)):
        side = 1 if i % 2 == 0 else -1
        st = k.bm("m_mast")
        tube(st, [(side * 4.9, y, 0.1), (side * 4.9, y, 6.2), (side * 4.3, y, 6.75), (side * 3.1, y, 6.9)], 0.055, 8)
        box(k.bm("m_grey"), (min(side * 2.5, side * 3.2), y - 0.13, 6.86), (max(side * 2.5, side * 3.2), y + 0.13, 6.98), 0.02)
        lamps.append((side * 2.85, y))
    k.build()
    K._puddles(bpy.data.materials["m_asphalt"].node_tree, bpy.data.materials["m_asphalt"].node_tree.nodes["Principled BSDF"])
    bpy.data.materials["m_asphalt"].node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 1.0
    for nd in bpy.data.materials["m_asphalt"].node_tree.nodes:
        if nd.type == "MAP_RANGE":
            nd.inputs[3].default_value = 0.20                                                # rain has been standing for hours
    off = (0, 158, 134, 112, 92, 72, 52)
    for i, (x, y) in enumerate(lamps):
        lens_m = K.glow_mat(f"lamp{i}", SODIUM, 26.0)
        me = bpy.data.meshes.new("Lens")
        me.from_pydata([(x - 0.24, y - 0.09, 6.855), (x + 0.24, y - 0.09, 6.855), (x + 0.24, y + 0.09, 6.855), (x - 0.24, y + 0.09, 6.855)], [], [(3, 2, 1, 0)])
        me.materials.append(lens_m)
        K.link(bpy.data.objects.new("Lens", me))
        l = light("SPOT", (x, y, 6.8), 1500.0 if i else 3400.0, SODIUM, 0.22, to=(x * 0.55, y, 0.0), angle=128.0, volume=1.5 if i else 0.6)
        if off[i]:
            f = off[i]
            pat = [(1, 1.0), (f - 9, 0.3), (f - 5, 1.1), (f, 0.0)]        # one stutter, then dark: easy on the eyes
            key(l.data, "energy", [(a, 1500.0 * b) for a, b in pat], "CONSTANT")
            es = lens_m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
            for a, b in pat:
                es.default_value = 26.0 * b
                es.keyframe_insert("default_value", frame=a)
            for fc in K.curves(lens_m.node_tree):
                for p in fc.keyframe_points:
                    p.interpolation = "CONSTANT"
    fog(0.0105, (-9.0, -30.0, 0.0), (9.0, 100.0, 14.0))
    tube_lamp = K.glow_mat("shop_tube", TUBE, 14.0)                                          # one shop left its tube on
    for x, y, z in ((-6.12, 9.4, 2.52), (6.12, 19.5, 2.52)):
        me = bpy.data.meshes.new("Tube")
        me.from_pydata([(x, y - 0.6, z), (x, y + 0.6, z), (x, y + 0.6, z + 0.04), (x, y - 0.6, z + 0.04)], [], [(0, 1, 2, 3)])
        me.materials.append(tube_lamp)
        K.link(bpy.data.objects.new("Tube", me))
        light("AREA", (x * 0.985, y, z), 34.0, TUBE, 1.1, to=(x * 0.80, y, 0.0), reach=9.0, volume=1.2)
    drops((-6.0, 6.0, -8.0, 40.0), (0.0, 8.5), 9000, [(0, 9.0), (n, 9.0)], keep_out=lambda x, y: abs(x + 0.25) < 1.5 and y < 3.6)
    light("SPOT", (0.6, -9.0, 4.2), 2600.0, TUBE, 0.5, to=(0.6, 6.0, 0.3), angle=44.0, volume=0.12)                          # the station's light on the road here
    dog = person("chr_dog", "walk", (-2.4, 12.4, 0.0), 180.0 + 23.8, speed=0.8)                         # out from behind the rickshaw, after you
    key(dog, "location", [(1, (-2.4, 12.4, 0.0)), (n, (1.0, 4.7, 0.0))], "LINEAR")      # 1.04 m/s: the paws hold the ground
    camera([(1, (-0.35, 2.0, 1.62), (0.2, 30.0, 1.9)), (n, (-0.15, -4.2, 1.50), (0.35, 14.0, 1.35))], 34.0, 2.8, focus=[(1, 10.6), (n, 8.9)], shake=1.2, step=0.022, interp="LINEAR")


def rickshaw(x: float, y: float, yaw: float) -> None:
    """A parked three-wheeler, seen from close by: rounded tub, rexine hood, three wheels, lamps."""
    k = Kit("Rickshaw", bpy.context.scene.collection)
    parts = {m: k.bm(m) for m in ("m_autoblack", "m_autoyellow", "m_dark", "m_paneglass", "m_steel", "m_red", "m_signyellow")}
    black, yellow, dark, pane, steel = (parts[m] for m in ("m_autoblack", "m_autoyellow", "m_dark", "m_paneglass", "m_steel"))
    box(black, (-0.63, -1.18, 0.34), (0.63, -0.28, 0.90), 0.09, 3)                            # engine and seat box
    box(black, (-0.60, -0.40, 0.30), (0.60, 0.62, 0.42), 0.03, 2)                             # floor
    box(black, (-0.50, 0.55, 0.34), (0.50, 0.98, 1.02), 0.15, 4)                              # cowl
    box(yellow, (-0.645, -0.98, 0.62), (0.645, -0.42, 0.80), 0.02, 2)                         # the yellow band
    box(dark, (-0.52, -0.80, 0.88), (0.52, -0.28, 1.00), 0.05, 2)                             # seat, back rest, driver's saddle
    box(dark, (-0.52, -0.92, 0.95), (0.52, -0.80, 1.38), 0.05, 2)
    box(dark, (-0.22, 0.02, 0.72), (0.22, 0.34, 0.84), 0.04, 2)
    hood = [(-1.17, 0.88), (-1.20, 1.20), (-1.17, 1.50), (-1.06, 1.66), (-0.85, 1.73), (-0.30, 1.765), (0.25, 1.755), (0.62, 1.70), (0.74, 1.64)]
    extrude_profile(yellow, hood, -0.64, 0.64, 0.03)
    for s in (-1, 1):                                                                         # hood sides behind the seat
        extrude_profile(yellow, [(-1.17, 1.26), (-0.86, 1.30), (-0.62, 1.42)], *sorted((s * 0.615, s * 0.64)), 0.78)
        tube(black, [(s * 0.50, 0.70, 0.98), (s * 0.55, 0.60, 1.35), (s * 0.58, 0.66, 1.66)], 0.020, 8)
        tube(black, [(s * 0.60, 0.05, 0.42), (s * 0.60, 0.00, 1.74)], 0.014, 6)
        tube(steel, [(s * 0.50, 0.74, 1.02), (s * 0.68, 0.80, 1.18)], 0.007, 6)              # mirrors
        box(dark, tuple(min(a, b) for a, b in zip((s * 0.66, 0.79, 1.15), (s * 0.77, 0.80, 1.24))), tuple(max(a, b) for a, b in zip((s * 0.66, 0.79, 1.15), (s * 0.77, 0.81, 1.24))), 0.01)
        cyl(dark, 0.20, 0.10, (s * 0.52, -0.74, 0.20), "X", 24)
        cyl(steel, 0.095, 0.104, (s * 0.52, -0.74, 0.20), "X", 18)
        box(parts["m_red"], (s * 0.50 - 0.045, -1.200, 0.60), (s * 0.50 + 0.045, -1.180, 0.70), 0.008)
    cyl(dark, 0.20, 0.09, (0.0, 0.90, 0.20), "X", 24)
    cyl(steel, 0.095, 0.094, (0.0, 0.90, 0.20), "X", 18)
    extrude_profile(black, [(0.90 + 0.25 * math.cos(a), 0.21 + 0.25 * math.sin(a)) for a in (0.1, 0.5, 0.9, 1.3, 1.7, 2.1, 2.5)], -0.09, 0.09, 0.012)
    pane.faces.new([pane.verts.new(p) for p in ((-0.48, 0.70, 1.00), (0.48, 0.70, 1.00), (0.54, 0.65, 1.64), (-0.54, 0.65, 1.64))])
    ball(steel, (0.0, 0.985, 0.76), (0.088, 0.045, 0.088), 20, 10)                            # headlamp
    ball(pane, (0.0, 1.005, 0.76), (0.074, 0.040, 0.074), 20, 10)
    box(parts["m_signyellow"], (-0.16, 0.982, 0.50), (0.16, 0.992, 0.58), 0.003)              # plate
    box(parts["m_signyellow"], (-0.18, -1.195, 0.46), (0.18, -1.185, 0.55), 0.003)
    box(dark, (-0.20, -1.215, 1.22), (0.20, -1.185, 1.42), 0.02)                              # little window at the back
    for o in k.build().values():
        o.matrix_world = Matrix.Translation((x, y, 0.0)) @ Matrix.Rotation(yaw, 4, "Z")


def ticket(n: int) -> None:
    """The window is shut. The machine still works."""
    platform(n, "ticket", rain=False, haze=0.004)
    face_x, y, z = -5.76, -17.5, 0.762                                                       # front of the machine, its slot
    light("POINT", (-5.55, y, 1.34), 5.0, (0.6, 0.8, 1.0), 0.15)
    light("AREA", (-4.9, y + 0.9, 1.7), 7.0, TUBE, 0.5, to=(face_x, y, 0.75), reach=4.0)
    lamp = light("SPOT", (face_x + 0.16, y, 0.98), 0.9, (0.55, 1.0, 0.62), 0.02, to=(face_x + 0.02, y, 0.72), angle=80.0, reach=1.2)
    key(lamp.data, "energy", [(1, 0.0), (36, 0.0), (37, 0.9)] + [q for f in range(42, n, 12) for q in ((f, 0.35), (f + 6, 0.9))], "CONSTANT")
    white, ink = flat_mat("decal_white", (0.72, 0.74, 0.74)), flat_mat("ticket_ink", (0.035, 0.03, 0.05))
    K.text("COLLECT TICKET HERE", (face_x + 0.0015, y, 0.872), 0.021, white, "+x", "NotoSans-Bold.ttf")
    K.text("▼", (face_x + 0.0015, y, 0.848), 0.020, white, "+x", "NotoSansMono-Bold.ttf")
    K.text("CARDS", (face_x + 0.0015, y + 0.19, 0.957), 0.012, white, "+x", "NotoSans-Medium.ttf")
    K.text("NOTES  10  20  50", (face_x + 0.0015, y - 0.175, 0.960), 0.012, white, "+x", "NotoSans-Medium.ttf")
    k = Kit("Sticker", bpy.context.scene.collection)
    box(k.bm("m_signyellow"), (face_x, y - 0.27, 0.555), (face_x + 0.0008, y - 0.13, 0.632))
    k.build()
    for i, (body, size) in enumerate((("COUNTER CLOSED", 0.0150), ("AFTER 23:30", 0.0150), ("USE MACHINE", 0.0120))):
        K.text(body, (face_x + 0.0015, y - 0.20, 0.617 - i * 0.022), size, ink, "+x", "NotoSans-Bold.ttf")
    # the ticket: thermal paper with a slight curl, printed
    slope, length, half = math.radians(9.5), 0.125, 0.041
    me = bpy.data.meshes.new("Ticket")
    rows = 10
    curl = lambda t: -math.sin(slope) * length * t + 0.011 * t * t
    me.from_pydata([(length * i / rows, s * half, curl(i / rows)) for i in range(rows + 1) for s in (-1, 1)], [], [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(rows)])
    me.polygons.foreach_set("use_smooth", [True] * rows)
    me.uv_layers.new(name="UVMap")
    me.materials.append(lf_paper())
    t = K.link(bpy.data.objects.new("Ticket", me))
    for at, size, body in ((0.092, 0.0098, "SECOND CLASS"), (0.078, 0.0066, "SINGLE  ·  ADULT 1"), (0.066, 0.0066, "VALID FOR ONE JOURNEY"), (0.054, 0.0066, "₹ 10.00"), (0.108, 0.0112, "|||||'||||''|||||'|||")):
        w = K.text(body, (0.0, 0.0, 0.0), size, ink, "+z", "NotoSansMono-Bold.ttf")
        w.parent = t
        w.matrix_basis = Matrix.Translation((length - at, 0.0, curl(1.0 - at / length) + 0.0006)) @ Matrix.Rotation(slope * 0.72, 4, "Y") @ Matrix.Rotation(math.pi / 2, 4, "Z")
    out = face_x + 0.012
    key(t, "location", [(1, (out - 0.13, y, z)), (40, (out - 0.13, y, z)), (45, (out - 0.095, y, z)), (51, (out - 0.062, y, z)), (57, (out - 0.030, y, z)), (62, (out - 0.004, y, z))], "LINEAR")
    camera([(1, (-4.62, -17.10, 1.52), (-5.84, -17.47, 1.32)), (34, (-4.66, -17.12, 1.46), (-5.84, -17.47, 1.22)), (60, (-5.10, -17.40, 1.13), (-5.72, y, 0.775)), (n, (-5.16, -17.42, 1.10), (-5.72, y, 0.765))], 32.0, 2.4, shake=0.5)


def flat_mat(name: str, colour: tuple[float, float, float]) -> bpy.types.Material:
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (*colour, 1.0), 0.6
    return m


def lf_paper() -> bpy.types.Material:
    m = flat_mat("ticket_paper", (0.80, 0.77, 0.68))
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = (0.80, 0.77, 0.68, 1.0), 0.03
    return m


def missed(n: int) -> None:
    """You run. The 00:34 is already leaving: red tail lamps in the rain."""
    platform(n, "missed", haze=0.012)
    r = rake(3, 0.0, True, seed=8)
    for o in list(r.children):                                                               # this end is its tail
        if o.instance_collection and o.instance_collection.name.startswith("trn_cab"):
            bpy.data.objects.remove(o)
    tail = place(K.model("train/trn_cab_front.glb", drop=("Cab_m_headlight",)), (0.0, -2 * PITCH - 10.3, 0.0), 180.0, r)
    for x in (-0.82, 0.82):
        o = light("POINT", (0.0, 0.0, 0.0), 46.0, (1.0, 0.05, 0.02), 0.07, volume=3.0)
        o.parent, o.location = r, (x, -2 * PITCH - 12.42, 0.40)
    y0 = 2 * PITCH + 13.0 - 15.0
    pos = [(f, (TRACK, y0 + 1.4 * (f / 24.0) + 0.62 * (f / 24.0) ** 2, 0.0)) for f in range(1, n + 4, 12)]
    key(r, "location", pos, "LINEAR")
    led((0.15, -10.63, 2.86), "-y", [(0, n + 9, "00:34  DEPARTED")], 0.17)
    camera([(1, (-0.6, -27.0, 1.60), (3.4, -6.0, 1.3)), (70, (0.55, -18.2, 1.60), (3.9, 4.0, 1.25)), (112, (0.95, -15.6, 1.60), (4.1, 20.0, 1.2)), (n, (1.0, -15.3, 1.58), (4.2, 34.0, 1.1))], 26.0, 3.2, focus=[(1, 14.0), (n, 26.0)], shake=1.5, step=0.03)


def chai(n: int) -> None:
    """An old man closing his stall. He does not look up."""
    platform(n, "chai", haze=0.006)
    chaiwala(n)
    stove(n)
    camera([(1, (-2.05, 4.35, 1.50), (-5.35, 6.05, 1.30)), (n, (-2.75, 4.70, 1.46), (-5.38, 6.10, 1.34))], 40.0, 2.0, shake=0.5)


def chaiwala(n: int) -> None:
    person("chr_chaiwala", "act", (-5.36, 5.95, 0.0), 90.0 + 180.0)
    light("POINT", (-5.0, 6.0, 2.24), 26.0, BULB, 0.06, reach=6.0)
    light("AREA", (-3.4, 4.6, 2.4), 16.0, TUBE, 0.8, to=(-5.3, 6.1, 1.4), reach=6.0)


def stove(n: int, body: float = 0.10) -> None:
    """The stall's own stove, lit: a ring of flame under the pan, tea on the boil, one glass poured."""
    x, y, z = -4.71, 6.42, 1.03
    ev = bpy.context.scene.eevee                                                              # steam is finer than fog
    ev.volumetric_end, ev.volumetric_samples, ev.volumetric_tile_size = 14.0, 96, "4"
    k = Kit("Stove", bpy.context.scene.collection)
    cyl(k.bm("m_snack"), 0.130, 0.006, (x, y, z + 0.1375), segs=28)
    gx, gy = x + 0.16, y - 0.46
    cyl(k.bm("m_cup"), 0.026, 0.085, (gx, gy, 0.9975), segs=24, r_top=0.034)
    cyl(k.bm("m_snack"), 0.030, 0.004, (gx, gy, 1.036), segs=24)
    k.build()
    blue, tip = K.glow_mat("flame", (0.05, 0.16, 1.0), 2.6), K.glow_mat("flame_tip", (1.0, 0.34, 0.04), 1.3)
    for a in range(26):
        c, s = math.cos(a * math.tau / 26), math.sin(a * math.tau / 26)
        rr = random.Random(a)
        for mt, r0, h in ((blue, 0.0075, 0.026), (tip, 0.0035, 0.040)):
            bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=r0, depth=h, location=(x + c * 0.128, y + s * 0.128, z + h / 2))
            o = bpy.context.object
            o.data.materials.append(mt)
            key(o, "scale", [(f, (1.0, 1.0, rr.uniform(0.6, 1.25))) for f in range(1, n + 3, 3)], "LINEAR")
    g = light("POINT", (x + 0.05, y - 0.19, z + 0.03), 1.1, (0.85, 0.58, 0.62), 0.05, reach=3.0)
    rr = random.Random(2)
    key(g.data, "energy", [(f, rr.uniform(0.8, 1.4)) for f in range(1, n + 3, 3)], "LINEAR")
    K.steam((x, y, z + 0.13), 0.70, 0.17, 55.0, body)
    K.steam((gx, gy, 1.04), 0.26, 0.05, 45.0, body)


def rain(n: int) -> None:
    """The rain stops. All at once: every drop hangs where it was. Then they are gone."""
    platform(n, "rain", rain=False, haze=0.008)
    under = lambda x, y: x < 2.05
    drops((1.9, 6.6, -9.0, 26.0), (-1.7, 6.0), 7000, [(0, 8.5), (62, 8.5), (70, 0.0), (150, 0.0), (156, 3.0), (172, 11.0), (n, 14.0)], keep_out=under, size=1.35, veil=0.48)
    drops((2.03, 3.6, -4.0, 1.0), (0.8, 2.5), 900, [(0, 8.5), (62, 8.5), (70, 0.0), (150, 0.0), (156, 3.0), (172, 11.0), (n, 14.0)], keep_out=under, size=3.0, seed=11, sides=12, veil=0.28)
    light("AREA", (1.2, 4.0, 2.7), 60.0, TUBE, 1.2, to=(2.8, -1.0, 1.4), reach=12.0)
    light("POINT", (9.0, 16.0, 7.5), 700.0, (0.7, 0.85, 1.0), 1.0, volume=0.2)
    camera([(1, (1.35, -5.6, 1.60), (3.1, 6.0, 1.75)), (64, (1.50, -5.0, 1.60), (3.0, 6.0, 1.70)), (150, (1.86, -4.1, 1.62), (2.75, 4.0, 1.66)), (n, (1.90, -4.0, 1.62), (2.75, 4.0, 1.60))], 30.0, 1.7, focus=[(1, 9.0), (60, 7.0), (92, 1.35), (150, 1.25), (n, 9.0)], shake=0.5)


def board(n: int) -> None:
    """The indicator flickers. It is waiting for something that is not in any timetable."""
    platform(n, "board", rain=False, haze=0.005)
    led((0.15, 4.36, 2.86), "-y", [(0, 14, "00:34  DEPARTED"), (17, 20, "00:34  DEPARTED"), (22, 24, "--:--"), (28, 30, "00:00"), (33, 37, "--:--"), (42, 45, "00:00  S  ???"), (49, n + 9, "00:00  S  ???  13")], 0.17)
    camera([(1, (0.62, 1.15, 1.72), (0.20, 4.4, 2.80)), (n, (0.48, 1.85, 1.86), (0.17, 4.4, 2.83))], 38.0, 1.8, shake=0.4)


def arrival(n: int) -> None:
    """Wrong platform, wrong direction, no horn."""
    platform(n, "arrival", rain=False, haze=0.016)
    r = rake(3, 180.0, True, seed=13)
    heads(r, 5200.0)
    m = bpy.data.materials.get("film_led") or K.glow_mat("film_led", (1.0, 0.22, 0.01), 3.2)
    stop, y1, y0, end = 226, -13.0, 104.0, 0.0
    pts = []
    for f in range(1, n + 6, 5):                                                             # constant braking to a stand
        t = min(1.0, (f - 1) / (stop - 1))
        pts.append((f, (TRACK, y0 + (y1 - y0) * (1.0 - (1.0 - t) ** 1.9), 0.0)))
    key(r, "location", pts, "LINEAR")
    camera([(1, (1.55, -6.4, 0.62), (4.0, 30.0, 0.9)), (110, (1.45, -6.6, 0.70), (4.0, 26.0, 1.0)), (165, (1.10, -7.0, 0.95), (4.1, 2.0, 1.35)), (n, (0.55, -7.4, 1.25), (4.2, -5.6, 1.35))], 24.0, 2.8, focus=[(1, 26.0), (110, 18.0), (165, 6.0), (n, 3.8)], shake=0.6)


def stove_empty(n: int) -> None:
    """The chaiwala is gone. His stove is still lit."""
    platform(n, "stove", rain=False, haze=0.006)
    r = rake(2, 180.0, False)
    r.location = (TRACK, -4.0, 0.0)
    light("POINT", (-5.0, 6.0, 2.24), 26.0, BULB, 0.06, reach=6.0)
    stove(n, 0.45)
    camera([(1, (-5.50, 5.35, 1.44), (-4.66, 6.36, 1.12)), (n, (-5.40, 5.48, 1.37), (-4.64, 6.38, 1.12))], 36.0, 1.7, focus=[(1, 1.45), (n, 1.32)], shake=0.3)


def door(n: int) -> None:
    """Its doors, like all Mumbai locals, are open. Everyone inside looks up."""
    platform(n, "door", rain=False, haze=0.008)
    r = rake(2, 180.0, False, people=False)
    r.location = (TRACK, 0.0, 0.0)
    dark, back = 118, 141                          # the tubes stutter, die, and come back
    cast = iter(("chr_pax_nurse", "chr_pax_clerk", "chr_pax_grandfather", "chr_pax_student", "chr_pax_manager", "chr_pax_cook", "chr_pax_watchman"))
    # The seats seen through the middle door from the platform: coach space turned half round.
    near = sorted((s for s in LAYOUT["seats"] if 1.0 < abs(s["p"][2]) < 4.2), key=lambda s: (abs(s["p"][2]), abs(s["p"][0])))
    folk = []
    for i, s in enumerate([s for i, s in enumerate(near) if i % 5 in (0, 3)][:7]):
        folk.append(person(next(cast), "sit", (TRACK - s["p"][0], s["p"][2], s["p"][1]), math.degrees(s["yaw"]) + 180.0, start=0.13 * i))
    holds = [s for s in LAYOUT["standing"] if s["kind"] == "grip" and abs(s["p"][2]) < 2.6]
    for who, s in zip(("chr_pax_stand_elder", "chr_pax_stand_teacher"), holds):
        near_door = 0.31 if who.endswith("teacher") else 0.0                                 # one grip along: clear of the pole
        body = person(who, "stand_strap", (TRACK - s["p"][0], s["p"][2] + near_door, 0.0), math.degrees(s["yaw"]) + 180.0)
        if who.endswith("teacher"):
            folk.append(body)                                                                # the old man keeps his back to you
    strap = K.model("train/trn_grab_strap.glb")
    for x, z in LAYOUT["grips"]:
        if abs(z) < 5.5:
            place(strap, (TRACK - x, z, LAYOUT["rail_y"]))
    flick = [(1, 1.0), (dark, 0.3), (dark + 4, 0.85), (dark + 9, 0.0), (back, 1.0)]
    K.dim("coach", flick)
    for y in (-3.0, 0.0, 3.0):
        o = light("AREA", (TRACK, y, 2.3), 30.0, TUBE, 1.2, to=(TRACK, y, 0.0), reach=7.0)
        key(o.data, "energy", [(f, 30.0 * v) for f, v in flick], "CONSTANT")
    for o in r.children:
        if o.type == "LIGHT":
            key(o.data, "energy", [(f, 60.0 * v) for f, v in flick], "CONSTANT")
    camera([(1, (-0.9, -2.3, 1.62), (4.2, 0.5, 1.45)), (120, (0.95, -1.35, 1.62), (4.4, 0.75, 1.40)), (n, (1.55, -1.0, 1.60), (4.5, 0.95, 1.36))], 27.0, 2.4, focus=[(1, 5.6), (120, 3.9), (n, 3.4)], shake=0.8, step=0.008)
    for who in folk:
        K.stare(who, bpy.context.scene.camera, dark + 9)


BUILD = {"desk": desk, "street": street, "ticket": ticket, "missed": missed, "chai": chai, "rain": rain, "board": board, "arrival": arrival, "stove": stove_empty, "door": door}


def main(argv: list[str]) -> None:
    def opt(name: str, default: str = "") -> str:
        return argv[argv.index(name) + 1] if name in argv else default

    names = [s for s in opt("--shots").split(",") if s] or [s for s, _ in SHOTS]
    out = Path(opt("--frames", str(FRAMES)))
    for shot, n in SHOTS:
        if shot not in names:
            continue
        reset_scene("Film")                        # one shot in memory at a time: 4 GB cards render this
        K._glb.clear()
        BUILD[shot](n)
        sc = bpy.context.scene
        sc.render.resolution_percentage = int(opt("--scale", "100"))
        if "--save" in argv:
            bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_DIR / f"film_{shot}.blend"), compress=True)
        want = [int(f) for f in opt("--at").split(",") if f] or ([n // 8, n // 2, n - n // 10] if "--stills" in argv else list(range(1, n + 1, int(opt("--every", "1")))))
        (out / shot).mkdir(parents=True, exist_ok=True)
        for f in want:
            path = out / shot / f"{f:04d}.png"
            if path.exists() and "--stills" not in argv and "--at" not in argv:
                continue                            # an interrupted render carries on where it stopped
            sc.frame_set(f)
            sc.render.filepath = str(path)
            bpy.ops.render.render(write_still=True, scene=sc.name)
        print(f"[build_film] {shot}: {len(want)} frames", flush=True)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
