/* DMGFormer native reference driver.
 *
 *   ./dmgformer "the cat"
 *   ./dmgformer --steps 8 "the dog"
 *   ./dmgformer --trace "the cat"
 *   ./dmgformer --selftest
 *
 * Uses exactly the same quantized weights and inference code as the Game Boy
 * ROM, so its output is the desktop reference for the golden-vector tests.
 */
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include "transformer.h"
#include "vocab.h"

static int find_token(const char *w) {
    int i;
    for (i = 0; i < VOCAB_SIZE; i++) {
        if (strcmp(w, vocab[i]) == 0) return i;
    }
    return -1;
}

static uint8_t seq[256];
static int seqn;

static int encode_prompt(const char *text) {
    char buf[256];
    char *tok;
    seqn = 0;
    strncpy(buf, text, sizeof(buf) - 1);
    buf[sizeof(buf) - 1] = '\0';
    tok = strtok(buf, " \t\n");
    while (tok) {
        int id = find_token(tok);
        if (id < 0) {
            fprintf(stderr, "unknown token: '%s'\n", tok);
            return -1;
        }
        seq[seqn++] = (uint8_t)id;
        tok = strtok(NULL, " \t\n");
    }
    return seqn;
}

/* Copy the last CTX tokens of seq into ctx[]; return the count. */
static uint8_t make_ctx(uint8_t *ctx) {
    int start = seqn > CTX ? seqn - CTX : 0;
    int n = seqn - start;
    int i;
    for (i = 0; i < n; i++) ctx[i] = seq[start + i];
    return (uint8_t)n;
}

static void print_top(int k) {
    int used[VOCAB];
    int r, i;
    memset(used, 0, sizeof(used));
    printf("top tokens:\n");
    for (r = 0; r < k; r++) {
        int best = -1;
        for (i = 0; i < VOCAB; i++) {
            if (used[i]) continue;
            if (best < 0 || tf_logit(i) > tf_logit(best)) best = i;
        }
        if (best < 0) break;
        used[best] = 1;
        printf("  %-8s %d\n", vocab[best], tf_score(best));
    }
}

static void do_trace(void) {
    uint8_t ctx[CTX];
    uint8_t n = make_ctx(ctx);
    uint8_t next, i, j;
    next = tf_forward(ctx, n);
    printf("input token ids:");
    for (i = 0; i < n; i++) printf(" %d", ctx[i]);
    printf("\nattention probs (last row):");
    for (j = 0; j < n; j++) printf(" %d", tf_prob(n - 1, j));
    printf("\nlogits:");
    for (i = 0; i < VOCAB; i++) printf(" %d", tf_logit(i));
    printf("\n");
    print_top(4);
    printf("next token: %s\n", vocab[next]);
}

static int do_selftest(void) {
    int g, fails = 0;
    for (g = 0; g < N_GOLDEN; g++) {
        uint8_t next = tf_forward(golden_tok[g], golden_len[g]);
        int ok = (next == golden_next[g]);
        printf("golden %d: next=%s expected=%s  %s\n",
               g, vocab[next], vocab[golden_next[g]], ok ? "OK" : "FAIL");
        if (!ok) fails++;
    }
    printf("%s (%d/%d)\n", fails ? "SELFTEST FAILED" : "SELFTEST PASSED",
           N_GOLDEN - fails, N_GOLDEN);
    return fails;
}

int main(int argc, char **argv) {
    int steps = 6, trace = 0, selftest = 0;
    const char *prompt = "the cat";
    int period_id, eos_id, i, s;

    for (i = 1; i < argc; i++) {
        if (strcmp(argv[i], "--steps") == 0 && i + 1 < argc) {
            steps = atoi(argv[++i]);
        } else if (strcmp(argv[i], "--trace") == 0) {
            trace = 1;
        } else if (strcmp(argv[i], "--selftest") == 0) {
            selftest = 1;
        } else {
            prompt = argv[i];
        }
    }

    if (selftest) return do_selftest();

    if (encode_prompt(prompt) < 0) return 1;

    printf("prompt: %s\n", prompt);

    if (trace) {
        do_trace();
        return 0;
    }

    period_id = find_token(".");
    eos_id = find_token("<eos>");

    for (s = 0; s < steps; s++) {
        uint8_t ctx[CTX];
        uint8_t n = make_ctx(ctx);
        uint8_t next = tf_forward(ctx, n);
        seq[seqn++] = next;
        if ((int)next == period_id || (int)next == eos_id) break;
    }

    printf("generated:");
    for (i = 0; i < seqn; i++) printf(" %s", vocab[seq[i]]);
    printf("\n");

    /* top tokens for the prediction right after the prompt */
    {
        uint8_t ctx[CTX];
        uint8_t n;
        seqn = encode_prompt(prompt);
        n = make_ctx(ctx);
        tf_forward(ctx, n);
        print_top(4);
    }
    return 0;
}
