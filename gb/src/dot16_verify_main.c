#include <gb/gb.h>
#include <stdint.h>
#include "multiply_table.h"

volatile uint8_t dot16_verify_result;
static const int16_t left[24] = {
    32767,-32768,1,-1,3000,-3000,127,-128,255,-256,1024,-1024,
    7,-7,19,-19,31,-31,63,-63,511,-511,2047,-2047
};
static const int16_t right[24] = {
    -32768,32767,-1,1,-3000,3000,-128,127,-256,255,-1024,1024,
    -7,7,-19,19,-31,31,-63,63,-511,511,-2047,2047
};

void main(void) {
    uint8_t i;
    int32_t expected = 0;
    for (i = 0; i < 24u; i++) expected += (int32_t)left[i] * right[i];
    dot16_verify_result = dot24_i16_lr35902(left, right) == expected ? 0x42u : 1u;
    for (;;) wait_vbl_done();
}
