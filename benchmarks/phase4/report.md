# DMGFormer Phase 4 benchmark

PyBoy 2.7.0 DMG timing at 59.7275 frames/s. The strict threshold is `< 119.455` frames.

| Measurement | Phase 3 | Phase 4 | Change |
|---|---:|---:|---:|
| Natural average token | 287.00 fr | 107.67 fr | -62.5% |
| Natural worst token | 294 fr | 112 fr | 1.875s |
| Fixed-8 average token | 287.25 fr | 108.12 fr | 1.810s |
| Eight-action average | n/a | 110.06 fr | 1.843s |
| Eight-action worst | n/a | 119 fr | 1.992s |
| Static WRAM | 2693 B | 2943 B | +250 B |
| ROM image | 65536 B | 131072 B | 8 allocated banks |

Natural output: `the cellar waits in silence .`  
Natural frames: `[105, 103, 106, 109, 111, 112]`  
Fixed-8 output: `the cellar waits in silence room fill .`  
Fixed-8 frames: `[105, 103, 106, 107, 109, 110, 113, 112]`

Quality: token accuracy `0.8436`, strict consistency `0.4250`, unique responses `41`. The internal projections use trained 6-bit weights in int8 storage; the untied autoregressive head remains int8.

Release SHA-256: `DE92BBBFC55407E3C0B6CD7F48A7EFF21F9A31DEB5EC07335C5136B0383B668C`.

All gates: **PASS**.
