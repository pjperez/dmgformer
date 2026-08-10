# Phase 7A Feasibility — Moon Below

## Decision

Moon Below is feasible within the existing 128 KiB ROM class, 8 KiB WRAM limit, CTX20 prompt contract, and approximately current transformer class. The design does **not** fit safely into the present Bank 0 layout without first moving cold Phase 6 code. Bank 0 recovery is therefore a Phase 7B entry gate, not an optional optimization.

## Verified Phase 6 baseline

Canonical values come from `benchmarks/phase6/results.json` and the production ROM audit:

| Metric | Phase 6 production value |
|---|---:|
| ROM | 131,072 bytes / 8 banks |
| ROM SHA-256 | `BB6A097657DC43700913EC86E2F0B8C68608FE58171A1D1B59D62C304075EA1F` |
| Model | D24, FFN32, 1 layer, 1 head, CTX20, VOCAB150 |
| Parameters | 11,822 |
| Model storage | 16,952 bytes |
| Static WRAM | 3,645 bytes |
| Conservative peak WRAM | 3,726 bytes |
| Bank 0 code | 15,750 / 15,872 bytes |
| Bank 0 headroom | 122 bytes |
| Bank 1 code | 8,795 bytes |
| Bank 2 | 16,384 bytes, model-full |
| Bank 3 | 568 bytes used |
| Bank 4 UI/compute | 7,721 bytes |
| Pure inference average | 101.92 frames / 1.706 s per token |
| Pure inference worst | 107 frames / 1.791 s per token |

The existing model's reported strict contradiction rate is 57.5%. That model is a performance fallback and parity reference; it is not content-quality evidence for the larger adventure.

## World-state memory

The complete persistent design fits in a 16-byte serialized state:

- 1 byte room;
- 1 byte inventory;
- 1 byte knowledge;
- 2 bytes world flags;
- 1 byte packed object modes;
- 3 bytes Warden position/target/meta;
- 1 byte lamp/corruption resources;
- 1 byte Vesper state;
- 1 byte turn;
- 2 bytes narration PRNG;
- 1 byte ending;
- 1 byte last outcome.

Flags used: 6 knowledge bits, 8 inventory bits, 16 world/event bits, 6 object-mode bits, and compact enums. The design does not need per-room prose state, arbitrary item positions, free-form dialogue history, health, a full map bitmap, or pathfinding work queues.

Estimated additional runtime WRAM beyond Phase 6:

| Allocation | Bytes |
|---|---:|
| Expanded serialized state and snapshot delta | 20–32 |
| Six-action menu IDs/targets | 12 |
| Transition condition/effect scratch | 16–32 |
| Threat resolution scratch | 8–16 |
| Prompt | remains 9 bytes |
| Route/test instrumentation in production | 0 |
| **Expected added production WRAM** | **56–92** |

Even allowing 160 bytes of implementation overhead raises the conservative peak to about 3,886 bytes, under 48% of 8 KiB. The existing 2,600-byte inference workspace remains the dominant allocation and must continue to be reused rather than duplicated.

## World and code ROM estimate

The deterministic world is table-friendly but not forced into a universal bytecode where a custom handler is smaller.

| Content | Estimate |
|---|---:|
| 14 room descriptors | 200–300 bytes |
| About 34 directed player exits | 140–220 bytes |
| Context-action references and conditions | 500–900 bytes |
| Ten object descriptors and modes | 100–180 bytes |
| Threat next-hop and patrol tables | 120–200 bytes |
| Ending predicates and route flags | 150–300 bytes |
| Static short UI labels and headers | 1.0–2.0 KiB |
| Banked world/action/threat code | 4–8 KiB |
| **World subtotal** | **about 6–12 KiB** |

Dataset sentences, paraphrase families, and route manifests are host artifacts and contribute zero production-ROM bytes.

The 128 KiB cartridge currently has three unused switchable banks (5–7), while Banks 1 and 4 also have substantial space. The expanded game and vocabulary are therefore ROM-feasible without changing cartridge size. A proposed allocation is:

