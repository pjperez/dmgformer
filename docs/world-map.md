# Moon Below — World Map

The world contains 14 locations. Four are static sanctuaries that the Warden cannot enter: Star Archive, Silver Reliquary, Owl Roost, and Moon Gate. All other rooms participate in its fixed pursuit graph.

## Readable map

```text
                                  [13 MOON GATE]
                                         |
                                  key    [12 MOON SHAFT]
                                         /            \
                              hatch open/              \vein open
                                       /                \
                         [11 OBSERVATORY DOME]       [7 SILVER RELIQUARY]*
                              /              \                 |
                     [10 OWL ROOST]*     [9 CLOCKWORK]     silver door
                           |               /       \            |
                      [8 RAIN COURT]------/       [6 LENS]   [2 OSSUARY]
                           |                         |          /       \
                           +--------[4 WEST HALL]----+   drain/         \sluice
                                      /       \             /           \
                           [5 STAR ARCHIVE]* [3 SERVICE STAIR]---[1 PUMP]
                                                                |
                                                        [0 FLOODED CELLAR]

* Warden sanctuary
```

The Court–Clockwork edge is the noisy Gear Walk. Clockwork–Dome requires the crank to be committed upstairs. Dome–Shaft requires the orrery hatch. Ossuary–Reliquary requires the echo puzzle. Reliquary–Shaft requires BREAK. Shaft–Gate requires the Moon Key.

## Machine-oriented adjacency table

Room indices and edge order are stable design identifiers. Phase 7B may generate packed tables from these rows but must not renumber them silently.

| From | To | Player condition | Base noise | Deterministic side effect |
|---:|---:|---|---:|---|
| 0 Flooded Cellar | 1 Pump Gallery | always | 0 | Dark-travel modifier may add 1 |
| 1 Pump Gallery | 0 Flooded Cellar | always | 0 | Dark-travel modifier may add 1 |
| 0 Flooded Cellar | 2 Ossuary | always | 0/1 | If not drained: noise 1, corruption +1, lose one fuel if lit |
| 2 Ossuary | 0 Flooded Cellar | always | 0/1 | Same flooded-sluice rule if not drained |
| 1 Pump Gallery | 2 Ossuary | `pump_drained` | 0 | None |
| 2 Ossuary | 1 Pump Gallery | `pump_drained` | 0 | None |
| 1 Pump Gallery | 3 Service Stair | always | 0 | Dark-travel modifier may add 1 |
| 3 Service Stair | 1 Pump Gallery | always | 0 | Dark-travel modifier may add 1 |
| 3 Service Stair | 4 West Hall | always | 0 | Dark-travel modifier may add 1 |
| 4 West Hall | 3 Service Stair | always | 0 | Dark-travel modifier may add 1 |
| 4 West Hall | 5 Star Archive | always | 0 | Entering sanctuary preserves source as Warden target threshold |
| 5 Star Archive | 4 West Hall | always | 0 | Collision is checked on Hall entry |
| 4 West Hall | 6 Lens Workshop | always | 0 | Dark entry without lamp makes noise 2 because of loose glass |
| 6 Lens Workshop | 4 West Hall | always | 0 | Dark-travel modifier may add 1 |
| 4 West Hall | 8 Rain Court | always | 0 | Court is ambient-lit |
| 8 Rain Court | 4 West Hall | always | 0 | Dark modifier applies on Hall entry |
| 6 Lens Workshop | 9 Clockwork Chamber | always | 0 | Dark-travel modifier may add 1 |
| 9 Clockwork Chamber | 6 Lens Workshop | always | 0 | Dark-travel modifier may add 1 |
| 8 Rain Court | 9 Clockwork Chamber | always | 1 | Gear Walk always targets Warden; dark modifier does not stack above 1 |
| 9 Clockwork Chamber | 8 Rain Court | always | 1 | Gear Walk always targets Warden |
| 8 Rain Court | 10 Owl Roost | always | 0 | Entering sanctuary preserves Court as threshold |
| 10 Owl Roost | 8 Rain Court | always | 0 | Collision is checked on Court entry |
| 9 Clockwork Chamber | 11 Observatory Dome | `crank_commit == clockwork` | 0 | None |
| 11 Observatory Dome | 9 Clockwork Chamber | `crank_commit == clockwork` | 0 | Dark modifier applies on Clockwork entry |
| 10 Owl Roost | 11 Observatory Dome | always | 0 | Dome is ambient-lit; collision checked immediately |
| 11 Observatory Dome | 10 Owl Roost | always | 0 | Entering sanctuary preserves Dome as threshold |
| 2 Ossuary | 7 Silver Reliquary | `reliquary_open` | 0 | Enter sanctuary; preserve Ossuary threshold |
| 7 Silver Reliquary | 2 Ossuary | `reliquary_open` | 0 | Collision checked immediately |
| 7 Silver Reliquary | 12 Moon Shaft | `vein_open` | 0 | Enter vulnerable Shaft; collision checked immediately |
| 12 Moon Shaft | 7 Silver Reliquary | `vein_open` | 0 | Enter sanctuary; preserve Shaft threshold |
| 11 Observatory Dome | 12 Moon Shaft | `hatch_open` | 0 | Shaft is dark; dark modifier may add 1 |
| 12 Moon Shaft | 11 Observatory Dome | `hatch_open` | 0 | Dome is ambient-lit |
| 12 Moon Shaft | 13 Moon Gate | Moon Key carried | 0 | Enter sanctuary; preserve Shaft threshold |
| 13 Moon Gate | 12 Moon Shaft | `ending == none` | 0 | Collision checked immediately on Shaft entry |

