#include <gb/gb.h>
#include <stdint.h>
#include "multiply_table.h"

volatile uint8_t dot_verify_result;
volatile int32_t dot_verify_expected;
volatile int32_t dot_verify_actual;
static int8_t weights[32];
static int16_t values[32];
static uint8_t bias_bytes[4] = { 0x78, 0x56, 0x34, 0x12 };

void main(void) {
    uint8_t i;
    int32_t expected = 0x12345678l;
    for (i = 0; i < 32u; i++) {
        weights[i] = (int8_t)((int16_t)i * 7 - 103);
        values[i] = (int16_t)((int16_t)i * 997 - 15000);
        expected += (int32_t)weights[i] * values[i];
    }
    dot_verify_result = dot32_lr35902(weights, values, bias_bytes) == expected ? 0x42u : 1u;
    expected = 0x12345678l;
    for (i = 0; i < 24u; i++) expected += (int32_t)weights[i] * values[i];
    dot_verify_expected = expected;
    dot_verify_actual = dot24_lr35902(weights, values, bias_bytes);
    if (dot_verify_actual != dot_verify_expected) dot_verify_result = 2u;
    for (;;) wait_vbl_done();
}
