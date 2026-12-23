# Credits — LAST FAST

Development assisted by Gemini (Antigravity) and Claude Code. See [AI-generated content](#ai-generated-content).

## Third-party sources
What these people gave away is the reason the game looks and sounds real. The downloads themselves are not in the repository; the build scripts fetch them again.

| Source | Licence | Used for |
|---|---|---|
| [Poly Haven](https://polyhaven.com) photo scans: `beige_wall_001`, `blue_metal_plate`, `brick_wall_09`, `concrete`, `corrugated_iron_02`, `granite_tile`, `grey_plaster_03`, `long_white_tiles`, `painted_plaster_wall`, `plywood`, `rocky_gravel`, `rusty_metal_02` | CC0 1.0 | Coach, station and land surfaces (`assets/textures/surf/`) |
| [ambientCG](https://ambientcg.com) materials: `Concrete034`, `DiamondPlate008C`, `Granite001A`, `Metal009`, `Metal012`, `PaintedPlaster017`, `Rubber004`, `Scratches004`, `Terrazzo005` | CC0 1.0 | Coach and station surfaces (`assets/textures/surf/`) |
| [MakeHuman](https://github.com/makehumancommunity/makehuman) base mesh, skeleton, body targets and system asset pack (skins, hair, eyes, shoes) | CC0 1.0 | Bodies, faces and hair of every person |
| [BigSoundBank](https://bigsoundbank.com) field recordings by Joseph Sardin: 0009, 0026, 0036, 0155, 0164, 0207, 0244, 0336, 0359, 0488, 0621, 0740, 0785, 1017, 1036, 1204, 1233, 1290, 1293, 1405, 1469, 1486, 1490, 1714, 1845, 2119, 2143, 2144, 2146, 2531, 2723, 2727, 2846, 3040, 3061, 3062, 3063, 3115, 3116, 3179, 3180, 3255, 3256, 3312 | CC0 1.0 / WTFPL | Every effect and ambience (`assets/audio/sfx/`, `assets/audio/amb/`) and the sound of the intro film |
| [VSCO 2 Community Edition](https://github.com/sgossner/VSCO-2-CE) sampled instruments by Versilian Studios | CC0 1.0 | The instruments that play the score (`assets/audio/mus/`) |
| [Piper](https://github.com/rhasspy/piper) voice `mr_IN-google-medium`, trained on [OpenSLR 64](https://www.openslr.org/64/) (Google, crowdsourced Marathi speech) and fine-tuned from a base voice trained on Hi-Fi TTS (OpenSLR 109, CC BY 4.0) | CC BY-SA 4.0 | Placeholder announcement voice (`assets/audio/vo/`) |
| Noto Sans, Noto Sans Devanagari, Noto Sans Mono by The Noto Project Authors (`assets/fonts/`) | SIL OFL 1.1 (`assets/fonts/OFL.txt`) | All text, in the game and painted on signs |

## Assets
Everything below is made by the project contributors with the scripts in `tools/` and licensed **CC BY-SA 4.0**. `python3 tools/blender/build_all.py --list` shows the whole chain.

| File / folder | Made by | Notes |
|---|---|---|
| `assets/textures/surf/*` | `tools/blender/build_surfaces.py` from the Poly Haven and ambientCG scans above | Painted steel, chequer plate, seat plywood, platform granite, plaster, dado, brick, ballast, roof sheets |
| `assets/textures/lightmaps/*` | Baked with Cycles by `build_coach.py`, `build_station.py` | The light of the coach, Coach 13 and the platform |
| `assets/textures/train/tex_coach_posters_alb.png` | `build_posters.py` | Notices and small advertisements. All brands, telephone numbers and offers are invented |
| `assets/textures/env/tex_station_signs_alb.png` | `build_station_signs.py` | Station signs, original drawings; no railway emblem |
| `assets/textures/env/tex_facades_*.png`, `tex_foliage_alb.png` | Rendered by `build_facades.py`, `build_foliage.py` | Building fronts with lit windows; leaves and grasses |
| `assets/textures/lut/*`, `env/tex_light_halo.png`, `env/tex_light_cone.png` | `tools/generate_assets.py` | Colour grading strips, light glow |
| `assets/textures/props/*` | `generate_photo_textures.py` | Small prop atlas |
| `assets/models/train/*.glb` | `build_coach.py`, `coach_exterior.py` | Suburban coach inside and out, cab, bellows, connecting door, Coach 13. Livery inspired by the real trains, not copied |
| `assets/models/env/env_station.glb` | `build_station.py`, `station_furniture.py` | The platform with stairs, tea stall, benches, tap, weighing machine |
| `assets/models/scn/*.glb` | `build_scenery.py`, `scenery_parts.py` | Land beside the line, 15 kinds |
| `assets/models/chr/*.glb` | `build_animated_characters.py`, `lf_makehuman.py`, `lf_garments.py`, `build_fabrics.py`, `build_clothes.py`, `lf_clips.py`, `build_dog.py` | 21 commuters, the constable, the ticket checker, the door hanger, the sleeper, the trackwalker, the chaiwala. Bodies from MakeHuman (CC0); clothes, cloth patterns, poses and animation are our own. The dog, its coat and its movement are our own work |
| `assets/models/props/*.glb` | `build_characters_props.py`, `build_newspaper.py` | Small props and lost things |
| `source_assets/blender/*.blend` | The same scripts | Editable Blender files |
| `assets/audio/sfx/*`, `assets/audio/amb/*` | `tools/build_audio.py` | Cut, filtered and mixed from the BigSoundBank recordings above |
| `assets/audio/mus/*` | `tools/build_score.py` | Original score, played on the VSCO 2 instruments |
| `assets/audio/vo/*` | `tools/build_announcements.py` | Announcements for 168 stations in Marathi, Hindi and English, original wording. **Synthetic placeholder voice**, not a recording of any railway |
| `assets/video/intro_cinematic.ogv` | `tools/blender/build_film.py`, `film_kit.py`, `tools/build_film_cut.py` | Intro film, rendered in Blender from the game's own models; sound and score from the sources above |
| `assets/ui/endings/*` | `tools/blender/build_ending_art.py` | One picture per ending, rendered in Blender |
| `docs/images/*` | Project contributors | README drawings and pictures of the game |

### Older files still in the repository
Replaced by the assets above and not loaded by the game. Same licence.

| File / folder | Made by |
|---|---|
| `assets/models/env/env_*.glb` except `env_station.glb` | `build_station_kit.py`, `build_biomes_and_hero.py` |
| `assets/models/chr/chr_hawker.glb`, `chr_passenger_*.glb` | An earlier `build_animated_characters.py` |
| The other textures in `assets/textures/env/`, `train/` and `chr/` | `generate_photo_textures.py`, `generate_pbr_textures.py` (Poly Haven CC0 scans listed in its `SOURCES`) |

## Voices
| Language | Voice | Licence |
|---|---|---|
| Marathi (`mr`), Hindi (`hi`), English (`en`) | Placeholder: Piper `mr_IN-google-medium` (synthetic, see above) | CC BY-SA 4.0 |
| All three, final | Wanted: volunteer speakers | CC BY 4.0 |

## AI-generated content
| File | Tool | Human edits |
|---|---|---|
| Initial codebase, shaders, data drafts | Gemini (Antigravity) | Pending developer review & playtest |
| `tools/blender/*.py`, `assets/models/*/*.glb`, `assets/textures/{train,env,chr,props}/tex_*`, `source_assets/blender/*.blend` | Gemini (Antigravity) via Blender MCP 5.3.1 | Procedural Python/Blender geometry & textures; pending developer art review |
| Realism pass: `tools/blender/generate_photo_textures.py`, `lf_human.py`, `build_all.py`, Cycles AO bake in `lf_common.py`, rebuilt `assets/models/*/*.glb` & `assets/textures/{train,env,chr,props}/tex_*` | Claude Code (Claude Opus 5.5), headless Blender 5.3.1 | Pending developer art review |
| Audio, lighting, feel & story pass: `tools/generate_audio.py`, `assets/audio/**`, `AudioDirector`, night lighting (`balance.json → render`), camera feel, `IdleVariety`, new `lf_anim.py` clips, night-city biome layer, `StoryTriggers`, prologue (`scenes/prologue`, `data/lore/prologue.json`) | Claude Code (Claude Opus 5.5), headless Blender 5.3.1 | Pending developer review & listening/playtest |
| Doors, halts & intro film pass: walk-through connecting doors (`build_coach.py` `build_end_door`, `CoachBuilder`), station docking & platform-side fixes (`TrainController`, `JourneyDirector`, `WorldScroller`, `PlayerController`), halt HUD, door/whistle SFX, `tools/blender/build_intro_cinematic.py`, `tools/build_intro_video.py`, `assets/video/intro_cinematic.ogv`, prologue film mode | Claude Code (Claude Opus 5.5), headless Blender 5.3.1 | Pending developer review & playtest |
| Realistic rebuild: all of `tools/blender/` and `tools/build_*.py` named above and what they produce (coach, station, scenery, people, animation, film, ending art, sounds, score), `scripts/guide/`, `scripts/run/`, `scripts/ui/`, story and interface text in `localization/strings.csv` including the **Hindi and Marathi translations** | Claude Code (Claude Opus 5.6), headless Blender 5.3.1. No image, video or music generator was used: pictures are 3D renders, sounds are recordings, the score is written as notes | Pending developer review, listening test, and a check of the Hindi and Marathi by native speakers |
| `assets/audio/vo/*` | Piper text-to-speech, voice `mr_IN-google-medium` | Placeholder until recorded by speakers |
