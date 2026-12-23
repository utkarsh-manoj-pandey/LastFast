"""The picture behind each ending (README §8.1): five stills on the film's own sets and people.

    blender -b -P tools/blender/build_ending_art.py -- [--only ghar,carshed] [--scale 50] [--out DIR]

Writes source_assets/ui/endings/<name>.png (full quality) and assets/ui/endings/art_<ending id>.webp.
The left third of every picture stays dark and quiet: the game sets its text there.
"""
from __future__ import annotations

import math
import random
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy

import build_film as F
import film_kit as K
from film_kit import BULB, TUBE, camera, drops, fog, light, person, place, scene
from lf_common import ROOT, reset_scene

SRC = ROOT / "source_assets/ui/endings"
OUT = ROOT / "assets/ui/endings"
DAWN = (0.46, 0.62, 1.0)
SEATED = ("chr_pax_nurse", "chr_pax_clerk", "chr_pax_grandfather", "chr_pax_student", "chr_pax_manager", "chr_pax_cook", "chr_pax_uncle", "chr_pax_coder", "chr_pax_banker", "chr_pax_designer")
STANDING = ("chr_pax_stand_elder", "chr_pax_stand_teacher", "chr_pax_stand_clerk", "chr_pax_stand_student", "chr_pax_stand_driver")


def coach(suffix_gain: float, straps: bool = True) -> None:
    """The coach round the origin, seen from inside."""
    place(K.model("train/trn_coach_interior.glb", "coach", gain=suffix_gain))
    if straps:
        strap = K.model("train/trn_grab_strap.glb")
        for x, z in F.LAYOUT["grips"]:
            place(strap, (x, -z, F.LAYOUT["rail_y"]))


def seat(who: str, s: dict, clip: str = "sit", start: float = 0.3) -> bpy.types.Object:
    x, z, gy = s["p"][0], s["p"][1], -s["p"][2]
    return person(who, clip, (x, gy, z), math.degrees(s["yaw"]), start=start)


def relight(suffix: str, colour: tuple[float, float, float], grey: float = 0.0) -> None:
    """Changes the baked light of a whole set: its colour, and how much of the old colour is left."""
    for m in bpy.data.materials:
        if not m.name.endswith("." + suffix) or not m.use_nodes:
            continue
        nt = m.node_tree
        ec = nt.nodes["Principled BSDF"].inputs["Emission Color"]
        src = ec.links[0].from_socket if ec.is_linked else None
        if src is None:
            v = ec.default_value
            lum = 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]
            ec.default_value = (*[(c * (1.0 - grey) + lum * grey) * k for c, k in zip(v, colour)], 1.0)
            continue
        if grey > 0.0:
            bw, mix = nt.nodes.new("ShaderNodeRGBToBW"), nt.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.inputs["Factor"].default_value = grey
            nt.links.new(src, bw.inputs[0])
            nt.links.new(src, mix.inputs[6])
            nt.links.new(bw.outputs[0], mix.inputs[7])
            src = mix.outputs[2]
        nt.links.new(K._mul(nt, src, colour), ec)


def ghar() -> None:
    """Home. The dog waits at the foot of the stairs; up there it is almost morning."""
    F.platform(1, "ghar", rain=False, haze=0.011, exposure=-0.75)
    relight("station", (0.62, 0.66, 0.78))
    person("chr_dog", "sit", (-4.25, 12.05, 0.0), 212.0, start=0.2)
    light("AREA", (-4.4, 25.5, 8.6), 4200.0, DAWN, 2.2, to=(-4.4, 14.0, 1.4), reach=0.0, volume=2.6)
    light("AREA", (-4.8, 15.4, 3.4), 150.0, DAWN, 1.6, to=(-4.3, 12.2, 0.2), reach=9.0)
    light("AREA", (-2.4, 10.7, 1.5), 60.0, BULB, 0.6, to=(-4.25, 12.1, 0.4), reach=6.0)
    camera([(1, (-2.62, 9.75, 0.74), (-6.10, 13.75, 1.32))], 24.0, 2.4, focus=[(1, 2.9)], shake=0.0)