### Threat-only graph

The Warden uses only the ten vulnerable nodes and these undirected edges:

```text
Ossuary—Cellar—Pump—Stair—Hall—Workshop—Clockwork—Dome—Shaft
                            \           /
                             Rain Court
```

It can use Cellar–Ossuary whether the water is drained; the creature is not constrained by the player's sluice hazard. Its next step is looked up in a generated 10×10 table. For equally short paths, the lower destination room index wins. There is no runtime pathfinding or random movement.

## Room catalogue

### 0. Flooded Cellar

- **Purpose:** establish escape, lamp economy, corruption, and the risky lower shortcut immediately.
- **Connections:** Pump Gallery; Ossuary through the sluice.
- **Objects:** brass lamp, initially with four fuel when taken.
- **Actions:** LOOK, LISTEN, TAKE LAMP, LIGHT/EXTINGUISH, ENTER PUMP, ENTER SLUICE; HIDE IN LOCKER replaces LISTEN when relevant.
- **Variants:** water high/drained; lamp present/taken; locker fresh/exposed; four Warden proximity states.
- **Hazards:** flooded crossing, darkness, and Warden collision.
- **Clues:** three water lines anticipate the pump rhythm; upward scratches point toward the normal route.
- **Irreversible events:** flooded crossing adds corruption; a successful locker evasion spends the locker.

### 1. Pump Gallery

- **Purpose:** present oil and crank opportunity costs and teach the Echo Door pattern.
- **Connections:** Cellar, Service Stair, and—after drainage—Ossuary.
- **Objects:** oil flask and single iron crank.
- **Actions:** LOOK, LISTEN, TAKE OIL, TAKE CRANK, USE OIL ON PUMP, USE CRANK ON PUMP, exits.
- **Variants:** idle/primed/drained; oil present/carried/spent; crank present/carried/committed.
- **Hazards:** an unprimed pump makes noise 2; the room is vulnerable and dark.
- **Clues:** LISTEN while idle records low-high-low; the oil label names flame and iron.
- **Irreversible events:** oil is consumed by priming; crank committed to the pump cannot open clockwork.

### 2. Ossuary

