#!/usr/bin/env python3
"""Validates all LAST FAST JSON data files and runs Dijkstra route-finding smoke tests."""
import csv
import heapq
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

VALID_BIOMES = {
    "city_dense", "sea_front", "creek_bridge", "far_north_fields",
    "victorian_terminus", "mill_district", "tunnel_hills", "ghats_forest",
    "rural_karjat", "harbour_docks", "mangrove_saltpan", "navi_mumbai",
    "midc_industrial", "half_built", "freight_corridor", "metro_elevated",
    "mono_elevated", "coach_13",
}
VALID_KITS = {
    "open_short", "open_long", "covered_short", "covered_long",
    "island", "terminus", "half_built", "elevated",
}


def load(rel):
    return json.loads((DATA / rel).read_text(encoding="utf-8"))


def find_route(stations_by_code, lines_by_id, services_data, origin, dest, mode="slow", preferred_line=""):
    services = services_data["services"]
    transfer_pen = services_data["transfer_penalty_min"]
    same_line_pen = services_data["same_station_transfer_min"]

    adj = {}
    station_services = {}

    for svc in services:
        sid = svc["id"]
        lid = svc["line"]
        line = lines_by_id[lid]
        br_map = {b["id"]: b["stations"] for b in line["branches"]}
        stops_set = set()
        for bid in svc["branches"]:
            seq = [
                c for c in br_map[bid]
                if svc["stops"] == "all" or stations_by_code[c]["fast_halt"].get(lid, False)
            ]
            for c in seq:
                stops_set.add(c)
                station_services.setdefault(c, []).append((sid, lid))
            for i in range(len(seq) - 1):
                a, b = seq[i], seq[i + 1]
                dt = abs(stations_by_code[b]["timetable_min"][lid] - stations_by_code[a]["timetable_min"][lid])
                dk = abs(stations_by_code[b]["km"][lid] - stations_by_code[a]["km"][lid])
                cost = max(1.0, float(dt) if dt > 0 else dk * 1.6)
                if mode == "fast" and svc["mode"] == "slow" and line["has_fast"]:
                    cost *= 1.15
                if preferred_line and lid != preferred_line:
                    cost *= 1.25
                adj.setdefault((a, sid), []).append(((b, sid), cost, 0, dk))
                adj.setdefault((b, sid), []).append(((a, sid), cost, 0, dk))

    for code, svc_list in station_services.items():
        unique = list(dict.fromkeys(svc_list))
        for i in range(len(unique)):
            for j in range(i + 1, len(unique)):
                s1, l1 = unique[i]
                s2, l2 = unique[j]
                pen = same_line_pen if l1 == l2 else transfer_pen
                adj.setdefault((code, s1), []).append(((code, s2), float(pen), 1, 0.0))
                adj.setdefault((code, s2), []).append(((code, s1), float(pen), 1, 0.0))

    pq = []
    dist = {}
    prev = {}
    for sid, _ in dict.fromkeys(station_services.get(origin, [])):
        key = (origin, sid)
        dist[key] = (0.0, 0, 0.0)
        heapq.heappush(pq, (0.0, 0, 0.0, origin, sid))

    best_goal = None
    while pq:
        c, tr, km, st, sid = heapq.heappop(pq)
        cur = (st, sid)
        if (c, tr, km) > dist.get(cur, (1e18, 10**9, 1e18)):
            continue
        if st == dest:
            best_goal = cur
            break
        for (nst, nsid), ec, etr, ekm in adj.get(cur, []):
            cand = (c + ec, tr + etr, km + ekm)
            if cand < dist.get((nst, nsid), (1e18, 10**9, 1e18)):
                dist[(nst, nsid)] = cand
                prev[(nst, nsid)] = cur
                heapq.heappush(pq, (cand[0], cand[1], cand[2], nst, nsid))

    if best_goal is None:
        return None
    path = []
    cur = best_goal
    while cur in prev:
        path.append(cur)
        cur = prev[cur]
    path.append(cur)
    path.reverse()
    return path, dist[best_goal]


