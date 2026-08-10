# Phase 7B.1 ML behavior audit

The audit records exact nine-token prompts, active masks, ranked logits, sampled tokens, and final narration for 1052 representative production-style generations.

| Same-state unique mean | 2.000 |
| Context feature recall | 31.6% |
| Room specificity | 29.7% |
| Threat specificity | 35.6% |
| Local-object specificity | 26.6% |
| Generic-only rate | 3.9% |
| Known contradiction rate | 0.0% |

Ablations and minimally changed counterfactuals are included in the JSON report. The full prompt scores higher than action-only and room-only baselines on original-state specificity.
