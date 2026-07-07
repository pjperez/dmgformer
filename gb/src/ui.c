#include <gb/gb.h>
#include <gbdk/console.h>
#include <stdio.h>
#include "ui.h"
#include "transformer.h"
#include "vocab.h"
#include "model_weights.h"

/* Build the last-CTX context from a token sequence into ctx[]; return count. */
static uint8_t make_ctx(const uint8_t *seq, uint8_t n, uint8_t *ctx) {
    uint8_t start = (n > CTX) ? (n - CTX) : 0;
    uint8_t cnt = n - start;
    uint8_t i;
    for (i = 0; i < cnt; i++) ctx[i] = seq[start + i];
    return cnt;
}

/* Print tokens as words, wrapping at the screen width. When hide_last is set,
 * the final word is printed as blanks of the same width -- this keeps the line
 * wrapping (and therefore everything below it) in exactly the same place, so we
 * can blink the newest word on/off without the layout jumping around. */
static void print_words_ex(const uint8_t *seq, uint8_t n, uint8_t hide_last) {
    uint8_t col = 0;
    uint8_t i, len, k;
    const char *w;
    for (i = 0; i < n; i++) {
        w = vocab[seq[i]];
        len = 0;
        while (w[len]) len++;
        if (col + len + 1 > 20) {
            printf("\n");
            col = 0;
        }
        if (hide_last && i == n - 1) {
            for (k = 0; k < len; k++) printf(" ");
            printf(" ");
        } else {
            printf("%s ", w);
        }
        col += len + 1;
    }
    printf("\n");
}

static void print_words(const uint8_t *seq, uint8_t n) {
    print_words_ex(seq, n, 0);
}

static void draw_header(void) {
    gotoxy(0, 0);
    printf("DMGFORMER\n");
    printf("4MHz TRANSFORMER\n");
}

static void draw_main(uint8_t prompt_idx, const uint8_t *gen, uint8_t genlen) {
    draw_header();
    printf("\nA:run B:prompt\nSTART:view\n");
    printf("\nPROMPT:\n%s\n", prompt_text[prompt_idx]);
    printf("\nOUTPUT:\n");
    print_words(gen, genlen);
}

/* Top-4 next tokens for the prediction right after the prompt. */
static void draw_top(uint8_t prompt_idx) {
    uint8_t ctx[CTX];
    uint8_t n, r, i;
    uint8_t used[VOCAB];
    n = make_ctx(prompt_tok[prompt_idx], prompt_len[prompt_idx], ctx);
    tf_forward(ctx, n);
    for (i = 0; i < VOCAB; i++) used[i] = 0;

    gotoxy(0, 0);
    printf("NEXT TOKEN\n");
    printf("prompt: %s\n\n", prompt_text[prompt_idx]);
    for (r = 0; r < 4; r++) {
        uint8_t best = 0xFF;
        for (i = 0; i < VOCAB; i++) {
            if (used[i]) continue;
            if (best == 0xFF || tf_logit(i) > tf_logit(best)) best = i;
        }
        if (best == 0xFF) break;
        used[best] = 1;
        printf("%s", vocab[best]);
        gotoxy(10, (uint8_t)(4 + r));
        printf("%d\n", (int)tf_score(best));
    }
}

/* Attention matrix for the last inference step of the generated sequence. */
static void draw_attn(const uint8_t *gen, uint8_t genlen) {
    uint8_t ctx[CTX];
    uint8_t n, i, j;
    n = make_ctx(gen, genlen, ctx);
    tf_forward(ctx, n);

    gotoxy(0, 0);
    printf("ATTENTION\n\n");
    /* column header: first letter of each token */
    printf("    ");
    for (j = 0; j < n; j++) printf("%c ", vocab[ctx[j]][0]);
    printf("\n");
    for (i = 0; i < n; i++) {
        /* row label: up to 3 chars of the token */
        const char *w = vocab[ctx[i]];
        printf("%c%c%c ", w[0], w[1] ? w[1] : ' ', (w[1] && w[2]) ? w[2] : ' ');
        for (j = 0; j < n; j++) {
            uint8_t p = (j <= i) ? tf_prob(i, j) : 0;
            uint8_t d = (uint8_t)(((uint16_t)p * 10) >> 8); /* 0..9 */
            printf("%d ", (int)d);
        }
        printf("\n");
    }
}

static void draw_stats(void) {
    gotoxy(0, 0);
    printf("MODEL STATS\n\n");
    printf("vocab   : %d\n", (int)VOCAB);
    printf("ctx len : %d\n", (int)CTX);
    printf("dim     : %d\n", (int)DIM);
    printf("heads   : %d\n", (int)N_HEADS);
    printf("layers  : %d\n", (int)N_LAYERS);
    printf("ffn dim : %d\n", (int)FFN_DIM);
    printf("weights : int8\n");
    printf("accum   : int32\n\n");
    printf("real local\ninference on DMG\n");
}

/* Live generation view, drawn from inside the generation loop so you can watch
 * the model work instead of staring at a frozen "thinking..." message.
 *   phase 0 = "computing": token count + sentence so far (attention not ready).
 *   phase 1 = "reveal on":  newest word + attention matrix + "-> word".
 *   phase 2 = "reveal off": newest word blanked (for the blink), matrix shown.
 * The attention values come straight from the transformer's probs buffer left
 * by the most recent tf_forward() -- no extra forward pass is run. */
void ui_live(const uint8_t *ctx, uint8_t n, const uint8_t *gen, uint8_t genlen,
             uint8_t step, uint8_t maxsteps, uint8_t picked, uint8_t phase) {
    uint8_t i, j;
    uint8_t hide = (phase == 2);
    cls();
    gotoxy(0, 0);
    printf("DMGFORMER  tok %d/%d\n", (int)step, (int)maxsteps);
    printf("--------------------\n");
    print_words_ex(gen, genlen, hide);
    printf("\n");

    if (phase == 0) {
        printf("computing next\ntoken");
        for (i = 0; i < (step & 3); i++) printf(".");
        printf("\n(%d weights, live)\n", (int)n);
        return;
    }

    /* reveal: attention matrix for the position that just predicted a token */
    printf("ATTENTION\n    ");
    for (j = 0; j < n; j++) printf("%c ", vocab[ctx[j]][0]);
    printf("\n");
    for (i = 0; i < n; i++) {
        const char *w = vocab[ctx[i]];
        /* '>' marks the row that chose the next token (last context position) */
        printf("%c%c%c%c",
               (i == n - 1) ? '>' : ' ',
               w[0], w[1] ? w[1] : ' ', (w[1] && w[2]) ? w[2] : ' ');
        for (j = 0; j < n; j++) {
            uint8_t p = (j <= i) ? tf_prob(i, j) : 0;
            uint8_t d = (uint8_t)(((uint16_t)p * 10) >> 8);
            printf("%d ", (int)d);
        }
        printf("\n");
    }
    /* The "-> word" pick line blinks in sync with the newest word above. */
    if (hide) printf("->\n");
    else      printf("-> %s\n", vocab[picked]);
}

void ui_draw(uint8_t screen, uint8_t prompt_idx,
             const uint8_t *gen, uint8_t genlen) {
    cls();
    switch (screen) {
        case SCR_MAIN:  draw_main(prompt_idx, gen, genlen); break;
        case SCR_TOP:   draw_top(prompt_idx); break;
        case SCR_ATTN:  draw_attn(gen, genlen); break;
        default:        draw_stats(); break;
    }
}
