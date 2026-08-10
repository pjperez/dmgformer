# Moon Below — Deterministic Game Systems

This document is normative for Phase 7B. `adventure/phase7a-world.json` provides stable identifiers and data; this file defines transition order and rule semantics. Generated narration never runs until these rules have resolved.

## Compact state

The serialized game truth occupies 16 bytes.

| Byte | Field | Bits or range |
|---:|---|---|
| 0 | Room | 0–13 |
| 1 | Inventory | lamp, oil, crank, Moon Key, fork, mirror, prism, feather |
| 2 | Knowledge | echo, chart, bind, turn, break, Warden rule |
| 3 | World flags A | pump primed/drained, Reliquary open, vein open, hatch open, lens aligned, key purified, moonwash spent |
| 4 | World flags B | bell spent, clockwork primed, oil spent, four spent hiding places, unknown rune touched |
| 5 | Object modes | two bits each for crank commitment, mirror state, and prism state |
| 6 | Warden room | vulnerable node 0–9; 15 means removed |
| 7 | Warden target | vulnerable node 0–9 |
| 8 | Warden meta | alertness 0–3, quiet streak 0–1, patrol cursor 0–13 |
| 9 | Resources | fuel 0–6, lamp on, lamp phase 0–3, corruption 0–3 |
| 10 | Vesper | unmet, wary, allied, fled; warned bit |
| 11 | Turn | saturating 0–255 |
| 12–13 | PRNG | xorshift16, used for wording only |
| 14 | Ending | none or 1–6 |
| 15 | Last outcome | narration transition identifier |

Object-mode encoding is fixed:

- Crank: `00` uncommitted, `01` pump, `10` clockwork, `11` invalid.
- Mirror: `00` Reliquary, `01` carried, `10` installed in Dome, `11` scarred.
- Prism: `00` Workshop, `01` carried, `10` installed in Dome, `11` invalid.

Inventory distinguishes “uncommitted and still in room” from “uncommitted and carried.” `oil_spent` distinguishes oil still in the Pump Gallery from oil consumed while not carried. Gear-stair state is derived from crank commitment. Ending ID plus Warden room derive final binding/release state. Derived facts such as `lens_focused` are not stored: they are true exactly when the orrery is truly aligned and unscarred mirror plus prism are installed.

## Action availability and ordering

Only actions with a meaningful current target are offered. A completed TAKE disappears; a locked route is either absent or represented by one informative local action, never by several equivalent failures. The fixed menu draws one sound pip for noise 1 and two for noise 2; dark-travel modifiers are previewed on the affected exit while the lamp is off.

The stable menu order is:

1. defensive HIDE when adjacent danger and a valid spot exist;
2. irreversible local actions;
3. reversible local actions;
4. exits in each room's data order;
5. LOOK;
6. LISTEN.

The compiler emits three to six actions. If a hub has six exits/local actions, LOOK is supplied by the automatic entry description and LISTEN is omitted until a local action disappears or threat makes it relevant. No action page is required. D-pad navigation remains direct and dirty-tile rendering remains applicable because only changed labels and cursor tiles are written.

Menu movement, status inspection, and proof mode do not consume turns. Every confirmed gameplay action consumes at least one turn. A rejected impossible input cannot arise from the menu; debug-only invalid action IDs change nothing and consume nothing.

## Transition order

For a one-turn action:

1. Snapshot the pre-action state for testing and narration metadata.
2. Validate the action against the generated current action list.
3. Apply immediate player effects, including room movement, item transfer, flags, and corruption.
4. If the player entered the Warden's vulnerable room, resolve collision immediately.
5. Increment the turn counter.
6. Advance the lamp phase and consume fuel if required.
7. Apply action noise, dark-travel noise, target change, quiet streak, and alertness change.
8. Perform the scheduled Warden step if due; resolve collision.
9. For noise 2, perform one bonus pursuit step; resolve collision.
10. If the player survives, resolve deferred puzzle or ending predicates.
11. Derive the fixed UI changes and nine narration tokens.
12. Invoke generation.

