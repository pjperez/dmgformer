# Moon Below — Endings

Moon Below has six ending identifiers. Five are authored conclusions and one is a legible failure ending. No ending depends on narration text or a random roll.

## Ending matrix

| ID | Title | Final action | Core predicate | Target share |
|---:|---|---|---|---:|
| 1 | Fled at Dawn | LEAVE AT DAWN | hatch open | 35% |
| 2 | Sealed Mercy | TOUCH BIND | key, BIND, corruption ≤2 | 20% |
| 3 | Open Sky | TOUCH TURN | key, TURN | 10% |
| 4 | Starless Morning | TOUCH SEVER | all three verbs, true focus, allied Vesper, feather, low corruption | 5% |
| 5 | New Warden | TOUCH CLAIM | key, corruption 3 | 10% |
| 6 | Taken Below | preceding action causes unprotected collision | Warden and player collide in a vulnerable room | 20% |

The percentages are balancing targets, not random probabilities. Automated play and blind playtests should measure actual distribution.

## Resolution and overlap rules

1. An existing ending is terminal; no further game action is accepted.
2. Collision caused by movement or threat update resolves before a pending room-exit ending.
3. A feather or valid hide resolves before capture.
4. Gate actions are distinct menu actions. The engine does not choose among overlapping predicates.
5. SEVER appears only when its complete predicate is true. BIND, TURN, and CLAIM may appear beside it if independently learned; the player knowingly selects one.
6. Once a successful final action sets an ending ID, the remaining turn has no threat update that can overwrite it. The Gate is a sanctuary.
7. Unknown-rune touch adds corruption once and sets no ending.

This order prevents a generic corruption check from stealing a selected BIND or TURN ending and prevents LEAVE from masking a capture during the final dash.

## 1. Fled at Dawn

**Deterministic condition**

```text
room == observatory_dome
&& action == leave_at_dawn
&& hatch_open
&& ending == none
&& final action survives Warden resolution
```

**Final action:** LEAVE AT DAWN.

**Required state:** opened hatch, by true alignment or force.

**Forbidden state:** prior ending. The Moon Key, corruption, and Vesper state do not block escape.

**Meaning:** The straightforward survival ending. The player reaches open air and chooses not to adjudicate an ancient mechanism. Dawn returns, but the Warden remains chained and the gate remains unresolved. It is survival, not moral certainty.

**Approximate rarity:** 35%, expected to be the most common first ending.

**Discoverability:** The opened hatch is visible in fixed room state and the explicit LEAVE action appears. The player never has to infer an exit from prose.

**Proof route:** Cellar → Pump → Stair → Hall → Archive for Chart or directly Court/Roost → Dome → ALIGN or FORCE → LEAVE. No Moon Key or lower route is required.

## 2. Sealed Mercy

**Deterministic condition**

```text
room == moon_gate
&& action == touch_bind
&& moon_key
&& knowledge.bind
&& corruption <= 2
&& ending == none
```

**Final action:** TOUCH BIND.

**Required state:** Moon Key and BIND knowledge.

**Forbidden state:** corruption three or prior ending.

**Meaning:** Apparently good but morally ambiguous. The presence remains sealed, but BIND pulls the Warden's living chains into the gate and makes its captivity permanent. The player saves the surface by ratifying the old keepers' cruelty.

**Approximate rarity:** 20%.

**Discoverability:** The reverse of the Star Chart names BIND. In the Moon Shaft the static chain state tightens toward the gate, previewing the cost. Vesper's warning adds interpretation but is not required.

**Proof route:** Take crank at Pump, carry it upstairs, read Chart and take Moon Key in Archive, install crank at Clockwork, align or force Dome, descend Shaft, select BIND. The alternate Reliquary–Shaft route also works.

## 3. Open Sky

**Deterministic condition**

```text
room == moon_gate
&& action == touch_turn
&& moon_key
&& knowledge.turn
&& ending == none
```

**Final action:** TOUCH TURN.

**Required state:** Moon Key and TURN knowledge.

**Forbidden state:** prior ending.

**Meaning:** Catastrophe. The gate turns outward, the Warden's chains fall, and the eclipse remains as an open wound in daylight. A hurried player can reasonably mistake TURN for opening the way home, but the Dome and Vesper both offer fair warnings.

**Approximate rarity:** 10%.

**Discoverability:** True alignment labels TURN as release. Allied Vesper teaches the same verb and warns that it is not escape. The fixed Gate art shows chains loosening when TURN is selected for confirmation.

**Proof route:** Take Moon Key, ally with Vesper or truly align the Dome, open the Shaft, and select TURN. No Reliquary objects are required.

## 4. Starless Morning

**Deterministic condition**

