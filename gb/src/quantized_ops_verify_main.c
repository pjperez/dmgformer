#include <gb/gb.h>
#include <stdint.h>
#include "quantized_ops.h"

volatile uint8_t quantized_verify_state;
volatile uint8_t quantized_verify_indices[64];
volatile uint8_t quantized_verify_edges[3];
volatile int16_t quantized_verify_normalized[2];
volatile int16_t quantized_verify_saturated[2];

void main(void) {
    QuantizedSoftmaxContract contract = {
        { 1, 19, 0, 63 }, 64, 255, 16,
        QUANT_DIVIDE_TRUNCATE_TOWARD_ZERO, 1
    };
    uint8_t index;
    quantized_verify_state = 1u;
    for (index = 0u; index < 64u; index++)
        quantized_verify_indices[index] = quantized_softmax_lut_index(
            (int32_t)index << 19, &contract);
    quantized_verify_edges[0] = quantized_softmax_lut_index(-1, &contract);
    quantized_verify_edges[1] = quantized_softmax_lut_index(
        ((int32_t)63 << 19) + 262143L, &contract);
    quantized_verify_edges[2] = quantized_softmax_lut_index(
        (int32_t)100 << 19, &contract);
    quantized_verify_normalized[0] = quantized_normalize_attention(-7, 3);
    quantized_verify_normalized[1] = quantized_normalize_attention(7, 3);
    quantized_verify_saturated[0] = quantized_saturating_add_i16(32767, 1);
    quantized_verify_saturated[1] = quantized_saturating_add_i16(-32768, -1);
    quantized_verify_state = 0x80u;
    for (;;) wait_vbl_done();
}
