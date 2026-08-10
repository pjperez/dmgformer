# LR35902 kernel and calibration audit

`gb/src/microbench_main.c` is an uninstrumented nine-case ROM. PyBoy watches a
WRAM case marker, so profiler overhead is excluded. Each case repeats long
enough to make the ±1-frame timer uncertainty small. The measured composite
costs are stored in `benchmarks/adventure/microbench.json`.

```text
make gb-microbench
python tools/read_microbench.py
```

| Operation | Repetitions | Frames | Cycles/op |
|---|---:|---:|---:|
| signed int8×int16 multiply | 8,192 | 302 | 2,588.8 |
| multiply-accumulate | 8,192 | 330 | 2,828.8 |
| accumulator widening | 8,192 | 535 | 4,586.2 |
| random ROM byte | 4,096 | 319 | 5,469.1 |
| sequential cursor byte | 8,192 | 275 | 2,357.4 |
| alternating-bank read | 1,024 | 85 | 5,829.1 |
| span setup | 8,192 | 445 | 3,814.7 |
| WRAM cache read/write byte | 65,536 | 316 | 338.6 |
| full 150×24 head | 4 | 830 | 14,571,480 |

These are composite loop costs, not additive exclusive coefficients. Phase 3
therefore retires the old single 14.041× wall-clock factor for product claims:
latency gates use direct uninstrumented frames. The per-operation ROM remains a
diagnostic for deciding what to optimize.

The portable reference is `macmul`, a variable-length shift/add exact product.
A fixed seven-bit `macmul_fast` and cursor inner loop were compiled separately
with the old 2-token model:

| Variant | Active frames | ROM0 code + home | Static WRAM | Result |
|---|---:|---:|---:|---|
| full-prefix span reference | 281 | 7,750 B | 1,509 B | bit-exact |
| KV span | 302 | 7,478 B | 841 B | bit-exact |
| KV sequential cursor | 407 | 7,272 B | 841 B | bit-exact |
| KV fixed-seven-bit MAC | 320 | 7,478 B | 841 B | bit-exact |

The fixed loop was 6.0% slower than the matching KV span build, and cursor MAC
iteration was 34.8% slower. Both remain available for research, but the release
keeps direct contiguous spans and the portable variable-length MAC. The largest
measured win came from specializing output scoring to allowed rows and removing
whole-token prefix recomputation, not from speculative assembly. SDCC assembly
inspection showed generic call/index overhead dominated; a handwritten kernel
was not adopted without a positive frame result.

## Phase 4 fixed-shape kernels

Phase 4 supersedes the earlier release decision for the D24/F32 adventure. It
adds measured assembly shift/add, quarter-square, fused dot24/dot32, fixed int16
attention-dot, and signed-magnitude column-major matrix kernels. The isolated
results and end-to-end selection rationale are in
[`phase4-performance.md`](phase4-performance.md); machine-readable multiplication
results are in `benchmarks/phase4/multiplication.json`.
