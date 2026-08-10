# Phase 7B Implementation Plan — Moon Below

Phase 7B begins only after the Phase 7A design artifacts and machine-readable world pass consistency validation. The current Phase 6 ROM remains a reproducible fallback throughout.

## Non-negotiable invariants

- The deterministic engine owns all game truth.
- The narrator receives a fixed nine-token prompt after transition resolution.
- No runtime sentence table, phrase trie, or seed-to-sentence mapping is introduced.
- No model training begins before executable transition classes and split keys are stable.
- Dirty-tile rendering, direct D-pad interaction, numerical parity, and production-ROM fingerprinting remain acceptance gates.
- The average token target remains under two seconds; 2.5 seconds requires explicit approval and demonstrated game-quality benefit.
- Bank 0 must have at least 1 KiB headroom before feature code lands; 2 KiB is preferred.

## Milestone 0 — Freeze the baseline and recover Bank 0

**Work**

1. Re-run Phase 6 acceptance and archive ROM SHA, model fingerprint, timings, map, and screenshots.
2. Add symbol-size reporting for fixed and switchable banks.
3. Move cold proof screens, ending screens, static labels, and safe transition helpers out of Bank 0.
4. Keep interrupt-sensitive code, the minimal main loop, and bank trampolines fixed.
5. Add a build failure when Bank 0 headroom is below the approved threshold.

**Gate**

- Phase 6 behavior and performance still pass.
- Bank 0 headroom ≥1,024 bytes; target ≥2,048 bytes.
- No unreviewed numerical or model change.

## Milestone 1 — Validate and generate world data

**Work**

1. Define a schema for `adventure/phase7a-world.json`.
2. Validate unique room/object/action/ending IDs, index continuity, reciprocal edges, conditions, and references.
3. Generate compact room, edge, object, label, and threat next-hop tables.
4. Emit a human-readable generated map and byte-cost report.
5. Place world tables in a new switchable bank, provisionally Bank 5.

**Tests**

- malformed and dangling design references fail generation;
- all 14 rooms are present and reachable under at least one legal state;
- threat next-hop table matches host shortest-path results for all 100 pairs;
- generated output is byte-identical across repeated builds.

**Gate**

- World generator and design validation pass without hand-edited generated C.

## Milestone 2 — Packed state and deterministic transition core

**Work**

1. Implement the documented 16-byte state with named pack/unpack helpers.
2. Implement reset, copy, equality, serialize, and deserialize.
3. Separate persistent state from ephemeral action-list and narration buffers.
4. Implement transition snapshots and last-outcome metadata.
5. Keep the PRNG outside all truth predicates.

**Tests**

- compile-time and runtime size assertions;
- round-trip every field value and boundary;
- invalid enum/mode rejection on host tools;
- byte-identical serialization in Python, native C, and Game Boy verification ROM;
- world transition equality across narration seeds.

**Gate**

- Exhaustive state-field round trips and cross-runtime vectors pass.

## Milestone 3 — Room graph and context-sensitive actions

**Work**

1. Implement legal exits and conditions from generated tables.
2. Implement stable action ordering and the three-to-six action cap.
3. Add item acquisition, installation, consumption, and local object modes.
4. Make confirmed LOOK/LISTEN/toggle/failure actions consume turns.
5. Return deterministic outcome IDs before any generation call.

**Tests**

- every edge in the adjacency table in both legal and illegal states;
- every room produces 3–6 unique meaningful actions;
- completed local actions disappear;
- no unavailable action is accepted by the engine;
- no crank placement, fuel state, or key state creates a softlock.

**Gate**

- All room transitions and item modes pass host and native tests.

## Milestone 4 — Lamp, corruption, Vesper, and Warden

Implement in this order so failures are isolated:

1. lamp phase/fuel, oil choices, and dark-room action restrictions;
2. corruption gains, cleanse paths, and level-three effects;
3. Vesper state machine, knowledge grant, feather, and moonwash;
4. noise calculation and exact transition order;
5. Warden patrol, pursuit table, alert decay, sanctuary thresholds;
6. single-use hides, feather ward, and capture.

