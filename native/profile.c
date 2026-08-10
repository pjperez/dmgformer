#include "profile.h"

#ifdef DMGFORMER_PROFILE

#include <string.h>

/* Deterministic LR35902 estimates. They deliberately model the unprofiled
 * operation, not the instrumentation overhead. See docs/profiling.md. */
#define CYCLES_WEIGHT_READ 52u
#define CYCLES_BANK_SWITCH 24u
#define CYCLES_MAC16       196u
#define CYCLES_CACHE_READ   12u
#define CYCLES_CACHE_WRITE  16u

ProfileData dmg_profile_data;

void profile_reset(void) {
    memset(&dmg_profile_data, 0, sizeof(dmg_profile_data));
}

void profile_begin(ProfileCategory category) {
    dmg_profile_data.scope_start[category] = dmg_profile_data.cycles[PROFILE_TOTAL];
}

void profile_end(ProfileCategory category) {
    dmg_profile_data.cycles[category] +=
        dmg_profile_data.cycles[PROFILE_TOTAL] - dmg_profile_data.scope_start[category];
}

void profile_add_cycles(ProfileCategory category, uint32_t cycles) {
    dmg_profile_data.cycles[category] += cycles;
    dmg_profile_data.cycles[PROFILE_TOTAL] += cycles;
}

void profile_weight_bytes(uint16_t count) {
    dmg_profile_data.weight_bytes += count;
    profile_add_cycles(PROFILE_ROM_READ, (uint32_t)count * CYCLES_WEIGHT_READ);
}

void profile_stream_request(uint16_t bytes) {
    (void)bytes;
    dmg_profile_data.stream_requests++;
}

void profile_stream_crossing(void) {
    dmg_profile_data.crossing_requests++;
}

void profile_bank_switch(void) {
    dmg_profile_data.bank_switches++;
    profile_add_cycles(PROFILE_BANK_SWITCH, CYCLES_BANK_SWITCH);
}

void profile_mac_i8(int8_t weight) {
    uint8_t magnitude;
    uint8_t bits = 0;
    uint8_t ones = 0;
    uint16_t cycles;
    magnitude = (weight < 0) ? (uint8_t)(-weight) : (uint8_t)weight;
    if (magnitude == 0) {
        cycles = 20u;
    } else {
        while (magnitude != 0) {
            bits++;
            if (magnitude & 1u) ones++;
            magnitude >>= 1;
        }
        cycles = (uint16_t)(36u + (uint16_t)bits * 28u + (uint16_t)ones * 16u);
        if (weight < 0) cycles += 16u;
    }
    dmg_profile_data.mac_operations++;
    profile_add_cycles(PROFILE_MAC, cycles);
}

void profile_mac_i16(void) {
    dmg_profile_data.mac_operations++;
    profile_add_cycles(PROFILE_MAC, CYCLES_MAC16);
}

void profile_cache_read(uint16_t bytes) {
    dmg_profile_data.cache_read_bytes += bytes;
    profile_add_cycles(PROFILE_CACHE, (uint32_t)bytes * CYCLES_CACHE_READ);
}

void profile_cache_write(uint16_t bytes) {
    dmg_profile_data.cache_write_bytes += bytes;
    profile_add_cycles(PROFILE_CACHE, (uint32_t)bytes * CYCLES_CACHE_WRITE);
}

void profile_inference(uint8_t context, uint32_t parameters, uint16_t peak_ram) {
    dmg_profile_data.inference_calls++;
    dmg_profile_data.parameter_count = parameters;
    if (context > dmg_profile_data.max_context) dmg_profile_data.max_context = context;
    if (peak_ram > dmg_profile_data.peak_ram_bytes) {
        dmg_profile_data.peak_ram_bytes = peak_ram;
    }
}

#endif /* DMGFORMER_PROFILE */
