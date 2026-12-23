"""Builds every person of LAST FAST: rigged, dressed, holding what they hold, animated
at 24 fps, one GLB each (specs §10.5, §10.8).

  blender -b --factory-startup -P tools/blender/build_animated_characters.py -- [group|name …]

Groups: seated_a, seated_b, standing, walkers. No argument builds everything (the dog: build_dog.py). Groups do not
depend on each other, so run them in separate processes to save time.
Needs the CC0 MakeHuman data (fetch_makehuman.py) and the cloth images (build_fabrics.py,
build_clothes.py, build_newspaper.py).
"""
from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bmesh
import bpy

import lf_anim as A
import lf_human as H
import lf_makehuman as M
from lf_clips import STRAP_AT, Actor
from lf_common import BLEND_DIR, MODELS_DIR, ROOT, get_or_create_collection, link_to_collection, reset_scene
from lf_garments import Cloth

FPS = 24

# Skins (CC0 MakeHuman); tints are linear multipliers towards the range of Mumbai skin tones.
_S = "skins/{0}_{1}/{0}_{2}_diffuse.png"
YM_L, MM_L, OM_L = ("skins/young_caucasian_male/young_lightskinned_male_diffuse.png", "skins/middleage_caucasian_male/middleage_lightskinned_male_diffuse.png",
                    "skins/old_caucasian_male/old_lightskinned_male_diffuse.png")
YM_D, MM_D, OM_D = ("skins/young_african_male/young_darkskinned_male_diffuse.png", "skins/middleage_african_male/middleage_darkskinned_male_diffuse.png",
                    "skins/old_african_male/old_darkskinned_male_diffuse.png")
YF_L, MF_L, OF_L = ("skins/young_caucasian_female/young_lightskinned_female_diffuse.png", "skins/middleage_caucasian_female/middleage_lightskinned_female_diffuse.png",
                    "skins/old_caucasian_female/old_lightskinned_female_diffuse.png")
WHEAT, BROWN, DUSK = (0.56, 0.385, 0.265), (0.45, 0.295, 0.20), (0.36, 0.23, 0.155)     # on light skins
DARK_UP, DARK_MID = (1.30, 1.10, 0.96), (1.10, 0.96, 0.86)                              # on dark skins
# Hair: the average colour wanted (linear).
BLACK, SALT, GREY = (0.013, 0.010, 0.009), (0.060, 0.056, 0.054), (0.26, 0.25, 0.24)

SHOES, SNEAKER, BOOT = "clothes/shoes04", "clothes/shoes05", "clothes/shoes03"


@dataclass
class Person:
    glb: str
    group: str
    look: M.Look
    role: str = "commuter"
    seated: bool = True
    item: str = ""                 # phone | newspaper | backpack | handbag | tiffin
    rest: tuple[str, ...] = ("sit",)
    extras: tuple[str, ...] = ()


def _b(male: float, age: float, weight: float = 0.5, height: float = 0.5, muscle: float = 0.5, mix=(0.35, 0.15, 0.5)) -> M.Body:
    return M.Body(male=male, age_years=age, weight=weight, height=height, muscle=muscle, african=mix[0], asian=mix[1], caucasian=mix[2])


def _suit(suit: str, style: str, shoes: str = SHOES, tuck: str = "") -> dict:
    return {"clothes": [f"clothes/{suit}", shoes], "cloth_tex": {f"clothes/{suit}": style}, "tuck": tuck}


def _kurta(fabric: str, legs: str, leg_kind: str, *extra: Cloth, hem: float = 0.0, sleeve: float = 1.5, ease: float = 0.16) -> dict:
    return {"clothes": [], "garments": [Cloth("kurta", fabric, sleeve=sleeve, hem=hem, ease=ease, budget=2200),
                                               Cloth(leg_kind, legs, ease=0.05 if leg_kind == "leggings" else 0.20, budget=900), *extra]}


