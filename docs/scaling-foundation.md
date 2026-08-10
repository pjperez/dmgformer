# Phase 2: architecture validation and scaling foundation

This phase validates DMGFormer's out-of-core design without increasing the
committed trained model. It adds deterministic synthetic graphs, an explicit ROM
layout compiler, span-specialized kernels, cost fitting, heatmaps, and regression
baselines. The generated evidence is in [the scaling report](scaling-report.md).

## Execution and metadata flow

The runtime still receives a compact immutable `ModelMetadata` root and a
`WeightReader`. Layer count no longer increases fixed-bank metadata: each layer
starts with a 46-byte packed descriptor inside the model stream, followed by its
packed linear rows. Only one `TransformerLayerDescriptor` is materialized on the
stack at a time.

A linear row is compiled as:

```text
[int32 little-endian bias][int8 weight 0]...[int8 weight N-1]
```

The kernel asks the reader for a contiguous span covering that row. Backend
dispatch and bank selection happen during span acquisition; the inner MAC loop
then walks a plain byte pointer. A benchmark-only bytewise kernel preserves the
old indirect-read behavior for controlled before/after measurement.

## Synthetic graph generator

`tools/synthetic_model.py` creates deterministic transformer graphs with
configurable layer count, embedding dimension, FFN hidden size, vocabulary,
context, heads, seed, and quantization declaration. Phase 2 accepts `int8` only;
INT4 and INT2 deliberately fail validation.

```powershell
python tools/synthetic_model.py --layers 32 --dim 16 --hidden 32 `
  --vocab 20 --quantization int8 --seed 1234 `
  --output synthetic.json --compile-dir synthetic-layout
```

The generator is independent of training and produces the same graph byte for
byte for the same configuration and seed.

## ROM layout compiler

`tools/compile_model.py` is the graph-to-ROM compiler front end. It emits the
logical image, placement manifest, bank heatmap, native chunked C, MBC5 bank C,
and storage-independent metadata C.

```powershell
python tools/compile_model.py synthetic.json --strategy bank-aware `
  --output compiled-model
```

The compiler owns offsets, row packing, alignment, padding, chunk assignment,
and bank statistics. Two strategies are available:

- `sequential`: packed rows and one global exp LUT;
- `bank-aware`: aligned layer blocks and a 64-byte exp LUT replica beside each
  layer, keeping frequently consumed data local without changing the math.

At 255,668 parameters, bank-aware placement reduces modeled switches per token
from 287 to 67. Current-model placement is recorded in
[`rom-layout.txt`](rom-layout.txt).

## Profiling methodology and cost model

Profiles contain exact semantic counts and deterministic LR35902 instruction
estimates. Exclusive buckets identify byte reads, bank selection, reader
dispatch, MAC arithmetic, activation, and other control work. Inclusive matrix,
attention, and MLP scopes intentionally overlap.

The benchmark does not use unconstrained regression for all coefficients:
streamed bytes and MACs are almost perfectly correlated in dense layers, making
that fit misleading. It obtains byte, bank-switch, and dispatch coefficients
from exclusive counters, then fits remaining compute/control cost against MACs:

```text
cycles = MACs             * 160.924
       + streamed bytes   * 52.000
       + bank switches    * 24.000
       + span dispatches  * 84.000
       + 5,016.6
```

The fit has R² greater than 0.999999. These are reproducible estimates, not
oscilloscope measurements; compiler-generated assembly remains the calibration
authority when GBDK or optimization flags change.

`gb/src/benchmark_main.c` removes the UI and exposes WRAM markers immediately
around `tf_forward`. GBDK 4.5.0 plus PyBoy 2.7.0 measured 281 active frames, or
19,732,944 DMG cycles, for the trained 2,948-parameter model. Its deterministic
estimate is 1,405,356 cycles, giving a 14.041× total wall-time calibration. The
factor is applied only to total runtime projections—not to individual exclusive
buckets—and is recorded in `benchmarks/hardware-calibration.json`.

## Scaling result

The series fixes `DIM=16`, `FFN=32`, `VOCAB=20`, and context two while increasing
layers from roughly 3K through 256K parameters. This isolates parameter scaling
from activation scaling.

- tracked inference RAM remains 1,613 bytes at every size;
- cycles, streamed bytes, and MACs grow approximately linearly;
- the 255,668-parameter image occupies 311,296 bytes of cartridge ROM;
- its deterministic estimate is 113,064,368 cycles; calibrated wall time is
  approximately 378.5 seconds per token;
- arithmetic is 58.21% of cycles and ROM reads plus switching are 27.38%, so the
  measured range remains compute-bound;
- extrapolating the fixed-shape series predicts about 442.2M estimated cycles,
  or 1,480 calibrated seconds per token, at one million parameters without
  building that model;
- span acquisition removes about 94.3% of reader dispatches and cuts the 256K
  bytewise estimate from 153.69M to 113.06M cycles.

As a hardware-path sanity check, the same headless PyBoy environment completed
the committed six-token boot sequence in 2,520 frames after span specialization,
versus 3,000 frames recorded immediately before this phase (about 16% fewer).

Complete tables are in [`scaling-report.md`](scaling-report.md).

## Reproducible benchmark and regression workflow

```powershell
mingw32-make benchmark
```

This regenerates 21 cases, executes native C inference, fits the model, compares
against `benchmarks/baseline.json`, and writes ignored Markdown/CSV/JSON beneath
`benchmarks/results/`. It flags regressions in cycles/token, RAM, switches,
streamed bytes, and ROM size.

Updating the committed baseline is explicit:

```powershell
mingw32-make benchmark-baseline
```

## Next limits

Activation RAM still scales with context and dimension; vocabulary IDs are
eight-bit; the safe generic MBC5 path addresses banks through 255 (about 4 MiB);
full-prefix recomputation remains expensive; and software multiply/divide
dominate runtime. Extending to the 9-bit 8 MiB path requires auditing banked
library calls.

INT4/INT2, compression, sparsity, MoE, KV-cache changes, and a committed
million-parameter model remain intentionally outside Phase 2.
