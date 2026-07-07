/* DMGFormer -- a tiny quantized transformer running locally on the Game Boy.
 *
 * The ROM performs the transformer forward pass itself using the baked-in
 * int8 weights (model_weights.c). Nothing is precomputed or streamed: each
 * next token is produced live by tf_forward().
 */
#include <gb/gb.h>
#include <gbdk/console.h>
#include <stdio.h>
#include "transformer.h"
#include "vocab.h"
#include "ui.h"

#define MAX_STEPS 6

/* These are intentionally global (not static) so a headless emulator can read
 * the generated tokens straight out of WRAM to verify on-hardware inference. */
uint8_t gen[CTX + MAX_STEPS];
uint8_t genlen;
uint8_t prompt_idx;
static uint8_t screen;
static uint8_t period_id, eos_id;

static uint8_t find_tok(const char *w) {
    uint8_t i, j;
    for (i = 0; i < VOCAB; i++) {
        const char *v = vocab[i];
        for (j = 0; w[j] && v[j] && w[j] == v[j]; j++) { }
        if (!w[j] && !v[j]) return i;
    }
    return 0xFF;
}

/* Run autoregressive generation for the current prompt, drawing a live view of
 * each step so the computation is visible instead of hidden behind a spinner. */
static void run_generation(void) {
    uint8_t i, steps;
    genlen = prompt_len[prompt_idx];
    for (i = 0; i < genlen; i++) gen[i] = prompt_tok[prompt_idx][i];

    for (steps = 0; steps < MAX_STEPS; steps++) {
        uint8_t ctx[CTX];
        uint8_t start = (genlen > CTX) ? (genlen - CTX) : 0;
        uint8_t n = genlen - start;
        uint8_t next;
        for (i = 0; i < n; i++) ctx[i] = gen[start + i];

        /* show what it's about to do, then the blocking forward pass runs */
        ui_live(ctx, n, gen, genlen, (uint8_t)(steps + 1), MAX_STEPS, 0, 0);
        next = tf_forward(ctx, n);
        gen[genlen++] = next;

        /* reveal the attention it just used and blink the newly chosen word */
        for (i = 0; i < 3; i++) {
            ui_live(ctx, n, gen, genlen, (uint8_t)(steps + 1), MAX_STEPS, next, 1);
            delay(230);
            ui_live(ctx, n, gen, genlen, (uint8_t)(steps + 1), MAX_STEPS, next, 2);
            delay(150);
        }
        ui_live(ctx, n, gen, genlen, (uint8_t)(steps + 1), MAX_STEPS, next, 1);
        delay(650);
        if (next == period_id || next == eos_id) break;
    }
    delay(500);
}

void main(void) {
    DISPLAY_ON;

    period_id = find_tok(".");
    eos_id = find_tok("<eos>");

    prompt_idx = 0;
    screen = SCR_MAIN;
    run_generation();
    ui_draw(screen, prompt_idx, gen, genlen);

    while (1) {
        uint8_t keys = joypad();
        if (keys & J_A) {
            run_generation();
            screen = SCR_MAIN;
            ui_draw(screen, prompt_idx, gen, genlen);
            waitpadup();
        } else if (keys & J_B) {
            prompt_idx = (uint8_t)((prompt_idx + 1) % N_PROMPTS);
            run_generation();
            screen = SCR_MAIN;
            ui_draw(screen, prompt_idx, gen, genlen);
            waitpadup();
        } else if (keys & J_START) {
            screen = (uint8_t)((screen + 1) % SCR_COUNT);
            ui_draw(screen, prompt_idx, gen, genlen);
            waitpadup();
        }
        wait_vbl_done();
    }
}
