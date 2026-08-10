# DMGFormer Synthetic Scaling Report

## Cost model

Method: exclusive counters + constrained least squares.

The fitted deterministic model is:

```text
cycles = MACs * 160.924
       + streamed_bytes * 52.000
       + bank_switches * 24.000
       + reader_dispatches * 84.000
       + 5016.6
```

R² = 1.000000

Total wall time uses an uninstrumented GBDK/PyBoy calibration factor of 14.041×; exclusive bucket coefficients remain deterministic instruction estimates.

## Scaling

| Parameters | ROM | RAM | Cycles/token | Bytes/token | Switches/token | MACs/token | Avg read | Cross-bank | Attention | MLP | Runtime |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2,948 | 16,384 | 1,613 | 1,044,444 | 5,569 | 1 | 4,512 | 16.88 B | 0.00% | 494,796 | 457,744 | 3.496s |
| 7,268 | 16,384 | 1,613 | 2,951,416 | 15,651 | 1 | 12,896 | 19.04 B | 0.00% | 1,477,644 | 1,374,392 | 9.880s |
| 15,908 | 32,768 | 1,613 | 6,789,320 | 35,815 | 4 | 29,664 | 19.83 B | 0.00% | 3,464,132 | 3,210,608 | 22.729s |
| 31,028 | 49,152 | 1,613 | 13,511,272 | 71,102 | 9 | 59,008 | 20.15 B | 0.06% | 6,939,016 | 6,429,240 | 45.232s |
| 63,428 | 81,920 | 1,613 | 27,861,900 | 146,717 | 15 | 121,888 | 20.33 B | 0.08% | 14,348,684 | 13,311,296 | 93.273s |
| 128,228 | 163,840 | 1,613 | 56,579,124 | 297,947 | 34 | 247,648 | 20.41 B | 0.10% | 29,189,356 | 27,067,464 | 189.410s |
| 255,668 | 311,296 | 1,613 | 113,064,368 | 595,366 | 67 | 494,976 | 20.45 B | 0.10% | 58,360,416 | 54,146,744 | 378.505s |

## Bottleneck finding

At 255,668 parameters, arithmetic accounts for 58.21% of estimated cycles; ROM reads plus switching account for 27.38%.
The current kernel is compute-bound across the measured range; ROM bandwidth does not overtake arithmetic before 256K parameters.
A same-shape one-million-parameter extrapolation is approximately 442,227,713 estimated cycles/token (1480.4 calibrated seconds), without generating or committing such a model.

## Layout comparison

| Parameters | Sequential switches | Bank-aware switches | Before crossings | After crossings |
|---:|---:|---:|---:|---:|
| 2,948 | 1 | 1 | 0.00% | 0.00% |
| 7,268 | 1 | 1 | 0.00% | 0.00% |
| 15,908 | 16 | 4 | 0.11% | 0.00% |
| 31,028 | 33 | 9 | 0.11% | 0.06% |
| 63,428 | 65 | 15 | 0.11% | 0.08% |
| 128,228 | 144 | 34 | 0.11% | 0.10% |
| 255,668 | 287 | 67 | 0.11% | 0.10% |

## Hot-loop dispatch comparison

| Parameters | Bytewise cycles | Span cycles | Dispatch reduction |
|---:|---:|---:|---:|
| 2,948 | 1,415,388 | 1,044,444 | 93.05% |
| 7,268 | 4,010,488 | 2,951,416 | 93.88% |
| 15,908 | 9,224,648 | 6,789,320 | 94.14% |
| 31,028 | 18,354,880 | 13,511,272 | 94.23% |
| 63,428 | 37,866,132 | 27,861,900 | 94.29% |
| 128,228 | 76,904,604 | 56,579,124 | 94.31% |
| 255,668 | 153,688,280 | 113,064,368 | 94.32% |