For `WAIT IN RAIN`, steps 5–9 repeat three times with noise 0. Corruption falls only after all three subturns are survived. This prevents the cleanse from occurring after a mid-wait capture.

Collision takes priority over a scene exit. A player can be caught while making the final dash through the Dome hatch. A successful gate rune acts in a sanctuary and therefore resolves without a possible Warden collision.

## Turn and noise rules

Noise has three values:

- **0 — quiet:** does not retarget the Warden. It advances `quiet_streak`; every second consecutive quiet subturn lowers alertness by one.
- **1 — heard:** targets the player's current vulnerable room, raises alertness to at least two, and causes normal alert movement.
- **2 — loud:** targets the player, sets alertness to three, causes normal alert movement, then one bonus step.

If the player is in a sanctuary, its entry threshold remains the sound target. Entering a sanctuary records the vulnerable source room as that threshold. A safe room is therefore refuge, not threat erasure.

Noise sources are exact:

| Event | Noise |
|---|---:|
| Quiet action or lit movement | 0 |
| Enter a dark room with lamp off | 1 |
| Enter unlit Lens Workshop | 2 |
| Gear Walk in either direction | 1 |
| SPEAK | 1 |
| Primed pump or primed clockwork | 0 |
| Unprimed crank installation | 2 |
| Correct fork pattern | 0 |
| Blind fork strike | 2 |
| Ring Bone Bell | 2 |
| True orrery alignment | 0 |
| Force orrery | 2 |
| Touch unknown rune | 0 |

Multiple causes cap at noise 2; they do not add a third Warden step. Noise applies on the first subturn of a multi-turn action only unless the action explicitly declares repeated noise.

## Warden system

### State and graph

The Warden occupies exactly one of ten vulnerable rooms. It never occupies the Archive, Reliquary, Roost, or Gate. Initial state is Observatory Dome, alertness zero.

Pursuit uses a build-generated `next_hop[10][10]` table over the graph documented in `world-map.md`. No breadth-first search runs on the Game Boy. If two paths are equally short, the lower destination room index is chosen. The table is deterministic and exhaustively testable.

### Movement

- Alertness 0–1: one step after every even-numbered turn.
- Alertness 2–3: one step after every consumed turn.
- Alertness 0: advance the stored patrol cursor modulo 14 and move to that cycle entry.
- Alertness 1–3: take `next_hop[current][target]`.
- Noise 2: add one pursuit step after the scheduled step.
- Two consecutive quiet subturns: lower alertness by one and clear quiet streak.
- At corruption 3, alertness cannot decay below one while the player is in a vulnerable room. Inside a sanctuary it may decay to zero normally, allowing a camped threshold to return to patrol and preventing a dead state.

After a pursuit step, set the patrol cursor to the lowest cycle index containing the new Warden room. Repeated rooms in the patrol are therefore unambiguous when alertness later reaches zero. Moon Shaft is the sole pursuit spur outside the patrol cycle; reaching it sets the cursor to the final Clockwork entry, so the next zero-alert patrol step returns to the Dome. A successful hide advances from the stored cursor; a feather ward moves to its predecessor. Cursor behavior is part of transition-vector tests.

If the Warden is already at a sanctuary's threshold target, it waits there until retargeted or alertness falls to zero. This makes sanctuary exits a route-planning problem visible through `NEAR` and LISTEN.

### Telegraphing

The fixed status glyph is derived before every decision:

- `STILL`: alertness zero and graph distance greater than one.
- `ECHO`: distance greater than one but alertness nonzero, or distance exactly two.
- `NEAR`: graph distance one, or Warden waiting at the current sanctuary threshold.
- `HERE`: collision resolution is active; no new gameplay menu is shown.

LISTEN always consumes one quiet turn. It reports FAR or ADJACENT in fixed UI. With `knowledge.warden_rule`, an adjacent result includes the exact exit label from which the Warden will arrive. Vesper and the Bone Bell teach the rule. Narration may describe steps or chains, but cannot weaken or replace the fixed warning.

