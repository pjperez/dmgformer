# Contributing to DMGFormer

Keep changes small enough to audit on both native C and LR35902. Before a ROM
change, read `docs/phase6-runtime-architecture.md` and
`docs/quantized-tensor-contract.md`.

For ordinary changes run:

```text
mingw32-make gb
mingw32-make test
```

For model, arithmetic, kernel, cache, sampling, UI, or storage changes run the
release gate:

```text
mingw32-make acceptance-phase6
```

Do not add dynamic allocation, runtime sentence/phrase tables, hidden numeric
constants, or indirect dispatch inside a MAC loop. A new quantized behavior
needs an exported model field, a normative documented rule, Python/native/GB
goldens, and range validation. An optimized kernel must name its readable
reference, valid input range, and parity test.

UI changes must preserve the 20×17 non-scrolling contract, update the shadow
map rather than VRAM directly during gameplay, and add a production-ROM tile
map/screenshot assertion. Full redraws are reserved for intentional scene
changes. Preserve unrelated generated models and benchmark evidence.

