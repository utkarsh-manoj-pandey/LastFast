"""One-shot LAST FAST asset build. Run from the repo root:

    blender -b -P tools/blender/build_all.py -- [--only coach,station,biomes,chars,anim,master] [--previews DIR]

Order matters: `chars` writes static chr_*.glb + props, then `anim` overwrites the chr_*.glb files
with the rigged, animated versions. Textures come first from generate_photo_textures.py (plain
python3, run separately because it needs network on first use).
"""
from __future__ import annotations

import importlib
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

STEPS = (
    ("coach", "build_coach"),
    ("station", "build_station_kit"),
    ("biomes", "build_biomes_and_hero"),
    ("chars", "build_characters_props"),
    ("anim", "build_animated_characters"),
    ("master", "build_master"),
)


def _args() -> tuple[set[str], Path | None]:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    only: set[str] = set()
    previews = None
    i = 0
    while i < len(argv):
        if argv[i] == "--only":
            only = set(argv[i + 1].split(","))
            i += 2
        elif argv[i] == "--previews":
            previews = Path(argv[i + 1]).resolve()
            i += 2
        else:
            i += 1
    return only, previews


def main() -> None:
    only, previews = _args()
    report = {}
    for key, module_name in STEPS:
        if only and key not in only:
            continue
        t0 = time.time()
        mod = importlib.import_module(module_name)
        result = mod.main() if key == "anim" else mod.main(previews)
        report[key] = {"seconds": round(time.time() - t0, 1), "result": result}
        print(f"[build_all] {key} done in {report[key]['seconds']} s")
    print(json.dumps(report, indent=1, default=str)[:20000])


if __name__ == "__main__":
    main()
