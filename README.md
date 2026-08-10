# DMGFormer

DMGFormer is a playable generative text adventure powered by a real, tiny,
int8-quantized transformer running locally in a Nintendo Game Boy `.gb` ROM.

The deterministic engine owns rooms, inventory, objects, actions, and endings.
DMGFormer generates short state-conditioned narration. It is not ChatGPT, a
sentence lookup table, or remote inference: the LR35902 streams trained weights
from MBC5 ROM and executes every visible attention/MLP/output token locally.

## What it does

The shared integer transformer forward pass is validated bit-exactly in Python
and native C, then compiled with GBDK for the Game Boy. The adventure model is:

- 15,840 trained parameters
- 232-token vocabulary, 20-token context
- D24 / FFN32 / one layer / one head
- exact KV cache plus exact projected state-prefix K/V
- seeded constrained top-k generation with a reproducible greedy reference
- persistent token-level PRNG state across player actions
- explicit UI state machine, direct two-column D-pad navigation, and dirty tiles
- four generated prologue segments and three generated ending segments
- proof details isolated from the stable narration-first gameplay layout
- contextual LOOK, LISTEN, and WAIT narration across 14 rooms

Recorded model responses for identical proof state with different seeds, followed
by a changed-state challenge:

```text
soft sound remains under the cellar .
in the cellar your breath answers water .
iron steps answer in the cellar .
```

![Moon Below gameplay](benchmarks/phase7b1/screenshots/gameplay.png)

## Screenshots

| Moon Below | ML context proof |
| --- | --- |
| ![Moon Below title](benchmarks/phase7b1/screenshots/title.png) | ![Context-conditioned model proof](benchmarks/phase7b1/screenshots/proof-same-state-a.png) |

## Repository layout

```text
adventure/ dataset, three-shape training, quantization, and adventure export
train/   original bit-exact training/quantization reference pipeline
native/  desktop C reference binary using the same quantized weights
gb/      GBDK-2020 Game Boy ROM UI and build
tests/   Python/native bit-exactness tests and golden vectors
tools/   synthetic graph, ROM compiler, profiling, and benchmark tooling
benchmarks/ committed regression baseline; generated results are ignored
docs/    design notes, math details, and limitations
```

## Prerequisites

- Python 3.12 (see `requirements.txt`; torch is only needed to retrain)
- GCC/MinGW for the native C reference
- GBDK-2020 v4.5.0 for the Game Boy ROM
- `mingw32-make` on Windows; plain `make` is usually not installed
- `GBDK_HOME`, defaulting to `C:/src/gbdk`
- Optional: PyBoy (in `requirements.txt`) for headless emulator verification

Install the Python dependencies once:

```powershell
pip install -r requirements.txt         # tests + tooling
pip install -r requirements-train.txt   # optional: torch for retraining
```

## Quick start

Build the native reference and playable ROM from committed weights:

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

Run the complete model, numerical, UI, ROM-audit, memory, and latency gate:

```powershell
mingw32-make acceptance-phase7b1
```

Phase 7B.1 release evidence is documented in
[the ML audit](docs/phase7b1-ml-audit.md),
[the UI review](docs/phase7b1-ui-review.md), and
[the release acceptance](docs/phase7b1-acceptance.md).

Build or rebuild individual stages:

```powershell
mingw32-make model   # train/train.py -> train/quantize.py -> train/export_c.py
mingw32-make adventure-train  # regenerate data + train/quantize 3 shapes
mingw32-make adventure-export # compile the selected graph into ROM banks
mingw32-make native  # builds native/dmgformer.exe
mingw32-make gb      # syncs shared C into gb/src, then builds gb/dmgformer.gb
mingw32-make test    # full suite: python -m pytest tests/ (bit-exactness, engine,
                     # world, UI, and ROM emulator gates; see tests/conftest.py)
mingw32-make benchmark-phase4 # release + fixed/stage/multiply ROMs, reports, gates
mingw32-make benchmark-phase5 # sampling + attention + audit + release gates
mingw32-make acceptance-phase6 # model/range + Python/C/GB + UI + latency gate
mingw32-make acceptance-phase7b1 # Moon Below ML + ROM + UI + parity release gate
```

Build an instrumented binary and convert its deterministic DMG cost profile:

```powershell
mingw32-make native PROFILE=1
native\dmgformer.exe --profile "the cat" > profile.txt
python tools/profile_report.py profile.txt --format markdown
```

Run the complete 3K–256K synthetic scaling suite and compare it with the
committed regression baseline:

```powershell
mingw32-make benchmark
```

The prebuilt ROM `gb/dmgformer.gb` is committed. Open it in BGB, SameBoy,
PyBoy, or Emulicious, or flash it to a compatible cartridge.

