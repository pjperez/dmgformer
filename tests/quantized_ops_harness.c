#include <stdio.h>
#include "quantized_ops.h"

int main(void) {
    static const int32_t values[] = {
        -1000000000L, -32769L, -32768L, -1L, 0L, 1L,
        32767L, 32768L, 1000000000L
    };
    QuantizedSoftmaxContract softmax = {
        { 1, 19, 0, 63 }, 64, 255, 16,
        QUANT_DIVIDE_TRUNCATE_TOWARD_ZERO, 1
    };
    unsigned i;
    for (i = 0; i < sizeof(values) / sizeof(values[0]); i++)
        printf("R %ld %d\n", (long)values[i],
               (int)quantized_requantize(values[i], 3));
    for (i = 0; i < 64; i++) {
        int32_t delta = (int32_t)i << 19;
        printf("L %u %u\n", i,
               quantized_softmax_lut_index(delta, &softmax));
    }
    printf("E %u %u %u\n",
           quantized_softmax_lut_index(-1, &softmax),
           quantized_softmax_lut_index(((int32_t)63 << 19) + 262143L, &softmax),
           quantized_softmax_lut_index((int32_t)100 << 19, &softmax));
    printf("N %d %d\n", quantized_normalize_attention(-7, 3),
           quantized_normalize_attention(7, 3));
    printf("S %d %d\n", quantized_saturating_add_i16(32767, 1),
           quantized_saturating_add_i16(-32768, -1));
    return 0;
}