def _sari(fabric: str, blouse: str) -> dict:
    return {"clothes": [], "garments": [Cloth("blouse", blouse, sleeve=0.62, ease=0.045, neck_drop=0.75, budget=900),
                                                    Cloth("skirt", fabric, ease=0.09, flare=0.24, budget=1500), Cloth("pallu", fabric, budget=1300)]}


STRAP_HANDS, PHONE_R, PHONE_L = ("relaxed", "grip"), ("relaxed", "phone"), ("phone", "grip")
NAP, EASY = ("doze",), ("sit", "sit_look_window")


def cast() -> list[Person]:
    L, P = M.Look, Person
    return [
        # --- seated -------------------------------------------------------------------------
        P("chr_pax_clerk", "seated_a", L(_b(1, 46, 0.62), MM_L, **_suit("male_casualsuit03", "office_white_check", tuck="belt"), hair="hair/short04", skin_tint=BROWN,
          hair_tint=SALT, gear=["glasses", "newspaper"], hands=("grip", "grip")), item="newspaper", rest=("sit_read",), extras=("sit_yawn", "sit_watch", "sit")),
        P("chr_pax_coder", "seated_a", L(_b(1, 26, 0.46, 0.56), YM_L, **_suit("male_casualsuit04", "tee_black", SNEAKER, tuck="plain"), hair="hair/short02", skin_tint=WHEAT,
          hair_tint=BLACK, gear=["phone", "headphones"], hands=PHONE_R), item="phone", rest=("sit_phone",), extras=("sit_yawn", "sit_look_window")),
        P("chr_pax_manager", "seated_a", L(_b(1, 39, 0.70, 0.52), MM_L, **_suit("male_casualsuit03", "office_blue", tuck="belt"), hair="hair/short04", skin_tint=WHEAT,
          hair_tint=BLACK, gear=["backpack"], lids=1.0), item="backpack", rest=NAP, extras=()),
        P("chr_pax_grandfather", "seated_a", L(_b(1, 74, 0.42, 0.40, 0.35), OM_L, **_kurta("kurta_white", "plain_white", "salwar", Cloth("stole", "gamcha", budget=900), hem=0.12, sleeve=1.8, ease=0.20),
          hair="hair/short04", skin_tint=BROWN, hair_tint=GREY, gear=["glasses"]), rest=EASY, extras=("sit_talk", "sit_yawn")),
        P("chr_pax_courier", "seated_a", L(_b(1, 29, 0.42, 0.50, 0.6), YM_D, **_suit("male_casualsuit02", "tee_orange", SNEAKER, tuck="plain"), hair="hair/short03", skin_tint=DARK_UP,
          hair_tint=BLACK, gear=[("phone", {"case": (0.25, 0.02, 0.02)})], hands=PHONE_R), item="phone", rest=("sit_call", "sit_phone"), extras=("sit_phone", "sit")),
        P("chr_pax_fitter", "seated_a", L(_b(1, 36, 0.45, 0.46, 0.65), MM_D, **_suit("male_casualsuit01", "denim_grey", BOOT), hair="hair/short03", skin_tint=DARK_MID,
          hair_tint=BLACK, lids=1.0), rest=NAP),
        P("chr_pax_uncle", "seated_a", L(_b(1, 57, 0.80, 0.45, 0.4), OM_L, **_suit("male_casualsuit03", "office_stripe", tuck="belt"), hair=None, skin_tint=BROWN,
          hair_tint=GREY, gear=["tiffin", "watch"]), item="tiffin", rest=("sit", "sit_talk"), extras=("sit_watch", "sit_yawn")),
        P("chr_pax_student", "seated_a", L(_b(1, 21, 0.36, 0.55, 0.42), YM_L, **_suit("male_casualsuit03", "shirt_green_check", SNEAKER, tuck="belt"), hair="hair/short02", skin_tint=BROWN,
          hair_tint=BLACK, gear=[("backpack", {"color": (0.12, 0.025, 0.02)}), "glasses"]), item="backpack", rest=("sit", "sit_look_window"), extras=("sit_yawn",)),
        P("chr_pax_nurse", "seated_b", L(_b(0, 34, 0.48), YF_L, **_kurta("kurta_teal", "plain_white", "leggings", Cloth("dupatta", "dupatta_white", budget=900), hem=0.0),
          hair="hair/braid01", eyebrows="eyebrows/eyebrow010", skin_tint=BROWN, hair_tint=BLACK, gear=[("handbag", {"color": (0.16, 0.05, 0.03)}), "watch"]),
          item="handbag", rest=EASY, extras=("sit_watch", "sit_yawn", "sit_talk")),
        P("chr_pax_grandmother", "seated_b", L(_b(0, 66, 0.66, 0.36), OF_L, **_sari("sari_green", "blouse_gold"), hair="hair/braid01", eyebrows="eyebrows/eyebrow010",
          skin_tint=BROWN, hair_tint=GREY, gear=[("handbag", {"cloth": True})]), item="handbag", rest=("sit", "sit_talk"), extras=("sit_yawn",)),
        P("chr_pax_designer", "seated_b", L(_b(0, 24, 0.42, 0.52), YF_L, **_suit("female_casualsuit01", "tee_f_rose", SNEAKER, tuck="plain"), hair="hair/long01", eyebrows="eyebrows/eyebrow010",
          skin_tint=WHEAT, hair_tint=BLACK, gear=[("phone", {"case": (0.30, 0.12, 0.16)})], hands=PHONE_R), item="phone", rest=("sit_phone",), extras=("sit_call", "sit_look_window")),
        P("chr_pax_banker", "seated_b", L(_b(0, 32, 0.50, 0.50), YF_L, **_kurta("kurta_navy", "plain_cream", "leggings", hem=0.12, sleeve=1.85), hair="hair/bob02", eyebrows="eyebrows/eyebrow010",
          skin_tint=BROWN, hair_tint=BLACK, gear=["handbag"], lids=1.0), item="handbag", rest=NAP),
        P("chr_pax_cook", "seated_b", L(_b(0, 45, 0.60, 0.42), MF_L, **_sari("sari_purple", "blouse_dark"), hair="hair/braid01", eyebrows="eyebrows/eyebrow010",
          skin_tint=DUSK, hair_tint=SALT, lids=1.0), rest=NAP),
        P("chr_pax_graduate", "seated_b", L(_b(0, 21, 0.38), YF_L, **_kurta("kurta_mustard", "plain_black", "leggings", hem=0.22, sleeve=1.4), hair="hair/ponytail01",
          eyebrows="eyebrows/eyebrow010", skin_tint=WHEAT, hair_tint=BLACK, gear=["phone", "glasses"], hands=PHONE_R), item="phone", rest=("sit_phone",), extras=("sit_yawn", "sit")),
        P("chr_pax_watchman", "seated_b", L(_b(1, 52, 0.55, 0.48), MM_D, **_suit("male_casualsuit03", "office_maroon", BOOT, tuck="belt"), hair="hair/short04", skin_tint=DARK_UP,
          hair_tint=SALT, gear=["watch"]), rest=("sit", "sit_talk"), extras=("sit_watch", "sit_yawn", "sit_look_window")),
        P("chr_pax_drifter", "seated_b", L(_b(1, 24, 0.38, 0.58, 0.5), YM_D, **_suit("male_casualsuit05", "jacket_brown"), hair="hair/afro01", skin_tint=DARK_UP,
          hair_tint=BLACK, lids=1.0), rest=NAP),
        # --- standing, one hand on a real grip -------------------------------------------------
        P("chr_pax_stand_clerk", "standing", L(_b(1, 31, 0.50, 0.52), YM_L, **_suit("male_casualsuit03", "office_yellow"), hair="hair/short04", skin_tint=BROWN,
          hair_tint=BLACK, hands=STRAP_HANDS), seated=False, rest=("stand_strap", "stand_strap_look")),
        P("chr_pax_stand_driver", "standing", L(_b(1, 42, 0.64, 0.50), MM_D, **_suit("male_casualsuit01", "denim_rust"), hair="hair/short04", skin_tint=DARK_UP,
          hair_tint=SALT, gear=[("phone", {"s": "l"})], hands=PHONE_L), seated=False, item="phone", rest=("stand_strap_phone",), extras=("stand_strap_look",)),
        P("chr_pax_stand_teacher", "standing", L(_b(0, 29, 0.46, 0.60), YF_L, **_kurta("kurta_maroon", "plain_cream", "leggings", Cloth("dupatta", "dupatta_pink", budget=900)), hair="hair/braid01",
          eyebrows="eyebrows/eyebrow010", skin_tint=BROWN, hair_tint=BLACK, hands=STRAP_HANDS), seated=False, rest=("stand_strap",), extras=("stand_strap_look",)),
        P("chr_pax_stand_student", "standing", L(_b(1, 20, 0.38, 0.56), YM_L, **_suit("male_casualsuit04", "tee_olive", SNEAKER), hair="hair/short02", skin_tint=WHEAT,
          hair_tint=BLACK, gear=[("phone", {"s": "l"}), "headphones"], hands=PHONE_L), seated=False, item="phone", rest=("stand_strap_phone", "stand_strap"), extras=("stand_strap_look",)),
        P("chr_pax_stand_elder", "standing", L(_b(1, 60, 0.52, 0.52), OM_L, **_kurta("kurta_grey", "plain_white", "salwar", hem=0.05, sleeve=1.85, ease=0.20), hair="hair/short04", skin_tint=DUSK,
          hair_tint=GREY, hands=STRAP_HANDS), seated=False, rest=("stand_strap",), extras=("stand_strap_look",)),
        # --- people with a part to play --------------------------------------------------------
        P("chr_constable", "walkers", L(_b(1, 44, 0.66, 0.60, 0.6), MM_L, **_suit("male_casualsuit01", "khaki_uniform"), hair="hair/short04", skin_tint=BROWN,
          hair_tint=BLACK, gear=["police_cap", "lathi"], hands=("flat", "grip")), role="constable", seated=False),
        P("chr_tc", "walkers", L(_b(1, 48, 0.62, 0.60), MM_L, ["clothes/male_elegantsuit01", SHOES], "hair/short04", skin_tint=BROWN,
          hair_tint=SALT, gear=["ticket_pad", "name_plate"], hands=("phone", "flat")), role="tc", seated=False),
        P("chr_tc_faceless", "walkers", L(_b(1, 48, 0.50, 0.74), MM_L, ["clothes/male_elegantsuit01", SHOES], "hair/short04", skin_tint=(0.42, 0.33, 0.28),
          hair_tint=BLACK, gear=["name_plate"], hands=("flat", "flat"), faceless=True), role="tc_faceless", seated=False),
        P("chr_darwaza_wala", "walkers", L(_b(1, 23, 0.40, 0.66, 0.62), YM_D, **_suit("male_casualsuit01", "denim_grey"), hair="hair/short03", skin_tint=DARK_MID,
          hair_tint=BLACK, hands=STRAP_HANDS), role="darwaza", seated=False),
        P("chr_sleeper", "walkers", L(_b(1, 30, 0.50), YM_L, **_suit("male_casualsuit03", "office_white_check", tuck="belt"), hair="hair/short02", skin_tint=(0.44, 0.35, 0.30),
          hair_tint=BLACK, faceless=True), role="sleeper", rest=NAP),
        P("chr_trackwalker", "walkers", L(_b(1, 56, 0.42, 0.5, 0.6), OM_D, ["clothes/male_worksuit01", BOOT], None, skin_tint=DARK_MID, hair_tint=GREY,
          cloth_tints={"clothes/male_worksuit01": (0.95, 0.42, 0.16)}, gear=["helmet", "lantern"], hands=("relaxed", "grip")), role="trackwalker", seated=False),
        P("chr_chaiwala", "walkers", L(_b(1, 62, 0.66, 0.34, 0.4), OM_L, **_kurta("plain_cream", "plain_white", "salwar", Cloth("stole", "gamcha", budget=900), hem=0.35, sleeve=1.1, ease=0.18),
          hair=None, skin_tint=BROWN, hair_tint=GREY, gear=["kettle"], hands=("grip", "grip")), role="chaiwala", seated=False),
    ]