## Controls and screens

The ROM uses constrained, context-sensitive actions:

- **D-pad** — move directly through the two-column action grid.
- **A** — apply the deterministic transition and generate narration.
- **B** — return from status/proof, or return gameplay to the title.
- **START in gameplay** — open the optional ML context-proof screen.
- **SELECT in gameplay** — show named inventory, condition, and known clues.
- **A / SELECT in proof** — resample the same state / change the challenge state.

Generation is drawn live, token by token. The normal screen contains the room,
narration, status, all eight spatial actions, and controls. Candidate scores,
persistent PRNG state, model identity, and the attention checksum stay in
inspection mode; no prerecorded animation hides inference.

## How it works

The model uses token/position embeddings, causal self-attention, residual O and
ReLU FFN paths, and an untied output head. The engine encodes a compact
nine-token prompt instead of retaining a transcript. State-aware semantic masks
prevent contradictions and reduce output-head work while leaving wording and
word order model-selected.

See:

- [`docs/tutorial.md`](docs/tutorial.md) — full step-by-step teachable walkthrough of the whole pipeline
- [`docs/design.md`](docs/design.md) for the pipeline, C sharing, ROM UI, buffers, and speed optimization
- [`docs/out-of-core-architecture.md`](docs/out-of-core-architecture.md) for streamed weights, MBC5 banking, profiling, and scaling boundaries
- [`docs/scaling-foundation.md`](docs/scaling-foundation.md) for the ROM compiler, synthetic tooling, cost model, and regressions
- [`docs/scaling-report.md`](docs/scaling-report.md) for measured 3K–256K results
- [`docs/phase3-adventure.md`](docs/phase3-adventure.md) for the adventure, cache, training, and end-to-end results
- [`docs/lr35902-kernels.md`](docs/lr35902-kernels.md) for measured kernel and memory-operation costs
- [`docs/phase4-performance.md`](docs/phase4-performance.md) for sub-two-second kernels, quality, and benchmarks
- [`docs/phase5-generative-demo.md`](docs/phase5-generative-demo.md) for seeded sampling, masks, live attention, auditing, and final gates
- [`docs/phase51-release-correction.md`](docs/phase51-release-correction.md) for the production sampling root cause, persistent PRNG lifecycle, corrected release gate, and new UI
- [`docs/phase6-ui-architecture.md`](docs/phase6-ui-architecture.md) for the explicit UI state machine, spatial menu, and dirty tiles
- [`docs/phase6-runtime-architecture.md`](docs/phase6-runtime-architecture.md) for inference workspace ownership and module boundaries
- [`docs/quantized-tensor-contract.md`](docs/quantized-tensor-contract.md) for normative fixed-point attention and softmax semantics
- [`docs/model-package.md`](docs/model-package.md) for compatible model replacement and validation
- [`docs/phase6-performance.md`](docs/phase6-performance.md) and [`docs/phase6-acceptance.md`](docs/phase6-acceptance.md) for performance preservation and the release command
- [`docs/phase7b1-ml-audit.md`](docs/phase7b1-ml-audit.md), [`docs/phase7b1-mask-audit.md`](docs/phase7b1-mask-audit.md), and [`docs/phase7b1-acceptance.md`](docs/phase7b1-acceptance.md) for the Moon Below release evidence
- [`docs/physical-dmg-testing.md`](docs/physical-dmg-testing.md) for original-hardware verification
- [`docs/math.md`](docs/math.md) for quantization, shifts, softmax, and bit-exactness
- [`docs/limitations.md`](docs/limitations.md) for what this model cannot do

## Honesty and limitations

This is still a narrow model. Its held-out exact match is 86.8% and semantic
consistency is 96.7%; token-level semantic masks materially shape its vocabulary,
and physical-DMG timing has not yet been verified. The production ROM visibly
resamples identical state and changes its output when the proof state changes,
but it is not a general language model. PyBoy DMG-mode measurements remain
below two seconds per recorded token; rendering is reported separately.
The committed legacy native corpus remains a compact bit-exact arithmetic
regression; the playable ROM embeds the separately trained adventure graph.

## How this was built

This project was built as a learning exercise, with the help of the Claude Opus 4.8 model, and it is aimed at other learners. The goal was to understand transformers, int8 quantization, and bit-exact integer inference end to end by making them small enough to run and verify on 1989 hardware. The docs are written to be read and followed, and [`docs/tutorial.md`](docs/tutorial.md) walks through the whole pipeline step by step. If you are learning this material too, the code is meant to be taken apart.

## License

MIT. See [`LICENSE`](LICENSE).