- **Purpose:** optional knowledge gate and single-use Warden lure.
- **Connections:** Cellar, drained Pump Gallery, and opened Silver Reliquary.
- **Objects:** fixed Bone Bell.
- **Actions:** LOOK, LISTEN, USE FORK, TOUCH BELL, and available exits.
- **Variants:** high/low water; bell intact/spent; silver door closed/open.
- **Hazards:** blind fork use and the bell each make noise 2; Warden can enter.
- **Clues:** three rib niches match the pump rhythm; bell carvings show the guardian following sound.
- **Irreversible events:** one bell ring spends it; solving the Echo Door permanently opens the Reliquary.

### 3. Service Stair

- **Purpose:** a narrow early threat tutorial and connector.
- **Connections:** Pump Gallery and West Hall.
- **Objects:** none.
- **Actions:** LOOK, LISTEN, ENTER PUMP, ENTER HALL, WAIT, conditional HIDE IN ALCOVE.
- **Variants:** dry/dripping after drainage; alcove fresh/exposed.
- **Hazards:** Warden and dark movement.
- **Clues:** tracks that end at walls suggest that sound, not sight, guides pursuit.
- **Irreversible events:** a successful evasion spends the alcove.

### 4. West Hall

- **Purpose:** central strategic hub where the threat can cut across route choices.
- **Connections:** Service Stair, Star Archive, Lens Workshop, Rain Court.
- **Objects:** none.
- **Actions:** four ENTER targets plus LOOK and LISTEN; HIDE IN CURTAINS replaces LISTEN when threatened.
- **Variants:** curtains fresh/exposed; doors become visually marked as their branch facts are learned.
- **Hazards:** the Warden has three onward pursuit branches; unlit travel is noisy.
- **Clues:** fixed door emblems communicate stars, glass, and rain.
- **Irreversible events:** a successful curtain evasion spends the curtains.

### 5. Star Archive

- **Purpose:** safe planning room, chart knowledge, and voluntary Moon Key commitment.
- **Connections:** West Hall only.
- **Objects:** fixed Star Chart; sealed Moon Key.
- **Actions:** LOOK, LISTEN, TOUCH CHART, TAKE MOON KEY, LIGHT/EXTINGUISH, LEAVE ARCHIVE.
- **Variants:** chart unread/read; key sealed/carried; corruption tone.
- **Hazards:** taking the key adds corruption; the Warden may wait outside.
- **Clues:** BIND, true alignment, and a note that the hunter guards the lock.
- **Irreversible events:** taking the key cannot be undone.

### 6. Lens Workshop

- **Purpose:** supply optional tools for the lower and hidden routes.
- **Connections:** West Hall and Clockwork Chamber.
- **Objects:** tuning fork and eclipse prism.
- **Actions:** LOOK, LISTEN, TAKE FORK, TAKE PRISM, two exits; conditional HIDE IN CABINET.
- **Variants:** tools present/taken; cabinet fresh/exposed.
- **Hazards:** unlit entry makes noise 2 because of loose glass; Warden can enter.
- **Clues:** three fork marks match the pump rhythm; prism inscription calls for silver reflection.
- **Irreversible events:** a successful cabinet evasion spends it.

### 7. Silver Reliquary

- **Purpose:** safe lower-route reward, BREAK knowledge, mirror choice, and alternate Shaft access.
- **Connections:** opened Ossuary door; opened bone vein to Moon Shaft.
- **Objects:** silver mirror.
- **Actions:** LOOK, LISTEN, TAKE MIRROR, TOUCH BREAK, USE MIRROR ON KEY, ENTER/LEAVE.
- **Variants:** mirror room/carried/installed/scarred; vein sealed/open.
- **Hazards:** key purification destroys the mirror's focusing utility; the Warden may wait at either exit.
- **Clues:** BREAK is carved behind the Echo Door; silver both reflects and absorbs.
- **Irreversible events:** vein opening; mirror scarring during purification.

### 8. Rain Court