def build_person(p: Person) -> dict:
    if not p.look.clothes:
        p.look.gear = p.look.gear + ["chappals"]
    col = get_or_create_collection(p.glb)
    name = "".join(w.capitalize() for w in p.glb.removeprefix("chr_").split("_"))
    meshes, pose, _tris = M.build_character(name, col, p.look, p.seated)
    arm = H.create_armature(f"Rig_{name}", col, pose)
    for m in meshes:
        H.bind(m, arm)
    actor = Actor(arm, pose, p.role, p.item)
    clips = actor.build()
    missing = [c for c in p.rest + p.extras if p.role == "commuter" and c not in clips]
    if missing:
        raise RuntimeError(f"{p.glb}: clips not built: {missing}")
    return _export_rigged_col(col, f"chr/{p.glb}.glb")


def write_commuters() -> Path:
    """data/commuters.json: who can be dealt into a coach, and what they do there."""
    rows = []
    for p in cast():
        if p.role != "commuter":
            continue
        r = {"id": p.glb.removeprefix("chr_pax_"), "glb": p.glb, "pose": "sit" if p.seated else "stand", "rest": list(p.rest), "extras": list(p.extras)}
        if not p.seated:
            r["hand"] = [STRAP_AT[0], STRAP_AT[2], -STRAP_AT[1]]     # Blender → Godot axes
        rows.append(r)
    out = ROOT / "data/commuters.json"
    body = ",\n ".join(json.dumps(r, ensure_ascii=False) for r in rows)
    out.write_text('{"schema_version": 1, "commuters": [\n ' + body + "\n]}\n", encoding="utf-8")
    return out


