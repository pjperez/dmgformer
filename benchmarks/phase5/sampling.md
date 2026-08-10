# Phase 5 decoding evaluation

| Strategy | Unique | Valid | Malformed | First-token | Beyond-first |
|---|---:|---:|---:|---:|---:|
| greedy | 1 | 16/16 | 0.0% | 1 | 1 |
| alternation | 2 | 16/16 | 0.0% | 2 | 2 |
| top-k3-t1 | 4 | 16/16 | 0.0% | 2 | 4 |
| top-k4-t0 | 3 | 16/16 | 0.0% | 2 | 3 |
| top-k4-t1 | 4 | 16/16 | 0.0% | 2 | 4 |
| top-k4-t2 | 4 | 16/16 | 0.0% | 2 | 4 |
| top-k5-t1 | 4 | 16/16 | 0.0% | 2 | 4 |

Selected: balanced seeded top-k=4 with the LOOK token-class grammar.
