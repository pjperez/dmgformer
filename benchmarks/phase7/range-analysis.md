# Phase 6 range analysis

Validation prompts: 240

| Tensor | Format | Min | Max | P0.1 | P99.9 | Saturations |
|---|---:|---:|---:|---:|---:|---:|
| embed | int16 | -1062 | 1269 | -949 | 1068 | 0 |
| query | int16 | -2248 | 2329 | -1984 | 2048 | 0 |
| key | int16 | -2388 | 2231 | -1947 | 1943 | 0 |
| value | int16 | -15510 | 17966 | -13187 | 11611 | 0 |
| scores | int32 | -13246633 | 9327335 | -9644901 | 9315942 | 0 |
| probs | uint8_q0.8 | 0 | 255 | 0 | 255 | 0 |
| attention_output | int16 | -13187 | 10997 | -11684 | 9393 | 0 |
| post_attention | int16 | -2526 | 3355 | -2392 | 2841 | 0 |
| ffn_activation | int16 | 0 | 16776 | 0 | 10598 | 0 |
| ffn_output | int16 | -6408 | 10144 | -5557 | 8328 | 0 |
| hidden | int16 | -7267 | 11006 | -6754 | 9201 | 0 |
| logits | int16 | -6191 | 3339 | -4641 | 2860 | 0 |

## Accumulator gates

- Observed Q/K peaks: 2329 / 2388.
- Synthetic QK bound at ±8191: 1,610,219,544 < INT32_MAX.
- Exact equal-component int32 limit: ±9459.
- Weighted-value bound: 167,116,800.
