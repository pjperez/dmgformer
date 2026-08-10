# Phase 4: sub-two-second token generation

Phase 4 reduces every recorded visible-token inference below two seconds in
PyBoy 2.7.0 DMG mode. The release is still a trained, autoregressive transformer:
it does not store complete narration responses, and the deterministic engine
only supplies state, action, and an auditable semantic candidate mask.

## Release result

DMG timing is 59.7275 frames/s, so the strict gate is `<119.455` frames.

| Benchmark | Token frames | Average | Worst |
|---|---|---:|---:|
| Natural LOOK | 105, 103, 106, 109, 111, 112 | 107.67 (1.803s) | 112 (1.875s) |
| Fixed eight-token | 105, 103, 106, 107, 109, 110, 113, 112 | 108.12 (1.810s) | 113 (1.892s) |
| All eight initial actions (49 tokens) | see `benchmarks/phase4/results.json` | 110.06 (1.843s) | 119 (1.992s) |

The shortest recorded valid response is `golden eyes follow you .` (five
tokens). The worst initial scenarios are LISTEN and OPEN DOOR at 119 frames.
The natural response and forced eight-token regression remain byte-for-byte
unchanged from Phase 3.

Phase 3 natural-token frames averaged 287.00 and peaked at 294. Phase 4 averages
107.67 and peaks at 112 for the same response, a 62.5% average reduction.

## Frame attribution

Stage markers are sampled once per DMG frame, so adjacent sub-frame stages have
±1-frame attribution uncertainty. The initial Phase 3 token profile measured
286 frames; projections consumed 213 frames (74.5%). The final six-token stage
ROM attributes its 677 sampled frames as follows:

| Stage | Frames/response | Share | Frames/token |
|---|---:|---:|---:|
| attention scores | 123 | 18.2% | 20.50 |
| weighted value | 79 | 11.7% | 13.17 |
| FFN second projection | 67 | 9.9% | 11.17 |
| FFN first projection | 62 | 9.2% | 10.33 |
| K projection | 54 | 8.0% | 9.00 |
| output projection | 53 | 7.8% | 8.83 |
| Q projection | 51 | 7.5% | 8.50 |
| V projection | 50 | 7.4% | 8.33 |
| output head | 45 | 6.6% | 7.50 |
| embedding | 32 | 4.7% | 5.33 |
| rendering | 25 | 3.7% | 4.17 |
| all remaining stages | 36 | 5.3% | 6.00 |

This is direct frame sampling, not a weighted operation estimate. The release
timing ROM is uninstrumented; its natural response is five frames faster than
the stage build.

## Selected kernels and layout

The portable C path remains available. The release selects generated and
LR35902-specific paths for the fixed D24/F32 shape:

- exact 24/32-element int8×int16 fused row dots for masked output scoring;
- an exact unsigned-byte×int16 quarter-square kernel for softmax probabilities;
- an exact 24-element signed int16 attention-score dot;
- a bank-4 column-major copy of the six internal projection tensors;
- signed-magnitude compute encoding (sign bit plus five-bit magnitude);
- one activation product table per input column, reused across 24/32 rows;
- fused bias initialization, matrix accumulation, requantization, and W1 ReLU;
- exact K/V writes and projected prefix seeding retained unchanged.

The trained Phase 4 graph constrains internal projection weights to six bits.
They remain int8 values in the generic model image; only the duplicated compute
layout changes representation. The untied autoregressive head remains int8.

## Multiplication study

The isolated ROM repeats each case long enough to reduce frame quantization.
Dot cases are normalized per MAC and include loop/call/accumulation overhead.

| Kernel | Frames | Operations | Cycles/op |
|---|---:|---:|---:|
| portable C shift/add int8×int16 | 302 | 8,192 | 2,588.8 |
| assembly shift/add int8×int16 | 140 | 8,192 | 1,200.1 |
| assembly quarter-square int8×int16 | 119 | 8,192 | 1,020.1 |
| assembly quarter-square uint8×int16 | 111 | 8,192 | 951.5 |
| fused dot24 int8×int16 | 213 | 12,288 MACs | 1,217.3 |
| fused dot24 int16×int16 | 878 | 12,288 MACs | 5,017.6 |

End-to-end selection mattered. A C quarter-square build was slower (300–314
frames/token), while assembly shift/add reached 231–246 and assembly
quarter-square reached 221–236. Fused row dots reached 154–168. The first C
column-major layout regressed to 259–273 and was rejected; the bank-local
assembly layout made column reuse profitable.

## Narrow-weight experiment and quality budget

Naive INT4 and trained INT4 did not pass quality and were rejected. The trained
INT4 candidate scored 0.8104 token accuracy, 0.3417 strict consistency, and 36
unique responses. A five-bit trial also failed. The selected trained six-bit
hybrid passes or improves every Phase 3 budget:

| Metric | Phase 3 | Phase 4 |
|---|---:|---:|
| token accuracy | 0.8258 | 0.8436 |
| exact match | 0.4250 | 0.4250 |
| strict state consistency | 0.4250 | 0.4250 |
| unique responses | 40 | 41 |

The model still contains 11,822 trained parameters. Sentence length, word order,
and token choice remain model-determined within the semantic mask.

## Output-head audit

The mask scores individual untied head rows; no phrases are stored. Natural
LOOK scores 9, 10, 10, 11, 10, and 9 rows. The release scans only the audited
narration vocabulary ranges (EOS/DOT 2–3 and lexical tokens 60–149), reducing
mask traversal from 150 to 92 rows. Masked best-token tracking is fused into
scoring, eliminating a redundant 150-logit pass. The external ranked selection
is intentionally outside inference timing and still reads the exact logits.

## Memory and cartridge image

| Resource | Phase 3 | Phase 4 |
|---|---:|---:|
| linked static WRAM | 2,693 B | 2,943 B |
| conservative peak WRAM | 2,774 B | 3,024 B |
| model storage | 16,952 B | 16,952 B |
| allocated ROM image | 64 KiB | 128 KiB |

The larger power-of-two MBC5 image holds the bank-4 compute copy and diagnostics.
It remains far below MBC5 and original DMG address-space limits.

## Correctness and reproducibility

The release passes Python/native bit-exact inference, exact KV-cache tests,
adventure transition tests, model compiler tests, all Phase 4 quality gates,
signed multiply extremes, unsigned probability extremes, dot24/dot32 tests,
signed int16 dot extremes, and a ROM test comparing all six specialized matrices
with generated scalar expected vectors.

Run the full build, benchmark, reports, microbenchmarks, and tests with:

```text
mingw32-make benchmark-phase4 GBDK_HOME=C:/path/to/gbdk
```

Artifacts are in `benchmarks/phase4/`. The release SHA-256 is
`DE92BBBFC55407E3C0B6CD7F48A7EFF21F9A31DEB5EC07335C5136B0383B668C`.
Physical DMG timing is not claimed; see `docs/physical-dmg-testing.md`.