- Bank 0: interrupt-sensitive code, minimal main loop, bank trampolines only;
- Bank 1: hot transition/sampling code already there, subject to measured call patterns;
- Banks 2–3: model package;
- Bank 4: inference compute and dirty renderer;
- Bank 5: world tables, condition/effect evaluator, and threat system;
- Bank 6: cold proof screens, ending screens, room headers, and static labels;
- Bank 7: model/vocabulary contingency or release spare.

No specific bank assignment is considered implemented in Phase 7A.

## Bank 0 gate

Only 122 bytes remain. Adding even a small unbanked dispatcher is unsafe.

Before world implementation, Phase 7B must:

1. map every Bank 0 symbol by size;
2. move proof UI, ending screens, static labels, cold transition helpers, and any non-interrupt code to switchable banks;
3. keep bank-switch trampolines and true hot/interrupt paths fixed;
4. add an automated map-file gate;
5. recover at least 1 KiB and target 2 KiB Bank 0 headroom;
6. fail the build on regression below the approved threshold.

World code must not begin until the 1 KiB gate passes. This is the only current hard implementation blocker; the design itself does not depend on the exact symbols moved.

## Prompt and context feasibility

The proposed encoder keeps the existing prompt length at nine tokens:

```text
ROOM LIGHT THREAT CONDITION ITEM OBJECT ACTION OUTCOME MOOD
```

Nine prompt tokens + up to ten visible tokens including punctuation + EOS equals the CTX20 limit exactly. Typical five-to-eight-token narration leaves additional slack. The entire world is not placed in context; exact transition outcome, one salient item, and one local object preserve semantic truth.

The fixed ordering is compatible with the current prefix-projection strategy in principle. Phase 7B should measure how many early slots are reusable. Room/light/threat/condition vary more than the Phase 6 static prefix, so cache benefit must be demonstrated rather than assumed.

## Vocabulary and model-size implications

Proposed vocabulary: approximately 228 tokens, reviewed before exceeding 232.

At current D24 storage:

- token embedding row: 24 int16 values = 48 bytes;
- output head row: 24 int8 values + int32 bias = 28 bytes;
- total marginal storage: about 76 bytes per vocabulary token.

From VOCAB150 to VOCAB228:

- +78 tokens;
- about +5,928 bytes model storage before padding;
- projected model storage about 22.3 KiB;
- +78 × 49 = 3,822 parameters;
- projected parameter count about 15,644 if the graph shape remains D24/F32.

This still fits in Banks 2–3 with room to spare. It increases output-head work by 52% for the head portion of inference, not for the entire transformer. A cautious Phase 7B performance planning range is roughly 1.9–2.15 seconds per token for the unchanged shape, but this is an estimate, not an acceptance result. The actual ROM must be profiled. Vocabulary pruning is the first performance response.

Model experiments should begin with D24/F32 and the controlled vocabulary. D24/F40 or D28/F40 may be evaluated only after the deterministic transition set and vocabulary are stable. No model may exceed 2.5 seconds per token without explicit approval and demonstrated game-quality benefit. The optimized Phase 6 model remains the fallback for kernel and performance regression isolation.

## UI implications

The existing Phase 6 two-column action grid can show a maximum of six actions as three rows. Moon Below requires:

- one compact room header, using short display forms where needed;
- one line of fixed state icons: fuel, corruption, threat, and key/feather relevance;
- generated narration area with incremental token writes;
- three-by-two direct action grid;
- changed labels when local actions disappear or learned rune verbs appear;
- explicit ending title and cause;
- proof mode remaining optional and visually separate.

No permanent model, build, attention, or performance banner belongs in the game screen. Dirty-tile rendering remains viable: ordinary turns update the narration rows, a few status tiles, and only action labels whose availability changed.

Potential short headers:

```text
FLOOD CELLAR   PUMP GALLERY   OSSUARY
SERVICE STAIR  WEST HALL      STAR ARCHIVE
LENS WORKSHOP  SILVER SHRINE  RAIN COURT
CLOCKWORK      OWL ROOST      OBSERVATORY
MOON SHAFT     MOON GATE
```

