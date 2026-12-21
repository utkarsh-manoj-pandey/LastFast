# Credits — LAST FAST

Development assisted by Gemini (Antigravity).

## Assets
| File / folder | Author | Source | Licence | Notes |
|---|---|---|---|---|
| `assets/textures/lut/lut_*.png` | Project contributors | Generated procedurally via `tools/generate_assets.py` | CC BY-SA 4.0 | 16³ colour grading LUT strips (256×16) |
| `assets/textures/env/*` | Project contributors | Composited by `tools/blender/generate_photo_textures.py` from Poly Haven CC0 scans (see below) over layouts from `generate_pbr_textures.py`; LUTs/halo/cone from `tools/generate_assets.py` | CC BY-SA 4.0 | Tileable albedo/normal/ORM/emissive: platform slabs, monsoon plaster, corrugated iron, painted steel, ballast, gothic stone, apartment facades, harbour, ghats basalt, shuttering concrete & tarp |
| `assets/textures/train/*` | Project contributors | Composited by `tools/blender/generate_photo_textures.py` from Poly Haven CC0 scans over layouts from `generate_pbr_textures.py` | CC BY-SA 4.0 | Coach enamel, aluminium chequer floor, teak, ceiling panels, fictional livery, aged fictional posters & notices |
| `assets/textures/chr/*` | Project contributors | `tools/blender/generate_photo_textures.py` (swatch layout from `generate_pbr_textures.py`, detail from Poly Haven CC0 fabric/leather scans) | CC BY-SA 4.0 | Character/entity cloth, leather, brass, skin & dog coat PBR atlas |
| `assets/textures/props/*` | Project contributors | `tools/blender/generate_photo_textures.py` (swatch layout + Poly Haven CC0 detail) | CC BY-SA 4.0 | Small prop PBR material atlas |
| Photo-scan sources (not committed; cached in `source_assets/textures_src/polyhaven/`, re-downloaded by `generate_photo_textures.py`) | Poly Haven contributors | https://polyhaven.com (1k maps) | CC0 1.0 | `blue_metal_plate`, `metal_plate`, `metal_plate_02`, `dark_wood`, `white_plaster_02`, `rusty_painted_metal`, `decrepit_wallpaper`, `worn_mossy_plasterwall`, `large_grey_tiles`, `dirty_concrete`, `worn_corrugated_iron`, `rusty_metal_sheet`, `rusty_metal_02`, `rocky_gravel`, `large_sandstone_blocks`, `mossy_rock`, `bark_brown_02`, `concrete`, `red_plaster_weathered`, `blue_plaster_weathered`, `worn_plaster_wall`, `painted_metal_shutter`, `denim_fabric`, `brown_leather`, `fabric_leather_02`, `green_metal_rust`, `cotton_jersey`, `stretch_poplin`, `caban`, `rough_linen`, `denim_fabric_04` |
| `assets/models/train/*.glb` | Project contributors | Built in Blender 5.3.1 via `tools/blender/build_coach.py` (`source_assets/blender/coach_interior.blend`) | CC BY-SA 4.0 | Coach interior (with walk-through bulkhead openings), Coach 13 overlay, EMU exterior, fan rotor, grab strap, animated connecting door + gangway (`trn_door_end.glb`, clip `open`) |
| `assets/models/env/*.glb` | Project contributors | Built in Blender 5.3.1 via `tools/blender/build_station_kit.py` & `build_biomes_and_hero.py` | CC BY-SA 4.0 | 24 modular station kit pieces, 12 biome scroll segments, Victorian-Gothic terminus bay (no real railway logos) |
| `assets/models/chr/*.glb` | Project contributors | Built & rigged in Blender 5.3.1 via `tools/blender/build_animated_characters.py` + `lf_human.py` (Skin-modifier bodies, sculpted heads; no third-party meshes) (`source_assets/blender/characters_animated.blend`) | CC BY-SA 4.0 | 11 rigged & animated passengers (incl. a standing commuter), entities, Chaiwala & stray dog; clips per specs §10.5 incl. commuter variety (`sit_call`, `sit_yawn`, `sit_read`, `sit_look_window`, `stand_strap`, `stand_phone`) @ 24 fps |
| `assets/video/intro_cinematic.ogv` | Project contributors | Rendered in Blender 5.3.1 (EEVEE) by `tools/blender/build_intro_cinematic.py` (`source_assets/blender/intro_cinematic.blend`) from the game's own kit, coach and rigged characters; cut, graded and scored from `assets/audio` by `tools/build_intro_video.py` (ffmpeg) | CC BY-SA 4.0 | ~64 s intro film (office, monsoon road, station gate, booking office, platform, the rain stopping, the train on platform zero). Fonts in signage: Noto Sans / Noto Sans Mono (OFL). All signage fictional, English only |
| `assets/models/props/*.glb` | Project contributors | Built in Blender 5.3.1 via `tools/blender/build_characters_props.py` | CC BY-SA 4.0 | 15 Mumbai suburban & lore small props |
| `source_assets/blender/*.blend` | Project contributors | Saved from Blender 5.3.1 via `tools/blender/*.py` | CC BY-SA 4.0 | Editable master `.blend` files incl. `last_fast_master.blend` |
| `assets/audio/sfx/*` | Project contributors | Synthesized from scratch by `tools/generate_audio.py` (numpy modal/noise synthesis; no recordings or samples) | CC BY-SA 4.0 | Rail joints ×4, steel-floor footsteps ×4, heartbeat, EMU horn, fictional PA chime, brake squeal & air release, thunder ×2, UI ticks, ticket punch ×3, phone buzz/ping, stingers, whispers ×3, breath, connecting-door slide open/close, locked-door rattle, guard's two-tone whistle. Field recordings may replace them later |
| `assets/audio/amb/*` | Project contributors | Synthesized from scratch by `tools/generate_audio.py` | CC BY-SA 4.0 | 30–60 s seamless stereo Ogg loops: traction motor, rail roar, monsoon rain, rain on roof, ceiling fans, door wind, night platform |
| `assets/audio/mus/*` | Project contributors | Composed procedurally by `tools/generate_audio.py` | CC BY-SA 4.0 | Menu theme (tanpura drone, pad, plucked melody) and Coach 13 drone |

