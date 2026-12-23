#!/usr/bin/env python3
"""Rebuilds every asset of LAST FAST from its scripts, in order. Run with the system Python:

    python3 tools/blender/build_all.py                     # everything (several hours)
    python3 tools/blender/build_all.py --list              # what there is
    python3 tools/blender/build_all.py --only coach,film   # just these steps
    python3 tools/blender/build_all.py --from station      # this step and all after it

Every step is a process of its own: Blender keeps data between scripts, and only one Blender may
render at a time (two of them fill a 4 GB graphics card and write grey pictures).
"""
from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PY = [sys.executable]
BLENDER = ["blender", "-b", "--factory-startup", "-P"]
GODOT_IMPORT = ["godot", "--headless", "--path", ".", "--import"]

# name, what it makes, command
STEPS: list[tuple[str, str, list[str]]] = [
    ("fetch_surfaces", "CC0 photo scans (cached, not committed)", [*PY, "tools/blender/fetch_surfaces.py"]),
    ("fetch_people", "CC0 MakeHuman data (cached, not committed)", [*PY, "tools/blender/fetch_makehuman.py"]),
    ("surfaces", "coach, station and land surfaces", [*PY, "tools/blender/build_surfaces.py"]),
    ("fabrics", "kurta, sari and shawl cloth", [*PY, "tools/blender/build_fabrics.py"]),
    ("clothes", "shirts, trousers, uniforms", [*PY, "tools/blender/build_clothes.py"]),
    ("newspaper", "the late-city paper", [*PY, "tools/blender/build_newspaper.py"]),
    ("posters", "coach notices and small ads", [*PY, "tools/blender/build_posters.py"]),
    ("signs", "station signs", [*PY, "tools/blender/build_station_signs.py"]),
    ("facades", "building fronts", [*BLENDER, "tools/blender/build_facades.py"]),
    ("foliage", "leaves", [*BLENDER, "tools/blender/build_foliage.py"]),
    ("coach", "coach, cab, gangway, fan, grip + baked light", [*BLENDER, "tools/blender/build_coach.py"]),
    ("station", "platform + baked light", [*BLENDER, "tools/blender/build_station.py"]),
    ("scenery", "twelve kinds of land beside the line", [*BLENDER, "tools/blender/build_scenery.py"]),
    ("props", "small props and lost things", [*BLENDER, "tools/blender/build_characters_props.py"]),
    ("people", "everybody on the train", [*BLENDER, "tools/blender/build_animated_characters.py"]),
    ("dog", "the station dog", [*BLENDER, "tools/blender/build_dog.py"]),
    ("sounds", "ambience and effects", [*PY, "tools/build_audio.py"]),
    ("score", "music", [*PY, "tools/build_score.py"]),
    ("voices", "station announcements (placeholder voice)", [*PY, "tools/build_announcements.py"]),
    ("film", "frames of the intro film", ["blender", "-b", "-P", "tools/blender/build_film.py"]),
    ("cut", "the finished intro film with sound", [*PY, "tools/build_film_cut.py"]),
    ("endings", "a picture for every ending", ["blender", "-b", "-P", "tools/blender/build_ending_art.py"]),
    ("import", "Godot import with the right texture settings", GODOT_IMPORT),
    ("texture_settings", "", [*PY, "tools/set_texture_imports.py"]),
    ("reimport", "", GODOT_IMPORT),
]


def main(argv: list[str]) -> int:
    names = [n for n, _, _ in STEPS]
    if "--list" in argv:
        for n, what, _ in STEPS:
            print(f"{n:17s} {what}")
        return 0
    want = names
    if "--only" in argv:
        want = argv[argv.index("--only") + 1].split(",")
    elif "--from" in argv:
        want = names[names.index(argv[argv.index("--from") + 1]):]
    unknown = [n for n in want if n not in names]
    if unknown:
        print("Unknown step:", ", ".join(unknown), "| see --list")
        return 2
    for n, _, cmd in STEPS:
        if n not in want:
            continue
        t0 = time.time()
        code = subprocess.run(cmd, cwd=ROOT, stdin=subprocess.DEVNULL).returncode
        print(f"[build_all] {n}: {'done' if code == 0 else f'FAILED ({code})'} in {time.time() - t0:.0f} s", flush=True)
        if code != 0:
            return code
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
