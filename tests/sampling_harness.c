#include <stdint.h>
#include <stdio.h>
#include "generation_mask.h"
#include "sampling.h"

static void print_mask(const char *name, uint8_t *allowed, uint8_t size) {
    uint8_t i;
    printf("mask %s", name);
    for (i = 0; i < size; i++) if (allowed[i]) printf(" %u", i);
    printf("\n");
}

int main(void) {
    static const int16_t logits[6] = {10, 40, 30, 20, 0, -1};
    static const uint8_t allowed[6] = {1, 1, 1, 1, 0, 1};
    static const uint16_t seeds[] = {1, 2, 4, 7, 12345, 65535};
    static const GenerationMaskTokens mask_tokens = {
        3u, 72u, 136u, 120u, 81u, 117u, 139u, 91u, 122u
    };
    static const uint8_t prefixes[][5] = {
        {0}, {136}, {72}, {136, 69}, {72, 120},
        {72, 120, 81}, {136, 69, 139}, {136, 69, 139, 91},
        {136, 69, 139, 91, 122}
    };
    static const uint8_t lengths[] = {0, 1, 1, 2, 2, 3, 3, 4, 5};
    static const char *names[] = {"start", "the", "cold", "noun", "shadows",
                                  "fill", "waits", "in", "complete"};
    uint16_t state = 1; uint8_t i, j, mask[150];
    printf("prng");
    for (i = 0; i < 8u; i++) printf(" %u", sampling_prng_next(&state));
    printf("\n");
    for (i = 0; i < sizeof(seeds) / sizeof(seeds[0]); i++) {
        uint16_t seed = seeds[i]; uint8_t top[5], count;
        int16_t scores[5];
        uint8_t selected = sampling_select(logits, 6u, allowed, &seed, 4u, 1u,
                                           top, scores, &count);
        printf("case %u %u %u %u", seeds[i], selected, seed, count);
        for (j = 0; j < count; j++) printf(" %u:%d", top[j], scores[j]);
        printf("\n");
    }
    for (i = 0; i < sizeof(lengths) / sizeof(lengths[0]); i++) {
        generation_mask_look(mask, 150u, prefixes[i], lengths[i], 69u, &mask_tokens);
        print_mask(names[i], mask, 150u);
    }
    return 0;
}
