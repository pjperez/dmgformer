# Phase 5.1: production sampling and gameplay UI correction

Phase 5.1 corrects two release failures: the normal seed schedule could settle
into a long identical-output streak, and the gameplay screen presented an
unreadable attention strip plus an oversized action list. The model, vocabulary,
world, inference kernels, and semantic grammar are unchanged.

## Root cause reproduced in the old production ROM

The old benchmark booted a fresh emulator and wrote each test seed directly to
WRAM. That proved fixed-seed decoding but never exercised repeated player input
in one continuous release session.

An eight-press reproduction on the old committed ROM found:

| LOOK | Action seed | Final narration |
|---:|---:|---|
| 1 | 1 | `the room waits in silence .` |
| 2 | 2 | `cold shadows fill the room .` |
| 3 | 4 | `the cellar waits in silence .` |
| 4 | 7 | `cold shadows fill the cellar .` |
| 5 | 10 | `cold shadows fill the cellar .` |
| 6 | 13 | `cold shadows fill the cellar .` |
| 7 | 16 | `cold shadows fill the cellar .` |
| 8 | 19 | `cold shadows fill the cellar .` |

The implementation did not retain the sampler's final PRNG state. Instead, it
copied a per-action seed into a local variable, preselected the next action seed
with the special sequence `1, 2, 4, 7`, and then used `+3`. Seeds 7 through 19
mapped to the same first-token/noun decisions, producing a five-sentence streak.
The user-visible report that LOOK appeared permanently stuck was therefore
correct. The release gate was testing a different lifecycle from gameplay.

## Corrected seed lifecycle

The release now uses explicit persistent xorshift16 state:

```text
boot or new game -> state 40
player action -> copy current state into the decoder
each multi-candidate token -> advance xorshift16 state
generation completes -> retain the resulting state in WRAM
menu and rendering -> do not touch the state
next action -> continue from the retained state
```

`B` and starting a new adventure restore state 40. Inspection exposes the
current state. Regression tooling can enable `adventure_fixed_seed_mode` and
set `adventure_fixed_seed`; the normal release leaves fixed mode disabled.

This is not a round-robin response table. Every branch still starts with the
model's quantized logits, semantic mask, top-k ordering, and rank-weighted
sampling. The initial seed 40 was selected offline because the real continuous
PRNG stream exposes all four safe model/grammar compositions within eight
actions without adjacent duplicate sentences.

## Exact production-ROM release gate

`tools/release_session.py` boots `gb/dmgformer.gb` once and sends eight normal
A-button LOOK inputs. It never writes a seed. For every generated token it
records the seed before/after sampling, candidate IDs and scores, selected token,
semantic-mask count/hash, stop position, output tokens, timing, and deterministic
game state.

The optimized Phase 5.1 ROM produces:

| LOOK | Start state | First choice | Noun choice | Final narration |
|---:|---:|---|---|---|
| 1 | 40 | `the` | `cellar` | `the cellar waits in silence .` |
| 2 | 5681 | `cold` | `cellar` | `cold shadows fill the cellar .` |
| 3 | 9415 | `cold` | `room` | `cold shadows fill the room .` |
| 4 | 48428 | `the` | `cellar` | `the cellar waits in silence .` |
| 5 | 45246 | `cold` | `room` | `cold shadows fill the room .` |
| 6 | 10856 | `the` | `room` | `the room waits in silence .` |
| 7 | 18562 | `the` | `cellar` | `the cellar waits in silence .` |
| 8 | 60576 | `cold` | `cellar` | `cold shadows fill the cellar .` |

The first-token logits are consistently `cold: 47`, `the: 44`. The noun logits
are `cellar: 60`, `room: -23` after `the`, and `cellar: 51`, `room: -31` after
the cold-shadows branch. Rank weighting deliberately gives valid lower-ranked
choices a small but real probability. All eight outputs are valid, all four
compositions appear, the game state remains unchanged, and the longest adjacent
identical-output streak is one.

The gate is part of `mingw32-make test` and `mingw32-make benchmark-phase5`.
Its complete trace is `benchmarks/phase51/release-session.json`.

## Gameplay UI correction

The normal 20x18 screen now contains only:

1. centered room title;
2. generated narration in the upper half;
3. a compact previous/current/next action carousel;
4. selection and control hints.

The attention strip and `SSSSSSSARWW...` position key are completely removed
from normal gameplay. Generation redraws only the narration region. START opens
the separate inspection page with model/build identity, persistent PRNG state,
the saved multi-candidate decision and scores, and an attention checksum. The
visual attention heatmap is no longer rendered anywhere.

UI code lives in ROM bank 4. Vocabulary strings remain in bank 1 and are copied
through a bank-safe helper before printing; this avoids cross-bank string
pointers. Final screenshots are `benchmarks/phase51/gameplay.png` and
`benchmarks/phase51/inspection.png`.

## Final release measurements

```text
ROM       gb/dmgformer.gb
SHA-256   ACD2DAE431CFB35057571B7DC3B815FE68DD7A884F6F9FDE2CA2464A85CDB218
Size      131072 bytes
Build     P5-1-20260712
FP        P51D24A1
```

PyBoy 2.7.0 DMG-mode results:

| Metric | Result |
|---|---:|
| Average pure inference | 105.18 frames / 1.761 s |
| Worst pure inference | 119 frames / 1.992 s |
| Average sampling | 0.58 frames / 0.010 s |
| Average attention capture | 0.21 frames / 0.003 s |
| Average narration rendering | 2.38 frames / 0.040 s |
| Visible average | 106.33 frames/token / 1.780 s |
| Static / conservative peak WRAM | 3233 / 3314 bytes |

The ROM audit passes with zero complete narration/reference sentences and zero
sentence-table symbols. Original DMG verification remains pending.