**Tests**

- fuel burns on exactly every fourth lit subturn;
- dark/noisy modifiers cap at two;
- every corruption source and reduction, including three-turn moonwash;
- every Vesper transition and forbidden alliance state;
- all Warden node/target/alertness transitions;
- collisions after player movement and each Warden step;
- HIDE and feather precedence;
- repeated LOOK/LISTEN/HIDE/WAIT cannot freeze danger;
- PRNG changes do not alter state.

**Gate**

- Exhaustive threat transitions pass for all nodes, targets, alertness values, parity values, and noise levels.

## Milestone 5 — Puzzles, irreversible choices, and endings

**Work**

1. Implement Echo Door, crank/oil commitments, Reliquary/vein, Orrery, lens focus, and Gate language.
2. Implement all knowledge acquisition as engine bits.
3. Implement six explicit ending IDs and terminal transitions.
4. Add static clue labels and confirmation previews where the design requires them.

**Route tests using real actions**

- Fled at Dawn via true alignment;
- Fled at Dawn via force;
- Sealed Mercy through machine route;
- Sealed Mercy through lower route;
- Open Sky via Vesper TURN;
- Open Sky via true-alignment TURN;
- Starless Morning full proof route;
- New Warden via three distinct corruption sources;
- Taken Below after movement and after Warden movement;
- hidden near-miss: scarred mirror;
- hidden near-miss: consumed feather;
- hidden near-miss: forced orrery;
- BIND forbidden at corruption three;
- no ending triggers before its final action.

**Gate**

- Every ending reachable; all negative predicates proven; no overlap accident.

At this point the deterministic transition space is stable enough to freeze a `world_transition_version`. Model work may now begin.

## Milestone 6 — Narration-state encoder parity

**Work**

1. Implement the nine fixed slots and exact derivation priority.
2. Generate encoder golden vectors from legal route transitions.
3. Implement matching Python, native, and Game Boy encoders.
4. Audit which prompt-prefix projections are safely reusable.

**Tests**

- all slot categories and `NONE` values;
- salient-item priority conflicts;
- threat proximity at sanctuary thresholds;
- condition and mood boundaries;
- exact nine-token length;
- Python/native/Game Boy byte parity.

**Gate**

- Encoder parity passes across all enumerated transition classes.

## Milestone 7 — Dataset generator and contradiction validator

**Work**

1. Enumerate transitions from reachable engine states and route simulations.
2. Assign split groups before surface realization.
3. Generate approximately 15,000 valid and 3,000 contradiction records.
4. Enforce vocabulary and 4–10-token output limits.
5. Produce split, route, class, and rare-state coverage reports.
6. Validate forbidden facts and route-level accumulated state.

**Gate**

- no paraphrase leakage;
- every transition class, ending, failure, resource exhaustion, and threat band covered;
- every synthetic contradiction rejected;
- no impossible state in any record;
- deterministic dataset hashes.

## Milestone 8 — Vocabulary and model experiments

**Candidate order**

1. D24/F32 with pruned vocabulary near 205;
2. D24/F32 with full proposal near 228;
3. modest FFN increase only if semantic metrics justify it;
4. modest dimension increase only if memory and measured latency remain viable.

For each candidate report:

- token accuracy and exact match;
- semantic validity and contradiction domains;
- held-out state and route validity;
- repeated-state unique valid outputs;
- malformed/overlength rate;
- parameter count and package layout;
- vocabulary marginal cost;
- static and peak WRAM;
- measured PyBoy DMG token latency;
- projected original-DMG risk.

**Selection gate**

- zero contradictions on critical route/ending set;
- <1% contradiction on held-out legal states;
- zero malformed runtime outputs;
- state-sensitive pair success ≥95%;
- common eligible transitions show at least three valid outputs across eight seeds;
- average token <2 seconds preferred; no candidate >2.5 seconds without approval.

Do not compensate for a weak model with sentence-path masks. Prune vocabulary, improve data, or adjust a modest model shape first.

## Milestone 9 — Game Boy UI integration

**Work**

