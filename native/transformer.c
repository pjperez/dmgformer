#include "transformer.h"
#include "fixedpoint.h"

/* ---- static working buffers (no heap) ---- */
static int16_t hid[CTX][DIM];       /* residual stream */
static int16_t qbuf[CTX][DIM];
static int16_t kbuf[CTX][DIM];
static int16_t vbuf[CTX][DIM];
static int16_t abuf[CTX][DIM];      /* attention output (pre wo) */
static uint8_t probs[CTX][CTX];     /* softmax probabilities (uint8) */
static int16_t ffn[FFN_DIM];
static int16_t tmp[DIM];
static int16_t logits[VOCAB];
static uint8_t seqlen;

/* y[o] = clamp16( (B[o] + sum_i W[o,i]*x[i]) >> shift ) */
static void linear(const int8_t *W, const int32_t *B, int8_t shift,
                   const int16_t *x, int16_t *y, uint8_t n_out, uint8_t n_in) {
    uint8_t o, i;
    for (o = 0; o < n_out; o++) {
        const int8_t *row = W + (uint16_t)o * n_in;
        int32_t acc = B[o];
        for (i = 0; i < n_in; i++) {
            acc += macmul(row[i], x[i]);
        }
        y[o] = clamp16(rshift_round(acc, shift));
    }
}

uint8_t tf_forward(const uint8_t *tokens, uint8_t T) {
    uint8_t t, i, j, d;

    seqlen = T;

    /* --- embeddings: hid = tok_emb[id] + pos_emb[t] --- */
    for (t = 0; t < T; t++) {
        const int16_t *te = tok_emb[tokens[t]];
        const int16_t *pe = pos_emb[t];
        for (d = 0; d < DIM; d++) {
            hid[t][d] = clamp16((int32_t)te[d] + (int32_t)pe[d]);
        }
    }

    /* --- Q, K, V --- */
    for (t = 0; t < T; t++) {
        linear(wq_w, wq_b, SHIFT_WQ, hid[t], qbuf[t], DIM, DIM);
        linear(wk_w, wk_b, SHIFT_WK, hid[t], kbuf[t], DIM, DIM);
        linear(wv_w, wv_b, SHIFT_WV, hid[t], vbuf[t], DIM, DIM);
    }

    /* --- causal attention --- */
    for (i = 0; i < T; i++) {
        int32_t rowmax = 0;
        int32_t sc[CTX];
        uint16_t psum;
        for (j = 0; j <= i; j++) {
            int32_t acc = 0;
            for (d = 0; d < DIM; d++) {
                acc += (int32_t)qbuf[i][d] * (int32_t)kbuf[j][d];
            }
            sc[j] = acc;
            if (j == 0 || acc > rowmax) rowmax = acc;
        }
        psum = 0;
        for (j = 0; j <= i; j++) {
            int32_t dd = rowmax - sc[j];       /* >= 0 */
            int32_t idx = rshift_round(dd, DSHIFT);
            uint8_t p;
            if (idx < 0) idx = 0;
            if (idx >= LUT_N) idx = LUT_N - 1;
            p = exp_lut[(uint8_t)idx];
            probs[i][j] = p;
            psum += p;
        }
        if (psum == 0) psum = 1;
        for (d = 0; d < DIM; d++) {
            int32_t acc = 0;
            for (j = 0; j <= i; j++) {
                acc += (int32_t)probs[i][j] * (int32_t)vbuf[j][d];
            }
            abuf[i][d] = clamp16(cdiv(acc, (int32_t)psum));
        }
    }

    /* --- output projection + residual --- */
    for (t = 0; t < T; t++) {
        linear(wo_w, wo_b, SHIFT_WO, abuf[t], tmp, DIM, DIM);
        for (d = 0; d < DIM; d++) {
            hid[t][d] = clamp16((int32_t)hid[t][d] + (int32_t)tmp[d]);
        }
    }

    /* --- FFN + residual (ReLU) --- */
    for (t = 0; t < T; t++) {
        linear(w1_w, w1_b, SHIFT_W1, hid[t], ffn, FFN_DIM, DIM);
        for (j = 0; j < FFN_DIM; j++) {
            if (ffn[j] < 0) ffn[j] = 0;
        }
        linear(w2_w, w2_b, SHIFT_W2, ffn, tmp, DIM, FFN_DIM);
        for (d = 0; d < DIM; d++) {
            hid[t][d] = clamp16((int32_t)hid[t][d] + (int32_t)tmp[d]);
        }
    }

    /* --- LM head on last position --- */
    linear(head_w, head_b, SHIFT_HEAD, hid[T - 1], logits, VOCAB, DIM);
    return tf_argmax();
}

int16_t tf_logit(uint8_t i) { return logits[i]; }

int16_t tf_score(uint8_t i) {
    return (int16_t)rshift_round((int32_t)logits[i], LOGIT_SHIFT);
}

uint8_t tf_argmax(void) {
    uint8_t i, best = 0;
    for (i = 1; i < VOCAB; i++) {
        if (logits[i] > logits[best]) best = i;
    }
    return best;
}

uint8_t tf_prob(uint8_t i, uint8_t j) { return probs[i][j]; }
uint8_t tf_seqlen(void) { return seqlen; }
