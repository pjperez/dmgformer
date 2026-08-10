# DMGFormer Game Boy ROM build (GBDK-2020).
#
# Override GBDK_HOME if your GBDK lives elsewhere, e.g.
#   mingw32-make GBDK_HOME=C:/gbdk

GBDK_HOME ?= C:/src/gbdk
LCC        = $(GBDK_HOME)/bin/lcc

# --opt-code-speed / --max-allocs-per-node bias SDCC toward faster (larger)
# code, which matters because the transformer forward pass is CPU-bound.
CFLAGS = -Isrc -Wf--opt-code-speed -Wf--max-allocs-per-node50000 -DDMGFORMER_KV_CACHE
RELEASE_CFLAGS = $(CFLAGS) -DDMGFORMER_DOT_ASM -DDMGFORMER_LR35902_QUARTER \
                 -DDMGFORMER_ATTENTION_KERNEL -DDMGFORMER_ATTENTION_DOT \
                 -DDMGFORMER_COMPUTE_LAYOUT -DDMGFORMER_ADVENTURE_CANDIDATES \
                 -DDMGFORMER_EXTERNAL_GENERATION
LDFLAGS = -Wm-yoA -Wm-yt0x19 -Wl-m -Wl-j

ROM   = dmgformer.gb
BENCH_ROM = dmgformer-benchmark.gb
MICRO_ROM = dmgformer-microbench.gb
EIGHT_ROM = dmgformer-eight-token.gb
STAGE_ROM = dmgformer-stage.gb
MULTIPLY_ROM = dmgformer-multiply-bench.gb
FIXED_VERIFY_ROM = dmgformer-fixed-verify.gb
QUANT_VERIFY_ROM = dmgformer-quantized-ops-verify.gb
GREEDY_ROM = dmgformer-greedy.gb
ATTENTION_ROM = dmgformer-attention.gb
NO_RENDER_ROM = dmgformer-no-render.gb
SRCS  = src/main.c src/gameplay_runtime.c src/ui.c src/ui_vocab.c src/generation.c src/sampling.c src/generation_mask.c src/adventure_compute.c src/fixed_matrix_lr35902.s src/transformer.c src/fixedpoint.c src/multiply_quarter_lr35902.s src/quarter_square_table.s src/dot_lr35902.s src/dot16_lr35902.s \
        src/weight_reader.c src/chunked_weight_reader.c src/rom_weight_reader.c src/model_weights.c \
        src/model_storage.c $(wildcard src/model_bank_*.c) src/vocab.c
MOON_OBJS = moon_engine.bo6.o moon_world_generated.bo6.o adventure.bo6.o \
            adventure_prefix_cache.bo7.o moon_masks.bo5.o

ifeq ($(PROFILE),1)
  CFLAGS += -DDMGFORMER_PROFILE
  SRCS += src/profile.c
endif

all: $(ROM)

benchmark: $(BENCH_ROM)
microbench: $(MICRO_ROM)
eight: $(EIGHT_ROM)
stage: $(STAGE_ROM)
multiply-bench: $(MULTIPLY_ROM)
fixed-verify: $(FIXED_VERIFY_ROM)
quantized-ops-verify: $(QUANT_VERIFY_ROM)
greedy: $(GREEDY_ROM)
attention: $(ATTENTION_ROM)
no-render: $(NO_RENDER_ROM)

$(ROM): $(SRCS) $(MOON_OBJS)
	$(LCC) $(RELEASE_CFLAGS) $(LDFLAGS) -o $(ROM) $(SRCS) $(MOON_OBJS)

$(EIGHT_ROM): $(SRCS) $(MOON_OBJS)
	$(LCC) $(RELEASE_CFLAGS) -DDMGFORMER_EIGHT_TOKEN_BENCHMARK $(LDFLAGS) -o $(EIGHT_ROM) $(SRCS) $(MOON_OBJS)

$(STAGE_ROM): $(SRCS) $(MOON_OBJS)
	$(LCC) $(RELEASE_CFLAGS) -DDMGFORMER_STAGE_MARKERS $(LDFLAGS) -o $(STAGE_ROM) $(SRCS) $(MOON_OBJS)

$(GREEDY_ROM): $(SRCS) $(MOON_OBJS)
	$(LCC) $(RELEASE_CFLAGS) -DDMGFORMER_GREEDY $(LDFLAGS) -o $(GREEDY_ROM) $(SRCS) $(MOON_OBJS)