## Voices
| Language | Voice | Licence |
|---|---|---|
| Marathi (`mr`) | TBD (Milestone 1 volunteer recording) | CC BY 4.0 |
| Hindi (`hi`) | TBD (Milestone 1 volunteer recording) | CC BY 4.0 |
| English (`en`) | TBD (Milestone 1 volunteer recording) | CC BY 4.0 |

## AI-generated content
| File | Tool | Human edits |
|---|---|---|
| Initial codebase, shaders, data drafts | Gemini (Antigravity) | Pending developer review & playtest |
| `tools/blender/*.py`, `assets/models/*/*.glb`, `assets/textures/{train,env,chr,props}/tex_*`, `source_assets/blender/*.blend` | Gemini (Antigravity) via Blender MCP 5.3.1 | Procedural Python/Blender geometry & textures; pending developer art review |
| Realism pass: `tools/blender/generate_photo_textures.py`, `lf_human.py`, `build_all.py`, Cycles AO bake in `lf_common.py`, rebuilt `assets/models/*/*.glb` & `assets/textures/{train,env,chr,props}/tex_*` | Claude Code (Claude Opus 5.5), headless Blender 5.3.1 | Pending developer art review |
| Audio, lighting, feel & story pass: `tools/generate_audio.py`, `assets/audio/**`, `AudioDirector`, night lighting (`balance.json → render`), camera feel, `IdleVariety`, new `lf_anim.py` clips, night-city biome layer, `StoryTriggers`, prologue (`scenes/prologue`, `data/lore/prologue.json`) | Claude Code (Claude Opus 5.5), headless Blender 5.3.1 | Pending developer review & listening/playtest |
| Doors, halts & intro film pass: walk-through connecting doors (`build_coach.py` `build_end_door`, `CoachBuilder`), station docking & platform-side fixes (`TrainController`, `JourneyDirector`, `WorldScroller`, `PlayerController`), halt HUD, door/whistle SFX, `tools/blender/build_intro_cinematic.py`, `tools/build_intro_video.py`, `assets/video/intro_cinematic.ogv`, prologue film mode | Claude Code (Claude Opus 5.5), headless Blender 5.3.1 | Pending developer review & playtest |