- **Purpose:** ambient-lit split to Vesper or the Gear Walk and a dangerous corruption recovery.
- **Connections:** West Hall, Owl Roost, Clockwork Chamber.
- **Objects:** none.
- **Actions:** LOOK, LISTEN, three exits, conditional WAIT IN RAIN.
- **Variants:** moonwash unused/spent; Warden approach branch.
- **Hazards:** Gear Walk noise 1; moonwash advances three complete turns; Warden can enter.
- **Clues:** rain falls upward toward the roost; Vesper explains its cleansing use only after alliance.
- **Irreversible events:** moonwash removes one corruption once.

### 9. Clockwork Chamber

- **Purpose:** commit the crank to the quiet machine stair or cross noisily between branches.
- **Connections:** Lens Workshop, Rain Court via Gear Walk, and conditionally the Dome.
- **Objects:** no loose object; crank and oil may be installed here.
- **Actions:** LOOK, LISTEN, USE OIL ON GEARS, USE CRANK ON GEARS, available exits.
- **Variants:** gears locked/primed/moving; stair closed/open.
- **Hazards:** unprimed use makes noise 2; Gear Walk makes noise 1; Warden can enter.
- **Clues:** socket matches the pump; moving gears expose a quiet stair.
- **Irreversible events:** crank and optional oil commitments.

### 10. Owl Roost

- **Purpose:** relationship choice, alternate TURN knowledge, threat rule, and feather ward.
- **Connections:** Rain Court and Observatory Dome.
- **Objects:** Vesper's feather, granted rather than found.
- **Actions:** LOOK, LISTEN, SPEAK TO VESPER, TOUCH VESPER, LIGHT/EXTINGUISH, exits.
- **Variants:** Vesper unmet/wary/allied/fled; lamp and corruption bands.
- **Hazards:** lamp-lit approach makes Vesper wary; touch or corruption three makes it flee; Warden can wait outside.
- **Clues:** TURN, sound pursuit, feather warning, and moonwash.
- **Irreversible events:** Vesper may flee; feather is granted once.

### 11. Observatory Dome

- **Purpose:** survival exit, major realization, orrery puzzle, and hidden focus assembly.
- **Connections:** Owl Roost, conditional Clockwork stair, conditional Moon Shaft lift.
- **Objects:** installed prism and mirror become fixed local states.
- **Actions:** LOOK, LISTEN, USE PRISM, USE MIRROR, ALIGN CHART or FORCE ORRERY, conditional LEAVE AT DAWN, exits.
- **Variants:** orrery idle/aligned/forced; prism and mirror modes; hatch closed/open.
- **Hazards:** force makes noise 2 and adds corruption; Warden can enter.
- **Clues:** chains descend toward the gate; true alignment identifies TURN as release.
- **Irreversible events:** forced orrery forbids focus; installed optics cannot be recovered; LEAVE triggers ending 1.

### 12. Moon Shaft

- **Purpose:** exposed final approach that tests threat preparation.
- **Connections:** opened Dome lift, opened Reliquary vein, and Moon Gate when the key is held.
- **Objects:** none.
- **Actions:** LOOK, LISTEN, and available exits. There is no reusable hide action.
- **Variants:** lift, vein, and key access state.
- **Hazards:** Warden; darkness; a collision is lethal without the feather.
- **Clues:** chains visibly connect the hunter to the gate.
- **Irreversible events:** none on entry; the player may still retreat from the Gate before selecting a final rune.

### 13. Moon Gate

- **Purpose:** safe final chamber whose action set is the run's accumulated state.
- **Connections:** Moon Shaft while no ending has fired.
- **Objects:** gate, chains, and eclipse focus are local state, not inventory.
- **Actions:** LOOK, LISTEN, learned BIND/TURN/SEVER/CLAIM actions, LEAVE GATE.
- **Variants:** learned verbs, corruption, focused/unfocused light, Vesper and feather state.
- **Hazards:** one unknown touch adds corruption but never guesses a solution.
- **Clues:** fixed rune labels and chain movement preview consequences.
- **Irreversible events:** any successful final rune immediately sets exactly one ending.
