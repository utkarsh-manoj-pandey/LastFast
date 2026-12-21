<p align="center">
  <img src="docs/images/banner.svg" alt="LAST FAST — a station indicator board reads 00:00 S ??? 13 above a night train whose 13th coach glows red" width="100%">
</p>

# LAST FAST — *Aakhri Local*

> 🚧 **Status: pre-production (design phase).** No playable build yet. Star/watch the repo to follow along.

> *"Ghar pahunch ke message karna."*
> *"Text me when you reach home."*

**LAST FAST** is an open-source, single-player, first-person horror game set on the **last local train of the night in Mumbai**.
You pick **any route, from any station**, across the Mumbai Suburban Rail network. Then you try to get home.

The train has **13 coaches**. Mumbai locals have 9, 12 or 15.

---

## Table of Contents

1. [Vision & Pillars](#1-vision--pillars)
2. [The Intro Story](#2-the-intro-story)
3. [The Lore (Spoilers for Developers)](#3-the-lore-spoilers-for-developers)
4. [Route Selection — The Whole Network](#4-route-selection--the-whole-network)
5. [Gameplay](#5-gameplay)
6. [Entities — Who Rides the Last Local](#6-entities--who-rides-the-last-local)
7. [Line Biomes — Every Line Feels Different](#7-line-biomes--every-line-feels-different)
8. [The End Game & All Endings](#8-the-end-game--all-endings)
9. [Graphics — Beautiful on a Potato](#9-graphics--beautiful-on-a-potato)
10. [Audio — The Real Star](#10-audio--the-real-star)
11. [Performance Budget](#11-performance-budget)
12. [Technical Architecture](#12-technical-architecture)
13. [Station Data Format](#13-station-data-format)
14. [Repository Structure](#14-repository-structure)
15. [Roadmap](#15-roadmap)
16. [Controls](#16-controls)
17. [Accessibility & Settings](#17-accessibility--settings)
18. [Localization](#18-localization)
19. [Content, Sensitivity & Legal Notes](#19-content-sensitivity--legal-notes)
20. [Contributing](#20-contributing)
21. [License](#21-license)

---

## 1. Vision & Pillars

### One-line pitch
*A rule-based, atmospheric horror game where every Mumbaikar's most ordinary ritual — catching the last train home — becomes a fight to stay awake, stay on the right train, and stay yourself.*

### Design pillars

| Pillar | What it means in practice |
|---|---|
| **Familiar first, then wrong** | Everything starts *exactly* like a real night ride: the tubelights, the fans, the open doors, the announcement in three languages. Horror comes from small things going wrong, not from jump-scares every 10 seconds. |
| **Sound is half the game** | Players should be able to play with their eyes closed for stretches. The rhythm of the rail joints, the announcements and the silence carry information. |
| **Runs on any laptop** | A 2016 laptop with integrated graphics and 4 GB RAM must run it smoothly. Low-poly, fog, strong art direction — never brute-force graphics. |
| **The network is the level select** | Your chosen route *is* your difficulty, your story and your map. Dadar → Bandra is a 15-minute nightmare. Churchgate → Dahanu Road is a 2-hour descent. |
| **Every run teaches you something** | Lore, rules and endings unlock across runs. Death is not "Game Over"; it is "You missed your stop." |

### Genre
First-person psychological horror · rule-based anomaly horror · light stealth · short-run replayable (roguelite-style meta progression, *no* combat).

### Target
- **Platform:** Windows / Linux / macOS (later: Steam Deck verified).
- **Session length:** 15 – 120 minutes per run depending on route.
- **Players:** 1 (local single player).
- **Engine:** Godot 4.x (MIT licensed, fully open source, very light).

---

## 2. The Intro Story

The intro is a **rendered film (~1 minute, made in Blender from the game's own models)** that tells scenes 1–5 below — the office, the road, the dog, the ticket, the platform, the rain stopping and the train on platform zero — with Aai's messages, your ticket and the subtitles overlaid live by the game (so they show *your* stations and your language). It ends on the player's choice in scene 5. The run then teaches movement, the phone, the ticket, and the core idea: *stay awake.*

### Scene 0 — Title screen
- A **station indicator board** (the orange/red LED kind) glows in the dark.
  It scrolls:
  `00:00  S  ???  13`
  (Time · Slow/Fast · Destination · Coaches)
- Behind it: rain, a distant horn, the hum of a single tubelight.
- Menu options are written *on the indicator board*: `NEW JOURNEY`, `CONTINUE`, `SEASON PASS` (meta-progression), `SETTINGS`, `GET OFF` (quit).

### Scene 1 — "Overtime" (Office, 00:21)
*Text on black, typed like a WhatsApp message:*

> **Aai:** Jevlas ka? (Did you eat?)
> **Aai:** Late ho raha hai. Last train mil jayegi na?
> **Aai:** Ghar pahunch ke message karna.
> *Seen 23:48*

- You are a nameless night-shift worker in a nearly empty office (location adapts to your chosen **origin station** — a call-centre near Andheri, a textile shop near Masjid Bunder, a port office near Uran, etc.).
- The phone shows **9% battery**. The in-game rail app **"Pudhil Station"** (fictional, "Next Station" in Marathi) says:
  *"Last train from [ORIGIN] — 00:34. Walk time: 11 min."*
- You have **12 minutes**. The prologue's first objective is simply: *get to the station.*
- Teaches: walk, run (stamina), phone, torch.

### Scene 2 — The road to the station
- Monsoon rain, empty streets, shuttered shops, a sodium-vapour streetlight that switches off as you pass under it, one by one, *behind* you.
- A stray dog follows you to the station entrance and refuses to go further. (The dog appears in every run, at every origin. Players will later learn why.)

### Scene 3 — The ticket window
- You reach the booking office. The window has a sign: *"Window closed."*
- The automatic ticket vending machine works. You buy a ticket: **Second Class, [ORIGIN] → [DESTINATION]**.
- The printed ticket has one detail wrong: the date is **tomorrow**. Nobody will notice for a long time.
- Teaches: the **Ticket** item (you will be checked).

### Scene 4 — The platform
- The indicator board reads: `00:34  S  [DESTINATION]  12`.
- An old **chaiwala** is closing his stall. He says, without looking up:
  > *"Aakhri gaadi nikal gayi, beta. Ghar jao."*
  > *("The last train has left, child. Go home.")*
- You check the app: the 00:34 shows *"Departed"*. You missed it.
- The rain stops. All at once. Completely.
- The indicator board flickers to:
  `00:00  S  ???  13`
- A train arrives on the **wrong platform**, with no horn, from the wrong direction. Its tubelights are on. Its doors — like all Mumbai locals — are open.
- The announcement plays, in a voice that is *almost* the normal one:
  > *"Platform kramaank shunya var yenaari gaadi… sarva stationavar thambel."*
  > *"Platform number zero par aane waali gaadi… sabhi stationon par rukegi."*
  > *"The train arriving on platform number zero… will stop at all stations."*
- The chaiwala is gone. His stove is still lit.

### Scene 5 — Boarding (Player choice)
You can:
1. **Board the train** → The game begins.
2. **Walk away** → You walk out of the station… into the same platform. (Repeat up to 3 times; the third time, the dog is waiting on the platform, and the train doors are directly in front of you. You board.)

### Scene 6 — Inside the coach
- Everything looks normal. A few tired passengers. Someone asleep with their head on the window. A hawker selling hairclips at 1 AM.
- On the coach wall, scratched into the paint next to the "No Smoking" sign, there is a list: **"RULES OF THE LAST FAST"** (see [§5.6](#56-the-rules-sheet)).
- Your phone buzzes with a message from **Aai** — sent *after* the "Seen" time, but showing as sent **years ago**:
  > *"Neend aa rahi hai toh khade raho. So mat jaana."*
  > *("If you're sleepy, stay standing. Don't fall asleep.")*
- **Title card:** `LAST FAST`
- The first announcement: *"Pudhil station… [next station on your route]."*

The run begins.

---

## 3. The Lore (Spoilers for Developers)

> ⚠️ Contributors: keep the lore drip-fed. Players should never get this as a wall of text.

### The 13th Coach — *Terahwa Dabba*

<p align="center">
  <img src="docs/images/coach13.svg" alt="Concept: the inside of Coach 13 lit deep red, a passenger slumped asleep on a bench and a faceless figure standing in the aisle" width="100%">
</p>

Every Mumbaikar has, at least once, fallen asleep on a local and woken up at the wrong station, or at the end of the line, or in the carshed. Most of them wake up.

Some don't.

The **Last Fast** is the train that collects people who **fell asleep and kept riding** — the overworked, the exhausted, those who never quite made it home in their heads even if their bodies did. It runs between the last train of the night and the **first train of the morning (~04:00)**, a stretch of time the city doesn't officially have.

- The train is a **13-coach rake** that only exists in that gap.
- Coaches 1 – 12 look like an ordinary local and mirror whichever line you're on.
- **Coach 13** has no number painted on it. It is where riders end up when they fall asleep fully. It is always attached *behind* whichever coach you're in.
- The **motorman** is never seen. The cab door is always locked. The horn sounds only when a rider is lost.
- The **stray dog** is the one creature that waits at every station for people who never came home. It is a guardian, not a threat.

### The protagonist's truth (revealed in the True Ending)
You are not *just* a passenger. Years ago, you fell asleep on the last train after a double shift. Your mother kept the message "Ghar pahunch ke message karna" open, waiting. What you're playing is the long night between falling asleep and waking up — and whether you wake up is up to you.

The game never confirms if you are dead, in a coma, or simply dreaming. That ambiguity is intentional.

### Lore delivery channels
- Lost items left on seats (tiffin boxes, ID cards, season passes, notebooks).
- Old **season passes** belonging to "regulars" — each pass is a short story.
- Corrupted **announcements**.
- Phone messages arriving out of order.
- Graffiti on coach walls (changes between runs).
- Station posters/ads that slowly change into missing-person notices.

---

## 4. Route Selection — The Whole Network

<p align="center">
  <img src="docs/images/network-map.svg" alt="Schematic map of the playable network: Western, Central, Harbour, Trans-Harbour, Uran, Indian Rail corridor, Metro 1, Monorail and the secret Matheran line" width="100%">
</p>

### 4.1 How route selection works
1. After the prologue's first completion (and on every new run), you open the **"Pudhil Station" network map** — a hand-drawn, stylised, original map of the network (we do **not** ship the m-Indicator map; see [§19](#19-content-sensitivity--legal-notes)).
2. Choose an **Origin** station (where you work tonight).
3. Choose a **Destination** station (home).
4. Choose **Slow (S)** or **Fast (F)**, where the line supports it (see [§5.10](#510-slow-vs-fast-trains)).
5. The game computes the route using the station graph (Dijkstra with an interchange penalty) and shows:
   - Lines used and **interchanges** (each interchange = an on-foot FOB section).
   - Distance (km), number of stops, estimated in-game time.
   - **Night Rating** (difficulty): `Jaagta (Awake)` → `Thaka Hua (Tired)` → `Neend (Sleep)` → `Gehri Neend (Deep Sleep)` → `Terahwa Dabba`.
6. Players can also hit **"Random Night"** — random origin and destination with a seed they can share with friends.

### 4.2 Difficulty from distance and stops

| Night Rating | Example route | Stops | Approx. real-time run |
|---|---|---|---|
| Jaagta | Dadar → Bandra (WR) | 3 | 12–15 min |
| Thaka Hua | CSMT → Kurla (Harbour) | ~10 | 25–30 min |
| Neend | Churchgate → Borivali | ~22 | 40–50 min |
| Gehri Neend | CSMT → Kalyan + change | ~26 + interchange | 60–70 min |
| Terahwa Dabba | Churchgate → Dahanu Road, or Vasai Rd → Roha via Diva/Panvel | 36+ | 90–120 min |

Longer routes = more entity events, more rules, more lore, better rewards (Season Pass stamps).

### 4.3 The complete network (as playable in the game)
Distances/times are taken from the reference map and are approximate. Kilometres are from the line's 0 km point.

#### Western Line — dark blue (Churchgate 0 km → Dahanu Road 124 km)
Churchgate (0 km) · Marine Lines · Charni Road · Grant Road · Mumbai Central · Mahalaxmi · Lower Parel · Prabhadevi · **Dadar** (~21 min) · Matunga Road · **Mahim** · **Bandra** · Khar Road · Santacruz · Vile Parle · **Andheri** · Jogeshwari · Ram Mandir · **Goregaon** · Malad · Kandivali · **Borivali** (34 km, 59 min) · Dahisar · Mira Road · Bhayandar · Naigaon · **Vasai Road** (1:25) · Nallasopara · **Virar** (60 km, 1:36) · Vaitarna · Saphale · Kelve Road · Palghar · Umroli · Boisar · Vangaon · **Dahanu Road** (124 km, 2:50)

#### Central Line — red (CSMT 0 km → Kalyan 53 km, then two branches)
**CSMT** (0 km) · Masjid Bunder · Sandhurst Road · Byculla · Chinchpokli · Currey Road · Parel · **Dadar** (~18 min) · Matunga · Sion · **Kurla** · Vidyavihar · **Ghatkopar** · Vikhroli · Kanjurmarg · Bhandup · Nahur · Mulund · **Thane** (33 km) · Kalwa · Mumbra · **Diva** (1:10) · Kopar · Dombivli (1:19) · Thakurli · **Kalyan** (53 km, 1:28)

- **Kasara branch (North-East):** Kalyan · Shahad · Ambivli · Titwala (1:53) · Khadavli · Vashind · Asangaon (2:05) · Atgaon · Thansit · Khardi · Umbermali · **Kasara** (120 km, 2:35)
- **Karjat/Khopoli branch (South-East):** Kalyan · Vitthalwadi · Ulhasnagar · Ambernath (1:42) · **Badlapur** (67 km, 1:50) · Vangani · Shelu · **Neral** · Bhivpuri Road · **Karjat** (100 km, 2:23) · Palasdhari · Kelavli · Dolavli · Lowjee · **Khopoli** (114 km, 2:48)
- **Secret — Matheran Hill Railway (from Neral):** Neral · Jummapatti · Waterpipe · Aman Lodge · Matheran → see [Secret Ending](#ending-7--matheran-secret)

#### Harbour Line — green (CSMT 0 km → Panvel 68 km)
**CSMT** · Masjid Bunder · Sandhurst Road · Dockyard Road · Reay Road · Cotton Green · Sewri · **Vadala Road** (~18 min) · GTB Nagar · Chunabhatti · **Kurla** · Tilak Nagar (LTT nearby) · **Chembur** · Govandi · Mankhurd · **Vashi** · **Sanpada** · **Juinagar** · **Nerul** · Seawoods–Darave · **Belapur CBD** · Kharghar · Manasarovar · Khandeshwar · **Panvel** (68 km, 1:20)

- **Harbour branch to the West (from Vadala Road):** Vadala Road · King's Circle · **Mahim** · **Bandra** · Khar Road · Santacruz · Vile Parle · **Andheri** · Jogeshwari · Ram Mandir · **Goregaon**

#### Trans-Harbour (Thane–Vashi) — purple
**Thane** · Airoli · Rabale · Ghansoli · Kopar Khairane · **Turbhe** → (a) **Sanpada / Vashi**, or (b) **Juinagar** · **Nerul** · Seawoods–Darave · **Belapur CBD** · Kharghar · Manasarovar · Khandeshwar · **Panvel**

#### Nerul / Belapur – Uran — pale grey-blue ("Under Construction" on the reference map)
Two branches meet at Bamandongari: **Nerul** · Seawoods–Darave · Bamandongari, and **Belapur CBD** · Targhar · Bamandongari. Then: Bamandongari · Kharkopar · Gavan · Ranjanpada · Nhava Sheva · Dronagiri · **Uran**

> In-game, this line is canon-**"half built"**: unfinished platforms, tarpaulins, rebar, stations that exist only as concrete shells. See [§7](#7-line-biomes--every-line-feels-different).

#### "Indian Rail" corridor — light blue (Vasai Road → Diva → Panvel → Roha)
**Vasai Road** · Juchandra · Kaman Road · Kharbao · Bhiwandi · **Kopar** · **Diva** · Dativali · Nilaje · Taloja · Navade Road · Kalamboli · **Panvel** · Somatne · Rasayani · Apta · Jite · Hamrapur · Pen · Kasu · Nagothane · **Roha**

> Treated as the **"long way round"** — mostly freight-yard darkness, very few passengers, the most dangerous route type.

#### Mumbai Metro Line 1 — yellow (side content, unlocked after 3 runs)
Versova · D N Nagar · Azad Nagar · **Andheri** · Western Express Highway · Chakala (J B Nagar) · Airport Road · Marol Naka · Saki Naka · Asalpha · Jagruti Nagar · **Ghatkopar**

#### Mumbai Monorail — orange (side content, unlocked after 5 runs)
**Chembur** · VNP Marg · Fertilizer Township · Bharat Petroleum · Mysore Colony · Bhakti Park · Wadala Depot · **GTB Nagar** · Antop Hill · Acharya Atre Nagar · Wadala Bridge · Dadar East · Naigaon · Ambedkar Nagar · Mint Colony · **Lower Parel** · Sant Gadge Maharaj Chowk

> ⚠️ Monorail/Metro station lists must be verified against official sources before content-lock. Contributors: open an issue if you spot an error.

### 4.4 Interchange stations (on-foot FOB sections)
| Interchange | Lines |
|---|---|
| Dadar | Western ⇄ Central |
| Mahim, Bandra, Andheri, Goregaon | Western ⇄ Harbour (West branch) |
| Andheri | + Metro 1 |
| Vadala Road | Harbour main ⇄ Harbour West branch |
| Kurla | Central ⇄ Harbour |
| Ghatkopar | Central ⇄ Metro 1 |
| Chembur, GTB Nagar | Harbour ⇄ Monorail |
| Thane | Central ⇄ Trans-Harbour |
| Vashi / Sanpada / Turbhe / Juinagar / Nerul / Belapur | Harbour ⇄ Trans-Harbour |
| Nerul / Belapur | ⇄ Uran line |
| Panvel | Harbour/Trans-Harbour ⇄ Indian Rail corridor |
| Diva, Kopar | Central ⇄ Indian Rail corridor |
| Vasai Road | Western ⇄ Indian Rail corridor |
| Kalyan | Central main ⇄ Kasara branch ⇄ Khopoli branch |
| Neral | Khopoli branch ⇄ Matheran (secret) |

---

## 5. Gameplay

### 5.1 Core loop

<p align="center">
  <img src="docs/images/core-loop.svg" alt="Core loop: Ride, then Announcement, then Halt, then the next station. From Halt you may reach Home or an Interchange. Falling asleep sends you to Coach 13, which you must escape." width="100%">
</p>

1. **Ride** (60–150 s between stations): stay awake, spot anomalies, follow or break the Rules, avoid entities, find lore.
2. **Announcement** (*"Pudhil station…"*): a clue — is it telling the truth?
3. **Halt** (~20–30 s): stay on, get off, switch coaches via the platform, buy chai.
4. At an **interchange**, cross the FOB on foot before the connecting train leaves.
5. Repeat until you reach **home**, or an **ending** reaches you.

### 5.2 The three core meters

#### 😴 Neend (Sleep) — *the central mechanic*
You are exhausted. Neend fills over time and faster when you sit, when the coach is warm, when the rail rhythm is steady.
- **0–40%:** Normal.
- **40–70%:** Micro-sleeps — the screen blinks shut for a moment. *Each blink, something in the coach may have changed.* (This is the anomaly engine's main trigger.)
- **70–90%:** Long blinks; sound goes muffled and underwater; you may "wake up" a station or two later.
- **100%:** You fall asleep → you wake up in **Coach 13** (see [§5.8](#58-coach-13--the-fail-state-that-isnt-game-over)).

Ways to reduce Neend:
- **Stand** and hold a hand-strap (slow reduction, but you can't hide while standing).
- **Stand at the open door** — fast reduction from the wind and rain, but very dangerous (the *Darwaza Wala* entity, things on the tracks, things on the platforms).
- **Chai** from a platform vendor (big reduction — but is the vendor real?).
- **Splash water** from a bottle (limited).
- **Phone**: scrolling keeps you awake but drains battery (and the phone screen light attracts some entities).

#### 💓 Dhadkan (Heartbeat / Fear)
Rises when you see anomalies, break rules, or are near entities. Audible heartbeat in the mix.
- High Dhadkan **lowers** Neend (fear keeps you awake — a deliberate risk/reward).
- But very high Dhadkan causes **hallucinations**: fake anomalies, fake announcements, and entities *noticing* you.
- Lower it with a **breathing** action (hold a key, timed with an on-screen/sound rhythm).

#### 🔋 Phone Battery
Starts low (5–15% depending on route). Used for:
- **Pudhil Station app** — shows the *real* next station (anomalous announcements can lie; the app is usually right… usually).
- **Torch.**
- **Camera** — some anomalies only show on the camera viewfinder (or *don't* show on camera, which is worse).
- **Messages** — story beats, sometimes useful warnings.
Recharge: a hawker sells a dodgy power bank; some stations have a working charging point on a pillar.

### 5.3 Ticket & Ticket Checker
- You always carry a **ticket** (paper) and sometimes a **season pass** (unlockable).
- The ticket shows origin, destination, class, date.
- Anomalies can **corrupt your ticket**: the destination changes, the class changes to "First", the date becomes a decade ago.
- The **TC** (see [§6](#6-entities--who-rides-the-last-local)) checks tickets. Valid ticket = he walks past. Invalid = he follows you, coach by coach.
- Fixing your ticket: buy a new one at a station ATVM during a halt (needs time — risk missing the train), or swap with a ticket found on a lost-item seat.

### 5.4 Anomaly system (the "spot the difference" layer)
Every ride segment, the **Anomaly Director** decides if one or more anomalies occur (probability scales with Night Rating, Neend and Dhadkan).

Examples (all built from cheap swaps of existing assets/materials — performance-friendly):
- Passenger count changes after a blink.
- The sleeping passenger is now facing you.
- The ceiling fan spins **backward**.
- An advertisement poster's text becomes your name.
- The station name on the coach route-map sticker shows a station not on your line.
- The coach number painted on the inner wall changes to **13**.
- The view outside the open door is the same station, again and again.
- The announcement says the correct station, but **in your mother's voice**.
- All passengers are reflected in the window glass — except one.
- A handbag on a seat in the ladies' coach adjacent window… moving coach to coach with you.

**What the player does about anomalies:** follows the matching **Rule** (e.g. "If the fans spin backward, move one coach toward the motorman at the next halt"). Correct response → the anomaly clears, small reward (lore, Dhadkan drop). Wrong response or ignoring → escalation (entity spawn, Neend spike, ticket corruption, or a "wrong station").

### 5.5 Station halts
- Halts are ~20–30 seconds; the **indicator** on the platform and the **sound** of the brake release tell you when it's leaving.
- Mumbai locals mostly don't close their doors → you can step off and on freely. The platform glides in and stops right alongside your doorway; a banner names the station and the platform side, and a countdown shows when the train leaves (the guard's whistle is your last warning). Stay on the platform of a station that isn't yours and the train leaves without you.
- **Connecting doors.** Real Mumbai locals have no doors between coaches. The Last Fast does — its first lie. Walk to either end of the coach and slide the door open to move up or down the 12-coach rake (the motorman's cab is always locked, and so is the door behind the last coach). **AC Local variants** (random, or chosen) have automatic doors: claustrophobic, and once closed, you're trapped with whatever is inside.
- On the platform you can:
  - Move to a different coach (escaping an entity, following a rule).
  - Buy from vendors (chai, vada pav, water, power bank, ticket at ATVM).
  - Read the station's yellow name board — **always check it**; the board can be wrong in subtle ways (misspelling, wrong language order, a station that doesn't exist: *"Shunya Road"*).
- **Getting off at a wrong / non-existent station** leads to a "Ghost Platform" sequence — a short exploration level where you must find your way back to a train before dawn.

### 5.6 The Rules Sheet
Scratched into the coach wall at the start of every run. A run has 5–8 rules drawn from a pool of ~60, plus **1 false rule** (later runs: 2). Learning which rules are false is part of mastery.

Example pool entries:
1. *"Never sit in the window seat after the train crosses water."*
2. *"If the announcement names a station that is not on your ticket, do not look out of the door."*
3. *"The TC always has a face. If he doesn't, show him nothing."*
4. *"Never be the last person to get off at a station."*
5. *"If someone asks you 'Kaunsa station aaya?' (Which station is this?), answer correctly. Never say 'I don't know.'"*
6. *"Do not accept a seat that someone gives up for you."*
7. *"The dog is safe."*
8. *"If you hear the horn twice, someone has been taken. Do not count the passengers."*
9. *"The ladies' coach is safe for everyone after 2 AM."* ← **false rule example**
10. *"Coach 13 has a window. Don't look into it."*

### 5.7 Interchanges — the FOB sections
At an interchange you must **physically change trains**: walk off, climb the **foot over-bridge (FOB)**, cross, descend to the correct platform before the connecting train leaves.
- The indicator boards (and your app) tell you the platform — they don't always agree.
- FOBs are the game's main **exploration/stealth** spaces: sleeping figures on the stairs, a crowd that moves when you aren't looking, a bridge that's longer than it should be.
- **Time pressure**: miss the connection and you're stranded on the platform until the "next" train… which is always the Last Fast again, but the night is darker (difficulty up).
- Hero stations (Dadar, Kurla, Thane, Kalyan, Andheri, CSMT, Churchgate, Panvel, Vashi) get **hand-built** FOB layouts; other interchanges use the modular kit.

### 5.8 Coach 13 — the fail state that isn't Game Over
When Neend hits 100% or you're "taken" by an entity:
- You wake up in **Coach 13**: same coach geometry, but deep-red light, everyone asleep, windows showing only darkness, the fan stopped, perfect silence except for breathing.
- You must **find the way out** — the connecting door to the next coach, a seat with your own sleeping body on it, or a ticket with your name.
- Escaping returns you to the ride with penalties (lost items, lower battery, harder night).
- Failing in Coach 13 → **ending** "Pass Holder" (see [§8](#ending-3--pass-holder-regular)).
- Visiting Coach 13 a few times across runs is **required** for the True Ending. Failure is content.

### 5.9 Inventory (tiny, by design)
Max **4 pocket slots** + phone + ticket. Items:
- Chai (cutting) · Water bottle · Vada pav (lowers Dhadkan) · Power bank · Spare ticket · **Lost items** (lore; some are keys to secrets: a motorman's cab key, an old season pass, a train-shed gate pass).

### 5.10 Slow vs Fast trains
- **Slow (S):** stops at every station. More halts = more chances to fix problems, more vendors, but more events and a longer night.
- **Fast (F):** skips stations. Fewer halts, shorter run — but the train **slows down at stations it shouldn't stop at**, and the darkness on those skipped platforms is where the worst events happen. The **"Last Fast"** of the title is the hardest mode on each line.

### 5.11 Time of night
In-game clock runs from **00:34 to ~04:00** (the first local of the morning). Your real-time run length is compressed to fit your route. As the clock approaches 04:00:
- Entities become more aggressive.
- The sky outside very slowly starts turning from black to deep blue (a reward the player *feels*).
- **Reaching 04:00 on the train without getting home** triggers the "First Local" ending.

### 5.12 Meta progression — the Season Pass
A punch-card **Season Pass** (your save file, displayed as a real-looking card) stores:
- **Stamps** — one per line completed, per Night Rating.
- **Lore items** found.
- **Rules discovered** (true/false noted).
- **Endings unlocked.**
- **Your previous selves**: each failed run leaves your character as a passenger in later runs (sleeping, in the clothes you had). Talking to them gives hints.

Unlocks: Metro & Monorail routes, AC Local mode, "Last Fast" (Fast) mode on every line, extra protagonists' outfits/origins, Commentary mode for open-source contributors.

---

## 6. Entities — Who Rides the Last Local

All entities are rooted in **railway archetypes**, never in religion, caste, ethnicity or community. No combat — the player avoids, obeys, distracts or hides.

| Entity | Archetype | Behaviour | Counter |
|---|---|---|---|
| **The TC** (*Ticket Checker*) | Black coat, punching machine | Walks coach to coach. Checks tickets. If invalid, follows you, silently, getting closer each halt. Sometimes has no face. | Valid ticket; switch coaches on the platform; Rule #3. |
| **Darwaza Wala** (*The Door Hanger*) | The guy always hanging at the door | Always at the door, back to you. If you stand at the door too long, he turns around. If he says "Aage chalo" ("move inside"), you must. | Don't linger at the door; obey him. |
| **The Sleeper** | Passenger asleep on your shoulder | Sits next to you, head drops on your shoulder. If you wake them, they look at you with your own face. | Don't move; wait for your station; or stand up *during* a halt when the train jerks. |
| **Pheriwala** (*The Hawker*) | Hawker selling clips, pens, chikki | Neutral. Sells real, useful items — at a price (battery, memories/lore, a station). Never refuse him twice. | Trade or politely decline once. |
| **The Crowd** (*Gardi*) | Peak-hour rush | At certain stations a crowd of silhouettes floods in, packing the coach. You're pushed toward the door (or toward Coach 13). | Hold a strap; get to a seat before the halt; use the platform to switch. |
| **Kaunsa Station?** (*The Asker*) | Elderly passenger | Asks "Kaunsa station aaya?" ("Which station is this?"). | Answer correctly (check board/app). Never "I don't know". |
| **The Trackwalker** | Gangman with a lantern | Seen beside the tracks between stations, lantern swinging. Each time you see him, he's closer to the train. If he reaches the door… | Look away (Rule-dependent); pull the emergency chain (risky). |
| **Platform Zero** | The stationmaster | Appears on the platform of ghost stations. Points you to a platform. Sometimes right. | Cross-check with the indicator & app. |
| **The Motorman** | Unseen | Only the horn. Two long horns = someone taken. One long horn at a station = **don't get off**. | Listen. |
| **The Dog** | The stray from the prologue | Safe. Always waits at the correct exit/platform. Follow the dog. | — |

### The Emergency Chain
Pulling the **alarm chain** stops the train between stations. Options open up (escaping an entity, reaching a lore spot) but you're now stopped in the dark, the Trackwalker *will* come, and the train only restarts after a timer. A big strategic, risky choice — and a nod to every Mumbaikar's curiosity about that chain.

---

## 7. Line Biomes — Every Line Feels Different

The train interior is a single reusable kit; **the outside, the stations, the sound and the events change per line and per segment**.

| Line / Segment | Visual mood | Signature sounds | Unique events |
|---|---|---|---|
| **Western – South** (Churchgate → Dadar) | Art-deco buildings, the sea wind at Marine Lines, closed mill chimneys at Lower Parel | Sea, wind through open doors, distant traffic | Marine Drive "Queen's Necklace" lights turning off one by one |
| **Western – Suburbs** (Bandra → Borivali) | Dense, neon signs, Mahim creek, airport lights near Vile Parle/Santacruz | A plane passing overhead that never passes | The creek bridge at Mahim: reflections show a different train |
| **Western – Far North** (Virar → Dahanu Rd) | Almost black, open fields, Vaitarna river bridge, orchards | Frogs, insects, the long Vaitarna bridge rumble | The Vaitarna bridge goes on far too long |
| **Central – South** (CSMT → Kurla) | Gothic Victorian CSMT, old mills, Byculla, narrow walls close to the track | Echoing terminus, mill sirens | CSMT clock tower showing 00:00 forever |
| **Central – Thane side** (Ghatkopar → Kalyan) | Hills, creek, the tunnel stretches near Mumbra/Kalwa, crowded platforms | Tunnel roar, reverb | The tunnel where the lights in the coach go out |
| **Central – Kasara** (Kalyan → Kasara) | Forest, ghats, fog, river bridges | Rain on leaves, monkeys, total silence on the ghats | The line continues *past* Kasara into the ghats (→ "Beyond the Map" ending) |
| **Central – Khopoli** (Kalyan → Khopoli) | Rural, Karjat paddy fields, Bhor ghat outline | Cattle bells, temple bells far away | Neral: a narrow-gauge toy train waiting on a side platform (→ secret ending) |
| **Harbour** (CSMT → Panvel) | Docks, cranes, mangroves, salt pans, Vashi creek bridge | Ship horns, water, cranes creaking | The Vashi creek bridge: water rising to the doorstep |
| **Harbour West** (Vadala → Goregaon) | Back-of-buildings, slums at night, tight curves at King's Circle | Pressure-cooker whistles from homes, TV sounds | Windows into homes where the same family is always watching you |
| **Trans-Harbour** (Thane → Turbhe → Vashi/Panvel) | MIDC industrial zone, chemical plants, flare stacks | Industrial hum, gas hiss | Factory sirens = the Crowd is coming |
| **Uran line** | **Half-built**: concrete shells, tarpaulins, rebar, unlit stations | Wind through scaffolding, flapping tarps | Stations that are still "Under Construction" — platforms end mid-air |
| **Indian Rail corridor** (Vasai → Diva → Panvel → Roha) | Freight yards, endless wagons, sodium lights | Freight couplings banging, distant diesel horns | A goods train runs parallel… with passengers in it |
| **Metro 1** *(side)* | Clean, white, elevated, sterile | Automated announcements, airport planes | The automated voice starts adding stations |
| **Monorail** *(side)* | Elevated, slow, swaying, empty | Creaking, wind, wheel squeal | It stops between stations. For a long time. |

---

## 8. The End Game & All Endings

### 8.1 Run endings (per run)

#### Ending 1 — "Ghar" (Home) — *Good*
Reach your chosen destination with a **valid ticket** and **Neend < 100%**, get off on the correct platform, follow the dog out of the station.
- Final scene: walking up your building's stairs at dawn. You type: *"Pahunch gaya/gayi, Aai."* — the message shows ✓✓ (blue).
- Unlocks a Season Pass stamp for that line.

#### Ending 2 — "Carshed" — *Bad*
You stayed on past your destination until the line's end. The train goes into the carshed. Doors are pulled shut. Lights go off coach by coach, towards you.

#### Ending 3 — "Pass Holder" (Regular) — *Bad*
You failed to escape Coach 13. You become one of the regulars. **In your next run, you are a passenger in the coach** (the "previous selves" system).

#### Ending 4 — "First Local" — *Neutral*
The clock reaches 04:00 while you're still riding. Daylight, the first local of the morning. The coach fills with real, living morning commuters who can't see you. You're home… but not really.

#### Ending 5 — "Ghost Platform" — *Bad*
You got off at a station that doesn't exist and couldn't find a train before dawn. The final shot: your face on a station missing-person poster in a *future* run.

#### Ending 6 — "Beyond the Map" — *Secret (Kasara or Khopoli)*
On the Kasara or Khopoli branch, stay on past the terminus while following a specific set of rules. The train continues into the ghats, off the map (toward Nashik/Pune). A long, beautiful, wordless ride through fog. You meet the Motorman's empty cab. Lore-heavy.

#### Ending 7 — Matheran — *Secret*
At Neral, with the old *season pass* lost item, board the toy train waiting on the side platform. A slow, quiet climb through the hills — the only peaceful sequence in the game. It reveals the history of the Last Fast through a conversation with a very old passenger.

### 8.2 The True Ending — "Zero Km"
**Requirements (meta):**
1. Stamps on all main lines: **Western, Central (Kasara), Central (Khopoli), Harbour, Trans-Harbour, Uran**.
2. Survived Coach 13 at least **3 times**.
3. Found the **Motorman's cab key** (lore item, random line).
4. Read all of Aai's out-of-order messages (they unlock across runs).

**The run:** a special route appears on the map — origin is your *first-ever* origin station, destination is **"0 km"** (Churchgate *and* CSMT at once).
- The train runs **every line at once**: stations from different lines interleave (Dadar → Vashi → Kasara → Mahim…). Every entity you've met appears, in order.
- You use the key to open the **motorman's cab**. Inside: your own work bag, your old phone, and the driver's seat — empty.
- **Final choice:**
  - **"Uth jaa" (Wake up):** You pull the horn yourself. White-out. A hand shakes your shoulder: *"Oye, uth! Last station aa gaya."* — you wake up on an ordinary morning train at Churchgate/CSMT. Your phone has 1% battery and one unread message: *"Ghar pahunch ke message karna."* You reply. **Credits roll over a real-feeling morning commute and a sunrise over the sea.**
  - **"Chalate raho" (Keep driving):** You become the Motorman. The cycle continues; the next player's horn is you. **Alternate credits** play to the sound of the rail rhythm with no music.

### 8.3 Post-game
- **Endless Night mode:** random routes, rules shuffle every station, leaderboard by stations survived (local only, seed-shareable).
- **Commuter Mode:** no entities, no HUD — just ride any line at night with the full audio design. (A "relaxing" mode; also great for showcasing the audio and for accessibility.)
- **Developer Commentary** nodes for open-source contributors.

---

## 9. Graphics — Beautiful on a Potato

The goal: **"looks like a moody indie film, runs like a 2008 game."** We achieve atmosphere with *art direction*, not raw GPU power.

### 9.1 Art direction: "Monsoon PSX+"
- **Low-poly models** (PS2-era counts) with **hand-painted / photo-sourced, low-res textures** (128–512 px), slightly **dithered**.
- **Rendered at a low internal resolution** (default 540p–720p, upscaled with nearest/sharp bilinear) — looks intentional, saves huge GPU time.
- **Colour palette** grounded in real Mumbai nights:
  - Tubelight cyan-white inside coaches.
  - Sodium-vapour orange on platforms.
  - Indicator-board red/amber.
  - Deep monsoon blue-black outside.
  - The Coach 13 deep red.
- **Fog everywhere** (monsoon haze) — hides draw distance *and* creates dread. Fog colour changes per biome.
- **Rain**: a single GPU-particle layer near the camera + a screen-space "water on the lens" overlay when at the door. Cheap and effective.
- **The open door** is our hero shot: the black world rushing past, rain blowing in, lights streaking.

### 9.2 Tricks that keep it cheap
| Trick | Why it's cheap |
|---|---|
| **Static train, scrolling world** | The coach never moves; the outside scenery is made of **modular segments** (walls, poles, trees, buildings, bridges) on a conveyor that's recycled (object pooling). Only ~10–20 segments exist at once. No streaming of a huge world. |
| **Modular station kit** | Every station = platform pieces + roof pieces + FOB + benches + stalls + **name boards generated from data**. ~150 stations from one ~40-piece kit, assembled from a per-station seed. Only "hero" stations are hand-built. |
| **Baked lighting** | Coach and station lighting baked into lightmaps / vertex colours. Only **1–2 real-time lights** at once (player torch + one flickering tubelight). |
| **No real-time shadows by default** | Fake blob shadows under characters; optional cheap shadows on "High". |
| **Billboard/impostor crowds** | Distant passengers and crowds are animated 2D impostors (sprite sheets). Only nearby entities are full 3D. |
| **Shared materials + texture atlases** | A handful of materials across the whole game = fewer draw calls. |
| **Anomalies = swaps** | Anomalies swap materials, toggle meshes, change a shader parameter — no extra heavy assets. |
| **Post-processing in one pass** | Film grain + vignette + slight chromatic aberration + colour LUT + dithering, all in **one** cheap fullscreen shader. |
| **Station name boards in-engine** | Yellow boards rendered with `Label3D`/text meshes from the station data in **Marathi (Devanagari), Hindi and English** using an open font (Noto Sans Devanagari, OFL). No unique texture per station. |

### 9.3 Graphics presets
| Preset | Internal res | Shadows | Fog/volumetrics | Target hardware |
|---|---|---|---|---|
| **Potato** | 480p | Off (blob) | Simple fog | Intel HD 4000/520, 4 GB RAM |
| **Low** (default on iGPU) | 540p | Off (blob) | Simple fog | Intel UHD 620, Vega 8 |
| **Medium** | 720p | 1 cheap light | Height fog | GTX 750 Ti / MX250 |
| **High** | Native | Few lights | Godot volumetric fog (Forward+ only) | GTX 1050+ |

---

## 10. Audio — The Real Star

Audio is where LAST FAST must be **best in class**. Good audio is cheap on hardware and enormously effective for horror.

### 10.1 The soundscape layers
1. **Rail rhythm** — the "dhak-dhak… dhak-dhak" of wheels over rail joints, **generated from train speed** (a short sample triggered at intervals proportional to speed). The rhythm is hypnotic — it *raises Neend*. When the rhythm breaks, players will notice instantly.
2. **Coach bed** — motors hum, fans whir, loose panels rattle, door-wind roar (louder near doors).
3. **Exterior** — per-biome ambience (sea, creek, city, forest, industrial), filtered through the coach walls (low-pass) and fully open at the doors.
4. **Platform** — reverb per station type (covered terminus, open platform, FOB tunnel).
5. **Announcements** — see below.
6. **Entities** — each has a recognisable *sound signature* (the TC's ticket punch, the Trackwalker's lantern creak, the hawker's chant).
7. **Body** — heartbeat (Dhadkan), breathing, muffled "underwater" filter at high Neend.
8. **Music** — *very little.* Sparse drones, a tanpura-like sustained tone for dread, a single harmonium phrase for the Home ending. Silence is a tool.

### 10.2 Announcement system
The trilingual announcement is the single most iconic Mumbai-local sound, and our main storytelling channel.
- Format (original wording for the game):
  *"Pudhil station: [Marathi name]. Agla station: [Hindi name]. Next station: [English name]. Darwaza [baayi/daayi] taraf khulega."*
- Built from **modular voice clips**: one recording per phrase + one recording per station name per language → assembled at runtime. (~150 stations × 3 languages ≈ 450 short clips — small Ogg files.)
- **Corruption effects at runtime** (no extra recordings): pitch shift, time-stretch, reversed syllables, wrong station name inserted, voice swapped with another speaker, **"Darwaza dono taraf khulega"** ("doors open on both sides") or **"Darwaza nahi khulega"** ("the doors will not open").
- **All voices must be original recordings by volunteer/hired voice actors.** Do **not** use real railway announcement recordings (see [§19](#19-content-sensitivity--legal-notes)).

### 10.3 Spatial audio
- Godot's 3D audio with attenuation + per-area reverb buses (coach, platform, FOB, tunnel, Coach 13).
- Optional **HRTF/binaural** via a community Steam Audio integration (stretch goal) — huge for headphone horror.
- "Behind you" cues are reserved for important moments only.

### 10.4 Field recordings — a community project
The authenticity will come from **real recordings made by the community**: rail joints, horns at a distance, platform crowds, vendor calls, rain on a coach roof, fans, door wind.
- Record **ambience only**, from public spaces, without capturing identifiable private conversations.
- Contributors license their recordings **CC BY 4.0 or CC0** and are credited.
- Format pipeline: record 48 kHz WAV → clean/normalise → export **Ogg Vorbis** (loops) / short WAV (one-shots).

### 10.5 Audio memory strategy
- Long ambiences and music: **streamed** Ogg Vorbis (tiny RAM footprint).
- Short SFX: preloaded, mono, 44.1 kHz, compressed where possible.
- Per-biome audio banks loaded/unloaded at interchanges.
- Target: **< 80 MB RAM for audio**.

---

## 11. Performance Budget

| Resource | Target (Low preset) | Hard limit |
|---|---|---|
| **System RAM** | ≤ 1.0 GB | 1.5 GB |
| **VRAM** | ≤ 256 MB | 512 MB |
| **Frame rate** | 60 fps @ 540p on Intel UHD 620 | 30 fps on Intel HD 4000 |
| **Draw calls (per frame)** | ≤ 300 | 600 |
| **Visible triangles** | ≤ 150k | 300k |
| **Real-time lights** | 2 | 4 |
| **Texture size** | 256–512 px (1024 px for hero assets only) | 2048 px (never in normal play) |
| **Install size** | ≤ 800 MB | 1.5 GB |
| **Load time (HDD)** | ≤ 10 s per run | 20 s |

### Minimum spec (goal)
- CPU: dual-core 2 GHz (Intel i3 6th gen / Ryzen 3 2200U)
- GPU: Intel HD 520 / UHD 620 (OpenGL 3.3)
- RAM: 4 GB
- Storage: 1.5 GB (HDD OK)

### Rules for contributors
- Every asset PR must state triangle count, texture sizes and material count.
- CI (later) runs a headless benchmark scene and fails PRs that regress memory beyond budget.
- **VRAM-compressed textures** (S3TC/BPTC on desktop) for everything except UI/text.
- Mipmaps on, anisotropic filtering low.

---

## 12. Technical Architecture

### 12.1 Engine choice: **Godot 4.x**
- **Why:** MIT-licensed (perfect for open source), tiny editor and exports, GDScript is easy for new contributors, the **Compatibility renderer** (OpenGL 3.3) runs on very old iGPUs, built-in audio buses/effects.
- Renderer: **Compatibility** by default; **Forward+** as an optional "High" path later.
- Language: **GDScript** (C# only if a hot path really needs it).

### 12.2 Core systems
| System | Responsibility |
|---|---|
| `NetworkGraph` | Loads `stations.json` + `lines.json`, builds the graph, pathfinding (Dijkstra with interchange penalty), Slow/Fast stopping patterns. |
| `JourneyDirector` | Owns the run: current segment, next station, clock (00:34 → 04:00), Night Rating, endings. |
| `TrainController` | Speed curve (accelerate → cruise → brake), drives the scrolling world & rail-rhythm audio, door states, emergency chain. |
| `WorldScroller` | Object-pooled scenery segments per biome; spawns station kit at halts. |
| `StationBuilder` | Assembles a station from the modular kit + station data + seed; generates trilingual name boards. |
| `AnomalyDirector` | Chooses anomalies per segment from a data-driven pool, respecting difficulty, Neend & Dhadkan. |
| `RulesSystem` | Picks the run's rules (incl. false ones), checks player behaviour against them. |
| `EntityDirector` | Spawns/controls entities with simple state machines (idle → notice → follow → act). |
| `PlayerState` | Neend, Dhadkan, battery, inventory, ticket. |
| `AnnouncementSystem` | Assembles & corrupts trilingual announcements from clips. |
| `AudioDirector` | Buses, reverb zones, biome ambience banks, adaptive mixing. |
| `SeasonPass` | Save/meta-progression (JSON in user://), previous-selves data. |
| `PhoneUI` | The in-game phone: Pudhil Station app, torch, camera, messages. |

### 12.3 Determinism & seeds
Every run has a **seed** (shareable: `LF-DDR-BDR-S-48213`). Rules, anomalies, station layouts and entity spawns derive from it → reproducible bug reports and challenge runs.

### 12.4 Toolchain (100% free / open source)
Every tool below is free and runs on Linux, Windows and macOS, so any contributor can join without buying anything.

| Job | Tool | Notes |
|---|---|---|
| Engine | **Godot 4.x** (pinned version in `project.godot`) | Compatibility renderer. Scenes (`.tscn`) and scripts (`.gd`) are plain text → easy to diff, review and edit with AI coding tools. |
| Code editor | VS Code-based editor + **godot-tools** extension | GDScript language server, debugger. |
| 3D modelling | **Blender** → export **glTF (`.glb`)** | Low-poly, baked vertex colours / lightmap UVs. Keep `.blend` sources in `source_assets/`. |
| Characters | **MPFB2** (MakeHuman for Blender, CC0 output) + **Quaternius / Kenney** CC0 packs | Entities are mostly silhouettes and impostors — keeps animation needs small. Avoid assets whose license forbids redistribution in a public repo. |
| Textures | **Krita** / GIMP, **Material Maker**, own photos, **ambientCG / Poly Haven** (CC0) | Downscale to 256–512 px. Own photos of tiles, grime, painted metal give the Mumbai look. |
| Audio editing | **Audacity** or **ocenaudio**; **Ardour** (open source DAW) | Cleanup, loops, Ogg export. |
| Sound design / music | **Surge XT**, **Vital** (free) synths; **Freesound** (CC0/CC-BY only) | Drones, tanpura-like pads, horror textures. |
| Field recording | A phone with a voice-memo app in lossless/WAV mode (optional: handheld recorder + windscreen) | Ambience only, from public spaces. |
| Batch processing | **ffmpeg** scripts in `tools/` | Normalise, convert WAV → Ogg, trim announcement clips. |
| Dialogue / messages | **Dialogic 2** (MIT) *or* our own JSON-driven system | For the phone messages and lore. |
| Version control | **git** + **Git LFS** for binaries | Track `*.glb *.png *.ogg *.wav` with LFS; check your host's LFS quota. |
| CI / builds | **GitHub Actions** + a Godot export Docker image | Automatic Windows / Linux / macOS builds on each tag. |
| Distribution | **itch.io** (via `butler`) + **GitHub Releases**; Steam later | Free to publish; pay-what-you-want optional. |
| Profiling | Godot **Profiler** + **Monitors** (video memory, draw calls, objects) | Check against the [Performance Budget](#11-performance-budget) on every milestone. |

> **AI-generated content policy:** AI-assisted code is fine if reviewed. AI-generated images may be used for *concept art*; anything shipped in the game must be disclosed in `CREDITS.md` (stores such as Steam require AI-content disclosure). Translations drafted by AI must be checked by a native Marathi/Hindi speaker.

---

## 13. Station Data Format

All network content is **data-driven** so contributors can fix stations without touching code.

### `data/lines.json` (excerpt)
```json
[
  {
    "id": "WR",
    "name": { "en": "Western", "hi": "पश्चिम", "mr": "पश्चिम" },
    "color": "#1F2A5A",
    "zero_km": "CCG",
    "biomes": ["wr_south", "wr_suburbs", "wr_far_north"],
    "has_fast": true
  },
  {
    "id": "HB",
    "name": { "en": "Harbour", "hi": "हार्बर", "mr": "हार्बर" },
    "color": "#0E9F55",
    "zero_km": "CSMT",
    "biomes": ["harbour_docks", "harbour_creek", "harbour_navi"],
    "has_fast": false
  }
]
```

### `data/stations.json` (excerpt)
```json
[
  {
    "code": "DDR",
    "name": { "en": "Dadar", "hi": "दादर", "mr": "दादर" },
    "lines": ["WR", "CR"],
    "km": { "WR": 10.2, "CR": 9.0 },
    "minutes_from_zero": { "WR": 21, "CR": 18 },
    "fast_halt": { "WR": true, "CR": true },
    "interchange": true,
    "hero": true,
    "biome": "city_dense",
    "platform_kit": "covered_long",
    "door_side": { "WR_up": "left", "WR_down": "right" }
  }
]
```

> **Note:** km/minute values must be filled from public timetable data and verified. The values above are illustrative.

### `data/rules.json`, `data/anomalies.json`, `data/entities.json`
Same idea: every rule, anomaly and entity is a data entry with tags (`line`, `min_rating`, `trigger`, `counter`), so writers and designers can add content without code.

---

## 14. Repository Structure

```
last_fast/
├── README.md
├── LICENSE                 # Code license (GPL-3.0 or MIT — see §21)
├── LICENSE-ASSETS          # CC BY-SA 4.0 for art/audio/writing
├── CONTRIBUTING.md
├── CREDITS.md              # Every contributor, every recording
├── project.godot
├── data/
│   ├── lines.json
│   ├── stations.json
│   ├── rules.json
│   ├── anomalies.json
│   ├── entities.json
│   └── lore/               # messages, passes, notes (localizable)
├── scenes/
│   ├── prologue/
│   ├── train/              # coach kit, coach 13, AC local variant
│   ├── stations/           # modular kit + hero stations
│   ├── biomes/             # scrolling segments per biome
│   ├── fob/                # interchange layouts
│   ├── endings/
│   └── ui/                 # menu (indicator board), phone, route map, season pass
├── scripts/
│   ├── core/               # NetworkGraph, JourneyDirector, SeasonPass
│   ├── train/
│   ├── directors/          # Anomaly, Rules, Entity, Audio
│   ├── player/
│   └── ui/
├── assets/
│   ├── models/
│   ├── textures/
│   ├── shaders/            # post-process, dither, rain, fog
│   ├── fonts/              # OFL fonts (Noto Sans / Devanagari)
│   └── audio/
│       ├── ambience/
│       ├── sfx/
│       ├── announcements/{mr,hi,en}/
│       └── music/
├── localization/           # en, hi, mr (CSV/PO)
├── tools/                  # station-data validators, audio batch scripts
└── docs/
    ├── images/             # README illustrations (SVG)
    ├── design/             # this doc split into chapters over time
    ├── art-guide.md
    ├── audio-guide.md
    └── performance.md
```

---

## 15. Roadmap

Scope is the biggest risk: ~150 stations across 9 lines. **We build a small, excellent slice first, then let data + modular kits scale it.**

### Milestone 0 — Foundations
- [ ] Godot project, Compatibility renderer, performance-test scene.
- [ ] `NetworkGraph` with full station data (no visuals) + route picker UI (2D map).
- [ ] Coach interior greybox; static-train + scrolling-world prototype.

### Milestone 1 — Vertical Slice: **Harbour Line, CSMT → Kurla** (≈10 stops)
- [ ] Prologue (origin: CSMT).
- [ ] Coach kit (final art), 1 biome (docks), station kit, 1 hero station (CSMT).
- [ ] Neend + Dhadkan + Phone + Ticket.
- [ ] 15 rules, 20 anomalies, 4 entities (TC, Sleeper, Hawker, Darwaza Wala).
- [ ] Announcement system with 10 stations recorded in 3 languages.
- [ ] Endings: Ghar, Carshed, Pass Holder (Coach 13).
- [ ] Hit the performance budget on an Intel UHD 620 laptop.
- [ ] **Public demo release.**

### Milestone 2 — Interchanges & Central Line
- [ ] Kurla + Dadar FOB sections; Central Line CSMT → Kalyan; Thane-side biome.
- [ ] Slow/Fast; First Local & Ghost Platform endings.

### Milestone 3 — Western Line + Harbour West branch
- [ ] Churchgate → Virar, then → Dahanu Road; sea / creek / far-north biomes.

### Milestone 4 — Navi Mumbai
- [ ] Harbour to Panvel, Trans-Harbour, Uran "half-built" line.

### Milestone 5 — The edges of the map
- [ ] Kasara & Khopoli branches; Beyond the Map + Matheran secret endings.
- [ ] Indian Rail corridor; Metro 1 & Monorail side routes.

### Milestone 6 — True Ending & 1.0
- [ ] Zero Km run, Motorman, all lore, Endless Night, Commuter Mode.
- [ ] Full Hindi & Marathi localization, accessibility pass, Steam Deck pass.

---

## 16. Controls

| Action | Keyboard/Mouse | Gamepad |
|---|---|---|
| Move / Look | WASD / Mouse | L-stick / R-stick |
| Run | Shift | L3 |
| Crouch | Ctrl / C | B / ○ |
| Interact / Hold strap / Sit / Stand | E | A / ✕ |
| Phone (toggle) | Tab | Y / △ |
| Torch | F | D-pad Up |
| Phone camera | Right Mouse (with phone) | LT |
| Breathe (lower Dhadkan) | Hold Space | Hold RB |
| Check ticket | T | D-pad Down |
| Inventory | 1–4 / Mouse wheel | D-pad Left/Right |
| Pause | Esc | Start |

---

## 17. Accessibility & Settings

- **Subtitles** for all announcements and voices (with speaker + language tags), size & background options; **sound captions** for important cues (horn, heartbeat, footsteps behind).
- **Visual cue mode**: important audio cues also shown as subtle icons (for Deaf/HoH players).
- **Blink/flicker reduction** toggle (photosensitivity); reduces micro-sleep flashes and tubelight flicker.
- **Motion**: head-bob off, FOV slider, camera sway off.
- **Difficulty modifiers**: Neend speed, entity aggression, FOB timer length, "Commuter Mode" (no threats).
- **Controls**: full remapping; hold-to-toggle options.
- **Colour-blind safe** line colours on the route map (each line also has a pattern/icon, not colour alone).
- **Graphics**: preset + individual sliders (internal resolution, fog, grain, chromatic aberration, rain on lens).

---

## 18. Localization
- Launch languages: **English, Hindi, Marathi** (UI, subtitles, lore).
- Announcements are *always* trilingual in-world (that's the setting), subtitled in the player's language.
- Station names stored in all three scripts in `stations.json`.
- Community translations welcome via `localization/` (Gujarati, Tamil, Bengali, Urdu, etc.).

---

## 19. Content, Sensitivity & Legal Notes

### Content warnings (shown at start)
Psychological horror, implied death, isolation, crowds, trains & heights, flickering lights. Optional photosensitivity mode.

### Sensitivity rules for contributors
- **Do not depict or reference real tragedies** on the Mumbai railways (e.g. real bombings, floods, stampedes, real accident victims). The horror is fictional and supernatural. The FOB crowd mechanics must never recreate a real incident.
- **Entities are railway archetypes**, never based on religion, caste, region, language community or ethnicity.
- No glorifying of dangerous real-world behaviour (door-hanging, roof-riding, track-crossing): in-game, these are always dangerous and punished.
- Respect the city: the game is a love letter to Mumbai's commuters, not a mockery of them.

### Legal / IP
- **Do not include the m-Indicator map image, name or logo in this repository or the game.** It was used only as a *reference* for network topology. The game ships its **own original, hand-made map**. Station names and line topology are public factual information.
- **Do not use** Indian Railways / Western Railway / Central Railway / MMRDA / Mumbai Metro **logos, official livery artwork or official announcement recordings.** Trains, boards and liveries must be *original designs inspired by* the real ones.
- **No real brand names** on in-game ads — use fictional brands.
- All fonts must be OFL/open licensed (e.g. Noto).
- All audio recordings must be made by contributors (public ambience only) or from CC0/CC-BY sources with attribution in `CREDITS.md`.
- All third-party assets must have a license compatible with the project; note the source and license in the asset's folder.

---

## 20. Contributing

Contributions of every kind are welcome: code, 3D art, textures, **field recordings**, **voice acting (Marathi/Hindi/English)**, writing (rules, lore, messages), translations, testing on low-end hardware.

1. Read this README and `CONTRIBUTING.md`.
2. Check open issues (labels: `good-first-issue`, `art`, `audio`, `station-data`, `writing`, `perf`).
3. For station data corrections, edit `data/stations.json` and run `tools/validate_stations` before opening a PR.
4. For assets, include: license, source, triangle count / texture size (art) or sample rate/length (audio).
5. Be kind. Commuters share the coach.

---

## 21. License

- **Code:** GPL-3.0 *(proposal — ensures forks stay open source; switch to MIT if maximum reuse is preferred)*.
- **Art, audio, writing & data:** **CC BY-SA 4.0**, unless a file's folder states otherwise.
- Godot Engine is MIT-licensed; see Godot's license for details.

---

<p align="center"><i>Pudhil station… ghar.</i><br><i>Next station… home.</i></p>
