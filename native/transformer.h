/* Tiny quantized transformer forward pass (int8 weights, int16 activations,
 * int32 accumulators, shift-only requantization, exp-LUT softmax).
 *
 * This is an exact C port of train/quant_infer.py. Identical arithmetic runs
 * here (desktop) and on the Game Boy, so both agree with the Python reference
 * token-for-token. No dynamic allocation: all buffers are file-scope static.
 */
#ifndef TRANSFORMER_H
#define TRANSFORMER_H
#include <stdint.h>
#include "model_weights.h"

/* Run the model over `tokens[0..T-1]` (T <= CTX). Fills the result buffers
 * below for the LAST position. Returns the greedy next-token id. */
uint8_t tf_forward(const uint8_t *tokens, uint8_t T);

/* Results from the most recent tf_forward call. */
int16_t tf_logit(uint8_t i);              /* raw logit for token i          */
int16_t tf_score(uint8_t i);              /* display score (logit >> shift)  */
uint8_t tf_argmax(void);                  /* greedy next token               */
uint8_t tf_prob(uint8_t i, uint8_t j);    /* attention prob row i, col j (u8)*/
uint8_t tf_seqlen(void);                  /* T of the last forward           */

#endif /* TRANSFORMER_H */