1. Replace Phase 6 demo labels with short room headers and six-action maximum.
2. Add fuel, corruption, threat, inventory, and learned-rune fixed indicators.
3. Preserve incremental token rendering and shadow tile map.
4. Update only changed action labels and status tiles.
5. Add explicit ending title/cause screens in a cold bank.
6. Keep proof mode optional and remove all permanent technical banners.

**Tests**

- all 14 room headers fit;
- every legal six-action state navigates in four directions;
- action confirmation maps to exact engine action ID;
- no ordinary transition performs a full redraw;
- long ten-token narration fits and completes cleanly;
- ending and return/reset flows are explicit;
- status truth remains readable with deliberately mediocre valid narration.

**Gate**

- automated tile-write acceptance and representative screenshot review pass.

## Milestone 10 — Balance and automated play

Build a host simulator that uses the same tables and transition semantics. Track:

- committed turns and wall-clock estimate;
- turns to first irreversible choice;
- rooms visited and unused content;
- fuel/oil/crank/mirror/feather use;
- threat encounters, hides, wards, and captures;
- corruption paths;
- ending distribution;
- route dominance;
- softlocks and unwinnable nonterminal states;
- repeated-action exploits.

Run exhaustive bounded search for reachability and thousands of policy-guided routes. Determinism means “seed” applies only to action policy and narration, not outcome rules.

Balance constants that may move without redesign: initial fuel, burn interval, alert decay cadence, and selected action noise. Preserve the documented opportunity costs and route identities.

**Gate**

- normal routes fall in 15–30 minutes in blind play;
- first meaningful choice under two minutes;
- all endings reasonably discoverable;
- no dominant route, infinite safe loop, or nonterminal dead state.

## Milestone 11 — `acceptance-phase7`

Add:

```text
mingw32-make acceptance-phase7
```

It must:

1. build the exact production ROM;
2. validate design and generated world data;
3. verify room and threat graph reachability;
4. run all route, puzzle, ending, and negative tests;
5. run encoder and inference parity;
6. evaluate held-out semantic validity and repeated-state variation;
7. measure inference, sampling, attention capture, and dirty rendering;
8. measure static/peak WRAM and every ROM bank;
9. enforce ≥1 KiB Bank 0 headroom;
10. audit ROM for sentence tables and phrase tries;
11. capture gameplay and ending screenshots;
12. emit Markdown/JSON/CSV reports;
13. emit ROM, model, world-data, vocabulary, and dataset fingerprints.

The acceptance target must build the same ROM that is distributed. Debug instrumentation and proof mode may be separate builds only when clearly labeled and never substituted for production measurements.

## Milestone 12 — Physical hardware preparation

If original hardware and a compatible flash cartridge are available, validate banking, LCD readability, input, dirty rendering, generation timing, long sessions, every ending, and state integrity. Record hardware, cartridge, ROM SHA, model fingerprint, and measured timings.

If hardware is unavailable, publish emulator evidence and a precise checklist. Do not claim physical validation.

## Proposed code and artifact boundaries

Names are provisional; responsibilities are not:

```text
adventure/phase7a-world.json        design source
adventure/phase7/                   generated data, dataset, model experiments
tools/generate_phase7_world.py      schema validation and packed tables
tools/simulate_phase7.py            route search and balance metrics
gb/src/game_state.*                 16-byte state and serialization
gb/src/world_data.*                 generated banked tables
gb/src/world_engine.*               actions and deterministic transitions
gb/src/warden.*                     pursuit and collision
gb/src/narration_state.*            nine-token encoder
tests/test_phase7_world.py          design/data consistency
tests/test_phase7_routes.py         real-action routes and endings
tests/test_phase7_narration.py      dataset and semantic validity
```

Generated files must carry schema version and source hash. Runtime modules must not read host narration targets.

## Completion definition

Phase 7B is complete only when Moon Below is a coherent 15–30 minute production ROM with three materially different routes, six reachable endings, clue-driven puzzles, a route-shaping deterministic threat, state-conditioned valid narration, performance and memory within approved budgets, reproducible acceptance artifacts, and blind-play evidence that the game works without explaining the transformer.