def carshed() -> None:
    """The yard at the end of the line: dark rakes side by side, one coach still lit."""
    scene("carshed", 1, (0.006, 0.008, 0.013), exposure=0.10)
    K.scenery("mills", -3, 6)
    relight("land_mills", (0.34, 0.42, 0.60), 0.5)
    for i, x in enumerate((4.9, 0.0)):                                 # the two tracks of the kit
        if i == 1:
            lit = F.rake(3, 0.0, True, people=False, seed=22)
            lit.location = (x, 26.0, 0.0)
            F.heads(lit, 420.0)
            continue
        for c in range(3):
            y = 24.0 - i * 9.0 - F.PITCH * c
            place(K.model("train/trn_coach_exterior.glb"), (x, y, 0.0))
            place(K.model("train/trn_coach_interior.glb", "coach~dark", gain=0.02), (x, y, 0.0))
        place(K.model("train/trn_cab_front.glb", drop=("Cab_m_headlight", "Cab_m_taillight")), (x, 34.3 - i * 9.0, 0.0))
    for m in bpy.data.materials:                                       # their tubes are off
        if m.name.endswith(".coach~dark") and m.use_nodes:
            es = m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
            es.default_value = min(es.default_value, 0.02)
    moon = light("AREA", (11.0, 52.0, 9.0), 1500.0, (0.55, 0.72, 1.0), 2.0, to=(3.5, 24.0, 0.0), volume=0.7)
    moon.data.specular_factor = 0.0                                    # or the windscreen mirrors the lamp
    light("POINT", (-8.6, 41.0, 6.6), 420.0, F.SODIUM, 0.2, volume=1.6)
    fog(0.013, (-20.0, -40.0, -1.7), (24.0, 70.0, 11.0))
    drops((-12.0, 9.0, 5.0, 60.0), (-1.7, 8.0), 5000, [(0, 9.0), (2, 9.0)], veil=0.4)
    camera([(1, (2.45, 47.5, -0.15), (2.95, 20.0, 1.0))], 26.0, 3.2, focus=[(1, 13.0)], shake=0.0)


def pass_holder() -> None:
    """Coach 13 has one more regular: you, asleep by the window. The others have already made room."""
    scene("pass_holder", 1, (0.010, 0.004, 0.004), exposure=0.05)
    K.scenery("harbour", -2, 3, 0.0)
    coach(0.20)
    relight("coach", (1.0, 0.085, 0.045), 0.55)
    relight("land_harbour", (0.10, 0.14, 0.24), 0.6)
    seats = sorted((s for s in F.LAYOUT["seats"] if s["p"][0] > 0.0 and 2.4 < abs(s["p"][2]) < 4.3 and s["p"][2] > 0.0), key=lambda s: (s["p"][2], s["p"][0]))
    you = max((s for s in seats if s["yaw"] > 1.0), key=lambda s: s["p"][0])
    seat("chr_sleeper", you, "doze", 0.35)
    across = [s for s in F.LAYOUT["seats"] if s["p"][0] < 0.0 and 1.0 < s["p"][2] < 4.3]
    folk = [seat(who, s, "sit", 0.1 * i) for i, (who, s) in enumerate(zip(SEATED, across[::3]))]
    for i, who in enumerate(STANDING[:3]):
        folk.append(person(who, "stand_strap", ((-0.30, 0.30, -0.28)[i], (-1.35, -0.55, 0.35)[i], 0.0), 180.0 + (12.0, -14.0, 8.0)[i], start=0.2 * i))
    for y in (-6.0, -2.9, 0.4):
        light("AREA", (0.0, y, 2.34), 17.0, (1.0, 0.12, 0.06), 1.1, to=(0.0, y, 0.0), reach=7.0)
    x, y = you["p"][0], -you["p"][2]
    light("AREA", (x + 0.05, y - 0.75, 1.62), 7.0, (0.62, 0.78, 1.0), 0.35, to=(x, y, 1.15), reach=2.2)      # the lamps going by
    fog(0.012, (-2.0, -11.0, 0.0), (2.0, 11.0, 2.5))
    cam = camera([(1, (-0.12, y - 1.75, 1.36), (x * 0.58, y + 0.3, 1.02))], 27.0, 2.0, focus=[(1, 2.15)], shake=0.0)
    for f in folk:
        K.stare(f, cam, 0, 0.8)


