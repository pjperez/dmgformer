# Phase 5: generative breadth and live attention

> Historical Phase 5 report. The player-facing seed lifecycle and gameplay UI
> were corrected in [Phase 5.1](phase51-release-correction.md). Use the Phase
> 5.1 ROM identity and measurements for the current release.

Phase 5 turns the Phase 4 performance build into a repeatable generative demo.
For one unchanged cellar state and the same LOOK action, fixed seeds 1, 2, 4,
and 7 produce four different valid sentences on the Game Boy. Tokens are
sampled autoregressively from the model's masked logits; no complete sentence
or phrase table is embedded in the ROM.

## Release identity and results

```text
ROM       gb/dmgformer.gb
SHA-256   575C9B69C5B5A522F8281482C7279B40CAE3A4E1AD1CB72C56D74DBC587FA5C5
Size      131072 bytes (8 banks)
Build     P5-20260712
FP        P5D24F6A
Model     D24F32-I6, 11822 trained parameters, vocabulary 150
```

The production ROM passed the PyBoy 2.7.0 DMG-mode Phase 5 gates:

| Metric | Result |
|---|---:|
| Valid unique LOOK responses, seeds 1/2/4/7 | 4/4 |
| Valid outputs over the 16-seed evaluation | 16/16 |
| Malformed or contradictory selected outputs | 0 |
| Average pure inference | 106.70 frames / 1.786 s |
| Worst pure inference | 119 frames / 1.992 s |
| Sampling overhead | 0.33 frames/token |
| Attention capture overhead | 0.42 frames/token |
| Attention plus narration rendering | 3.08 frames/token |
| Static / conservative peak WRAM | 3048 / 3129 bytes |

The four controlled responses are:

```text
seed 1  the room waits in silence .
seed 2  cold shadows fill the room .
seed 4  the cellar waits in silence .
seed 7  cold shadows fill the cellar .
```

`benchmarks/phase5/results.json` is the machine-readable result and
`benchmarks/phase5/report.md` is its compact report.

## Seeded constrained sampling

The selected decoder is balanced top-k sampling with `k=4`. A 16-bit xorshift
PRNG makes every choice reproducible. Candidates are ordered by quantized model
logit, with token ID as the deterministic tie-breaker, and ranks receive integer
weights 8, 4, 2, and 1. LOOK samples at every position; other actions sample
from the top two valid first tokens and then use greedy continuation to retain
their Phase 4 quality.

The evaluation compares greedy decoding, the former top-1/top-2 alternation,
top-k 3/4/5, and three lightweight temperature profiles. Greedy produces one
response, alternation two, and the selected top-k=4 policy four, while all
selected-policy outputs are valid. The full comparison is in
`benchmarks/phase5/sampling.md` and can be regenerated with:

```powershell
python tools/phase5_sampling_eval.py
```

The PRNG state is advanced only when more than one candidate exists. Resetting
the game restores seed 1. Repeated LOOK actions advance through 1, 2, 4, 7 and
then continue deterministically. A test or emulator script can write
`adventure_sampling_seed` to force a run. The greedy ROM remains a separate
bit-exact reference build.

## State authority and mask categories

The deterministic adventure engine remains authoritative for room, inventory,
objects, doors, owl/rune state, transitions, and endings. The transformer only
chooses narration tokens. The decoder applies these mask categories before
sampling:

1. **Sentence start:** permits only valid opening word classes.
2. **Outcome lexicon:** exposes words for LOOK, LISTEN, lamp, key, door,
   movement, rune, owl, win, or loss outcomes.
3. **Object presence:** suppresses `key` when it is not present/owned in the
   relevant state.
4. **Transition consistency:** a locked door cannot generate open/opening
   tokens; an unlit rune cannot claim blue fire, shining, or waking.
5. **Room consistency:** LOOK exposes only the current concrete room noun, plus
   the generic `room` noun.
6. **Repetition guard:** previously emitted content words are suppressed;
   `the` may recur but never consecutively.
7. **Termination and length:** punctuation is unavailable until a valid clause
   exists; a period terminates visible narration and is followed only by EOS.
8. **LOOK token-class grammar:** valid next-token classes enforce article/noun
   and subject/verb structure. The model and sampler still decide between
   `cold`/`the`, generic/concrete room nouns, ordering, and every chosen token.

The LOOK grammar is a portable shared C module in `native/generation_mask.c`,
copied unchanged into the Game Boy build, and mirrored by the Python evaluation.
Golden tests compare the allowed set at every grammar position. It is not a
phrase trie: it contains token classes and transitions, never complete response
strings.

## Live attention and presentation

During generation, narration appears token by token in the upper screen. The
lower screen shows one cell per actual context position: state prefix (`S`),
action (`A`), deterministic result (`R`), and visible generated words (`W`).
Unused and future positions are not drawn as evidence.

The transformer exposes the exact attention row already computed for the token
decision. Display code does not perform another attention pass. Because the
integer softmax uses a common denominator, comparing captured exponent/LUT
values relative to their row maximum is equivalent to comparing their normalized
probabilities. Four display buckets are derived with max-relative thresholds:

- white: zero/negligible;
- light gray: below 25% of the row maximum;
- dark gray: 25% to below 75%;
- black: at least 75%.

This is a quantized view of normalized relative attention, not a complete
explanation of why the model selected a word. The four shade tiles are built
once and only changed positions are rendered, avoiding flicker and full-screen
redraws.

START opens inspection mode. It shows the model/build identity, seed, action,
the latest genuine multi-candidate branch, its quantized scores and selected
token, the current attention checksum/heatmap, and the held-out challenge
selector. Forced final punctuation does not overwrite the saved branch proof.

## Held-out composition

Inspection SELECT cycles three complete state combinations from the validation
split: a dark tower, a dark crypt, and a tower with lamp plus key. These exact
combinations were not in the training-state split. Each is evaluated with all
four fixed seeds rather than a cherry-picked run. All 12 generated narrations
are valid; the concrete noun changes to `tower` or `crypt` when selected.

## Audit, tests, and reproduction

Run the release audit directly:

```powershell
python tools/audit_rom.py gb/dmgformer.gb
```

It reports identity, MBC5 model regions, model dimensions, vocabulary and UI
strings, sampling configuration, attention status, complete reference/demo
matches, and suspicious sentence-table symbols. The release audit passes with
zero complete narration/reference strings and zero sentence-table symbols.

The complete workflow is:

```powershell
mingw32-make benchmark-phase5
```

It builds release, greedy, attention-capture, rendering-disabled, and fixed
verification ROMs; runs sampler/mask/attention parity and regression tests;
checks deterministic diversity and held-out states; measures inference and UI
overhead; audits the ROM; and writes Markdown/JSON/CSV reports. The uninterrupted
demo and screenshots can be reproduced separately:

```powershell
python tools/demo_phase5.py --rom gb/dmgformer.gb --screenshots
```

Native C matches the Python token scores and attention rows. Incremental KV
attention matches full-prefix attention, projected-prefix cache seeding preserves
visible-token attention, Game Boy buckets/checksums match Python, and render-on
and render-off ROMs generate identical tokens for the same seed.

## Physical DMG status

The release uses no emulator-only delay or timing branch, updates after token
selection, and uses stable DMG-friendly shades without high-frequency flicker.
Build fingerprint, deterministic outputs, and attention checksums are available
on the inspection screen and in the demo JSON. Original DMG-01 verification is
still pending and is not claimed; follow `docs/physical-dmg-testing.md` before
making a hardware timing claim.
