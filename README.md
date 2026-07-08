# DMGFormer

DMGFormer is a real, tiny, int8-quantized transformer language model that runs a genuine autoregressive forward pass locally on an original Nintendo Game Boy (DMG) as a `.gb` ROM.

It is not a faked demo, not streamed, not precomputed, not canned, and not ChatGPT: the ROM runs real integer inference from int8 weights baked into the cartridge image. It is also deliberately a toy model with a 20-token vocabulary trained on 8 short sentences.

## What it does

The same integer transformer forward pass runs bit-identically in three places:

- Python reference: `train/quant_infer.py`
- native desktop C binary: `native/dmgformer.exe`
- Game Boy C build: `gb/dmgformer.gb`

Verified built-in prompts:

```text
the cat  -> the cat ate the fish .
the dog  -> the dog chased the cat .
the bird -> the bird sat in the tree .
the fish -> the fish swam in the pond .
```

## Screenshots

Real inference running on a Game Boy (captured in the BGB emulator):

| Live generation | Attention matrix | Next token |
| --- | --- | --- |
| ![DMGFormer generating a token live on the Game Boy](docs/images/screen-main.png) | ![DMGFormer showing the causal attention matrix](docs/images/screen-attention.png) | ![DMGFormer computing the next token](docs/images/screen-generation.png) |

The sentence is drawn token by token (`tok N/6`), the causal attention matrix it just used is revealed with `>` marking the row that chooses the next word, and the top candidate is picked live on the Sharp LR35902.

## Repository layout

```text
train/   Python training, quantization, integer reference, and C export
native/  desktop C reference binary using the same quantized weights
gb/      GBDK-2020 Game Boy ROM UI and build
tests/   Python/native bit-exactness tests and golden vectors
docs/    design notes, math details, and limitations
```

## Prerequisites

- Python 3.12 with PyTorch CPU support
- GCC/MinGW for the native C reference
- GBDK-2020 v4.5.0 for the Game Boy ROM
- `mingw32-make` on Windows; plain `make` is usually not installed
- `GBDK_HOME`, defaulting to `C:/src/gbdk`
- Optional: PyBoy for headless emulator verification

## Quick start

Build the native binary and Game Boy ROM from committed weights:

```powershell
mingw32-make
```

Run the native reference:

```powershell
native\dmgformer.exe "the cat"
native\dmgformer.exe --steps 8 "the dog"
native\dmgformer.exe --trace "the cat"
native\dmgformer.exe --selftest
```

Build or rebuild individual stages:

```powershell
mingw32-make model   # train/train.py -> train/quantize.py -> train/export_c.py
mingw32-make native  # builds native/dmgformer.exe
mingw32-make gb      # syncs shared C into gb/src, then builds gb/dmgformer.gb
mingw32-make test    # runs tests/test_quant.py and tests/test_native.py
```

The prebuilt ROM `gb/dmgformer.gb` is committed, so you can run it without a toolchain: open it in a Game Boy emulator such as BGB, SameBoy, or Emulicious, or flash it to a real cartridge. You can also download the latest `dmgformer.gb` from the [Releases](../../releases) page. In the ROM, START cycles screens, A re-runs generation, and B changes the built-in prompt.

## Controls and screens

The ROM is interactive with three buttons:

- **B** — cycle the built-in prompt (`the cat`, `the dog`, `the bird`, `the fish`) and generate.
- **A** — re-run generation for the current prompt.
- **START** — cycle the static view screens: MAIN, NEXT TOKEN, ATTENTION, MODEL STATS.

Generation is drawn **live**, token by token, so you can watch the model work instead of waiting behind a spinner. For each step it shows the growing sentence, then reveals the causal attention matrix it just used (with `>` marking the row that chooses the next word) and the token it picked. The NEXT TOKEN screen shows the top-4 candidate words with their logit scores, and MODEL STATS lists the (tiny) architecture. This is real inference: each pause is the Sharp LR35902 actually computing the forward pass.

## How it works

The model is intentionally small: `VOCAB=20`, `CTX=8`, `DIM=16`, `FFN_DIM=32`, `N_HEADS=1`, `N_LAYERS=1`, `HEAD_DIM=16`. It uses token and learned positional embeddings, one causal self-attention block with Q/K/V/O projections and a residual connection, a ReLU FFN with another residual connection, and a final LM head. There is no LayerNorm, because the project keeps the entire inference path integer-only and tractable on the Game Boy CPU.

See:

- [`docs/tutorial.md`](docs/tutorial.md) — full step-by-step teachable walkthrough of the whole pipeline
- [`docs/design.md`](docs/design.md) for the pipeline, C sharing, ROM UI, buffers, and speed optimization
- [`docs/math.md`](docs/math.md) for quantization, shifts, softmax, and bit-exactness
- [`docs/limitations.md`](docs/limitations.md) for what this model cannot do

## Honesty and limitations

DMGFormer proves that a real transformer forward pass can run on 1989 Game Boy hardware. It is not a useful language model. It has a 20-word vocabulary, knows only 8 sentence patterns, uses greedy decoding, and generalizes poorly.

One important deviation from the original spec is intentional: the original target was `DIM=8` and `FFN_DIM=16`, but the int8-quantized attention could not reliably route the subject-to-object dependency at that size. The `DIM=8` version produced only 2/4 valid built-in corpus sentences after quantization; the current `DIM=16`, `FFN_DIM=32` model produces 4/4 while still fitting comfortably in Game Boy work RAM.

## How this was built

This project was built as a learning exercise, with the help of the Claude Opus 4.8 model, and it is aimed at other learners. The goal was to understand transformers, int8 quantization, and bit-exact integer inference end to end by making them small enough to run and verify on 1989 hardware. The docs are written to be read and followed, and [`docs/tutorial.md`](docs/tutorial.md) walks through the whole pipeline step by step. If you are learning this material too, the code is meant to be taken apart.

## License

MIT. See [`LICENSE`](LICENSE).
