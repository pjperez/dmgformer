# Phase 7B.1 semantic-mask audit

The old outcome-by-position table was removed. The release mask uses an unordered outcome lexicon, a corpus-global grammar-position class, exact room/item/local/threat grounding, and punctuation only.

| Table bytes | 4796 |
| Minimum candidates | 1 |
| Median candidates | 8.0 |
| Maximum candidates | 22 |
| Single-candidate positions | 2.10% |
| Two-candidate positions | 1.33% |
| At least four candidates | 94.40% |
| Mean logit entropy | 0.312 bits |
| Mask-only determined sentences | 0.00% |

No mask is conditioned on an action-specific output position or generated-token sequence.
