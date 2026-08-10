#include <gb/gb.h>
#include <stdint.h>
#include "fixedpoint.h"
#include "model_weights.h"
#include "transformer.h"
#include "weight_reader.h"

#define CASES 9
volatile uint8_t microbench_state;
volatile uint16_t microbench_frames[CASES];
volatile int32_t microbench_sink;
static volatile int16_t cache_ram[256];
static uint16_t frame_counter;

static void on_vblank(void) { frame_counter++; }
static void begin(uint8_t id) { microbench_state = (uint8_t)(id + 1u); microbench_frames[id] = frame_counter; }
static void finish(uint8_t id) { microbench_frames[id] = (uint16_t)(frame_counter - microbench_frames[id]); }

void main(void) {
    uint16_t i;
    const WeightReader *reader = model_default_reader();
    uint8_t allowed[VOCAB];
    add_VBL(on_vblank); set_interrupts(VBL_IFLAG); DISPLAY_OFF;

    begin(0); for (i = 0; i < 8192u; i++) microbench_sink = macmul((int8_t)(i | 1u), (int16_t)(i + 31u)); finish(0);
    begin(1); for (i = 0; i < 8192u; i++) microbench_sink += macmul((int8_t)(i | 1u), (int16_t)(i + 31u)); finish(1);
    begin(2); for (i = 0; i < 8192u; i++) microbench_sink += (int32_t)(int16_t)i * (int32_t)(int16_t)(i + 3u); finish(2);
    begin(3); for (i = 0; i < 4096u; i++) microbench_sink += weight_read_i8(reader, (uint32_t)((i * 37u) & 0x3FFFu)); finish(3);
    begin(4); {
        WeightCursor cursor; weight_cursor_open(&cursor, reader, 0, 8192u);
        for (i = 0; i < 8192u; i++) microbench_sink += weight_cursor_next_i8(&cursor);
    } finish(4);
    begin(5); for (i = 0; i < 512u; i++) {
        microbench_sink += weight_read_u8(reader, 0);
        microbench_sink += weight_read_u8(reader, 16400ul);
    } finish(5);
    begin(6); for (i = 0; i < 8192u; i++) {
        WeightSpan span; microbench_sink += weight_open_span(reader, (uint32_t)(i & 0x3FFFu), 16u, &span);
    } finish(6);
    begin(7); for (i = 0; i < 32768u; i++) {
        uint8_t index = (uint8_t)i; cache_ram[index] = (int16_t)i;
        microbench_sink += cache_ram[index];
    } finish(7);
    for (i = 0; i < VOCAB; i++) allowed[i] = 1;
    begin(8); for (i = 0; i < 4u; i++) microbench_sink += tf_benchmark_head(allowed); finish(8);

    microbench_state = 0x80u;
    for (;;) wait_vbl_done();
}
