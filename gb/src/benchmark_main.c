/* Minimal hardware-path benchmark: no UI or deliberate delays. An emulator can
 * watch benchmark_state in WRAM and count frames spent only inside tf_forward. */
#include <gb/gb.h>
#include "transformer.h"

volatile uint8_t benchmark_state;
volatile uint8_t benchmark_result;

void main(void) {
    static const uint8_t tokens[2] = { 18, 7 };
    DISPLAY_OFF;
    benchmark_state = 1;
    benchmark_result = tf_forward(tokens, 2);
    benchmark_state = 2;
    for (;;) wait_vbl_done();
}
