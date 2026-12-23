# LAST FAST: 3D asset manifest

Written by `tools/blender/verify_glbs.py`. Do not edit by hand.

- **Models the game loads:** 85 (131.9 MB)
- **Over their triangle budget:** 0
- **Retired, still in the repository:** 42 (116.7 MB)

Every model is built by a script in `tools/blender/` and saved next to its editable `.blend` in
`source_assets/blender/`. `python3 tools/blender/build_all.py --list` shows which script makes what.

## Models in the game
| Asset | Triangles | Budget | Status | Materials | Collision | Size (KB) |
|---|---:|---:|:---:|---:|:---:|---:|
| `assets/models/chr/chr_chaiwala.glb` | 8283 | 12000 | OK | 1 | - | 1296.7 |
| `assets/models/chr/chr_constable.glb` | 10583 | 12000 | OK | 1 | - | 3385.2 |
| `assets/models/chr/chr_darwaza_wala.glb` | 9729 | 12000 | OK | 1 | - | 3063.2 |
| `assets/models/chr/chr_dog.glb` | 6894 | 7500 | OK | 2 | - | 2804.5 |
| `assets/models/chr/chr_pax_banker.glb` | 10443 | 12000 | OK | 1 | - | 3573.7 |
| `assets/models/chr/chr_pax_clerk.glb` | 10231 | 12000 | OK | 1 | - | 3790.7 |
| `assets/models/chr/chr_pax_coder.glb` | 10412 | 12000 | OK | 2 | - | 3639.1 |
| `assets/models/chr/chr_pax_cook.glb` | 10407 | 12000 | OK | 1 | - | 3744.3 |
| `assets/models/chr/chr_pax_courier.glb` | 9892 | 12000 | OK | 2 | - | 3433.7 |
| `assets/models/chr/chr_pax_designer.glb` | 9891 | 12000 | OK | 2 | - | 3537.4 |
| `assets/models/chr/chr_pax_drifter.glb` | 9730 | 12000 | OK | 1 | - | 4594.5 |
| `assets/models/chr/chr_pax_fitter.glb` | 9730 | 12000 | OK | 1 | - | 3485.8 |
| `assets/models/chr/chr_pax_graduate.glb` | 10412 | 12000 | OK | 2 | - | 3998.1 |
| `assets/models/chr/chr_pax_grandfather.glb` | 11108 | 12000 | OK | 1 | - | 1975.0 |
| `assets/models/chr/chr_pax_grandmother.glb` | 10934 | 12000 | OK | 1 | - | 1818.6 |
| `assets/models/chr/chr_pax_manager.glb` | 10530 | 12000 | OK | 1 | - | 3468.7 |
| `assets/models/chr/chr_pax_nurse.glb` | 11450 | 12000 | OK | 1 | - | 3965.9 |
| `assets/models/chr/chr_pax_stand_clerk.glb` | 9730 | 12000 | OK | 1 | - | 3356.0 |
| `assets/models/chr/chr_pax_stand_driver.glb` | 9893 | 12000 | OK | 2 | - | 3299.3 |
| `assets/models/chr/chr_pax_stand_elder.glb` | 9797 | 12000 | OK | 1 | - | 1121.5 |
| `assets/models/chr/chr_pax_stand_student.glb` | 10412 | 12000 | OK | 2 | - | 3154.7 |
| `assets/models/chr/chr_pax_stand_teacher.glb` | 10745 | 12000 | OK | 1 | - | 3633.1 |
| `assets/models/chr/chr_pax_student.glb` | 10949 | 12000 | OK | 1 | - | 3509.4 |
| `assets/models/chr/chr_pax_uncle.glb` | 7459 | 12000 | OK | 1 | - | 3586.9 |
| `assets/models/chr/chr_pax_watchman.glb` | 9840 | 12000 | OK | 1 | - | 3605.7 |
| `assets/models/chr/chr_sleeper.glb` | 8998 | 12000 | OK | 1 | - | 3125.1 |
| `assets/models/chr/chr_tc.glb` | 9825 | 12000 | OK | 1 | - | 3003.7 |
| `assets/models/chr/chr_tc_faceless.glb` | 9040 | 12000 | OK | 1 | - | 2693.2 |
| `assets/models/chr/chr_trackwalker.glb` | 7995 | 12000 | OK | 2 | - | 3323.3 |
| `assets/models/env/env_station.glb` | 52040 | 55000 | OK | 37 | Yes | 3648.6 |
| `assets/models/props/prop_backpack.glb` | 276 | 300 | OK | 1 | - | 719.6 |
| `assets/models/props/prop_cab_key.glb` | 188 | 300 | OK | 1 | - | 713.8 |
| `assets/models/props/prop_chai_glass.glb` | 220 | 300 | OK | 1 | - | 716.5 |
| `assets/models/props/prop_chai_kettle.glb` | 278 | 300 | OK | 1 | - | 721.3 |
| `assets/models/props/prop_lantern.glb` | 296 | 300 | OK | 2 | - | 722.8 |
| `assets/models/props/prop_lost_handbag.glb` | 296 | 300 | OK | 1 | - | 721.8 |
| `assets/models/props/prop_newspaper.glb` | 192 | 300 | OK | 1 | - | 713.0 |
| `assets/models/props/prop_phone.glb` | 164 | 300 | OK | 1 | - | 710.5 |
| `assets/models/props/prop_power_bank.glb` | 132 | 300 | OK | 1 | - | 707.3 |
| `assets/models/props/prop_season_pass.glb` | 88 | 300 | OK | 1 | - | 705.4 |
| `assets/models/props/prop_ticket.glb` | 76 | 300 | OK | 1 | - | 704.2 |
| `assets/models/props/prop_tiffin_box.glb` | 292 | 300 | OK | 1 | - | 722.7 |
| `assets/models/props/prop_umbrella.glb` | 256 | 300 | OK | 1 | - | 719.1 |
| `assets/models/props/prop_vada_pav.glb` | 276 | 300 | OK | 1 | - | 719.9 |
| `assets/models/props/prop_water_bottle.glb` | 300 | 300 | OK | 1 | - | 723.4 |
| `assets/models/scn/scn_city_a.glb` | 11116 | 15000 | OK | 12 | - | 922.5 |
| `assets/models/scn/scn_city_b.glb` | 10548 | 15000 | OK | 11 | - | 877.0 |
| `assets/models/scn/scn_city_c.glb` | 11850 | 15000 | OK | 12 | - | 986.0 |
| `assets/models/scn/scn_creek_a.glb` | 5796 | 15000 | OK | 8 | - | 491.3 |
| `assets/models/scn/scn_creek_b.glb` | 5106 | 15000 | OK | 8 | - | 435.4 |
| `assets/models/scn/scn_freight_a.glb` | 11904 | 15000 | OK | 10 | - | 963.1 |
| `assets/models/scn/scn_freight_b.glb` | 14114 | 15000 | OK | 10 | - | 1109.7 |
| `assets/models/scn/scn_ghats_a.glb` | 5558 | 15000 | OK | 7 | - | 472.1 |
| `assets/models/scn/scn_ghats_b.glb` | 5046 | 15000 | OK | 8 | - | 430.0 |
| `assets/models/scn/scn_harbour_a.glb` | 7854 | 15000 | OK | 16 | - | 685.4 |
| `assets/models/scn/scn_harbour_b.glb` | 7352 | 15000 | OK | 16 | - | 650.1 |
| `assets/models/scn/scn_heritage_a.glb` | 7608 | 15000 | OK | 9 | - | 643.6 |
| `assets/models/scn/scn_heritage_b.glb` | 6802 | 15000 | OK | 9 | - | 580.6 |
| `assets/models/scn/scn_hills_a.glb` | 5396 | 15000 | OK | 8 | - | 458.7 |
| `assets/models/scn/scn_hills_b.glb` | 4796 | 15000 | OK | 8 | - | 409.4 |
| `assets/models/scn/scn_industry_a.glb` | 5928 | 15000 | OK | 11 | - | 494.4 |
| `assets/models/scn/scn_industry_b.glb` | 5322 | 15000 | OK | 11 | - | 444.3 |
| `assets/models/scn/scn_marsh_a.glb` | 5012 | 15000 | OK | 8 | - | 427.0 |
| `assets/models/scn/scn_marsh_b.glb` | 5068 | 15000 | OK | 8 | - | 432.9 |
| `assets/models/scn/scn_mills_a.glb` | 8964 | 15000 | OK | 11 | - | 753.1 |
| `assets/models/scn/scn_mills_b.glb` | 8454 | 15000 | OK | 11 | - | 706.3 |
| `assets/models/scn/scn_navi_a.glb` | 8356 | 15000 | OK | 11 | - | 703.6 |
| `assets/models/scn/scn_navi_b.glb` | 11504 | 15000 | OK | 11 | - | 970.7 |
| `assets/models/scn/scn_rural_a.glb` | 6462 | 15000 | OK | 9 | - | 544.8 |
| `assets/models/scn/scn_rural_b.glb` | 5862 | 15000 | OK | 9 | - | 495.9 |
| `assets/models/scn/scn_sea_a.glb` | 7894 | 15000 | OK | 11 | - | 657.7 |
| `assets/models/scn/scn_sea_b.glb` | 7170 | 15000 | OK | 11 | - | 600.0 |
| `assets/models/scn/scn_site_a.glb` | 12778 | 15000 | OK | 10 | - | 1071.9 |
| `assets/models/scn/scn_site_b.glb` | 11164 | 15000 | OK | 10 | - | 937.3 |
| `assets/models/scn/scn_viaduct_a.glb` | 9936 | 15000 | OK | 8 | - | 824.1 |
| `assets/models/scn/scn_viaduct_b.glb` | 9424 | 15000 | OK | 8 | - | 785.5 |
| `assets/models/train/trn_alarm_handle.glb` | 588 | 1500 | OK | 2 | - | 30.0 |
| `assets/models/train/trn_cab_front.glb` | 3420 | 5000 | OK | 14 | - | 180.0 |
| `assets/models/train/trn_ceiling_fan.glb` | 192 | 1500 | OK | 1 | - | 11.0 |
| `assets/models/train/trn_coach_13_overlay.glb` | 4412 | 5000 | OK | 3 | - | 238.1 |
| `assets/models/train/trn_coach_exterior.glb` | 13236 | 15000 | OK | 7 | - | 668.6 |
| `assets/models/train/trn_coach_interior.glb` | 94160 | 100000 | OK | 15 | - | 5559.1 |
| `assets/models/train/trn_door_end.glb` | 826 | 1500 | OK | 5 | - | 46.5 |
| `assets/models/train/trn_gangway.glb` | 252 | 1500 | OK | 4 | - | 19.6 |
| `assets/models/train/trn_grab_strap.glb` | 428 | 1500 | OK | 2 | - | 20.7 |

