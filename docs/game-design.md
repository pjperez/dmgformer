# Moon Below — Game Design

Status: Phase 7A design lock  
Machine-readable source: `adventure/phase7a-world.json`

## 1. High concept

The player is the last junior keeper of a ruined hilltop observatory, waking ankle-deep in water during a lunar eclipse with no memory of sounding the alarm. The immediate objective is to get out; the deeper objective, discovered rather than announced, is to decide what to do with the Moon Gate beneath the building. A blind, chain-draped Warden hunts sound through the observatory, but its chains run toward the gate: it may be guarding the player from the thing below rather than guarding the thing below from the player. Lamp fuel, one iron crank, a cursed Moon Key, three learned rune verbs, and the player's treatment of an owl named Vesper determine which routes and endings remain possible. The identity comes from making a small transformer the unreliable-sounding but semantically constrained voice of a completely deterministic gothic clockwork world.

Working title: **Moon Below**. Tagline: **The thing hunting you may be the only lock still holding.**

## Why this premise was selected

The provisional observatory premise is retained because it makes the technical limits productive:

- One building supports a dense 14-room graph without implausible scale.
- Repeated astronomical, metal, water, bone, and shadow language suits a controlled vocabulary.
- The eclipse creates three naturally lit rooms and an obvious 15–30 minute clock without requiring a literal countdown.
- A sound-hunting Warden creates route pressure with a tiny deterministic state and a precomputed first-step table.
- The same final mechanism supports survival, binding, release, corruption, and a difficult non-sacrificial solution.
- The owl and Warden are the only major entities. No nuanced dialogue or long social memory is required.

The design rejects a more conventional key-and-door cellar crawl because it would reproduce the Phase 6 problem at a larger scale: collect everything, open everything, then choose a final button. Here, the crank, oil, mirror, feather, corruption, and learned rune meanings change later affordances and exclude outcomes.

## 2. Player experience

### Opening: trapped, but already choosing

The player wakes in the Flooded Cellar. A brass lamp is within reach; a stair leads to the pump, while a half-submerged sluice offers a dangerous shortcut. The first two minutes contain three legible choices:

- take and light the lamp, gaining precise information but beginning a finite fuel clock;
- move in darkness, conserving fuel but making noise in dark rooms;
- enter the flooded sluice, gaining early access to the Ossuary at the cost of corruption and danger.

The Pump Gallery then presents the single iron crank and oil flask. The player can commit the crank to draining the lower route, or carry it toward the observatory machinery. Oil can quiet one machine or refill the lamp. These are real opportunity costs, not flavor selections.

### Exploration: learn a place and a predator

The West Hall opens three branches: knowledge in the safe Star Archive, tools in the unsafe Lens Workshop, and Vesper's route through the Rain Court. The Warden's deterministic movement becomes understandable through its status glyph, LISTEN, footprints, the Bone Bell, and Vesper. Safe rooms are useful but can become camped thresholds; noisy shortcuts can move danger away from one route and toward another.

### Escalation: every convenience closes something

Taking the Moon Key makes gate endings possible and adds corruption. Forcing the orrery opens the way quickly but adds corruption, makes noise, and permanently prevents true lens focus. Purifying the key removes corruption but scars the mirror, removing the hidden ending. The feather can save a life automatically, but once spent cannot complete the hidden ending.

### Major realization

At the Dome and Moon Shaft, visible chains reveal that the Warden is physically connected to the gate. The Star Chart calls one rune BIND; Vesper or true alignment calls another TURN; the Reliquary calls the third BREAK. TURN is not “escape.” BIND is not cost-free. The game's mystery resolves as a mechanical fact before the final choice.

### Final decision

The player may leave through the opened Dome, descend with only enough knowledge to bind or release, embrace corruption and claim the chains, or assemble the full silver-light solution. The final action menu contains only meanings the player has learned. An unknown rune can be touched once, but it raises corruption and never invents an outcome.

### Ending

Each ending is a deterministic consequence of the route: what was learned, which objects were committed, whether Vesper allied, whether the feather survived, how the orrery was opened, and how much corruption was accepted. The model narrates the consequence; it does not select it.

## 3. Core loop

```text
Read room, status glyph, and 3–6 current actions
→ choose one committed action
→ deterministic room/object/player state changes
→ fuel, noise, corruption, and Warden advance
→ collision or ending resolves
→ nine structured state tokens are encoded
→ transformer narrates the resolved event in 4–10 tokens
→ changed actions and status become visible
```

The loop remains interesting after twenty actions because each action has position in several overlapping economies:

