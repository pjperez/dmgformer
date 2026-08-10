# Phase 6 range analysis

Validation prompts: 240

| Tensor | Format | Min | Max | P0.1 | P99.9 | Saturations |
|---|---:|---:|---:|---:|---:|---:|
| embed | int16 | -2515 | 2682 | -2213 | 2126 | 0 |
| query | int16 | -2109 | 2046 | -2071 | 1672 | 0 |
| key | int16 | -2126 | 2152 | -2062 | 2152 | 0 |
| value | int16 | -11988 | 14182 | -11988 | 13467 | 0 |
| scores | int32 | -12110489 | 7947162 | -9848517 | 7850465 | 0 |
| probs | uint8_q0.8 | 0 | 255 | 0 | 255 | 0 |
| attention_output | int16 | -10840 | 7227 | -9425 | 6444 | 0 |
| post_attention | int16 | -5487 | 3560 | -5487 | 3353 | 0 |
| ffn_activation | int16 | 0 | 9567 | 0 | 8161 | 0 |
| ffn_output | int16 | -5968 | 6312 | -4024 | 5085 | 0 |
| hidden | int16 | -8874 | 8368 | -7129 | 7120 | 0 |
| logits | int16 | -8036 | 5181 | -6671 | 4517 | 0 |

## Accumulator gates

- Observed Q/K peaks: 2109 / 2152.
- Synthetic QK bound at ±8191: 1,610,219,544 < INT32_MAX.
- Exact equal-component int32 limit: ±9459.
- Weighted-value bound: 167,116,800.