### Hiding and capture

There are four hiding places: Cellar locker, Service Stair alcove, West Hall curtains, and Workshop cabinet.

HIDE is offered only when:

- the lamp is off;
- the Warden is at graph distance one;
- that room's hiding place is unspent.

HIDE protects only during its own action resolution. If the Warden enters that room during the action, the player evades, the hide becomes permanently spent, the Warden moves to the next patrol-cycle node, and alertness becomes one. If no collision occurs, the hiding place is not spent, but the turn still passes. At corruption three, HIDE remains valid; the alertness floor simply makes danger return sooner.

An intact Vesper feather automatically prevents one otherwise fatal collision, including collision caused by player movement. The feather is consumed, the Warden moves one node backward on its patrol cycle, and alertness becomes one. The player cannot opt out at the moment of capture; preserving the feather for the hidden ending requires not being caught.

Any other collision in a vulnerable room triggers `taken_below`. Capture contains no random roll.

## Lamp and oil

- Taking the lamp sets fuel to four and leaves it off.
- LIGHT and EXTINGUISH each consume a quiet turn.
- Every fourth consumed turn while lit removes one fuel and resets lamp phase.
- At fuel zero the lamp turns off automatically.
- Oil adds three fuel, capped at six, when used on the lamp.
- Oil may instead prime the pump or clockwork; it is then consumed.
- A primed machine makes noise 0 when the crank is installed; an unprimed machine makes noise 2.
- Clue-reading and precise object actions in dark rooms require a lit lamp. Navigation and LISTEN remain possible without it.
- Entering a dark room unlit makes noise 1; Lens Workshop makes noise 2 because of loose glass.

The lamp does not repel or attract the blind Warden directly. It changes the player's noise and access to knowledge, avoiding a redundant “light monster” meter.

## Crank and route commitment

The single crank begins in the Pump Gallery.

- Installing it at the pump permanently drains the Cellar and opens Pump–Ossuary. Clockwork can no longer open.
- Installing it at clockwork permanently opens Clockwork–Dome. The pump remains flooded.
- Keeping it carried preserves both choices but costs travel and threat turns.
- Court–Roost–Dome bypasses clockwork.
- The flooded Cellar–Ossuary sluice permits lower-route scouting before drainage.

No crank placement creates a softlock. It changes route length, hazard, and available shortcuts.

## Knowledge and clue rules

Knowledge is a six-bit authoritative field. It is never inferred from generated text.

| Bit | Deterministic acquisition | Changed affordance |
|---|---|---|
| Echo | LISTEN at idle Pump Gallery | `USE LOW-HIGH-LOW` appears at Ossuary; quiet success replaces noisy blind strike |
| Chart | TOUCH CHART while lamp-lit | `ALIGN CHART` appears at Dome |
| Bind | Read lit chart reverse | `TOUCH BIND` appears at Gate if key is held |
| Turn | True alignment or allied Vesper | `TOUCH TURN` appears at Gate |
| Break | Enter opened Reliquary and inspect rune | `OPEN BONE VEIN`; contributes to SEVER |
| Warden rule | Allied Vesper or survive/observe Bell response | LISTEN names adjacent threshold and Bell action shows its lure target |

The UI uses static rune icons before learning and short fixed labels afterward. The model can describe discovery but cannot grant a bit.

## Corruption

Corruption ranges from zero to three and is visible once first acquired.

Gains:

- take Moon Key: +1;
- cross the undrained sluice: +1 per crossing, capped at three;
- force the orrery: +1;
- touch an unknown Gate rune: +1 once.

Reductions:

- Purify Moon Key with carried mirror at Reliquary: set corruption to zero, mark key purified, set mirror scarred.
- With allied Vesper, WAIT IN RAIN for three survived turns: −1, once.