```text
room == moon_gate
&& action == touch_sever
&& moon_key
&& knowledge.bind
&& knowledge.turn
&& knowledge.break
&& lens_aligned
&& mirror_mode == installed_dome
&& prism_mode == installed_dome
&& vesper_state == allied
&& feather_carried
&& corruption <= 1
&& ending == none
```

**Final action:** TOUCH SEVER.

**Required state:** Moon Key; BIND, TURN, and BREAK; true orrery alignment; installed unscarred mirror and prism; allied Vesper; intact feather; corruption zero or one.

**Forbidden state:** forced orrery, scarred mirror, consumed feather, fled Vesper, corruption two or three, prior ending.

**Meaning:** The difficult hidden ending. The player reflects the eclipse through the prism, uses all three rune meanings as a grammar rather than a command, and severs the presence from the living Warden. Morning is starless—the supernatural proof is gone—but neither jailer nor sacrifice remains.

**Approximate rarity:** 5%.

**Discoverability:** It is assembled from explicit pieces:

- Chart: BIND and true alignment.
- Vesper or alignment: TURN.
- Reliquary: BREAK.
- Prism inscription: silver reflection.
- Mirror inscription: reflection versus absorption.
- Shaft chains: Warden and gate are connected.
- Feather: Vesper's freely given witness.

SEVER does not appear until every predicate is true, so discovery is about connecting clues and preserving resources, not guessing a final verb.

**Proof route:**

1. Take lamp, LISTEN at Pump for Echo, take crank and oil.
2. Read Chart and take Moon Key; corruption is now one.
3. Take fork and prism in Workshop.
4. Return to Pump, optionally prime it, and commit crank below.
5. Enter drained Ossuary, play low-high-low, open Reliquary.
6. Take mirror, learn BREAK, open bone vein; do not purify the key.
7. Return through Hall/Court, extinguish lamp, ally with Vesper; preserve feather.
8. Enter Dome, install prism and mirror, align from Chart.
9. Descend Shaft and choose SEVER.

The route is reachable without the Clockwork stair because Roost connects directly to Dome.

## 5. New Warden

**Deterministic condition**

```text
room == moon_gate
&& action == touch_claim
&& moon_key
&& corruption == 3
&& ending == none
```

**Final action:** TOUCH CLAIM.

**Required state:** Moon Key and maximum corruption.

**Forbidden state:** prior ending.

**Meaning:** A dark power ending rather than simple failure. The player takes the Warden's chains, keeps the presence contained, and becomes the next guardian. It rewards the mechanically convenient corrupt route while revealing its personal price.

**Approximate rarity:** 10%.

**Discoverability:** At corruption three the Moon Key's fixed item label changes from KEY to CLAIM at the Gate, the status marks are full, and Vesper flees. The ending is not triggered merely by reaching maximum corruption; the player still chooses CLAIM.

**Proof route:** Cross the flooded sluice (+1), take Moon Key (+1), force the orrery (+1), enter Gate, select CLAIM. Other corruption sources can substitute.

## 6. Taken Below

**Deterministic condition**

```text
warden_room == player_room
&& room is vulnerable
&& no valid hide resolves
&& no feather resolves
&& ending == none
```

**Final action:** The last ordinary action whose movement or threat update causes collision.

**Required state:** unprotected collision in one of ten vulnerable rooms.

**Forbidden state:** sanctuary, valid current-action hide, intact feather, prior ending.

**Meaning:** Failure. The Warden drags the player into the mechanism, either mistaking them for an intruder or accepting them as another piece of the seal. It supports the story's ambiguity without hiding the mechanical cause.

**Approximate rarity:** 20% on first runs, lower on learned runs.

**Discoverability:** The fixed threat glyph, LISTEN output, known noise classes, exposed-hide markers, and feather icon all explain the failure. The final screen includes the static cause label `CAUGHT AFTER: <ACTION>`; generated narration is supplemental.

**Proof route:** Any deliberately loud sequence can produce it. Automated tests use real actions to ring the Bone Bell, wait on the predicted approach, and enter the occupied threshold without feather or hide.

## Ending-state writes

The transition into each ending writes the ending ID first, then a compact final world mutation:

| Ending | Final deterministic mutation |
|---|---|
| Fled at Dawn | player marked outside; gate and Warden unchanged |
| Sealed Mercy | Warden room becomes removed; ending ID records the binding; gate sealed |
| Open Sky | gate open; Warden room becomes removed; presence released |
| Starless Morning | presence severed; Warden removed from pursuit but alive; feather committed |
| New Warden | player bound; old Warden removed; gate sealed |
| Taken Below | player captured; Warden remains at collision room |

These mutations are test-visible and serialize with the ending. Final narration receives an ending-specific outcome token but cannot alter the identifier.
