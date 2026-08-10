#include "quantized_ops.h"

int16_t quantized_requantize(int32_t accumulator, int8_t right_shift) {
    return clamp16(rshift_round(accumulator, right_shift));
}

int8_t quantized_clip_int8(int32_t value) {
    if (value > 127) return 127;
    if (value < -128) return -128;
    return (int8_t)value;
}

int32_t quantized_apply_scale(int32_t value, const QuantizedScale *scale) {
    int32_t scaled;
    /* Compatibility validation currently requires multiplier=1 for the
     * cartridge kernel.  Keeping it in this reference makes the package
     * format extensible and gives unsupported models a testable meaning. */
    scaled = value * (int32_t)scale->multiplier;
    scaled = rshift_round(scaled, scale->right_shift);
    if (scaled < scale->clamp_min) scaled = scale->clamp_min;
    if (scaled > scale->clamp_max) scaled = scale->clamp_max;
    return scaled;
}

uint8_t quantized_softmax_lut_index(
    int32_t score_delta, const QuantizedSoftmaxContract *contract) {
    return (uint8_t)quantized_apply_scale(score_delta,
                                          &contract->score_delta_scale);
}