- A quiet detour may save corruption but spend lamp fuel and let the patrol move.
- A noisy action may solve a puzzle and deliberately pull the Warden away from the next route.
- A safe room permits planning but does not clear the threat waiting outside.
- Knowledge replaces dangerous generic actions with quiet, named actions.
- Tools are committed to routes or endings and cannot all be used for every benefit.
- Repeated LOOK and LISTEN consume turns, so information is useful but not free.

Menu navigation, proof mode, and status inspection consume no game turn. Every confirmed gameplay action does, including LOOK, LISTEN, WAIT, lamp toggles, and failed attempts.

## Player-facing truth

The game remains coherent even if the narrator emits a dull sentence. The fixed UI always owns:

- room name;
- lamp fuel pips and lamp state;
- corruption marks once corruption is discovered;
- Warden status: `STILL`, `ECHO`, `NEAR`, or `HERE`;
- inventory icons;
- sound pips on actions that will make noise;
- learned rune labels;
- available action labels;
- deterministic ending title.

Narration adds atmosphere, local reaction, and varied emphasis. It is never the only statement that a key was taken, a route opened, danger is adjacent, or an ending occurred.

## Interaction model

The design uses ten verb kinds: LOOK, LISTEN, TAKE, USE, ENTER, HIDE, WAIT, SPEAK, TOUCH, and LEAVE. Targets make the action concrete: `USE FORK`, `ENTER ROOST`, `TOUCH BIND`.

The menu compiler emits three to six actions in stable priority order:

1. immediate defensive action, if relevant;
2. one or two local object actions;
3. exits in fixed room order;
4. LOOK or LISTEN when space remains.

When a hub would exceed six choices, threat-specific HIDE replaces LISTEN, and a completed local action disappears. No pagination is required for ordinary play. The Moon Gate can present up to six actions because learned rune actions replace unknown ones rather than accumulate without limit.

## Persistent dramatic systems

Five persistent gameplay dimensions interact:

1. **Lamp fuel and light** control clue access and quiet traversal.
2. **Warden position and alertness** turn noise into route pressure.
3. **Knowledge bits** replace dangerous attempts with safe, meaningful actions.
4. **Corruption** grants CLAIM while closing Vesper and hidden-ending paths.
5. **Vesper state and feather** provide knowledge, one capture ward, and hidden-ending eligibility.

Inventory and world flags support those systems but are not additional decorative meters.

## 8. Puzzle and decision design

| Design beat | Clue | Deterministic resolution | Cost or exclusion |
|---|---|---|---|
| Echo Door | LISTEN at the idle pump records low-high-low; the fork has three marked tones | USE FORK with `knowledge.echo` opens the Reliquary quietly | Blind use fails and creates noise 2 |
| Orrery | The lit Star Chart shows crown-eye-root | ALIGN CHART opens the hatch, focuses the lens, and teaches TURN | FORCE opens it noisily, adds corruption, and forbids true focus |
| Crank commitment | Pump and clockwork sockets visibly match the one crank | Install at pump for the lower route or at clockwork for the machine stair | The crank cannot be recovered |
| Oil commitment | Label mentions flame and iron | Refill lamp by three or prime one machine | Oil is consumed once |
| Mirror choice | Reliquary says silver absorbs stain and reflects eclipse | Purify the key to corruption zero or install the mirror at the Dome | Purification scars it; installation is permanent |
| Vesper approach | Owl shields its eyes from the lamp and recoils from the key | Extinguish and SPEAK at corruption 0–1 to ally | TOUCH or corruption 3 makes Vesper flee permanently |
| Risky shortcut | Water lines and the pump telegraph the sluice state | Cross before drainage to reach the Ossuary | Corruption +1, noise 1, and one fuel lost if lit |
| Bone Bell lure | Ossuary marks show the guardian answering a bell | Ring once to retarget the Warden to the Ossuary | Noise 2; bell cracks and cannot be reused |
| Moonwash | Allied Vesper explains the upward rain | WAIT three turns to remove one corruption | Works once while the threat advances three times |
| Gate language | BIND, TURN, and BREAK are learned in different branches | Only known rune meanings appear as actions | Unknown touch adds corruption once and does not resolve the gate |

This supplies three knowledge puzzles (Echo Door, Orrery, Gate language), four inventory/state interactions, more than two irreversible choices, one explicit risky shortcut, and multiple actions whose benefit depends on earlier knowledge.

## Route structure

### Dawn escape

Cellar → Pump → Stair → Hall → Court → Roost → Dome → LEAVE. The player can finish without taking the Moon Key or visiting the lower world. The orrery may be aligned from the chart or forced. This route emphasizes survival, fuel, and Vesper.

### Keeper route

Cellar → Pump → Stair → Hall → Archive/Workshop → Clockwork → Dome → Shaft → Gate. Carrying the crank upward creates a quieter machine approach. The player takes the Moon Key and accumulates enough language to bind, turn, or—if corrupted—claim.

