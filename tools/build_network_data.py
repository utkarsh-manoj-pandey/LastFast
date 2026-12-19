#!/usr/bin/env python3
"""Generates data/lines.json, data/services.json, and data/stations.json for LAST FAST.

All km/timetable_min values are approximate interpolations from README.md §4.3
anchors and are marked verified: false until checked against public timetables.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"

# (code, en, hi, mr, official_code, fast_lines, biome, kit, tags)
# Coordinates are assigned in normalized [0.05..0.95] map space below.

STATION_META = {
    # Western Line (CCG -> DRD)
    "CCG": ("Churchgate", "चर्चगेट", "चर्चगेट", True, ["WR"], "sea_front", "terminus", ["terminus"]),
    "MEL": ("Marine Lines", "मरीन लाइन्स", "मरीन लाईन्स", True, [], "sea_front", "open_long", ["water"]),
    "CYR": ("Charni Road", "चरनी रोड", "चर्नी रोड", True, [], "sea_front", "open_long", ["water"]),
    "GTR": ("Grant Road", "ग्रांट रोड", "ग्रँट रोड", True, [], "city_dense", "covered_long", []),
    "BCT": ("Mumbai Central", "मुंबई सेंट्रल", "मुंबई सेंट्रल", True, ["WR"], "city_dense", "covered_long", ["hero_like"]),
    "MX": ("Mahalaxmi", "महालक्ष्मी", "महालक्ष्मी", True, [], "mill_district", "covered_long", []),
    "PL": ("Lower Parel", "लोअर परेल", "लोअर परळ", True, [], "mill_district", "covered_long", []),
    "PBHD": ("Prabhadevi", "प्रभादेवी", "प्रभादेवी", True, [], "mill_district", "covered_long", []),
    "DDR": ("Dadar", "दादर", "दादर", True, ["WR", "CR"], "city_dense", "covered_long", ["crowded"]),
    "MRU": ("Matunga Road", "माटुंगा रोड", "माटुंगा रोड", True, [], "city_dense", "covered_short", []),
    "MM": ("Mahim", "माहिम", "माहीम", True, [], "creek_bridge", "covered_long", ["water"]),
    "BA": ("Bandra", "बांद्रा", "वांद्रे", True, ["WR"], "creek_bridge", "covered_long", ["water", "crowded"]),
    "KHAR": ("Khar Road", "खार रोड", "खार रोड", True, [], "city_dense", "covered_long", []),
    "STC": ("Santacruz", "सांताक्रूज़", "सांताक्रूझ", True, [], "city_dense", "covered_long", []),
    "VLP": ("Vile Parle", "विले पार्ले", "विले पार्ले", True, [], "city_dense", "covered_long", []),
    "ADH": ("Andheri", "अंधेरी", "अंधेरी", True, ["WR"], "city_dense", "covered_long", ["crowded"]),
    "JOS": ("Jogeshwari", "जोगेश्वरी", "जोगेश्वरी", True, [], "city_dense", "covered_long", []),
    "RMAR": ("Ram Mandir", "राम मंदिर", "राम मंदिर", True, [], "city_dense", "open_long", []),
    "GMN": ("Goregaon", "गोरेगांव", "गोरेगाव", True, ["WR"], "city_dense", "covered_long", []),
    "MDD": ("Malad", "मलाड", "मालाड", True, [], "city_dense", "covered_long", []),
    "KILE": ("Kandivali", "कांदिवली", "कांदिवली", True, [], "city_dense", "covered_long", []),
    "BVI": ("Borivali", "बोरीवली", "बोरीवली", True, ["WR"], "city_dense", "covered_long", ["crowded"]),
    "DIC": ("Dahisar", "दहिसर", "दहिसर", True, [], "city_dense", "covered_long", []),
    "MIRA": ("Mira Road", "मीरा रोड", "मीरा रोड", True, [], "creek_bridge", "covered_long", ["water"]),
    "BYR": ("Bhayandar", "भायंदर", "भाईंदर", True, ["WR"], "creek_bridge", "covered_long", ["water"]),
    "NIG": ("Naigaon", "नायगांव", "नायगाव", True, [], "creek_bridge", "open_long", ["water"]),
    "BSR": ("Vasai Road", "वसई रोड", "वसई रोड", True, ["WR"], "far_north_fields", "covered_long", []),
    "NSP": ("Nallasopara", "नालासोपारा", "नालासोपारा", True, [], "far_north_fields", "covered_long", []),
    "VR": ("Virar", "विरार", "विरार", True, ["WR"], "far_north_fields", "covered_long", ["crowded"]),
    "VTN": ("Vaitarna", "वैतरणा", "वैतरणा", True, [], "creek_bridge", "open_short", ["water", "dark"]),
    "SAH": ("Saphale", "सफाले", "सफाळे", True, [], "far_north_fields", "open_short", ["dark"]),
    "KLV": ("Kelve Road", "केलवे रोड", "केळवे रोड", True, [], "far_north_fields", "open_short", ["dark"]),
    "PLG": ("Palghar", "पालघर", "पालघर", True, ["WR"], "far_north_fields", "covered_short", []),
    "UOI": ("Umroli", "उमरोली", "उमरोळी", True, [], "far_north_fields", "open_short", ["dark"]),
    "BOR": ("Boisar", "बोईसर", "बोईसर", True, ["WR"], "far_north_fields", "covered_short", []),
    "VGN": ("Vangaon", "वाणगांव", "वाणगाव", True, [], "far_north_fields", "open_short", ["dark"]),
    "DRD": ("Dahanu Road", "डहाणू रोड", "डहाणू रोड", True, ["WR"], "far_north_fields", "terminus", ["terminus", "dark"]),

    # Central Line (CSMT -> KYN -> KSRA / KHPI)
    "CSMT": ("CSMT", "सीएसएमटी", "सीएसएमटी", True, ["CR"], "victorian_terminus", "terminus", ["terminus", "harbour_start"]),
    "MSD": ("Masjid Bunder", "मस्जिद बंदर", "मशीद बंदर", True, [], "harbour_docks", "covered_short", []),
    "SNRD": ("Sandhurst Road", "सैंडहर्स्ट रोड", "सँडहर्स्ट रोड", True, [], "harbour_docks", "elevated", []),
    "BY": ("Byculla", "भायखला", "भायखळा", True, ["CR"], "mill_district", "covered_long", []),
    "CHG": ("Chinchpokli", "चिंचपोकली", "चिंचपोकळी", True, [], "mill_district", "open_short", []),
    "CRD": ("Currey Road", "करी रोड", "करी रोड", True, [], "mill_district", "open_short", []),
    "PR": ("Parel", "परेल", "परळ", True, [], "mill_district", "covered_long", []),
    "MTN": ("Matunga", "माटुंगा", "माटुंगा", True, [], "city_dense", "covered_short", []),
    "SIN": ("Sion", "सायन", "शीव", True, [], "city_dense", "covered_long", []),
    "CLA": ("Kurla", "कुर्ला", "कुर्ला", True, ["CR"], "city_dense", "covered_long", ["crowded"]),
    "VVH": ("Vidyavihar", "विद्याविहार", "विद्याविहार", True, [], "city_dense", "open_long", []),
    "GC": ("Ghatkopar", "घाटकोपर", "घाटकोपर", True, ["CR"], "city_dense", "covered_long", ["crowded"]),
    "VK": ("Vikhroli", "विखरोली", "विक्रोळी", True, [], "city_dense", "covered_long", []),
    "KJMG": ("Kanjurmarg", "कांजुरमार्ग", "कांजूरमार्ग", True, [], "mangrove_saltpan", "open_long", []),
    "BND": ("Bhandup", "भांडुप", "भांडुप", True, [], "city_dense", "covered_long", []),
    "NHU": ("Nahur", "नाहूर", "नाहूर", True, [], "city_dense", "open_short", []),
    "MLND": ("Mulund", "मुलुंड", "मुलुंड", True, ["CR"], "city_dense", "covered_long", []),
    "TNA": ("Thane", "ठाणे", "ठाणे", True, ["CR"], "tunnel_hills", "covered_long", ["crowded"]),
    "KLVA": ("Kalwa", "कलवा", "कळवा", True, [], "tunnel_hills", "open_long", []),
    "MBQ": ("Mumbra", "मुंब्रा", "मुंब्रा", True, [], "tunnel_hills", "open_long", ["tunnel"]),
    "DIVA": ("Diva", "दिवा", "दिवा", True, ["CR"], "tunnel_hills", "covered_long", []),
    "KOPR": ("Kopar", "कोपर", "कोपर", True, [], "city_dense", "open_long", []),
    "DI": ("Dombivli", "डोंबिवली", "डोंबिवली", True, ["CR"], "city_dense", "covered_long", ["crowded"]),
    "THK": ("Thakurli", "ठाकुर्ली", "ठाकुर्ली", True, [], "city_dense", "open_short", []),
    "KYN": ("Kalyan", "कल्याण", "कल्याण", True, ["CR"], "city_dense", "covered_long", ["crowded"]),

    # Kasara branch
    "SHAD": ("Shahad", "शहाड", "शहाड", True, [], "midc_industrial", "open_short", []),
    "ABY": ("Ambivli", "आंबिवली", "आंबिवली", True, [], "rural_karjat", "open_short", []),
    "TLA": ("Titwala", "टिटवाला", "टिटवाळा", True, ["CR"], "rural_karjat", "covered_short", []),
    "KDV": ("Khadavli", "खडवली", "खडवली", True, [], "ghats_forest", "open_short", ["dark"]),
    "VSD": ("Vashind", "वासिंद", "वाशिंद", True, [], "ghats_forest", "open_short", ["dark"]),
    "ASO": ("Asangaon", "आसनगांव", "आसनगाव", True, ["CR"], "ghats_forest", "covered_short", ["dark"]),
    "ATG": ("Atgaon", "आटगांव", "आटगाव", True, [], "ghats_forest", "open_short", ["dark"]),
    "THS": ("Thansit", "थानसीट", "थानसीट", True, [], "ghats_forest", "open_short", ["dark"]),
    "KE": ("Khardi", "खर्डी", "खर्डी", True, [], "ghats_forest", "open_short", ["dark"]),
    "OMB": ("Umbermali", "उंबरमाली", "उंबरमाळी", True, [], "ghats_forest", "open_short", ["dark"]),
    "KSRA": ("Kasara", "कसारा", "कसारा", True, ["CR"], "ghats_forest", "terminus", ["terminus", "dark"]),

    # Khopoli branch
    "VLDI": ("Vitthalwadi", "विठ्ठलवाड़ी", "विठ्ठलवाडी", True, [], "city_dense", "open_short", []),
    "ULNR": ("Ulhasnagar", "उल्हासनगर", "उल्हासनगर", True, [], "city_dense", "covered_short", []),
    "ABH": ("Ambernath", "अंबरनाथ", "अंबरनाथ", True, ["CR"], "midc_industrial", "covered_long", []),
    "BUD": ("Badlapur", "बदलापुर", "बदलापूर", True, ["CR"], "rural_karjat", "covered_long", []),
    "VGI": ("Vangani", "वांगनी", "वांगणी", True, [], "rural_karjat", "open_short", ["dark"]),
    "SHLU": ("Shelu", "शेलू", "शेलू", True, [], "rural_karjat", "open_short", ["dark"]),
    "NRL": ("Neral", "नेरळ", "नेरळ", True, ["CR"], "rural_karjat", "covered_short", []),
    "BVS": ("Bhivpuri Road", "भिवपुरी रोड", "भिवपुरी रोड", True, [], "ghats_forest", "open_short", ["dark"]),
    "KJT": ("Karjat", "कर्जत", "कर्जत", True, ["CR"], "rural_karjat", "covered_long", []),
    "PDI": ("Palasdhari", "पळसधरी", "पळसधरी", True, [], "ghats_forest", "open_short", ["dark"]),
    "KLY": ("Kelavli", "केलवली", "केळवली", True, [], "ghats_forest", "open_short", ["dark"]),
    "DLV": ("Dolavli", "डोलवली", "डोलवली", True, [], "ghats_forest", "open_short", ["dark"]),
    "LWJ": ("Lowjee", "लौजी", "लौजी", True, [], "ghats_forest", "open_short", ["dark"]),
    "KHPI": ("Khopoli", "खोपोली", "खोपोली", True, ["CR"], "ghats_forest", "terminus", ["terminus", "dark"]),

    # Harbour Line (CSMT -> PNVL)
    "DKRD": ("Dockyard Road", "डॉकयार्ड रोड", "डॉकयार्ड रोड", True, [], "harbour_docks", "open_long", ["docks"]),
    "RRD": ("Reay Road", "रे रोड", "रे रोड", True, [], "harbour_docks", "open_long", ["docks"]),
    "CTGN": ("Cotton Green", "कॉटन ग्रीन", "कॉटन ग्रीन", True, [], "harbour_docks", "covered_short", ["docks"]),
    "SVE": ("Sewri", "शिवड़ी", "शिवडी", True, [], "harbour_docks", "open_long", ["docks", "water"]),
    "VDLR": ("Vadala Road", "वडाला रोड", "वडाळा रोड", True, [], "harbour_docks", "island", ["docks"]),
    "GTBN": ("GTB Nagar", "जीटीबी नगर", "जीटीबी नगर", True, [], "harbour_docks", "covered_short", []),
    "CHF": ("Chunabhatti", "चुनाभट्टी", "चुनाभट्टी", True, [], "mangrove_saltpan", "open_short", []),
    "TKNG": ("Tilak Nagar", "तिलक नगर", "टिळक नगर", True, [], "city_dense", "open_short", []),
    "CMBR": ("Chembur", "चेम्बूर", "चेंबूर", True, [], "midc_industrial", "covered_long", []),
    "GV": ("Govandi", "गोवंडी", "गोवंडी", True, [], "mangrove_saltpan", "open_short", []),
    "MNKD": ("Mankhurd", "मानखुर्द", "मानखुर्द", True, [], "creek_bridge", "covered_short", ["water"]),
    "VSH": ("Vashi", "वाशी", "वाशी", True, [], "navi_mumbai", "covered_long", ["water"]),
    "SNCR": ("Sanpada", "सानपाड़ा", "सानपाडा", True, [], "navi_mumbai", "covered_short", []),
    "JNJ": ("Juinagar", "जुईनगर", "जुईनगर", True, [], "navi_mumbai", "covered_short", []),
    "NEU": ("Nerul", "नेरूल", "नेरूळ", True, [], "navi_mumbai", "covered_long", []),
    "SWDV": ("Seawoods-Darave", "सीवुड्स-दारावे", "सीवूड्स-दारावे", True, [], "navi_mumbai", "covered_long", []),
    "CBD": ("Belapur CBD", "बेलापुर सीबीडी", "बेलापूर सीबीडी", True, [], "navi_mumbai", "covered_long", []),
    "KHAG": ("Kharghar", "खारघर", "खारघर", True, [], "navi_mumbai", "covered_long", []),
    "MANR": ("Manasarovar", "मानसरोवर", "मानसरोवर", True, [], "mangrove_saltpan", "open_long", []),
    "KNDS": ("Khandeshwar", "खांदेश्वर", "खांदेश्वर", True, [], "mangrove_saltpan", "open_long", []),
    "PNVL": ("Panvel", "पनवेल", "पनवेल", True, [], "navi_mumbai", "terminus", ["terminus"]),

    # Harbour West extra
    "KCE": ("King's Circle", "किंग्स सर्कल", "किंग्ज सर्कल", True, [], "city_dense", "elevated", []),

    # Trans-Harbour extra
    "AIRL": ("Airoli", "ऐरोली", "ऐरोली", True, [], "midc_industrial", "covered_long", []),
    "RABE": ("Rabale", "रबाळे", "रबाळे", True, [], "midc_industrial", "covered_short", []),
    "GNSL": ("Ghansoli", "घनसोली", "घनसोली", True, [], "midc_industrial", "covered_short", []),
    "KPHN": ("Kopar Khairane", "कोपर खैरणे", "कोपर खैरणे", True, [], "midc_industrial", "covered_long", []),
    "TUH": ("Turbhe", "तुर्भे", "तुर्भे", True, [], "midc_industrial", "covered_long", []),

    # Uran Line
    "TGR": ("Targhar", "तरघर", "तरघर", False, [], "half_built", "half_built", ["under_construction"]),
    "BMDG": ("Bamandongari", "बामनडोंगरी", "बामणडोंगरी", False, [], "half_built", "half_built", ["under_construction"]),
    "KHKP": ("Kharkopar", "खारकोपर", "खारकोपर", False, [], "half_built", "half_built", ["under_construction"]),
    "GAVN": ("Gavan", "गवण", "गव्हाण", False, [], "half_built", "half_built", ["under_construction"]),
    "RNPD": ("Ranjanpada", "रंजनपाड़ा", "रंजनपाडा", False, [], "half_built", "half_built", ["under_construction"]),
    "NHSV": ("Nhava Sheva", "न्हावा शेवा", "न्हावा शेवा", False, [], "half_built", "half_built", ["under_construction"]),
    "DRNG": ("Dronagiri", "द्रोणगिरी", "द्रोणगिरी", False, [], "half_built", "half_built", ["under_construction"]),
    "URAN": ("Uran", "उरण", "उरण", False, [], "half_built", "terminus", ["under_construction", "terminus"]),

    # Indian Rail corridor (Vasai-Diva-Panvel-Roha)
    "JCNR": ("Juchandra", "जूचंद्रा", "जुचंद्र", False, [], "freight_corridor", "open_short", ["freight"]),
    "KMNR": ("Kaman Road", "कामन रोड", "कामन रोड", False, [], "freight_corridor", "open_short", ["freight"]),
    "KHBV": ("Kharbao", "खारबाव", "खारबाव", False, [], "freight_corridor", "open_short", ["freight"]),
    "BIRD": ("Bhiwandi Road", "भिवंडी रोड", "भिवंडी रोड", True, [], "freight_corridor", "covered_short", ["freight"]),
    "DTVL": ("Dativali", "दातीवली", "दातिवली", False, [], "freight_corridor", "open_short", ["freight"]),
    "NIIJ": ("Nilaje", "निलजे", "निळजे", False, [], "freight_corridor", "open_short", ["freight"]),
    "TPND": ("Taloja Panchnand", "तळोजा पांचनंद", "तळोजा पांचनंद", True, [], "freight_corridor", "open_short", ["freight"]),
    "NVRD": ("Navade Road", "नावडे रोड", "नावडे रोड", False, [], "freight_corridor", "open_short", ["freight"]),
    "KLMC": ("Kalamboli", "कळंबोली", "कळंबोली", False, [], "freight_corridor", "open_short", ["freight"]),
    "SMNE": ("Somatne", "सोमाटणे", "सोमाटणे", True, [], "freight_corridor", "open_short", ["freight"]),
    "RSYI": ("Rasayani", "रसायनी", "रसायनी", True, [], "freight_corridor", "open_short", ["freight"]),
    "APTA": ("Apta", "आपटा", "आपटा", True, [], "freight_corridor", "open_short", ["freight"]),
    "JITE": ("Jite", "जिते", "जिते", True, [], "freight_corridor", "open_short", ["freight"]),
    "HMRR": ("Hamrapur", "हमरापुर", "हमरापूर", True, [], "freight_corridor", "open_short", ["freight"]),
    "PEN": ("Pen", "पेण", "पेण", True, [], "freight_corridor", "covered_short", ["freight"]),
    "KASU": ("Kasu", "कासू", "कासू", True, [], "freight_corridor", "open_short", ["freight"]),
    "NGTN": ("Nagothane", "नागोठणे", "नागोठणे", True, [], "freight_corridor", "open_short", ["freight"]),
    "ROHA": ("Roha", "रोहा", "रोहा", True, [], "freight_corridor", "terminus", ["freight", "terminus"]),

    # Metro 1
    "VERS": ("Versova", "वर्सोवा", "वर्सोवा", False, [], "metro_elevated", "elevated", []),
    "DNN": ("D N Nagar", "डी एन नगर", "डी एन नगर", False, [], "metro_elevated", "elevated", []),
    "AZN": ("Azad Nagar", "आज़ाद नगर", "आझाद नगर", False, [], "metro_elevated", "elevated", []),
    "WEH": ("Western Express Hwy", "वेस्टर्न एक्सप्रेस हाईवे", "वेस्टर्न एक्सप्रेस हायवे", False, [], "metro_elevated", "elevated", []),
    "CHKL": ("Chakala", "चकाला", "चकाला", False, [], "metro_elevated", "elevated", []),
    "APRD": ("Airport Road", "एयरपोर्ट रोड", "एअरपोर्ट रोड", False, [], "metro_elevated", "elevated", []),
    "MRLN": ("Marol Naka", "मरोळ नाका", "मरोळ नाका", False, [], "metro_elevated", "elevated", []),
    "SKNK": ("Saki Naka", "साकी नाका", "साकी नाका", False, [], "metro_elevated", "elevated", []),
    "ASLP": ("Asalpha", "असल्फा", "असल्फा", False, [], "metro_elevated", "elevated", []),
    "JGNT": ("Jagruti Nagar", "जागृति नगर", "जागृती नगर", False, [], "metro_elevated", "elevated", []),

    # Monorail
    "VNPM": ("VNP Marg", "वीएनपी मार्ग", "व्हीएनपी मार्ग", False, [], "mono_elevated", "elevated", []),
    "FZTS": ("Fertilizer Township", "फर्टिलाइज़र टाउनशिप", "फर्टिलायझर टाउनशिप", False, [], "mono_elevated", "elevated", []),
    "BPCL": ("Bharat Petroleum", "भारत पेट्रोलियम", "भारत पेट्रोलियम", False, [], "mono_elevated", "elevated", []),
    "MSCL": ("Mysore Colony", "मैसूर कॉलोनी", "म्हैसूर कॉलनी", False, [], "mono_elevated", "elevated", []),
    "BHPK": ("Bhakti Park", "भक्ति पार्क", "भक्ती पार्क", False, [], "mono_elevated", "elevated", []),
    "WDPT": ("Wadala Depot", "वडाला डिपो", "वडाळा डेपो", False, [], "mono_elevated", "elevated", []),
    "ANTH": ("Antop Hill", "एंटॉप हिल", "अँटॉप हिल", False, [], "mono_elevated", "elevated", []),
    "AANG": ("Acharya Atre Nagar", "आचार्य अत्रे नगर", "आचार्य अत्रे नगर", False, [], "mono_elevated", "elevated", []),
    "WDBR": ("Wadala Bridge", "वडाला ब्रिज", "वडाळा ब्रिज", False, [], "mono_elevated", "elevated", []),
    "DDRE": ("Dadar East", "दादर पूर्व", "दादर पूर्व", False, [], "mono_elevated", "elevated", []),
    "NIGM": ("Naigaon Mono", "नायगांव मोनो", "नायगाव मोनो", False, [], "mono_elevated", "elevated", []),
    "AMBN": ("Ambedkar Nagar", "अंबेडकर नगर", "आंबेडकर नगर", False, [], "mono_elevated", "elevated", []),
    "MINT": ("Mint Colony", "मिंट कॉलोनी", "मिंट कॉलनी", False, [], "mono_elevated", "elevated", []),
    "SGMC": ("Sant Gadge Maharaj Chowk", "संत गाडगे महाराज चौक", "संत गाडगे महाराज चौक", False, [], "mono_elevated", "elevated", []),

    # Secret Matheran Hill Railway
    "JMPT": ("Jummapatti", "जुम्मापट्टी", "जुम्मापट्टी", False, [], "ghats_forest", "open_short", ["secret"]),
    "WTPT": ("Waterpipe", "वॉटरपाइप", "वॉटरपाईप", False, [], "ghats_forest", "open_short", ["secret"]),
    "AMLG": ("Aman Lodge", "अमन लॉज", "अमन लॉज", False, [], "ghats_forest", "open_short", ["secret"]),
    "MTHN": ("Matheran", "माथेरान", "माथेरान", False, [], "ghats_forest", "terminus", ["secret", "terminus"]),
}

HERO_STATIONS = {"CSMT", "DDR", "CLA", "TNA", "KYN", "ADH", "CCG", "PNVL", "VSH"}

LINES_DEF = [
    {
        "id": "WR",
        "name": {"en": "Western", "hi": "पश्चिम", "mr": "पश्चिम"},
        "color": "#3B82F6",
        "pattern": "solid",
        "zero_km_station": "CCG",
        "has_fast": True,
        "side_content": False,
        "unlock": None,
        "branches": [
            {
                "id": "WR_MAIN",
                "stations": [
                    "CCG", "MEL", "CYR", "GTR", "BCT", "MX", "PL", "PBHD", "DDR",
                    "MRU", "MM", "BA", "KHAR", "STC", "VLP", "ADH", "JOS", "RMAR",
                    "GMN", "MDD", "KILE", "BVI", "DIC", "MIRA", "BYR", "NIG", "BSR",
                    "NSP", "VR", "VTN", "SAH", "KLV", "PLG", "UOI", "BOR", "VGN", "DRD"
                ],
                "anchors": [
                    (0, 0.0, 0.0), (8, 10.2, 21.0), (21, 34.0, 59.0),
                    (26, 51.0, 85.0), (28, 60.0, 96.0), (36, 124.0, 170.0),
                ],
            }
        ],
    },
    {
        "id": "CR",
        "name": {"en": "Central", "hi": "मध्य", "mr": "मध्य"},
        "color": "#EF4444",
        "pattern": "solid",
        "zero_km_station": "CSMT",
        "has_fast": True,
        "side_content": False,
        "unlock": None,
        "branches": [
            {
                "id": "CR_MAIN",
                "stations": [
                    "CSMT", "MSD", "SNRD", "BY", "CHG", "CRD", "PR", "DDR", "MTN",
                    "SIN", "CLA", "VVH", "GC", "VK", "KJMG", "BND", "NHU", "MLND",
                    "TNA", "KLVA", "MBQ", "DIVA", "KOPR", "DI", "THK", "KYN"
                ],
                "anchors": [
                    (0, 0.0, 0.0), (7, 9.0, 18.0), (10, 15.5, 29.0),
                    (18, 33.0, 58.0), (21, 43.0, 70.0), (23, 48.0, 79.0), (25, 53.0, 88.0),
                ],
            },
            {
                "id": "CR_KASARA",
                "stations": [
                    "KYN", "SHAD", "ABY", "TLA", "KDV", "VSD", "ASO", "ATG",
                    "THS", "KE", "OMB", "KSRA"
                ],
                "total_km": 120.0,
                "total_min": 155.0,
                "start_km": 53.0,
                "start_min": 88.0,
            },
            {
                "id": "CR_KHOPOLI",
                "stations": [
                    "KYN", "VLDI", "ULNR", "ABH", "BUD", "VGI", "SHLU", "NRL",
                    "BVS", "KJT", "PDI", "KLY", "DLV", "LWJ", "KHPI"
                ],
                "total_km": 114.0,
                "total_min": 168.0,
                "start_km": 53.0,
                "start_min": 88.0,
            },
        ],
    },
    {
        "id": "HB",
        "name": {"en": "Harbour", "hi": "हार्बर", "mr": "हार्बर"},
        "color": "#10B981",
        "pattern": "solid",
        "zero_km_station": "CSMT",
        "has_fast": False,
        "side_content": False,
        "unlock": None,
        "branches": [
            {
                "id": "HB_MAIN",
                "stations": [
                    "CSMT", "MSD", "SNRD", "DKRD", "RRD", "CTGN", "SVE", "VDLR",
                    "GTBN", "CHF", "CLA", "TKNG", "CMBR", "GV", "MNKD", "VSH",
                    "SNCR", "JNJ", "NEU", "SWDV", "CBD", "KHAG", "MANR", "KNDS", "PNVL"
                ],
                "anchors": [
                    (0, 0.0, 0.0), (7, 9.0, 18.0), (10, 15.5, 29.0),
                    (15, 28.0, 48.0), (24, 68.0, 80.0),
                ],
            },
            {
                "id": "HB_WEST",
                "stations": [
                    "VDLR", "KCE", "MM", "BA", "KHAR", "STC", "VLP", "ADH",
                    "JOS", "RMAR", "GMN"
                ],
                "total_km": 32.0,
                "total_min": 52.0,
                "start_km": 9.0,
                "start_min": 18.0,
            },
        ],
    },
    {
        "id": "TH",
        "name": {"en": "Trans-Harbour", "hi": "ट्रांस-हार्बर", "mr": "ट्रान्स-हार्बर"},
        "color": "#A855F7",
        "pattern": "solid",
        "zero_km_station": "TNA",
        "has_fast": False,
        "side_content": False,
        "unlock": None,
        "branches": [
            {
                "id": "TH_VASHI",
                "stations": ["TNA", "AIRL", "RABE", "GNSL", "KPHN", "TUH", "SNCR", "VSH"],
                "total_km": 22.0,
                "total_min": 31.0,
                "start_km": 0.0,
                "start_min": 0.0,
            },
            {
                "id": "TH_PANVEL",
                "stations": [
                    "TUH", "JNJ", "NEU", "SWDV", "CBD", "KHAG", "MANR", "KNDS", "PNVL"
                ],
                "total_km": 39.0,
                "total_min": 52.0,
                "start_km": 16.0,
                "start_min": 22.0,
            },
        ],
    },
    {
        "id": "UR",
        "name": {"en": "Uran", "hi": "उरण", "mr": "उरण"},
        "color": "#94A3B8",
        "pattern": "dashed",
        "zero_km_station": "NEU",
        "has_fast": False,
        "side_content": False,
        "unlock": None,
        "branches": [
            {
                "id": "UR_NERUL",
                "stations": ["NEU", "SWDV", "BMDG"],
                "total_km": 9.0,
                "total_min": 14.0,
                "start_km": 0.0,
                "start_min": 0.0,
            },
            {
                "id": "UR_BELAPUR",
                "stations": ["CBD", "TGR", "BMDG"],
                "total_km": 8.0,
                "total_min": 12.0,
                "start_km": 0.0,
                "start_min": 0.0,
            },
            {
                "id": "UR_MAIN",
                "stations": ["BMDG", "KHKP", "GAVN", "RNPD", "NHSV", "DRNG", "URAN"],
                "total_km": 27.0,
                "total_min": 42.0,
                "start_km": 9.0,
                "start_min": 14.0,
            },
        ],
    },
    {
        "id": "IR",
        "name": {"en": "Indian Rail Corridor", "hi": "इंडियन रेल कॉरिडोर", "mr": "इंडियन रेल कॉरिडॉर"},
        "color": "#38BDF8",
        "pattern": "dotted",
        "zero_km_station": "BSR",
        "has_fast": False,
        "side_content": False,
        "unlock": None,
        "branches": [
            {
                "id": "IR_MAIN",
                "stations": [
                    "BSR", "JCNR", "KMNR", "KHBV", "BIRD", "KOPR", "DIVA",
                    "DTVL", "NIIJ", "TPND", "NVRD", "KLMC", "PNVL", "SMNE",
                    "RSYI", "APTA", "JITE", "HMRR", "PEN", "KASU", "NGTN", "ROHA"
                ],
                "total_km": 118.0,
                "total_min": 175.0,
                "start_km": 0.0,
                "start_min": 0.0,
            }
        ],
    },
    {
        "id": "M1",
        "name": {"en": "Metro Line 1", "hi": "मेट्रो लाइन 1", "mr": "मेट्रो मार्ग 1"},
        "color": "#FACC15",
        "pattern": "solid",
        "zero_km_station": "VERS",
        "has_fast": False,
        "side_content": True,
        "unlock": "unlock_metro",
        "branches": [
            {
                "id": "M1_MAIN",
                "stations": [
                    "VERS", "DNN", "AZN", "ADH", "WEH", "CHKL", "APRD",
                    "MRLN", "SKNK", "ASLP", "JGNT", "GC"
                ],
                "total_km": 11.4,
                "total_min": 21.0,
                "start_km": 0.0,
                "start_min": 0.0,
            }
        ],
    },
    {
        "id": "MONO",
        "name": {"en": "Monorail", "hi": "मोनोरेल", "mr": "मोनोरेल"},
        "color": "#FB923C",
        "pattern": "dashed",
        "zero_km_station": "CMBR",
        "has_fast": False,
        "side_content": True,
        "unlock": "unlock_mono",
        "branches": [
            {
                "id": "MONO_MAIN",
                "stations": [
                    "CMBR", "VNPM", "FZTS", "BPCL", "MSCL", "BHPK", "WDPT",
                    "GTBN", "ANTH", "AANG", "WDBR", "DDRE", "NIGM", "AMBN",
                    "MINT", "PL", "SGMC"
                ],
                "total_km": 19.5,
                "total_min": 42.0,
                "start_km": 0.0,
                "start_min": 0.0,
            }
        ],
    },
    {
        "id": "MTH",
        "name": {"en": "Matheran Hill Railway", "hi": "माथेरान हिल रेलवे", "mr": "माथेरान हिल रेल्वे"},
        "color": "#E2E8F0",
        "pattern": "dotted",
        "zero_km_station": "NRL",
        "has_fast": False,
        "side_content": True,
        "unlock": "unlock_matheran",
        "branches": [
            {
                "id": "MTH_MAIN",
                "stations": ["NRL", "JMPT", "WTPT", "AMLG", "MTHN"],
                "total_km": 20.0,
                "total_min": 110.0,
                "start_km": 0.0,
                "start_min": 0.0,
            }
        ],
    },
]

SERVICES = [
    {"id": "WR_SLOW", "line": "WR", "mode": "slow", "branches": ["WR_MAIN"], "stops": "all"},
    {"id": "WR_FAST", "line": "WR", "mode": "fast", "branches": ["WR_MAIN"], "stops": "fast_halt"},
    {"id": "CR_MAIN_SLOW", "line": "CR", "mode": "slow", "branches": ["CR_MAIN"], "stops": "all"},
    {"id": "CR_MAIN_FAST", "line": "CR", "mode": "fast", "branches": ["CR_MAIN"], "stops": "fast_halt"},
    {"id": "CR_KASARA_SLOW", "line": "CR", "mode": "slow", "branches": ["CR_MAIN", "CR_KASARA"], "stops": "all"},
    {"id": "CR_KHOPOLI_SLOW", "line": "CR", "mode": "slow", "branches": ["CR_MAIN", "CR_KHOPOLI"], "stops": "all"},
    {"id": "HB_MAIN", "line": "HB", "mode": "slow", "branches": ["HB_MAIN"], "stops": "all"},
    {"id": "HB_WEST", "line": "HB", "mode": "slow", "branches": ["HB_WEST"], "stops": "all"},
    {"id": "TH_VASHI", "line": "TH", "mode": "slow", "branches": ["TH_VASHI"], "stops": "all"},
    {"id": "TH_PANVEL", "line": "TH", "mode": "slow", "branches": ["TH_VASHI", "TH_PANVEL"], "stops": "all"},
    {"id": "UR_NERUL", "line": "UR", "mode": "slow", "branches": ["UR_NERUL", "UR_MAIN"], "stops": "all"},
    {"id": "UR_BELAPUR", "line": "UR", "mode": "slow", "branches": ["UR_BELAPUR", "UR_MAIN"], "stops": "all"},
    {"id": "IR_CORRIDOR", "line": "IR", "mode": "slow", "branches": ["IR_MAIN"], "stops": "all"},
    {"id": "M1_SLOW", "line": "M1", "mode": "slow", "branches": ["M1_MAIN"], "stops": "all"},
    {"id": "MONO_SLOW", "line": "MONO", "mode": "slow", "branches": ["MONO_MAIN"], "stops": "all"},
    {"id": "MTH_TOY", "line": "MTH", "mode": "slow", "branches": ["MTH_MAIN"], "stops": "all"},
]


def _interp_anchor(idx, anchors):
    for i in range(len(anchors) - 1):
        i0, k0, m0 = anchors[i]
        i1, k1, m1 = anchors[i + 1]
        if i0 <= idx <= i1:
            t = (idx - i0) / max(1, i1 - i0)
            return round(k0 + t * (k1 - k0), 1), int(round(m0 + t * (m1 - m0)))
    return anchors[-1][1], int(round(anchors[-1][2]))


def build_stations():
    stations = {}
    for line in LINES_DEF:
        lid = line["id"]
        for br in line["branches"]:
            st_list = br["stations"]
            n = max(1, len(st_list) - 1)
            for idx, code in enumerate(st_list):
                if "anchors" in br:
                    km, mins = _interp_anchor(idx, br["anchors"])
                else:
                    t = idx / n
                    km = round(br["start_km"] + t * (br["total_km"] - br["start_km"]), 1)
                    mins = int(round(br["start_min"] + t * (br["total_min"] - br["start_min"])))
                if code not in stations:
                    en, hi, mr, official, fast_lines, biome, kit, tags = STATION_META[code]
                    stations[code] = {
                        "code": code,
                        "official_code": official,
                        "name": {"en": en, "hi": hi, "mr": mr},
                        "lines": [],
                        "km": {},
                        "timetable_min": {},
                        "fast_halt": {},
                        "interchange": False,
                        "hero": code in HERO_STATIONS,
                        "biome": biome,
                        "platform_kit": kit,
                        "platforms": 4 if code in HERO_STATIONS else 2,
                        "door_side": {},
                        "fob_layout": f"fob_{code.lower()}" if code in HERO_STATIONS else None,
                        "tags": list(tags),
                        "verified": False,
                    }
                st = stations[code]
                if lid not in st["lines"]:
                    st["lines"].append(lid)
                if lid not in st["km"]:
                    st["km"][lid] = km
                if lid not in st["timetable_min"]:
                    st["timetable_min"][lid] = mins
                if line["has_fast"]:
                    st["fast_halt"][lid] = lid in STATION_META[code][4]
                st["door_side"][f"{br['id']}:up"] = "left"
                st["door_side"][f"{br['id']}:down"] = "right"

    for st in stations.values():
        st["interchange"] = len(st["lines"]) > 1 or st["code"] in {"VDLR", "KYN", "NRL", "BMDG", "TUH"}

    # Harbour CSMT -> Kurla special platform polish matching Milestone 1
    hb_left = {"CSMT", "MSD", "SNRD", "DKRD", "RRD", "CTGN", "SVE", "VDLR", "GTBN", "CHF", "CLA"}
    for code in hb_left:
        if code in stations:
            stations[code]["door_side"]["HB_MAIN:up"] = "left"
            stations[code]["door_side"]["HB_MAIN:down"] = "left" if code in {"CSMT", "VDLR"} else "right"

    return list(stations.values())


def build_lines_out():
    out = []
    for line in LINES_DEF:
        entry = {
            "id": line["id"],
            "name": line["name"],
            "color": line["color"],
            "pattern": line["pattern"],
            "zero_km_station": line["zero_km_station"],
            "has_fast": line["has_fast"],
            "side_content": line["side_content"],
            "unlock": line["unlock"],
            "branches": [
                {"id": br["id"], "stations": br["stations"]} for br in line["branches"]
            ],
        }
        out.append(entry)
    return out


def main():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    stations = build_stations()
    lines_out = build_lines_out()

    (DATA_DIR / "lines.json").write_text(
        json.dumps({"schema_version": 1, "lines": lines_out}, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    (DATA_DIR / "stations.json").write_text(
        json.dumps({"schema_version": 1, "stations": stations}, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    (DATA_DIR / "services.json").write_text(
        json.dumps(
            {
                "schema_version": 1,
                "services": SERVICES,
                "transfer_penalty_min": 8,
                "same_station_transfer_min": 4,
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"Wrote {len(lines_out)} lines, {len(SERVICES)} services, {len(stations)} stations.")


if __name__ == "__main__":
    main()