def first_local() -> None:
    """04:00. Blue light over the water, a coach full of living people, and none of them sees you."""
    scene("first_local", 1, (0.20, 0.34, 0.62), exposure=0.0)
    K.scenery("harbour", -3, 4, 0.0)
    coach(0.40)
    relight("land_harbour", (1.15, 1.95, 4.0), 0.85)
    r = random.Random(9)
    seats = [s for s in F.LAYOUT["seats"] if -5.4 < s["p"][2] < 2.6 and abs(s["p"][0]) > 0.5]
    for i, s in enumerate(r.sample(seats, 22)):
        place(K.frozen(SEATED[i % len(SEATED)], ("sit", "sit_look_window", "sit_talk", "sit_watch")[i % 4], 0.2 + 0.13 * (i % 5)), (s["p"][0], -s["p"][2], s["p"][1]), math.degrees(s["yaw"]))
    for i in range(9):
        place(K.frozen(STANDING[i % 5], "stand_strap", 0.17 * (i % 6)), (0.29 * (1 if i % 2 else -1), -1.2 + i * 1.02, 0.0), (180.0 if i % 3 else 20.0) + r.uniform(-25.0, 25.0))
    for side in (-1.0, 1.0):
        light("AREA", (side * 5.0, 3.0, 2.7), 620.0, (0.62, 0.76, 1.0), 5.0, to=(0.0, 1.5, 0.9), volume=2.0)
    fog(0.012, (-1.8, -10.0, 0.0), (1.8, 10.0, 2.5))
    camera([(1, (0.0, -4.4, 1.60), (0.62, 3.0, 1.38))], 25.0, 2.8, focus=[(1, 4.6)], shake=0.0)


def ghost_platform() -> None:
    """The doors closed without you. The tail lamps get smaller; the board still waits for its train."""
    F.platform(1, "ghost", haze=0.013)
    place(K.model("train/trn_cab_front.glb", drop=("Cab_m_headlight",)), (F.TRACK, 20.0, 0.0), 180.0)
    for x in (-0.82, 0.82):
        light("POINT", (F.TRACK + x, 17.86, 0.40), 60.0, (1.0, 0.05, 0.02), 0.07, volume=4.0)
    for c in range(3):
        y = 20.0 + 10.3 + F.PITCH * c
        place(K.model("train/trn_coach_exterior.glb"), (F.TRACK, y, 0.0))
        place(K.model("train/trn_coach_interior.glb", "coach", gain=0.55), (F.TRACK, y, 0.0))
    F.led((0.82, 4.36, 2.86), "-y", [(0, 9, "00:00  S  ???  13")], 0.17)
    camera([(1, (0.35, -1.15, 1.62), (0.15, 10.0, 1.86))], 27.0, 3.2, focus=[(1, 9.0)], shake=0.0)


ART = {"ghar": ghar, "carshed": carshed, "pass_holder": pass_holder, "first_local": first_local, "ghost_platform": ghost_platform}


def main(argv: list[str]) -> None:
    def opt(name: str, default: str = "") -> str:
        return argv[argv.index(name) + 1] if name in argv else default

    src = Path(opt("--out", str(SRC)))
    src.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    for name in [n for n in opt("--only").split(",") if n] or list(ART):
        reset_scene("Art")
        K._glb.clear()
        ART[name]()
        sc = bpy.context.scene
        sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
        sc.render.resolution_percentage = int(opt("--scale", "100"))
        sc.render.use_motion_blur = False
        sc.eevee.taa_render_samples = 96
        sc.frame_set(1)
        sc.render.filepath = str(src / f"{name}.png")
        bpy.ops.render.render(write_still=True, scene=sc.name)
        if "--out" not in argv:
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src / f"{name}.png"), "-quality", "90", str(OUT / f"art_ending_{name}.webp")], check=True)
        print(f"[build_ending_art] {name}", flush=True)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
