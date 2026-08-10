# Moon Below — production-ROM playtest report

## Scope

Ten structured emulator sessions were run through the production UI using only
D-pad/A controller inputs after boot. No final state was injected. Every menu
and serialized 16-byte state was checked against the deterministic host engine.

This is strong integration evidence, but it is **not a blind human playtest**.
Confusion, delight, first-time puzzle comprehension, and the 15–30 minute pacing
target still require external players.

## Sessions

- `dawn_true` — 16 actions, `FLED_AT_DAWN`, 13.72 s/action
- `dawn_forced` — 10 actions, `FLED_AT_DAWN`, 13.60 s/action
- `machine_bind` — 27 actions, `SEALED_MERCY`, 13.36 s/action
- `lower_bind` — 48 actions, `SEALED_MERCY`, 13.36 s/action
- `alignment_turn` — 27 actions, `OPEN_SKY`, 13.28 s/action
- `vesper_turn` — 32 actions, `OPEN_SKY`, 13.17 s/action
- `starless_morning` — 56 actions, `STARLESS_MORNING`, 13.35 s/action
- `new_warden_three_sources` — 28 actions, `NEW_WARDEN`, 13.07 s/action
- `taken_after_player_movement` — 7 actions, `TAKEN_BELOW`, 12.98 s/action
- `taken_after_warden_movement` — 12 actions, `TAKEN_BELOW`, 13.20 s/action

All six endings were reached and visibly presented. Across the sweep there were
zero menu/state mismatches, malformed outputs, or action-time full redraws.

## Issues found and corrected during ROM playtesting

- A post-action cursor refresh overwrote ending state for endings selected from nonzero menu slots; fixed and rerun across all endings.
- LOOK sampled every word and produced grammatical drift; changed to model-selected sentence-start sampling with conditioned continuation.
- Concrete nouns leaked across rooms; exact room/item/local grounding plus action/threat/outcome/position masks now prevent it.
- Chart, Reliquary, Vesper, and plural-room target grammar was corrected at the dataset source and all candidates were retrained.
- Proof-screen model identity was stale; it now matches `1050EC7326D18924`.

## Remaining human test checklist

- First-time blind, cautious, aggressive, knowledge, corruption, and resource-starved players
- Intentional bad decisions and repeated alternate-ending discovery
- Puzzle clue comprehension, perceived Warden fairness, UI abbreviations, and generation-wait tolerance
- Physical DMG/MGB/CGB timing and display inspection
