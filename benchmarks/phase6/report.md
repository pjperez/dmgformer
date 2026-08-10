# DMGFormer Phase 6 acceptance

Status: **PASS**

| Metric | Average | Worst |
|---|---:|---:|
| Pure inference | 101.92 frames / 1.706 s | 107 frames / 1.791 s |
| Dirty narration rendering | 3.08 frames / 0.052 s | 4 frames / 0.067 s |
| Sampling | 0.10 frames | 1 frames |

- Direct D-pad navigation: four directions pass; 2 changed tiles per cursor move.
- First narration token: 3 changed tiles; no full redraw.
- Intentional full redraws: gameplay boot and proof/gameplay scene switches only.
- All eight actions, inventory, room transition, proof return, and ending pass through real inputs.
- Static WRAM: 3645 B; conservative peak: 3726 B; workspace contract: 2600 B.
- Bank 0: 15750 / 15872 B (122 B headroom).
- Generated-code audit: fixed dot/attention/quarter-square kernels present,
  explicit workspace API present, banked-call trampoline present, unused
  generic ranker absent from the production configuration.
- ROM: `BB6A097657DC43700913EC86E2F0B8C68608FE58171A1D1B59D62C304075EA1F`, 131072 B.
- Model package: `29F2EC82D09E165B`; attention scale {'multiplier': 1, 'right_shift': 19, 'clamp_min': 0, 'clamp_max': 63}.
- ROM audit: no complete narration table or suspicious phrase-table symbol.
