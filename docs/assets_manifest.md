# LAST FAST — 3D Asset Manifest

Audited **68** glTF Binary (`.glb`) assets exported from Blender (`source_assets/blender/*.blend`) against `specs.md §10.3` budgets.
- **Total GLB size on disk:** 157.49 MB
- **Budget failures:** 10

## Source `.blend` Master Files (`source_assets/blender/`)
- `last_fast_master.blend` — unified Harbour night station showcase (coach + platform + characters + props)
- `coach_interior.blend` — Mumbai local interior, Coach 13 overlay, exterior EMU shell, fan rotor, grab strap
- `station_kit.blend` — all 24 modular station kit pieces (10 m / 0.5 m grid, bottom-centre pivots)
- `biomes_exterior.blend` — 12 exterior biome scroll segments (18 m) + hero Victorian-Gothic terminus bay
- `characters_props.blend` — 10 characters/entities + 15 small props

## Exported `.glb` Assets
| Asset | Tris | Budget | Status | Materials | Images | `-col` | Size (KB) |
|---|---:|---:|:---:|---:|---:|:---:|---:|
| `assets/models/chr/chr_chaiwala.glb` | 6495 | 5000 | OVER | 2 | 5 | — | 3532.0 |
| `assets/models/chr/chr_darwaza_wala.glb` | 7831 | 5000 | OVER | 1 | 2 | — | 3237.5 |
| `assets/models/chr/chr_dog.glb` | 1400 | 5000 | OK | 1 | 3 | — | 818.1 |
| `assets/models/chr/chr_hawker.glb` | 7894 | 5000 | OVER | 2 | 5 | — | 3667.7 |
| `assets/models/chr/chr_passenger_a.glb` | 7842 | 2500 | OVER | 2 | 5 | — | 4060.2 |
| `assets/models/chr/chr_passenger_b.glb` | 7480 | 2500 | OVER | 1 | 2 | — | 3352.5 |
| `assets/models/chr/chr_passenger_sleeper.glb` | 7831 | 2500 | OVER | 1 | 2 | — | 3091.1 |
| `assets/models/chr/chr_passenger_standing.glb` | 7829 | 2500 | OVER | 1 | 2 | — | 3231.2 |
| `assets/models/chr/chr_sleeper.glb` | 7096 | 5000 | OVER | 1 | 2 | — | 2954.0 |
| `assets/models/chr/chr_tc.glb` | 7569 | 5000 | OVER | 2 | 5 | — | 3255.6 |
| `assets/models/chr/chr_trackwalker.glb` | 6946 | 5000 | OVER | 3 | 5 | — | 3612.1 |
| `assets/models/env/env_atvm.glb` | 84 | 1500 | OK | 2 | 0 | Yes | 9.1 |
| `assets/models/env/env_bench.glb` | 380 | 1500 | OK | 2 | 6 | Yes | 1732.3 |
| `assets/models/env/env_board_indicator.glb` | 128 | 1500 | OK | 2 | 0 | — | 11.8 |
| `assets/models/env/env_board_name.glb` | 164 | 1500 | OK | 2 | 3 | — | 976.1 |
| `assets/models/env/env_dustbin.glb` | 188 | 1500 | OK | 2 | 3 | Yes | 979.3 |
| `assets/models/env/env_fence.glb` | 244 | 1500 | OK | 1 | 3 | Yes | 983.0 |
| `assets/models/env/env_fob_landing.glb` | 176 | 1500 | OK | 2 | 6 | Yes | 1856.0 |
| `assets/models/env/env_fob_span_10m.glb` | 1240 | 1500 | OK | 3 | 9 | Yes | 3204.9 |
| `assets/models/env/env_fob_stair.glb` | 740 | 1500 | OK | 2 | 6 | Yes | 1894.3 |
| `assets/models/env/env_half_built_shell.glb` | 424 | 1500 | OK | 1 | 3 | Yes | 844.5 |
| `assets/models/env/env_hero_csmt_bay.glb` | 4536 | 80000 | OK | 7 | 15 | Yes | 8843.1 |
| `assets/models/env/env_lamp_sodium.glb` | 124 | 1500 | OK | 2 | 3 | — | 974.2 |
| `assets/models/env/env_overhead_mast.glb` | 264 | 1500 | OK | 1 | 3 | — | 979.8 |
| `assets/models/env/env_pillar.glb` | 112 | 1500 | OK | 1 | 3 | Yes | 971.6 |
| `assets/models/env/env_platform_end.glb` | 316 | 1500 | OK | 2 | 6 | Yes | 1863.2 |
| `assets/models/env/env_platform_ramp.glb` | 590 | 1500 | OK | 1 | 3 | Yes | 902.3 |
| `assets/models/env/env_platform_straight_10m.glb` | 872 | 1500 | OK | 2 | 6 | Yes | 4747.1 |
| `assets/models/env/env_roof_10m.glb` | 988 | 1500 | OK | 2 | 6 | — | 2305.5 |
| `assets/models/env/env_roof_end.glb` | 160 | 1500 | OK | 1 | 3 | — | 972.8 |
| `assets/models/env/env_scaffold.glb` | 408 | 1500 | OK | 1 | 3 | — | 990.0 |
| `assets/models/env/env_seg_city_dense.glb` | 1404 | 3000 | OK | 8 | 16 | — | 8034.8 |
| `assets/models/env/env_seg_creek_bridge.glb` | 2024 | 3000 | OK | 5 | 10 | — | 6000.3 |
| `assets/models/env/env_seg_freight_corridor.glb` | 792 | 3000 | OK | 6 | 13 | — | 6834.2 |
| `assets/models/env/env_seg_ghats_forest.glb` | 1420 | 3000 | OK | 5 | 9 | — | 3978.7 |
| `assets/models/env/env_seg_half_built.glb` | 876 | 3000 | OK | 5 | 13 | — | 6761.2 |
| `assets/models/env/env_seg_harbour_docks.glb` | 2160 | 3000 | OK | 8 | 16 | — | 7786.1 |
| `assets/models/env/env_seg_metro_elevated.glb` | 312 | 3000 | OK | 1 | 0 | — | 15.1 |
| `assets/models/env/env_seg_midc_industrial.glb` | 1432 | 3000 | OK | 5 | 6 | — | 2724.2 |
| `assets/models/env/env_seg_mono_elevated.glb` | 164 | 3000 | OK | 1 | 0 | — | 10.1 |
| `assets/models/env/env_seg_rural_karjat.glb` | 1148 | 3000 | OK | 7 | 9 | — | 3975.5 |
| `assets/models/env/env_seg_sea_front.glb` | 1528 | 3000 | OK | 8 | 16 | — | 8011.8 |
| `assets/models/env/env_seg_tunnel_portal.glb` | 1368 | 3000 | OK | 4 | 9 | — | 3953.6 |
| `assets/models/env/env_stall_chai.glb` | 528 | 1500 | OK | 3 | 6 | Yes | 2148.0 |
| `assets/models/env/env_stall_closed.glb` | 252 | 1500 | OK | 2 | 3 | Yes | 1167.5 |
| `assets/models/env/env_track_10m.glb` | 852 | 1500 | OK | 3 | 3 | — | 1720.8 |
| `assets/models/env/env_track_points.glb` | 752 | 1500 | OK | 2 | 3 | — | 1705.2 |
| `assets/models/env/env_wall_back_10m.glb` | 576 | 1500 | OK | 1 | 3 | Yes | 1179.6 |
| `assets/models/props/prop_backpack.glb` | 276 | 300 | OK | 1 | 3 | — | 719.6 |
| `assets/models/props/prop_cab_key.glb` | 188 | 300 | OK | 1 | 3 | — | 713.8 |
| `assets/models/props/prop_chai_glass.glb` | 220 | 300 | OK | 1 | 3 | — | 716.5 |
| `assets/models/props/prop_chai_kettle.glb` | 278 | 300 | OK | 1 | 3 | — | 721.3 |
| `assets/models/props/prop_lantern.glb` | 296 | 300 | OK | 2 | 3 | — | 722.8 |
| `assets/models/props/prop_lost_handbag.glb` | 296 | 300 | OK | 1 | 3 | — | 721.8 |
| `assets/models/props/prop_newspaper.glb` | 192 | 300 | OK | 1 | 3 | — | 713.0 |
| `assets/models/props/prop_phone.glb` | 164 | 300 | OK | 1 | 3 | — | 710.5 |
| `assets/models/props/prop_power_bank.glb` | 132 | 300 | OK | 1 | 3 | — | 707.3 |
| `assets/models/props/prop_season_pass.glb` | 88 | 300 | OK | 1 | 3 | — | 705.4 |
| `assets/models/props/prop_ticket.glb` | 76 | 300 | OK | 1 | 3 | — | 704.2 |
| `assets/models/props/prop_tiffin_box.glb` | 292 | 300 | OK | 1 | 3 | — | 722.7 |
| `assets/models/props/prop_umbrella.glb` | 256 | 300 | OK | 1 | 3 | — | 719.1 |
| `assets/models/props/prop_vada_pav.glb` | 276 | 300 | OK | 1 | 3 | — | 719.9 |
| `assets/models/props/prop_water_bottle.glb` | 300 | 300 | OK | 1 | 3 | — | 723.4 |
| `assets/models/train/trn_ceiling_fan.glb` | 124 | 1500 | OK | 1 | 0 | — | 9.4 |
| `assets/models/train/trn_coach_13_overlay.glb` | 2218 | 3000 | OK | 3 | 4 | — | 2733.1 |
| `assets/models/train/trn_coach_exterior.glb` | 6496 | 15000 | OK | 5 | 3 | — | 2019.5 |
| `assets/models/train/trn_coach_interior.glb` | 21902 | 25000 | OK | 12 | 16 | Yes | 8890.6 |
| `assets/models/train/trn_grab_strap.glb` | 264 | 1500 | OK | 2 | 0 | — | 15.5 |
