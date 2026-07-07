/* DMGFormer Game Boy UI (text-only). */
#ifndef UI_H
#define UI_H
#include <stdint.h>

/* Screen ids cycled with START. */
#define SCR_MAIN  0   /* title + prompt + generated output */
#define SCR_TOP   1   /* top next-token scores             */
#define SCR_ATTN  2   /* attention matrix (last step)      */
#define SCR_STATS 3   /* model stats                       */
#define SCR_COUNT 4

/* Draw the given screen using the current prompt / generated sequence. */
void ui_draw(uint8_t screen, uint8_t prompt_idx,
             const uint8_t *gen, uint8_t genlen);

/* Live per-token view drawn during generation (phase 0=computing, 1=reveal). */
void ui_live(const uint8_t *ctx, uint8_t n, const uint8_t *gen, uint8_t genlen,
             uint8_t step, uint8_t maxsteps, uint8_t picked, uint8_t phase);

#endif /* UI_H */
