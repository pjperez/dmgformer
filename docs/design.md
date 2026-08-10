# DMGFormer design

DMGFormer is built around one rule: the Game Boy ROM must perform the same real autoregressive transformer inference as the Python and native C references. Model bytes live in cartridge ROM and are streamed through a storage abstraction; output tokens are never precomputed or looked up from canned completions. See [the out-of-core architecture](out-of-core-architecture.md) for the storage and profiling design.

## End-to-end pipeline

```mermaid
flowchart LR
    A[train/train.py\nfloat warm-up + QAT] --> B[train/quantize.py\nint8 weights + calibrated shifts]
    B --> V[tools/model_package.py\nranges + compatibility + contract]
    V --> LC[tools/model_compiler.py\nrow packing + bank layout]
    LC --> C[train/export_c.py\nmetadata + bank sources + vocab]
    C --> D[native/dmgformer.exe\ndesktop C reference]
    C --> E[gb/dmgformer.gb\nGBDK Game Boy ROM]
    B --> F[train/quant_infer.py\nsource-of-truth integer forward pass]
    F --> G[tests/test_quant.py]
    D --> H[tests/test_native.py]
```

The top-level build reflects the same stages:

```powershell
mingw32-make model   # train -> quantize -> export
mingw32-make native  # native C reference
mingw32-make gb      # copy shared C into gb/src and build ROM
mingw32-make test    # Python quant test + native-vs-Python bit-exact test
```

## Shared C and bit identity

`train/quant_infer.py` is the source-of-truth integer implementation. The C code in `native/transformer.c` and `native/fixedpoint.c` mirrors it using:

- int8 weights
- int16 activations
- int32 accumulators
- shift-only requantization
- a uint8 exp lookup table for attention softmax
- fixed-size static buffers

For the Game Boy build, the top-level `gb` target copies the shared handwritten C files from `native/` into `gb/src/` before invoking GBDK. The native and Game Boy builds therefore use the same transformer, reader interface, profiler hooks, and fixed-point helpers. Generated model metadata is identical; storage differs intentionally: native uses one byte array and DMG uses MBC5-banked chunks.

This is why Python, native C, and the ROM can be checked against each other token-for-token and logit-for-logit.

## Model architecture

The committed model dimensions (the playable Moon Below release) are:

```text
VOCAB=232
CTX=20
DIM=24
FFN_DIM=32
N_HEADS=1
N_LAYERS=1
HEAD_DIM=24
```

The release model is trained, quantized, and exported by the adventure pipeline
(`adventure/phase7/train_models.py` -> `tools/model_package.py` ->
`adventure/export_adventure.py`); see `phase7b-acceptance.md` and
`phase7b1-acceptance.md`.  The `train/` pipeline below is the retained
arithmetic tutorial (the tiny 20-token corpus and D16 graph described in
`limitations.md`); its dims differ and are not what the ROM ships.

The forward pass is:

```text
token embedding + learned positional embedding
    -> Q/K/V linear projections with bias
    -> single-head causal self-attention
    -> output projection with bias
    -> residual add
    -> Linear DIM->FFN_DIM with bias
    -> ReLU
    -> Linear FFN_DIM->DIM with bias
    -> residual add
    -> final LM head Linear DIM->VOCAB with bias
    -> greedy argmax next token
```

There is deliberately no LayerNorm. That omission is not an accident: LayerNorm would add more difficult scaling and division behavior to an implementation whose goal is simple, bounded, bit-identical integer arithmetic on the Game Boy.

No `<bos>` token is inserted during generation. Prompts are encoded directly as word tokens, the last `CTX` tokens are passed to `tf_forward`, and the greedy next token is appended until `.` or `<eos>` is produced or the step limit is reached.

## Static buffers and no heap

The transformer owns all mutable buffers in one file-scope static workspace:

```c
static InferenceWorkspace inference_workspace;
```

The named workspace contains exact K/V caches, hidden/query/projection scratch,
attention probabilities/output, FFN storage, and output logits. It avoids
dynamic allocation and stack pressure while making ownership and lifetime
auditable. See `phase6-runtime-architecture.md`.

## Game Boy ROM UI

The MBC5 ROM presents a stable room/narration/status view and all eight actions
in a direct two-column grid. D-pad cursor movement writes only the old and new
cursor tiles. Generation emits controller-level UI events and appends only the
new word into a 20×17 shadow map. Proof/candidate details occupy a separate
intentional full-screen scene entered with START. The production-ROM test reads
generated tokens, UI states, write counters, and the actual BGM tile map from
WRAM/VRAM. See `phase6-ui-architecture.md`.

## Game Boy speed optimization

The Sharp LR35902 CPU runs at about 4.19 MHz and has no hardware multiply or divide. The dominant cost is multiplying int8 weights by int16 activations in the linear layers.

`fixedpoint.c` therefore uses `macmul(int8_t w, int16_t x)`, a dedicated shift-add helper over the at-most-7 magnitude bits of the int8 weight:

```c
if (m & 1) acc += xx;
m >>= 1;
xx += xx;
```

This computes exactly the same integer product as `w * x`, so it preserves bit-exactness with the Python reference and the native C behavior. Historically it reduced a direct-array 2-token forward pass from roughly 600 frames to roughly 194. The Phase 3 generalized out-of-core runtime measured 281 frames for its first adventure token. Phase 4 adds fixed-shape assembly, compute-specific signed-magnitude layout, and trained six-bit internal projections; the same release scenario now begins at 105 frames. See `phase4-performance.md`.

The Game Boy Makefile also passes SDCC speed-oriented flags:

```make
-Wf--opt-code-speed -Wf--max-allocs-per-node50000
```