$(ATTENTION_ROM): $(SRCS) $(MOON_OBJS)
	$(LCC) $(RELEASE_CFLAGS) -DDMGFORMER_ATTENTION_CAPTURE $(LDFLAGS) -o $(ATTENTION_ROM) $(SRCS) $(MOON_OBJS)

$(NO_RENDER_ROM): $(SRCS) $(MOON_OBJS)
	$(LCC) $(RELEASE_CFLAGS) -DDMGFORMER_NO_RENDER $(LDFLAGS) -o $(NO_RENDER_ROM) $(SRCS) $(MOON_OBJS)

# Keep the hot transformer on the aggressive allocator, but compile the large
# cold transition switch normally so clean builds do not spend minutes there.
moon_engine.bo6.o: src/moon_engine.c src/moon_engine.h src/moon_world_generated.h
	$(LCC) -Isrc -Wf--opt-code-speed -Wf-bo6 -c -o $@ $<

moon_world_generated.bo6.o: src/moon_world_generated.c src/moon_world_generated.h
	$(LCC) -Isrc -Wf-bo6 -c -o $@ $<

adventure.bo6.o: src/adventure.c src/adventure.h src/moon_engine.h src/vocab.h
	$(LCC) -Isrc -Wf--opt-code-size -Wf-bo6 -c -o $@ $<

adventure_prefix_cache.bo7.o: src/adventure_prefix_cache.c src/adventure_prefix_cache.h
	$(LCC) -Isrc -Wf--opt-code-size -Wf-bo7 -c -o $@ $<

moon_masks.bo5.o: src/moon_masks.c src/moon_masks.h src/vocab.h
	$(LCC) -Isrc -Wf--opt-code-size -Wf-bo5 -c -o $@ $<

$(MULTIPLY_ROM): src/multiply_bench_main.c src/fixedpoint.c \
                 src/multiply_lr35902.s src/multiply_quarter_lr35902.s \
                 src/quarter_square_table.s src/dot_lr35902.s src/dot16_lr35902.s
	$(LCC) $(CFLAGS) $(LDFLAGS) -o $(MULTIPLY_ROM) $^

$(FIXED_VERIFY_ROM): src/fixed_matrix_verify_main.c src/adventure_compute.c \
                     src/fixed_matrix_lr35902.s src/fixedpoint.c
	$(LCC) $(CFLAGS) $(LDFLAGS) -o $(FIXED_VERIFY_ROM) $^

$(QUANT_VERIFY_ROM): src/quantized_ops_verify_main.c src/quantized_ops.c \
                     src/fixedpoint.c
	$(LCC) $(CFLAGS) $(LDFLAGS) -o $(QUANT_VERIFY_ROM) $^

$(BENCH_ROM): src/benchmark_main.c src/transformer.c src/fixedpoint.c \
              src/multiply_table.c \
              src/multiply_lr35902.s \
              src/weight_reader.c src/chunked_weight_reader.c \
              src/rom_weight_reader.c src/model_weights.c src/model_storage.c \
              $(wildcard src/model_bank_*.c)
	$(LCC) $(CFLAGS) $(LDFLAGS) -o $(BENCH_ROM) $^

$(MICRO_ROM): src/microbench_main.c src/transformer.c src/fixedpoint.c \
              src/multiply_table.c \
              src/multiply_lr35902.s \
              src/weight_reader.c src/chunked_weight_reader.c \
              src/rom_weight_reader.c src/model_weights.c src/model_storage.c \
              $(wildcard src/model_bank_*.c)
	$(LCC) $(CFLAGS) -DDMGFORMER_BENCHMARK_API $(LDFLAGS) -o $(MICRO_ROM) $^

clean:
	-$(RM) $(ROM) $(BENCH_ROM) $(MICRO_ROM) $(EIGHT_ROM) $(STAGE_ROM) \
	        $(GREEDY_ROM) $(ATTENTION_ROM) $(NO_RENDER_ROM) \
	        $(MULTIPLY_ROM) $(FIXED_VERIFY_ROM) $(QUANT_VERIFY_ROM) $(MOON_OBJS) src/*.o src/*.lst src/*.sym \
	        src/*.asm src/*.rel src/*.map *.map *.noi *.sym

.PHONY: all benchmark microbench eight stage multiply-bench fixed-verify quantized-ops-verify greedy attention no-render clean
