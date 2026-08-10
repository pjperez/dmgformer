#include <gb/gb.h>
#include <stdint.h>
#include "multiply_table.h"

volatile uint8_t multiply_verify_result;

#ifdef VERIFY_QUARTER
#define VERIFY_MULTIPLY macmul_lr35902_quarter
#else
#define VERIFY_MULTIPLY macmul_lr35902
#endif

void main(void) {
#ifdef VERIFY_UNSIGNED
    static const uint8_t weights[] = { 0, 1, 127, 128, 255, 255 };
    static const int16_t activations[] = { -32768, 32767, -32768, 32767, 32767, -32768 };
    static const int32_t expected[] = { 0, 32767, -4161536, 4194176, 8355585, -8355840 };
#else
    static const int8_t weights[] = { 3, -3, 3, -3, 127, -127, 127, -127, 0 };
    static const int16_t activations[] = { 1000, 1000, -1000, -1000,
                                           32767, 32767, -32768, -32768, -1234 };
    static const int32_t expected[] = { 3000, -3000, -3000, 3000,
                                        4161409, -4161409, -4161536, 4161536, 0 };
#endif
    uint8_t i;
    multiply_verify_result = 0;
    for (i = 0; i < sizeof(weights); i++) {
#ifdef VERIFY_UNSIGNED
        if (macmul_u8_i16_lr35902_quarter(weights[i], activations[i]) != expected[i]) {
#else
        if (VERIFY_MULTIPLY(weights[i], activations[i]) != expected[i]) {
#endif
            multiply_verify_result = (uint8_t)(i + 1u);
            for (;;) wait_vbl_done();
        }
    }
    multiply_verify_result = 0x42u;
    for (;;) wait_vbl_done();
}
