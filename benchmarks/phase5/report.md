# DMGFormer Phase 5 benchmark

Eight-press production LOOK diversity: **4 valid responses**.

| Metric | Frames | Seconds |
|---|---:|---:|
| Average pure inference | 105.18 | 1.761 |
| Worst pure inference | 119 | 1.992 |
| Average sampling | 0.58 | 0.010 |
| Average attention capture | 0.21 | 0.003 |
| Average attention+narration render | 2.38 | 0.040 |
| Visible response/token | 106.33 | 1.780 |

Responses:
- seed 40: `the cellar waits in silence .`
- seed 5681: `cold shadows fill the cellar .`
- seed 9415: `cold shadows fill the room .`
- seed 48428: `the cellar waits in silence .`
- seed 45246: `cold shadows fill the room .`
- seed 10856: `the room waits in silence .`
- seed 18562: `the cellar waits in silence .`
- seed 60576: `cold shadows fill the cellar .`

ROM audit: **PASS**; complete narration strings found: 0.
All gates: **PASS**.
