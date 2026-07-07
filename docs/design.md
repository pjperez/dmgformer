# DMGFormer design

DMGFormer is built around one rule: the Game Boy ROM must perform the same real autoregressive transformer inference as the Python and native C references. The weights are baked into the ROM as C arrays; no output tokens are streamed, precomputed, or looked up from canned completions.

## End-to-end pipeline

```mermaid
flowchart LR
    A[train/train.py\nfloat warm-up + QAT] --> B[train/quantize.py\nint8 weights + calibrated shifts]
    B --> C[train/export_c.py\nmodel_weights.c/h + vocab.c/h]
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

For the Game Boy build, the top-level `gb` target copies the shared handwritten C files from `native/` into `gb/src/` before invoking GBDK. The native and Game Boy builds therefore use the same transformer and fixed-point helper code, plus identical generated `model_weights.c/h` and `vocab.c/h` arrays.

This is why Python, native C, and the ROM can be checked against each other token-for-token and logit-for-logit.

## Model architecture

The committed model dimensions are:

```text
VOCAB=20
CTX=8
DIM=16
FFN_DIM=32
N_HEADS=1
N_LAYERS=1
HEAD_DIM=16
```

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

The transformer uses file-scope static buffers such as:

```c
static int16_t hid[CTX][DIM];
static int16_t qbuf[CTX][DIM];
static int16_t kbuf[CTX][DIM];
static int16_t vbuf[CTX][DIM];
static int16_t abuf[CTX][DIM];
static uint8_t probs[CTX][CTX];
static int16_t ffn[FFN_DIM];
static int16_t tmp[DIM];
static int16_t logits[VOCAB];
```

This avoids dynamic allocation and keeps memory use predictable for the DMG. The model is microscopic, but it is still a real transformer block with learned embeddings, attention, an FFN, residuals, and an LM head.

## Game Boy ROM UI

The ROM is a 32 KB `.gb` program built with GBDK-2020. It contains four screens, cycled with START:

1. **MAIN**: prompt and generated output; A re-runs generation, B cycles through the four built-in prompts.
2. **NEXT TOKEN**: top-4 candidate tokens and display scores for the token immediately after the prompt.
3. **ATTENTION**: causal attention matrix for the generated sequence, shown as 0-9 intensities with token-letter row/column labels.
4. **MODEL STATS**: vocabulary size, context length, dimension, heads, layers, FFN dimension, int8 weights, int32 accumulators, and the note that inference is real and local on DMG.

The ROM keeps `gen`, `genlen`, and `prompt_idx` in WRAM so a headless emulator can verify the generated tokens by reading memory.

Generation is rendered live from inside the loop (`ui_live` in `gb/src/ui.c`): before each step it shows the sentence so far and a "computing" indicator, then after `tf_forward` returns it reveals the attention matrix that step produced (read from the transformer's `probs` buffer, with no extra forward pass) and the token that was chosen. This turns the otherwise-hidden compute into a watchable, token-by-token animation.

## Game Boy speed optimization

The Sharp LR35902 CPU runs at about 4.19 MHz and has no hardware multiply or divide. The dominant cost is multiplying int8 weights by int16 activations in the linear layers.

`fixedpoint.c` therefore uses `macmul(int8_t w, int16_t x)`, a dedicated shift-add helper over the at-most-7 magnitude bits of the int8 weight:

```c
if (m & 1) acc += xx;
m >>= 1;
xx += xx;
```

This computes exactly the same integer product as `w * x`, so it preserves bit-exactness with the Python reference and the native C behavior. On Game Boy hardware it avoids SDCC's generic 32x32 software multiply path and is much faster. In emulator measurements, one forward pass over a 2-token context dropped from roughly 600 frames to roughly 194 frames. A full 4-token generation is still slow: about 1400 emulated frames, or roughly 20-25 seconds at the real 60 Hz frame rate, but near-instant under emulator fast-forward.

The Game Boy Makefile also passes SDCC speed-oriented flags:

```make
-Wf--opt-code-speed -Wf--max-allocs-per-node50000
```
