#include <gb/gb.h>
#include <stdint.h>
#include "fixedpoint.h"
#include "multiply_table.h"

#define CASES 6
volatile uint8_t multiply_bench_state;
volatile uint16_t multiply_bench_frames[CASES];
volatile int32_t multiply_bench_sink;
static uint16_t frame_counter;
static int8_t weights[24];
static int16_t values[24];
static int16_t other[24];
static const uint8_t zero_bias[4] = { 0, 0, 0, 0 };

static void on_vblank(void) { frame_counter++; }
static void begin(uint8_t id) {
    multiply_bench_state = (uint8_t)(id + 1u);
    multiply_bench_frames[id] = frame_counter;
}
static void finish(uint8_t id) {
    multiply_bench_frames[id] = (uint16_t)(frame_counter - multiply_bench_frames[id]);
}

void main(void) {
    uint16_t i;
    for (i = 0; i < 24u; i++) {
        weights[i] = (int8_t)((int16_t)i * 7 - 80);
        values[i] = (int16_t)((int16_t)i * 197 - 2100);
        other[i] = (int16_t)((int16_t)i * 113 - 1200);
    }
    add_VBL(on_vblank); set_interrupts(VBL_IFLAG); DISPLAY_OFF;
    begin(0); for (i = 0; i < 8192u; i++)
        multiply_bench_sink = macmul((int8_t)(i | 1u), (int16_t)(i + 31u)); finish(0);
    begin(1); for (i = 0; i < 8192u; i++)
        multiply_bench_sink = macmul_lr35902((int8_t)(i | 1u), (int16_t)(i + 31u)); finish(1);
    begin(2); for (i = 0; i < 8192u; i++)
        multiply_bench_sink = macmul_lr35902_quarter((int8_t)(i | 1u), (int16_t)(i + 31u)); finish(2);
    begin(3); for (i = 0; i < 8192u; i++)
        multiply_bench_sink = macmul_u8_i16_lr35902_quarter((uint8_t)i, (int16_t)(i + 31u)); finish(3);
    begin(4); for (i = 0; i < 512u; i++)
        multiply_bench_sink = dot24_lr35902(weights, values, zero_bias); finish(4);
    begin(5); for (i = 0; i < 512u; i++)
        multiply_bench_sink = dot24_i16_lr35902(values, other); finish(5);
    multiply_bench_state = 0x80u;
    for (;;) wait_vbl_done();
}