At corruption two, Vesper warns but will not ally. Existing alliance is not broken until corruption three. At three, Vesper becomes fled, CLAIM appears at the Gate, alertness cannot fall below one while the player is vulnerable, and narration uses the possessed condition token. Sanctuary quiet can still reduce alertness to zero so a camped exit cannot become a permanent lock. The deterministic UI and actions remain truthful; “unreliable narrator” means hostile tone and ambiguous imagery, not false item or route state.

## Vesper

Vesper has four states:

- **unmet:** initial;
- **wary:** entered Roost with lamp lit;
- **allied:** SPEAK with lamp off and corruption 0–1;
- **fled:** TOUCH before alliance or reach corruption 3.

SPEAK at corruption two gives a deterministic warning and sets no alliance, allowing a later attempt after cleansing. Alliance grants TURN, Warden-rule knowledge, moonwash availability, and the feather. The player does not conduct free dialogue; one context action changes a compact state.

## Object interactions

| Object | Initial | State-changing actions | System or ending effect |
|---|---|---|---|
| Brass lamp | Cellar | take, toggle, refill | clue access, dark noise, fuel |
| Oil flask | Pump | refill or prime one machine | resource/noise opportunity cost |
| Iron crank | Pump | install below or above | major route commitment |
| Moon Key | Archive | take, purify, present | corruption and all Gate endings |
| Tuning fork | Workshop | play known pattern or strike | Echo Door and noise |
| Silver mirror | Reliquary | purify key or install | corruption versus hidden ending |
| Eclipse prism | Workshop | install | hidden ending |
| Vesper feather | granted | automatic ward or SEVER | threat insurance versus hidden ending |
| Star Chart | fixed Archive | read lit | Chart and BIND knowledge |
| Bone Bell | fixed Ossuary | ring once | deterministic threat lure and knowledge |

## Puzzle predicates

### Echo Door

`USE FORK` with Echo knowledge sets `reliquary_open=1`, noise 0. Without Echo knowledge, `STRIKE FORK` leaves it closed and produces noise 2. The player is not required to solve it to finish.

### Bone vein

Inside the opened Reliquary, inspecting the silver rune grants BREAK. `TOUCH BREAK` then sets `vein_open=1`. There is no guess action after the meaning is learned.

### Orrery

- With Chart: `ALIGN CHART` appears and sets `hatch_open=1`, `lens_aligned=1`, grants TURN, noise 0.
- With or without Chart: `FORCE ORRERY` remains the explicit destructive alternative; it sets `hatch_open=1`, leaves `lens_aligned=0`, adds corruption 1, noise 2.
- Once open, neither action appears again.

Mirror and prism installation may happen before or after alignment. Focus is derived and requires true alignment plus both installed optics.

### Gate

Known final verbs appear independently. The action itself selects the ending predicate; there is no priority accident between BIND, TURN, SEVER, and CLAIM. Conditions and negative predicates are in `endings.md`.

## Anti-exploit and no-softlock rules

- LOOK and LISTEN always consume turns.
- Hiding only protects during one action and successful spots are single-use.
- Bone Bell is single-use.
- Moonwash is single-use and costs three threat updates.
- Oil and feather are consumed.
- Crank, mirror, and prism installations are permanent.
- No mandatory item can be dropped or lost to an invalid target.
- Every crank commitment retains a path to Dome or an ending.
- A player without Moon Key can always pursue the Dome escape once the hatch opens.
- The Gate always offers LEAVE before an ending.
- Fuel exhaustion never makes navigation impossible; it makes dark travel noisy and clue actions unavailable until refilled.
- Corruption never produces a dead state: at three, CLAIM remains possible if the key is held, and Dome escape remains possible.
- If all hides and the feather are spent, danger is severe but legible; safe-room lures and quiet alert decay remain available.

## Determinism boundary

The PRNG is excluded from every condition above. It is read only by seeded top-k narration sampling after `last_outcome` is committed. Re-running a state/action transition with a different narration seed must produce byte-identical world state and may produce different semantically valid text.
