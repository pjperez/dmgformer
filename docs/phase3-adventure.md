# Phase 3: interactive generative adventure

## What runs on the cartridge

The deterministic engine owns eight rooms, six world objects (lamp, key, door,
rune, owl, and moon gate), eight actions, inventory/door/rune/owl flags, and win
and loss endings. It encodes the pre-action state, action, and deterministic
transition result as nine tokens. The transformer owns only the visible
narration. No runtime sentence table exists.

The minimal scenario is completable: the player begins with a small key, takes
the cellar lamp, opens the passage, travels north to the crypt, wakes the owl
once, and touches the rune to open the moon gate. Waking the owl a second time
drives it away; touching the crypt rune after that reaches the loss ending.

The selected quantized decoder has 11,822 trained parameters, a 150-token
vocabulary, 20-token context, dimension 24, FFN dimension 32, one attention
head, and one layer. Its 16,952-byte physical image occupies MBC5 banks 2–3.
Bank 1 holds UI text, engine code, and a 2,688-byte sparse projected-prefix
table. ROM0 ends below `0x4000`; linked static WRAM is 2,693 bytes.

## Prefix recomputation audit

The old loop called a full forward pass for every output token. For a prefix of
length `T`, it recomputed all `T` embeddings, Q/K/V/O projections, attention
rows, and MLPs. Only the last output head was useful.

The incremental path keeps exact int16 K/V for every layer and position. A new
token computes one embedding, one Q/K/V set, one attention row, one O/MLP path,
and the constrained output rows. Cache K/V storage is 1,920 bytes; the profiler's
conservative inference peak is 2,774 bytes.

For the fixed one-layer adventure prompt, positions 0–7 have only 28 possible
token/position combinations. Their layer-0 K/V projections are generated
offline with the bit-exact quantized arithmetic. Copying these exact values into
the ordinary cache is mathematically equivalent to live projection; the final
outcome token and all visible output tokens still run through real attention,
MLP, and output scoring on the Game Boy. This optimization is deliberately
disabled as a general multilayer shortcut.

Measured uninstrumented PyBoy frames for the same six-token LOOK response:

| Path | Token 1 | Token 2 | Token 3 | Token 4 | Token 5 | Token 6 | Total |
|---|---:|---:|---:|---:|---:|---:|---:|
| Full-prefix reference | 2,392 | 2,655 | 2,920 | 3,191 | 3,464 | 3,743 | 18,394 |
| KV cache, live nine-token prefill | 2,234 | 288 | 289 | 297 | 301 | 305 | 3,743 |
| KV cache + exact projected state prefix | 281 | 281 | 284 | 290 | 292 | 294 | 1,751 |

At 59.7275 DMG frames/s, the final first token is 4.705 s, the mean is 4.805 s,
the median is 4.805 s, and the worst token is 4.922 s. The target below 5 s is
met for every recorded token; the stretch target of 2 s is not met.

## Training and evaluation

`adventure/generate_dataset.py` creates 1,536 examples from 96 complete state
combinations. Every state/action has at least two phrasings. Validation holds
out 15 entire state combinations, rather than random sentences.

| Shape | Parameters | Quant token accuracy | Exact match | Unique responses |
|---|---:|---:|---:|---:|
| D16 / F24 | 7,166 | 75.12% | 32.50% | 28 |
| D20 / F32 | 9,562 | 53.91% | 0.00% | 47 |
| D24 / F32 | 11,822 | 82.58% | 42.50% | 40 |

The strict consistency metric counts only an exact known-valid reference and
therefore reports 42.5% before constraints. The ROM adds semantic bag-of-words
masks: state tokens are invisible, closed-door and dark-rune contradictions are
forbidden, only the current room name is available, repetition/punctuation are
guarded, and each transition exposes several synonymous content words. This is
not a phrase trie: word order, sentence length, and the final wording remain
model-scored. Alternating top-1/top-2 first-token selection produced, for the
identical initial LOOK action:

```text
the cellar waits in silence .
cold shadows fill the cellar .
```

## Product benchmark

The release ROM performs state encoding, exact prefix-cache seeding, local
generation, masking, and rendering. For the recorded response it averaged 4,656
MACs, 4,910 streamed model bytes, and two model-bank switches per visible token.
The eight cached prefix positions add 768 bytes of bank-1 reads to the first
token. Logical operation counts are in `benchmarks/adventure/profile.json`;
direct DMG frame measurements are in `benchmarks/adventure/e2e.json`.

The fixed eight-token regression build suppresses sentence punctuation until
token 8, then renders the result. It measured 2,337 frames (39.13 s) total:
281-frame first token, 288.14-frame average subsequent token, 288-frame p50,
and 293-frame worst token. These raw results are in
`benchmarks/adventure/e2e-eight-token.json`. The release ROM does not suppress
punctuation and normally stops after 4–8 visible tokens.

The primary remaining limits are arithmetic cost, the 150-row untied output
head (mitigated by masked-row scoring), quantized consistency, and growth of
attention/cache work with context. Physical DMG verification remains pending;
all reported timing is PyBoy 2.7.0 in DMG mode with one-frame uncertainty.