### Silver route

The player learns the pump rhythm, obtains the fork, returns below, opens the Reliquary, learns BREAK, allies with Vesper, and assembles prism plus mirror under true alignment. It traverses both lower and upper loops and can reach the hidden ending. Committing the crank to the pump prevents the machine stair but the Court/Roost route still reaches the Dome.

The routes diverge well before the ending through crank placement, key acquisition, oil use, Vesper state, the lower-route puzzle, and orrery method. Backtracking allows recovery from many decisions, but not erasure of their costs.

## Playtime model

A normal route is expected to contain 32–62 committed actions; the hidden route contains roughly 58–82. At the existing measured inference rate, a six-token sentence takes roughly ten seconds of generation plus reading and decision time. Not every transition needs a full six-token generation—movement and status transitions may use four or five—but a first run naturally lands in the 15–30 minute target.

The game does not require visiting every location:

- Dawn escape: about 7 of 14 rooms.
- Keeper route: about 10 of 14 rooms.
- Hidden route: 13 of 14 rooms by design.

## Failure fairness

- `NEAR` is shown before an ordinary one-step collision can occur.
- LISTEN reports proximity deterministically; with Warden knowledge it identifies the adjacent threshold.
- Noise values are tied to visible action classes and documented through early consequences.
- Loud noise grants an extra Warden step, but the status updates before the next player decision.
- Four hiding places are single-use and visibly become exposed.
- The feather visibly trembles and automatically prevents one capture.
- Safe rooms are always identified by their silver or owl threshold art and cannot be entered by the Warden.
- No random roll changes movement, puzzle success, capture, or ending state.

## 10. Replayability

Second runs differ through more than prose:

- committing the crank below or above;
- spending oil on light, pump, or gears;
- taking or refusing the Moon Key;
- using the risky sluice before drainage;
- learning the Echo Door solution;
- allying with, frightening, or losing Vesper;
- using the feather as insurance or preserving it;
- purifying the key or preserving the mirror;
- aligning or forcing the orrery;
- manipulating the Warden with one bell lure;
- leaving early or pursuing one of four gate resolutions;
- different deterministic Warden positions caused by action timing and route.

Seeded generation then varies valid wording within those materially different states. PRNG never changes world truth.

## Design review answers

| Review question | Answer |
|---|---|
| Interesting decision within two minutes? | Yes: lamp/darkness, sluice/stair, then carry/install crank and oil use. |
| Can the player understand failure? | Yes: fixed threat status, LISTEN, noise consequences, exposed hides, and explicit ending title. |
| Can two runs differ before the ending? | Yes: route and state diverge at the Cellar, Pump, Hall, Archive, and Roost. |
| Does the threat alter route planning? | Yes: it moves through vulnerable hubs, camps safe thresholds, and follows player-created sound. |
| Are resources useful? | Yes: lamp/oil determine clue access, noise, and machine safety. |
| Does knowledge change decisions? | Yes: it exposes quiet puzzle actions and final rune meanings. |
| Can a reasonable choice be disastrous? | Yes: TURN sounds like escape but releases the presence; forcing the hatch enables survival while closing the best ending. |
| Are endings accumulated consequences? | Yes: predicates combine knowledge, objects, corruption, relationship, and route state. |
| Does generated narration add more than synonyms? | Yes: it conditions tone and local imagery on light, threat, corruption, salient items, and irreversible outcomes, while remaining non-authoritative. |
| Is mediocre narration survivable? | Yes: all game truth remains in fixed UI, state, and action availability. |
| Is it worth playing without the technical story? | The design offers readable stealth, resource trade-offs, clue-driven puzzles, route discovery, and a hard hidden resolution. Phase 7B blind playtests must confirm this claim. |

## Locked design versus validation questions

Phase 7A locks the room graph, objects, rules, ending predicates, and narration schema. The following are explicit Phase 7B validation questions, not permissions to invent new mechanics:

- Is lamp fuel 4 with one burn per four lit turns tense without encouraging constant menu toggling?
- Does the Court/Roost bypass make committing the crank to the pump strictly better than clockwork?
- Does the loud-action extra Warden step produce fair pressure at the two hubs?
- Are 32–82 committed turns consistent with a 15–30 minute physical-hardware session?
- Can D24/F32 support the proposed vocabulary and state distinctions at an acceptable contradiction rate, or is a modest shape change justified?
- Are `BIND`, `TURN`, `BREAK`, and `CLAIM` readable on the DMG screen without extra exposition?

Balance constants may move after simulation, but any change must preserve the documented opportunity costs and route identities.
