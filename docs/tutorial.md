# DMGFormer Tutorial — Build a Transformer That Really Runs on a Game Boy

This is a complete, teachable walkthrough of the DMGFormer project. It explains
**every step of the pipeline and exactly what each one does**, from an empty
folder to a `.gb` cartridge image that runs a genuine transformer forward pass
on 1989 hardware.

By the end you will understand:

- how a tiny decoder-only transformer is built and trained in PyTorch,
- how to quantize it to **integer-only** arithmetic that a 8-bit CPU can run,
- how to make Python, desktop C, and Game Boy C produce **bit-identical** output,
- how the Game Boy ROM performs and visualizes real inference, and
- why every design decision was made.

> **The one rule of this project (honesty):** the Game Boy actually computes the
> answer. Nothing is faked, pre-baked, or looked up from canned text. Every next
> token is produced live while int8 weights stream directly from cartridge ROM. The
> model is *deliberately tiny* (20 words, 8 sentences) — it is a proof of
> concept, not a useful language model.

---

## Table of contents

0. [The big idea](#0-the-big-idea-one-algorithm-three-runtimes)
1. [Prerequisites and setup](#1-prerequisites-and-setup)
2. [Project map](#2-project-map)
3. [Step 1 — Corpus and vocabulary](#3-step-1--corpus-and-vocabulary)
4. [Step 2 — The float transformer](#4-step-2--the-float-transformer)
5. [Step 3 — Training (float + QAT)](#5-step-3--training-float-warm-up--qat)
6. [Step 4 — Quantization, the theory](#6-step-4--quantization-the-theory)
7. [Step 5 — Quantization, the code](#7-step-5--quantization-the-code)
8. [Step 6 — Exporting to C](#8-step-6--exporting-to-c)
9. [Step 7 — The native C reference](#9-step-7--the-native-c-reference)
10. [Step 8 — Bit-exactness tests](#10-step-8--bit-exactness-tests)
11. [Step 9 — The Game Boy ROM](#11-step-9--the-game-boy-rom)
12. [Step 10 — Running and verifying](#12-step-10--running-and-verifying)
13. [Exercises for learners](#13-exercises-for-learners)
14. [Troubleshooting / FAQ](#14-troubleshooting--faq)

Companion documents: [`design.md`](design.md) (architecture overview),
[`math.md`](math.md) (the integer math in precise form), and
[`limitations.md`](limitations.md) (what the model cannot do).

---

## 0. The big idea: one algorithm, three runtimes

A transformer forward pass is just a sequence of matrix multiplies, a softmax,
and some adds. Normally those run in floating point on a fast CPU/GPU. The Game
Boy's Sharp LR35902 CPU (~4.19 MHz) has **no floating point and no hardware
multiply or divide**. So the whole trick is:

1. Train normally in floating point (Python/PyTorch).
2. **Quantize** the model so inference uses only `int8` weights, `int16`
   activations, and `int32` accumulators — with *power-of-two* scales so that
   "rescaling" is a bit shift, never a multiply or divide.
3. Write that integer forward pass **once** as the source of truth
   (`train/quant_infer.py`), then mirror it exactly in C.
4. Run the *same integer arithmetic* in three places and prove they match
   bit-for-bit:

```mermaid
flowchart LR
    PT[PyTorch float model] -->|quantize| QI[quant_infer.py\nint-only reference]
    QI -->|export_c.py| NC[native C\ndmgformer.exe]
    QI -->|export_c.py| GB[Game Boy C\ndmgformer.gb]
    QI -. bit-exact .-> NC
    NC -. bit-exact .-> GB
```

Because the scales are powers of two and no floating point or 64-bit math is
used anywhere in inference, Python `>>`, desktop C `>>`, and SDCC's Game Boy
`>>` all produce identical results. That equivalence is what makes the project
*verifiable* rather than just a demo.

---

## 1. Prerequisites and setup

You need:

| Tool | Purpose | Notes |
|------|---------|-------|
| Python 3.12 + PyTorch (CPU) | train, quantize, export, test | `pip install torch numpy` |
| GCC (MinGW on Windows) | build the native C reference | provides `gcc` |
| GBDK-2020 v4.5.0 | build the Game Boy ROM | provides `lcc`/SDCC |
| `mingw32-make` | run the Makefiles on Windows | plain `make` is usually absent |
| PyBoy (optional) | headless emulator verification | `pip install pyboy` |

Set `GBDK_HOME` to wherever you unpacked GBDK-2020 (default in the Makefiles is
`C:/src/gbdk`). On Windows, use `mingw32-make` everywhere this tutorial says
`make`.

Sanity check your toolchain:

```powershell
python --version
python -c "import torch; print(torch.__version__)"
gcc --version
C:/src/gbdk/bin/lcc --version
```

---

## 2. Project map

```text
dmgformer/
├─ Makefile              top-level orchestration (train/quant/export/native/gb/test)
├─ README.md
├─ train/                everything that runs in Python
│  ├─ corpus.txt         the 8 training sentences
│  ├─ config.py          dims + vocabulary utilities
│  ├─ float_model.py     the PyTorch transformer (+ QAT fake-quant)
│  ├─ train.py           training loop (float warm-up then QAT)
│  ├─ quant_infer.py     THE integer forward pass (source of truth)
│  ├─ quantize.py        calibrate + quantize to int8, write model_quant.json
│  ├─ infer_quant.py     small CLI to run the quantized model
│  └─ export_c.py        emit C weight/vocab arrays + golden vectors
├─ native/               desktop C reference (identical math to the ROM)
│  ├─ fixedpoint.{c,h}   rshift_round, clamp16, cdiv, macmul
│  ├─ transformer.{c,h}  the C forward pass (mirrors quant_infer.py)
│  ├─ main.c             CLI driver (generate / trace / selftest)
│  ├─ model_weights.{c,h}  GENERATED metadata
│  ├─ model_storage.c      GENERATED native byte stream
│  └─ vocab.{c,h}          GENERATED
├─ gb/                   the Game Boy ROM
│  ├─ src/               shared C + UI + generated MBC5 model banks
│  └─ Makefile           GBDK build
├─ tests/                bit-exactness tests + golden_vectors.json
└─ docs/                 design.md, math.md, limitations.md, this tutorial
```

Two categories of C files matter:

- **Shared, hand-written C** (`transformer.*`, `fixedpoint.*`, `weight_reader.*`,
  `model.h`, `profile.*`): `native/` is the
  source of truth; the top-level `gb` target copies these into `gb/src/` before
  building the ROM.
- **Generated C** (`model_weights.*`, `model_storage.c`, `model_bank_*.c`,
  `vocab.*`): produced by `export_c.py`. Metadata is shared, while physical
  storage is native-contiguous or MBC5-banked.

---

## 3. Step 1 — Corpus and vocabulary

**Files:** `train/corpus.txt`, `train/config.py`
**Run:** nothing yet — this is read by later steps.

### The corpus

The entire training set is 8 short subject–verb–object sentences:

```text
the cat sat on the mat .
the dog sat on the rug .
the cat ate the fish .
the dog ate the bone .
the bird sat in the tree .
the fish swam in the pond .
the cat chased the bird .
the dog chased the cat .
```

Keeping it this small is intentional: it lets a microscopic model *memorize*
clean patterns, so we can focus on the quantization + hardware story instead of
fighting model quality.

### The vocabulary (`config.py`)

`build_vocab()` produces a **deterministic** word-level vocabulary: three special
tokens first, then every corpus word in sorted order.

```python
SPECIALS = ["<pad>", "<bos>", "<eos>"]
ordered = list(SPECIALS) + sorted(words)   # -> 20 tokens
```

Determinism matters because token IDs are baked into the ROM; the order must be
reproducible. The result (index → token):

```text
0=<pad> 1=<bos> 2=<eos> 3=. 4=ate 5=bird 6=bone 7=cat 8=chased 9=dog
10=fish 11=in 12=mat 13=on 14=pond 15=rug 16=sat 17=swam 18=the 19=tree
```

`config.py` also fixes the model dimensions that **must stay in sync** with the
C headers:

```python
CTX = 8       # context length (max tokens the model sees)
DIM = 16      # embedding / hidden width
N_HEADS = 1   # attention heads
N_LAYERS = 1  # transformer blocks
FFN_DIM = 32  # feed-forward hidden width
```

`encode`/`decode` convert between text and ID lists, and `save_vocab`/
`load_vocab` persist the token order to `vocab.json`.

> **Teaching note — why DIM=16 and not 8?** The original design targeted DIM=8.
> After int8 quantization, DIM=8 could not reliably route the subject→object
> dependency (e.g. mapping "the cat sat on the ___" to "mat") and produced only
> 2 of 4 valid sentences. DIM=16 gives 4/4 and still fits easily in Game Boy
> RAM. This is documented honestly in [`limitations.md`](limitations.md).

---

## 4. Step 2 — The float transformer

**File:** `train/float_model.py`

This is a real, if tiny, decoder-only transformer. Read `forward()` in `Block`
alongside this section.

### Architecture

```text
idx ──> token embedding + positional embedding                 (B, T, DIM)
     ──> ┌ self-attention block ──────────────────────────┐
         │  q = Wq·x + bq   k = Wk·x + bk   v = Wv·x + bv  │
         │  att = softmax( causal_mask( q·kᵀ / √d ) )      │
         │  ctx = att·v                                    │
         │  x = x + Wo·ctx + bo            (residual)      │
         └─────────────────────────────────────────────────┘
     ──> ┌ feed-forward block ────────────────────────────┐
         │  h = ReLU(W1·x + b1)                            │
         │  x = x + W2·h + b2             (residual)       │
         └─────────────────────────────────────────────────┘
     ──> logits = Whead·x + bhead                          (B, T, VOCAB)
```

Key points a learner should notice:

- **One attention head, one block.** `N_HEADS=1` means "the whole `DIM` vector is
  one head," which keeps attention indexing trivial.
- **Causal mask.** `torch.tril(...)` forbids a position from attending to future
  tokens — this is what makes it a *language model* rather than a bidirectional
  encoder.
- **Residual connections** around both the attention and FFN sub-blocks.
- **No LayerNorm.** This is deliberate. LayerNorm needs a mean, a variance, and a
  division per position — awkward and error-prone to make bit-exact in integer
  arithmetic on the Game Boy. Omitting it keeps the integer path simple and
  bounded. A tiny memorizing model does not need it.
- **Greedy generation.** `generate()` repeatedly takes `argmax` of the last
  position's logits and appends it. No sampling, no beam search.

### Quantization-aware training hooks (QAT)

The clever part of this file is that the *same* module can train in plain float
**or** simulate int8 during training, controlled by a global toggle:

```python
QAT = {"on": False}
```

Two "fake quantization" helpers use the **straight-through estimator (STE)** —
they round in the forward pass but let gradients flow through unchanged:

```python
def fake_quant_pow2(W):        # weights -> int8 grid with power-of-two scale
    fw = math.floor(math.log2(127.0 / W.abs().max()))
    scale = 2.0 ** (-fw)
    q = torch.clamp(torch.round(W / scale), -127, 127) * scale
    return W + (q - W).detach()   # value = q, gradient = dW  (STE)

def fake_quant_act(x, frac):   # activations -> int16 grid
    scale = 2.0 ** (-frac)
    q = torch.clamp(torch.round(x / scale), -32768, 32767) * scale
    return x + (q - x).detach()
```

Crucially, `fake_quant_pow2` computes `fw` **exactly** the way the real
quantizer will (`floor(log2(127/max|W|))`), and `fake_quant_act` uses the same
per-tensor fractional bits (`ACT_FRAC`) the deployed model will use. So the model
learns weights that are *already robust to the rounding it will actually suffer*.
Without QAT, this model loses several argmax decisions after quantization; with
QAT it survives.

---

## 5. Step 3 — Training (float warm-up + QAT)

**File:** `train/train.py`
**Run:** `make train`  →  `python train/train.py`
**Produces:** `train/model.pt`, `train/vocab.json`

The training loop is deliberately plain: full-batch Adam over the 8 sentences,
next-token cross-entropy, `<pad>` targets ignored via `-100`.

```python
EPOCHS = 3000        # float warm-up
QAT_EPOCHS = 3000    # quantization-aware fine-tuning
...
for epoch in range(1, EPOCHS + QAT_EPOCHS + 1):
    float_model.QAT["on"] = epoch > EPOCHS      # flip QAT on halfway
    logits = model(X)
    loss = F.cross_entropy(logits.reshape(-1, V), Y.reshape(-1), ignore_index=-100)
    loss.backward(); opt.step(); opt.zero_grad()
```

Two phases:

1. **Float warm-up (epochs 1–3000).** The model learns the task in clean floating
   point.
2. **QAT fine-tune (epochs 3001–6000).** With `QAT["on"]=True`, every linear layer
   fake-quantizes its weights and every activation is snapped to its int16 grid.
   The model adapts to rounding noise while it can still move its weights.

At the end it saves a checkpoint and prints greedy generations, which should
already reproduce the target sentences (e.g. `the cat -> the cat ate the fish .`).

> **Why warm up first?** Starting QAT from random weights makes optimization
> harder — the rounding noise drowns the early signal. Warm-up gets the model to
> a good basin, then QAT hardens it against quantization.

---

## 6. Step 4 — Quantization, the theory

This is the conceptual heart of the project. (Precise formulas live in
[`math.md`](math.md); here we build intuition.)

### Fixed-point numbers

An `int16` activation `X` represents a real number `x = X / 2^frac`, where `frac`
is a per-tensor number of "fractional bits." Larger `frac` = more precision but
smaller range. Example: with `frac=9`, the integer `4608` means `4608/512 = 9.0`.

### Power-of-two weight quantization

For a weight tensor `W` we pick the largest integer `fw` such that the biggest
weight still fits in int8's range of ±127:

```text
fw = floor(log2(127 / max|W|))
Wq = clip(round(W · 2^fw), -127, 127)     # int8
```

Because the scale is `2^fw`, converting back later is a shift, not a multiply.

### One matmul, step by step

For `y = W·x + b` where `x` has `in_frac` fractional bits and `W` has `fw`:

```text
acc = b_scaled + Σ  Wq[i] · Xq[i]        # int32 accumulator
                 i
```

Each product `Wq[i]·Xq[i]` has `fw + in_frac` fractional bits, so the whole sum
does too. The bias is pre-scaled to that same `acc_frac = in_frac + fw` when the
model is exported, so it can be added directly into the accumulator. Then we
**requantize** the result down to the output tensor's chosen `out_frac` with a
single rounding right shift:

```text
shift = acc_frac - out_frac
y = clamp16( rshift_round(acc, shift) )
```

That's it — no floating point, no division. Every linear layer in the model is
exactly this pattern with its own `shift` (`SHIFT_WQ`, `SHIFT_WK`, …).

### Rounding right shift

```text
rshift_round(x, s) = (x + (1 << (s-1))) >> s      # for s > 0
```

Adding half an LSB before shifting gives round-to-nearest. The subtle part: this
must behave identically in Python and C. It does, because arithmetic right shift
of a *negative* number floors in both languages, and `>>` on the biased value is
the same operation everywhere.

### Softmax without `exp` or floats

Real softmax needs `exp` and a division. We approximate it with a **64-entry
lookup table** and integer bookkeeping. For each attention row:

```text
scores[j] = Σ_d q[d]·k[d]            # int32 dot products (causal: j ≤ i)
rowmax    = max_j scores[j]
idx       = rshift_round(rowmax - scores[j], DSHIFT)   # 0..63, clamped
prob[j]   = exp_lut[idx]             # uint8, where exp_lut[k]=round(255·e^(-k/8))
psum      = Σ_j prob[j]
out[d]    = cdiv( Σ_j prob[j]·v[j][d], psum )          # truncating divide
```

Subtracting `rowmax` (standard softmax stabilization) makes every LUT index
non-negative. `DSHIFT` is *calibrated* so the largest score spread maps near the
end of the table.

### Truncating division (`cdiv`)

The only division in inference is the final `/psum`. C integer division
**truncates toward zero**; Python's `//` **floors** (differs for negatives). To
stay bit-exact, the Python reference uses an explicit truncating divide:

```python
def cdiv(a, b):
    q = abs(a) // abs(b)
    return q if (a < 0) == (b < 0) else -q
```

### Why it's provably identical across targets

1. Rounding right shift relies on arithmetic-shift flooring of negatives — same
   in Python and C.
2. Attention normalization uses truncating `cdiv`, matching C `/`.
3. **No floating point** appears in inference.
4. **No 64-bit** integers are needed (Q/K ranges and int32 accumulators are
   sized to stay within 32 bits).
5. The same hand-written C runs in the native and Game Boy builds.

---

## 7. Step 5 — Quantization, the code

**Files:** `train/quant_infer.py` (the reference), `train/quantize.py` (the tool),
`train/infer_quant.py` (a CLI)
**Run:** `make quant`  →  `python train/quantize.py`
**Produces:** `train/model_quant.json`

### `quant_infer.py` — the source of truth

This module is the **single definition** of the integer forward pass. Everything
else — native C, Game Boy C — is a translation of it. It contains exactly the
primitives from Step 4:

- `rshift_round`, `clamp16`, `cdiv` (the fixed-point helpers),
- `QuantModel.linear(W, b, shift, x, ...)` — the `y = W·x + b >> shift` pattern,
- `QuantModel.forward(tokens)` — embeddings → attention → FFN → LM head, returning
  the last position's logits,
- `next_token`/`generate` — greedy decoding.

If you ever change the algorithm, **change it here first**, then mirror it into
the C files and re-run the tests. Note the optional `trace` dict: passing one
records the intermediate scores/probs/logits, which `quantize.py` uses for
calibration and `main.c --trace` mirrors for debugging.

### `quantize.py` — calibrate, quantize, validate

This tool does four things:

**1. Calibrate activation ranges.** It runs a *float* forward pass
(`float_forward`) over every corpus prefix, recording the maximum absolute value
seen by each activation tensor (`res`, `q`, `k`, `v`, `h`, `logits`). From those
maxima it picks per-tensor fractional bits:

```python
def frac_for(maxabs, target):        # choose frac so maxabs ≈ target
    return floor(log2(target / maxabs))
```

Most tensors target `T_ACT=30000` (nearly fill the int16 range for precision).
**Q and K target a smaller `T_QK=4000`** on purpose: their dot product sums
`DIM=16` products, so keeping them small guarantees the `int32` score
accumulator never overflows. The calibrated result:

```text
res=9  q=9  k=9  v=12  h=10  logits=9
```

**2. Quantize weights and biases.** For each linear layer, `qlin` computes `fw`,
quantizes the weight to int8, pre-scales the bias to the accumulator frac, and
records the requantization `shift = (in_frac + fw) - out_frac`.

**3. Build the softmax LUT and calibrate the shifts.** It builds
`exp_lut[k] = round(255·e^(-k/8))`, then:

- runs the integer model with tracing to find the largest score spread across all
  corpus rows and picks `DSHIFT` so that spread lands at ~¾ of the table;
- finds the largest absolute logit and picks `LOGIT_SHIFT` so on-screen display
  scores are a couple hundred-ish.

**4. Validate.** It generates from the *quantized* model for the four prompts and
checks each output is a real corpus sentence. Success looks like:

```text
quant produces valid corpus sentences: 4/4
```

Everything is written to `model_quant.json` (dims, fracs, int weights, biases,
per-op shifts, the LUT, `DSHIFT`, `LOGIT_SHIFT`).

> **Try it:** run `python train/infer_quant.py --trace "the cat"` to watch the
> integer model's attention row, logits, and top tokens for a single step.

---

## 8. Step 6 — Exporting to C

**File:** `train/export_c.py`
**Run:** `make export`  →  `python train/export_c.py`
**Produces:** shared `model_weights.{c,h}` metadata and `vocab.{c,h}`, a native
`model_storage.c`, Game Boy `model_storage.c` plus `model_bank_*.c`, and
`tests/golden_vectors.json`.

This step sends `model_quant.json` through `tools/model_compiler.py`, which packs
bias/weight rows, streams layer descriptors, applies bank-aware placement, and
then emits:

- `model_weights.h` — compile-time dimensions and declarations for immutable
  `ModelMetadata` plus the platform-default `WeightReader`.
- `model_weights.c` — tensor offsets/shapes/types, shifts, attention constants,
  and golden vectors; it contains no raw parameter arrays.
- `model_storage.c` / `model_bank_*.c` — one canonical little-endian byte stream,
  exposed as simulated chunks on native and 16 KiB MBC5 chunks on Game Boy.
- `vocab.c/h` — the token strings and the four built-in prompts.
- `tests/golden_vectors.json` — a handful of prompts with their expected next
  tokens, used by the self-test.

All model bytes are `const`. On Game Boy each generated bank source uses
`#pragma bank N`; `rom_weight_reader.c` switches MBC5 banks automatically. No
matrix is copied into WRAM. See [the out-of-core architecture](out-of-core-architecture.md).

---

## 9. Step 7 — The native C reference

**Files:** `native/fixedpoint.{c,h}`, `native/transformer.{c,h}`, `native/main.c`,
`native/Makefile`
**Run:** `make native`  →  builds `native/dmgformer.exe`

The native binary exists so we have a **fast desktop reference** that runs the
*exact same integer code* the Game Boy will. It's the oracle the tests compare
against.

### `fixedpoint.c` — the primitives

Direct C translations of the Python helpers: `rshift_round`, `clamp16`, `cdiv`,
plus one Game-Boy-oriented helper, `macmul` (explained in Step 9).

### `transformer.c` — the forward pass

A line-for-line port of `quant_infer.py`, using fixed-size `static` buffers (no
heap):

```c
static int16_t hid[CTX][DIM];   // residual stream
static int16_t qbuf[CTX][DIM], kbuf[CTX][DIM], vbuf[CTX][DIM];
static uint8_t probs[CTX][CTX]; // attention probabilities
static int16_t logits[VOCAB];
```

`tf_forward(tokens, T)` runs embeddings → Q/K/V → causal attention (with the LUT
softmax and `cdiv` normalization) → output projection + residual → FFN + residual
→ LM head, then returns the argmax. Helper accessors (`tf_logit`, `tf_score`,
`tf_prob`, `tf_argmax`) let the UI and tests inspect internals **without
recomputing** — they read the buffers left by the last `tf_forward`.

### `main.c` — the CLI driver

```powershell
native\dmgformer.exe "the cat"            # generate
native\dmgformer.exe --steps 8 "the dog"  # generate up to 8 tokens
native\dmgformer.exe --trace "the cat"    # dump attention row, logits, top-4
native\dmgformer.exe --selftest           # run the golden vectors
```

Expected:

```text
the cat  -> the cat ate the fish .
the dog  -> the dog chased the cat .
the bird -> the bird sat in the tree .
the fish -> the fish swam in the pond .
```

> **Build gotcha:** GNU `make` predefines `CC=cc`, which doesn't exist on MinGW,
> so `native/Makefile` hard-codes `CC = gcc`.

---

## 10. Step 8 — Bit-exactness tests

**Files:** `tests/test_quant.py`, `tests/test_export.py`, `tests/test_native.py`,
`tests/test_profile_report.py`
**Run:** `make test`

This is what turns "it seems to work" into "it is provably correct."

- **`test_quant.py`** loads `model_quant.json`, runs the Python integer model, and
  checks it against the golden vectors and validity expectations.
- **`test_native.py`** is the critical cross-check. It builds the native binary,
  runs its self-test, then for **every corpus prefix** compares the *full `int16`
  logits vector* from native C against the Python `quant_infer` reference:

```text
compared 52 corpus prefixes, 0 mismatch(es)
test_native: PASSED (native C == python quant, bit-exact)
```

Zero mismatches across all 52 prefixes is the proof that Python and C execute
identical arithmetic. Any future change to the shared C (including the Game Boy
optimization) must keep this at 0.

---

## 11. Step 9 — The Game Boy ROM

**Files:** `gb/src/main.c`, `gb/src/ui.{c,h}`, the copied shared C, generated
weights, `gb/Makefile`
**Run:** `make gb`  →  builds `gb/dmgformer.gb` (32 KB)

The `gb` target first **copies** the shared C from `native/` into `gb/src/` so the
ROM provably uses the same forward pass, then invokes GBDK's `lcc`/SDCC.

### The generation loop (`main.c`)

`gen`, `genlen`, and `prompt_idx` are intentionally **global** (not `static`) so a
headless emulator can read the generated tokens straight out of work RAM.

```c
for (steps = 0; steps < MAX_STEPS; steps++) {
    build ctx from the last CTX tokens;
    ui_live(..., phase=0);            // "computing" — shown while the CPU works
    next = tf_forward(ctx, n);        // the real, blocking forward pass
    gen[genlen++] = next;
    blink the new word (phases 1/2);  // reveal + flash (see below)
    if (next is '.' or <eos>) break;
}
```

Controls:

- **B** — cycle the built-in prompt and generate.
- **A** — re-run generation for the current prompt.
- **START** — cycle the static screens.

### The four static screens (`ui.c`)

1. **MAIN** — prompt + generated output.
2. **NEXT TOKEN** — the top-4 candidate tokens and their display scores for the
   token right after the prompt. This shows the model *weighing options*, not
   emitting a canned answer.
3. **ATTENTION** — the causal attention matrix as single-digit 0–9 intensities,
   with token-letter row/column labels. You can see the lower-triangular (causal)
   structure directly.
4. **MODEL STATS** — vocab/ctx/dim/heads/layers/ffn, int8 weights, int32 accum,
   and "real local inference on DMG."

### The live view and word "flash" (`ui_live`)

Rather than hide the compute behind a frozen "thinking…", generation is drawn
**token by token**. `ui_live` has three phases:

- **phase 0 — computing:** shows the sentence so far and a "computing next
  token…" indicator (this is on screen while `tf_forward` runs).
- **phase 1 — reveal on:** shows the newest word, the attention matrix that
  produced it (with `>` marking the row that made the choice), and `-> word`.
- **phase 2 — reveal off:** same, but the newest word and the `-> word` line are
  blanked.

The loop alternates phases 1 and 2 a few times, so the freshly chosen word
**blinks** as it lands. To keep the display from jumping while it blinks,
`print_words_ex(..., hide_last=1)` prints *blanks of the same width* for the
hidden word — so line wrapping (and the attention matrix below it) stays put.

### Speed: the `macmul` optimization

The Sharp LR35902 has no multiply instruction. The dominant cost of inference is
the thousands of `int8 weight × int16 activation` products. SDCC compiles a plain
`(int32)w * (int32)x` into its **generic 32×32 software multiply** (`__mullong`),
which is slow. We replace it with a dedicated shift-add over the ≤7 magnitude bits
of the int8 weight:

```c
int32_t macmul(int8_t w, int16_t x) {
    uint8_t m = |w|;          // 1..127, at most 7 set bits
    int32_t acc = 0, xx = x;  // running x << k
    for (;;) {
        if (m & 1) acc += xx; // add the shifted activation for each set bit
        m >>= 1;
        if (m == 0) break;
        xx += xx;             // xx <<= 1
    }
    return (w < 0) ? -acc : acc;
}
```

This computes **exactly** `w*x`, so the desktop build (which just uses `*`) stays
bit-identical — the tests still report 0 mismatches. On hardware it roughly
**triples** throughput: a forward pass over a 2-token context dropped from ~600
to ~194 emulated frames. The `gb/Makefile` also passes SDCC
`--opt-code-speed --max-allocs-per-node50000`.

> The current span-streaming runtime's UI-free 2-token forward benchmark is 281
> frames (about 4.7 s), while the four-new-token boot flow takes about 2,520
> frames including reveal delays. It is slow, but genuinely computing.

---

## 12. Step 10 — Running and verifying

### One command for everything

```powershell
mingw32-make model    # train -> quantize -> export
mingw32-make          # build native + ROM from the exported weights
mingw32-make test     # prove native C == Python, bit-exact
```

### Run the ROM

Open `gb/dmgformer.gb` in a Game Boy emulator (**BGB**, **SameBoy**, or
**Emulicious**), or flash it to a real cartridge. On boot it generates the first
prompt; press **B** to change prompt, **A** to re-run, **START** to switch
screens.

### Headless verification with PyBoy (optional)

Because `gen`/`genlen` live at fixed WRAM addresses, you can prove the ROM's
output on the emulator by reading memory — no screen scraping:

```python
from pyboy import PyBoy
pb = PyBoy("gb/dmgformer.gb", window="null")
GEN, GENLEN = 0xC0B1, 0xC0BF
while pb.memory[GENLEN] < 6:
    pb.tick()
print([pb.memory[GEN + i] for i in range(pb.memory[GENLEN])])
# -> [18, 7, 4, 18, 10, 3]  == "the cat ate the fish ."
```

This is the same technique the project used to confirm all four prompts on the
Game Boy match the native reference exactly.

---

## 13. Exercises for learners

1. **Add a sentence.** Add a new line to `corpus.txt`, then run `make model` and
   `make`. Watch the vocab grow and the ROM learn the new pattern. (If a new word
   appears, the vocabulary and all IDs shift — that's expected.)
2. **Break bit-exactness on purpose.** Change `cdiv` in `quant_infer.py` to plain
   `//` and run `make test`. Watch mismatches appear for negative numerators —
   this teaches why truncation vs. floor matters.
3. **Shrink it.** Set `DIM=8`, `FFN_DIM=16` in `config.py`, retrain, and see how
   many of the 4 prompts survive quantization. This reproduces the design
   decision behind DIM=16.
4. **Change the LUT.** Try `LUT_N=32` or a different `exp` base and observe how
   `DSHIFT` recalibrates and whether generations stay valid.
5. **Profile the ROM.** Revert `linear()` to `(int32)w*(int32)x`, rebuild, and
   compare emulated frames-per-token to the `macmul` version.

---

## 14. Troubleshooting / FAQ

**`make` says "Nothing to be done" / `cc` not found.**
Use `mingw32-make`. The native Makefile hard-codes `CC = gcc` because GNU make
predefines `CC=cc`, which MinGW doesn't provide.

**SDCC reports a ROM bank overflow.**
Re-run `make export` so the byte stream is split into fresh `model_bank_*.c`
chunks, and verify the MBC5 link flags remain in `gb/Makefile`.

**`lcc` not found.**
Set `GBDK_HOME` to your GBDK-2020 install, e.g.
`mingw32-make gb GBDK_HOME=C:/gbdk`.

**Quantization validates fewer than 4/4.**
Retrain (`make train`) — QAT needs both phases. If you changed dimensions, the
calibration targets (`T_ACT`, `T_QK`) may need adjusting so accumulators stay in
int32.

**Native and Python disagree.**
Something diverged from `quant_infer.py`. The shared C must mirror it exactly;
re-sync `gb/src/` (the `gb` target does this) and re-run `make test`.

**Is the Game Boy really doing the work?**
Yes. The weights are `const` bytes in banked ROM; `tf_forward` runs every matmul,
softmax, and argmax on the DMG CPU; and the emulator's WRAM readout of the
generated tokens matches the desktop reference bit-for-bit. Parameters stream
from ROM, but outputs are never streamed or pre-baked.

---

## Recap

You built a full pipeline: a real transformer trained in PyTorch, hardened with
QAT, quantized to power-of-two int8 so all rescaling is a bit shift, expressed
once as an integer reference, exported to C, verified bit-exact on the desktop,
and run — for real, with a live visualization — on a 1989 Game Boy. The model is
tiny by design; the *method* is the lesson.

For the current adventure release, continue with
`phase6-ui-architecture.md`, `phase6-runtime-architecture.md`,
`quantized-tensor-contract.md`, and `model-package.md`. They replace the
earlier tutorial's small demonstration dimensions and full-screen educational
UI with the production D24 adventure, exact KV cache, dirty renderer, and
formal exported fixed-point contract.