Final wording and layout are Phase 7B UI work, not Phase 7A implementation.

## Compute feasibility of game systems

- Threat movement is one table lookup, not pathfinding.
- Action conditions are byte/bit tests over a 16-byte state.
- At most six action records are emitted.
- Ending checks are short predicates after explicit final actions.
- Multi-turn WAIT repeats the normal update loop three times.
- Serialization is a fixed 16-byte copy.

These costs are negligible next to transformer inference. They should not threaten the sub-two-second token budget.

## Content-quality feasibility

The controlled setting and recurring syntax are favorable to a small model, but the design has more semantic axes than Phase 6: 14 rooms, four threat bands, four corruption bands, relationship state, object modes, and six endings. The nine-slot factorization prevents a full Cartesian explosion, while the proposed 18,000-record dataset and semantic masks provide coverage.

This is still a risk. Phase 7B must reject a model that is atmospheric but contradictory. The deterministic game remains playable under mediocre valid wording, but high contradiction rates would undermine the narrator premise and cannot be hidden behind masks that encode sentence paths.

## Playtime feasibility

Designed committed turns:

- Dawn escape: 32–48;
- Keeper route: 42–62;
- Silver/hidden route: 58–82.

At roughly five to eight generated tokens per action, current token latency alone contributes several minutes per run. Reading, route selection, threat planning, and puzzle discovery bring the first run into the 15–30 minute target. Phase 7B simulation must measure actions and ending distribution; physical-hardware playtests must measure wall-clock session length.

## Cut order if limits are exceeded

Cut or compress in this order:

1. low-frequency visible synonyms and the comma/two-clause option;
2. generated proper name `Vesper` in favor of `owl`;
3. room-specific visible nouns where prompt room tokens plus generic words suffice;
4. decorative LOOK-only object variants with no gameplay effect;
5. exact threat-direction words in generated prose, retaining fixed UI direction;
6. the optional Court–Clockwork cross-edge if balancing and table cost do not justify it;
7. separate outcome tokens that can be factored safely through item/object/mood slots.

Do not cut first:

- the three route identities;
- oil/crank/mirror opportunity costs;
- deterministic threat telegraphing;
- clue-based Echo and Orrery puzzles;
- accumulated ending predicates;
- fixed UI truth;
- hidden ending requirements.

If those core features do not fit, reduce presentation breadth or increase switchable ROM allocation before flattening the game into a linear demo.

## Acceptance audit

| Phase 7A criterion | Evidence |
|---|---|
| Entire game deterministic | 16-byte state, transition order, system rules, object modes, and ending predicates documented |
| Rooms/systems/items/transitions/puzzles/endings specified | `world-map.md`, `game-systems.md`, `endings.md`, and machine JSON |
| 15–30 minute target | Three route turn ranges and latency model |
| Three materially different routes | Dawn, Keeper, and Silver routes |
| At least four accumulated endings | Five authored conclusions plus capture; predicates combine route state |
| Narrator schema within context | 9 + 10 + EOS = CTX20 |
| Vocabulary and dataset strategy | about 228 tokens and about 18,000 records |
| Game Boy feasibility | 16-byte state, 56–92 expected new WRAM bytes, 6–12 KiB world ROM, two model banks |
| Phase 7B plan | `phase7b-implementation-plan.md` |
| Unresolved questions explicit | Listed below and in `game-design.md` |

## Unresolved validation questions

There are no blocking ambiguities in the deterministic design. These measured questions remain for Phase 7B:

- exact Bank 0 symbols to move and recovered headroom;
- actual VOCAB228 output-head latency;
- D24/F32 semantic capacity on held-out combinations;
- fuel and loud-action balance under simulation;
- route dominance and ending distribution in blind playtests;
- final DMG action-label readability;
- original-hardware timing and long-session stability, if hardware is available.

No physical-DMG validation is claimed by this phase.