## Retired models
Replaced by the set above and loaded by nothing.

- `assets/models/chr/chr_hawker.glb`
- `assets/models/chr/chr_passenger_a.glb`
- `assets/models/chr/chr_passenger_b.glb`
- `assets/models/chr/chr_passenger_sleeper.glb`
- `assets/models/chr/chr_passenger_standing.glb`
- `assets/models/env/env_atvm.glb`
- `assets/models/env/env_bench.glb`
- `assets/models/env/env_board_indicator.glb`
- `assets/models/env/env_board_name.glb`
- `assets/models/env/env_dustbin.glb`
- `assets/models/env/env_fence.glb`
- `assets/models/env/env_fob_landing.glb`
- `assets/models/env/env_fob_span_10m.glb`
- `assets/models/env/env_fob_stair.glb`
- `assets/models/env/env_half_built_shell.glb`
- `assets/models/env/env_hero_csmt_bay.glb`
- `assets/models/env/env_lamp_sodium.glb`
- `assets/models/env/env_overhead_mast.glb`
- `assets/models/env/env_pillar.glb`
- `assets/models/env/env_platform_end.glb`
- `assets/models/env/env_platform_ramp.glb`
- `assets/models/env/env_platform_straight_10m.glb`
- `assets/models/env/env_roof_10m.glb`
- `assets/models/env/env_roof_end.glb`
- `assets/models/env/env_scaffold.glb`
- `assets/models/env/env_seg_city_dense.glb`
- `assets/models/env/env_seg_creek_bridge.glb`
- `assets/models/env/env_seg_freight_corridor.glb`
- `assets/models/env/env_seg_ghats_forest.glb`
- `assets/models/env/env_seg_half_built.glb`
- `assets/models/env/env_seg_harbour_docks.glb`
- `assets/models/env/env_seg_metro_elevated.glb`
- `assets/models/env/env_seg_midc_industrial.glb`
- `assets/models/env/env_seg_mono_elevated.glb`
- `assets/models/env/env_seg_rural_karjat.glb`
- `assets/models/env/env_seg_sea_front.glb`
- `assets/models/env/env_seg_tunnel_portal.glb`
- `assets/models/env/env_stall_chai.glb`
- `assets/models/env/env_stall_closed.glb`
- `assets/models/env/env_track_10m.glb`
- `assets/models/env/env_track_points.glb`
- `assets/models/env/env_wall_back_10m.glb`