def check_references(loaded, errors):
    """Every text key has its three languages, every sound, model and picture named in data/ is there."""
    with open(ROOT / "localization/strings.csv", encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))
    for r in rows:
        if len(r) != 4 or not all(c.strip() for c in r):
            errors.append(f"strings.csv: {r[:1]} needs a key and three languages")
    keys = {r[0]: r[1:] for r in rows if len(r) == 4}
    for k, texts in keys.items():
        marks = [sorted(re.findall(r"%[ds]", t)) for t in texts]
        if marks[0] != marks[1] or marks[0] != marks[2]:
            errors.append(f"strings.csv: {k} has different placeholders per language")

    def walk(node, where):
        if isinstance(node, dict):
            for k, v in node.items():
                if k.endswith("_key") and isinstance(v, str) and v and v not in keys:
                    errors.append(f"{where}: no text for {k} {v}")
                walk(v, where)
        elif isinstance(node, list):
            for v in node:
                walk(v, where)

    for name, doc in loaded.items():
        walk(doc, name)
    guide = loaded["guide.json"]
    said = [*guide["clues"].values(), *guide["actions"].values(), *guide["constable_lines"], *guide["chaiwala_lines"]]
    errors += [f"guide.json: no text for {k}" for k in said if k not in keys]
    wanted = {a["correct_response"] for a in loaded["anomalies.json"]["anomalies"] if a.get("correct_response")}
    errors += [f"guide.json: nothing tells the player how to '{a}'" for a in sorted(wanted - set(guide["actions"]))]

    levels = loaded["balance.json"]["audio"]
    for sid, d in {**loaded["sounds.json"]["sfx"], **loaded["sounds.json"]["beds"]}.items():
        files = [d["file"] % (i + 1) for i in range(d["count"])] if "%" in d["file"] else [d["file"]]
        errors += [f"sounds.json: {sid}: missing {f}" for f in files if not (ROOT / "assets/audio" / f).exists()]
        if "db" in d and d["db"] not in levels:
            errors.append(f"sounds.json: {sid}: no level {d['db']} in balance.json")
    scenery = loaded["scenery.json"]
    for biome in sorted({st["biome"] for st in loaded["stations.json"]["stations"]}):
        if scenery["biomes"].get(biome, scenery["default"]) not in scenery["kits"]:
            errors.append(f"scenery.json: biome {biome} has no land")
    for kit, d in scenery["kits"].items():
        errors += [f"scenery.json: missing scn_{kit}_{v}.glb" for v in d["variants"] if not (ROOT / f"assets/models/scn/scn_{kit}_{v}.glb").exists()]
    errors += [f"commuters.json: missing {c['glb']}.glb" for c in loaded["commuters.json"]["commuters"] if not (ROOT / f"assets/models/chr/{c['glb']}.glb").exists()]
    errors += [f"endings.json: {e['id']}: missing {e['art']}" for e in loaded["endings.json"]["endings"] if not (ROOT / e["art"].removeprefix("res://")).exists()]


def main():
    errors = []
    files = [
        "lines.json", "stations.json", "services.json", "balance.json",
        "rules.json", "anomalies.json", "entities.json", "items.json",
        "endings.json", "lore/messages.json", "lore/lost_items.json", "lore/prologue.json",
        "guide.json", "sounds.json", "scenery.json", "commuters.json",
    ]
    loaded = {}
    for f in files:
        try:
            d = load(f)
            if "schema_version" not in d:
                errors.append(f"{f}: missing schema_version")
            loaded[f] = d
        except Exception as exc:
            errors.append(f"{f}: failed to parse: {exc}")

    if errors:
        print("\n".join(errors))
        sys.exit(1)

    stations_by_code = {}
    for st in loaded["stations.json"]["stations"]:
        code = st["code"]
        if code in stations_by_code:
            errors.append(f"Duplicate station code: {code}")
        for lang in ("en", "hi", "mr"):
            if not st["name"].get(lang):
                errors.append(f"{code}: missing name.{lang}")
        if st["biome"] not in VALID_BIOMES:
            errors.append(f"{code}: invalid biome {st['biome']}")
        if st["platform_kit"] not in VALID_KITS:
            errors.append(f"{code}: invalid platform_kit {st['platform_kit']}")
        stations_by_code[code] = st

    lines_by_id = {}
    for line in loaded["lines.json"]["lines"]:
        lid = line["id"]
        lines_by_id[lid] = line
        if line["zero_km_station"] not in stations_by_code:
            errors.append(f"Line {lid}: unknown zero_km_station {line['zero_km_station']}")
        for br in line["branches"]:
            for code in br["stations"]:
                if code not in stations_by_code:
                    errors.append(f"Line {lid} branch {br['id']}: unknown station {code}")

    if len(loaded["rules.json"]["rules"]) < 15:
        errors.append("Expected at least 15 rules for Milestone 1")
    if len(loaded["anomalies.json"]["anomalies"]) < 20:
        errors.append("Expected at least 20 anomalies for Milestone 1")
    if len(loaded["entities.json"]["entities"]) < 4:
        errors.append("Expected at least 4 entities for Milestone 1")

    # Route smoke tests matching specs.md §16.1
    tests = [
        ("CSMT", "CLA", "slow", "HB", lambda p: any(s == "HB_MAIN" for _, s in p)),
        ("CCG", "CSMT", "slow", "", lambda p: any(c == "DDR" for c, _ in p)),
        ("TNA", "VSH", "slow", "", lambda p: any(s.startswith("TH_") for _, s in p)),
        ("NEU", "URAN", "slow", "", lambda p: any(s.startswith("UR_") for _, s in p)),
        ("CCG", "BVI", "fast", "", lambda p: any(s == "WR_FAST" for _, s in p)),
        ("NRL", "MTHN", "slow", "", lambda p: any(s == "MTH_TOY" for _, s in p)),
    ]
    for a, b, mode, pref, pred in tests:
        res = find_route(stations_by_code, lines_by_id, loaded["services.json"], a, b, mode, pref)
        if res is None:
            errors.append(f"Route {a} -> {b} ({mode}) not found")
        else:
            path, (cost, tr, km) = res
            if not pred(path):
                errors.append(f"Route {a} -> {b} ({mode}) failed predicate: {path}")
            else:
                print(f"OK {a} -> {b} ({mode}): {len(path)} steps, {tr} transfers, {km:.1f} km, ~{cost:.0f} min")

    check_references(loaded, errors)

    if errors:
        print("VALIDATION FAILED:")
        for e in errors:
            print("  -", e)
        sys.exit(1)

    print(
        f"ALL DATA VALID: {len(lines_by_id)} lines, {len(stations_by_code)} stations, "
        f"{len(loaded['rules.json']['rules'])} rules, {len(loaded['anomalies.json']['anomalies'])} anomalies, "
        f"{len(loaded['entities.json']['entities'])} entities."
    )


if __name__ == "__main__":
    main()
