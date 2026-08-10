# Compile-time model package and replacement workflow

`adventure/model-package.json` is the reproducible host-side description of
the cartridge model. It contains:

- graph dimensions and layer count;
- weight/activation/accumulator widths and zero point;
- the explicit attention scale and softmax contract;
- vocabulary path, token count, and SHA-256;
- quantized graph path/SHA-256 and compiled tensor placements;
- model fingerprint and export version;
- training/quality metrics;
- expected model, ROM-bank, inference-workspace, and WRAM limits; and
- the selected model's complete range analysis.

The package is not loaded dynamically by the cartridge. It is validated and
then compiled into MBC5 banks, which preserves the simple and auditable target
runtime.

## Replace a compatible model

```text
mingw32-make adventure-export \
  ADVENTURE_MODEL=adventure/experiments/phase4-int6/model_quant.json
mingw32-make gb
```

The first command performs the pipeline:

```text
quantized training graph
→ compatibility and range validation
→ model package
→ logical model image and metadata
→ bank-local storage/compute layout
→ prefix KV cache
```

`mingw32-make acceptance-phase6 ADVENTURE_MODEL=...` performs that replacement,
builds the production and fixed-point verification ROMs, and runs every gate.

The production specialized path currently requires CTX=20, DIM=24, FFN=32,
VOCAB=232, one head, one layer, int8 weights, int16 activations, int32
accumulators, a 64-entry uint8 LUT, multiplier 1, u16 probability sums, and
truncate-toward-zero normalization. A different supported generic build may be
recompiled separately; changing these production dimensions requires
regenerating/revalidating LR35902 compute layout and cache assumptions.