def _export_rigged_col(col: bpy.types.Collection, rel_out: str) -> dict:
    out_path = MODELS_DIR / rel_out
    out_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    tris = 0
    for o in col.all_objects:
        o.select_set(True)
        if o.type == "MESH":
            o.data.calc_loop_triangles()
            tris += len(o.data.loop_triangles)
    bpy.context.view_layer.objects.active = [o for o in col.all_objects if o.type == "ARMATURE"][0]
    bpy.ops.export_scene.gltf(
        filepath=str(out_path),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=False,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        export_skins=True,
        export_animations=True,
        export_animation_mode="NLA_TRACKS",
        export_nla_strips=True,
        # keep constant channels: every clip must key every bone or Godot crossfades leave
        # bones stuck in the previous clip's pose (lf_anim keys all bones for this reason)
        export_optimize_animation_size=False,
        export_force_sampling=True,
    )
    return {
        "file": str(out_path.relative_to(ROOT)),
        "tris": tris,
        "size_kb": round(out_path.stat().st_size / 1024.0, 1),
    }


def main(want: list[str]) -> dict:
    scene = reset_scene("LastFast_AnimatedCharacters")
    scene.render.fps = FPS
    if not M.available():
        raise SystemExit("MakeHuman data missing: run tools/blender/fetch_makehuman.py first")
    people = [p for p in cast() if not want or p.group in want or p.glb in want]
    exports = [build_person(p) for p in people]
    write_commuters()
    BLEND_DIR.mkdir(parents=True, exist_ok=True)
    tag = "_".join(want) if want else "all"
    if len(tag) < 40:
        bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_DIR / f"characters_{tag}.blend"), compress=True)
    for e in exports:
        print("[build_characters]", e)
    return {"exports": exports}


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
