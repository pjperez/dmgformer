# DMGFormer -- top-level build orchestration.
#
# A tiny int8 transformer that is trained/quantized/exported offline in Python,
# runs as a native C reference binary, and runs *for real* on a Game Boy ROM.
#
# On Windows use mingw32-make (plain `make` is usually unavailable):
#   mingw32-make            # build native binary + Game Boy ROM (uses committed weights)
#   mingw32-make model      # retrain -> quantize -> export C weights
#   mingw32-make test       # run the Python + native bit-exactness tests
#
# Individual stages:
#   mingw32-make train      # float warm-up + QAT fine-tune  -> train/model.pt, vocab.json
#   mingw32-make quant      # int8 quantization + validation -> train/model_quant.json
#   mingw32-make export     # emit model metadata/storage + vocab + golden vectors
#   mingw32-make native     # build native/dmgformer.exe
#   mingw32-make gb         # sync shared C + build gb/dmgformer.gb
#
# GBDK-2020 location (override if yours lives elsewhere):
#   mingw32-make gb GBDK_HOME=C:/gbdk

PYTHON    ?= python
GBDK_HOME ?= C:/src/gbdk
PROFILE   ?= 0
ADVENTURE_MODEL ?= adventure/experiments/phase4-int6/model_quant.json
PHASE7_MODEL ?= adventure/phase7/experiments/d24-f32-v232/model_quant.json
PHASE7_VOCAB ?= adventure/phase7/data/vocab.json
PHASE7_DATA ?= adventure/phase7/data

# Shared, hand-written C that must stay identical between the native reference
# and the Game Boy build. native/ is the source of truth; it is copied into
# gb/src/ before the ROM is built. Generated metadata/vocabulary are emitted to
# both trees; generated physical model storage is platform-specific.
SHARED = transformer.c transformer.h fixedpoint.c fixedpoint.h quantized_ops.c quantized_ops.h multiply_table.c multiply_table.h sampling.c sampling.h generation_mask.c generation_mask.h \
	 model.h weight_reader.c weight_reader.h chunked_weight_reader.c \
	 chunked_weight_reader.h profile.c profile.h

.PHONY: all model train quant export adventure-data adventure-train adventure-export phase7-world phase7-data phase7-train phase7-export phase7-host-test phase7-sim phase7-report native gb sync-shared gb-benchmark gb-microbench gb-eight gb-stage gb-multiply-bench gb-fixed-verify gb-quantized-ops-verify gb-greedy gb-attention gb-no-render bank0-gate test benchmark benchmark-baseline benchmark-phase4 benchmark-phase5 acceptance-phase6 acceptance-phase7 acceptance-phase7b1 clean

# Default: build both binaries from the already-exported weights.
all: native gb

# Copy the shared, hand-written C from native/ into gb/src (native is the
# source of truth).  Every gb-* target depends on this so the ROM always
# builds from the same sources the native reference uses.
sync-shared:
	$(PYTHON) -c "import shutil; [shutil.copy('native/'+f, 'gb/src/'+f) for f in '$(SHARED)'.split()]"

# Full offline pipeline: (re)train, quantize, and export the C model image.
model: train quant export

train:
	$(PYTHON) train/train.py

quant:
	$(PYTHON) train/quantize.py

export:
	$(PYTHON) train/export_c.py

adventure-data:
	$(PYTHON) adventure/generate_dataset.py

adventure-train: adventure-data
	$(PYTHON) adventure/train_adventure.py

adventure-export:
	$(PYTHON) tools/model_package.py --model $(ADVENTURE_MODEL)
	$(PYTHON) adventure/export_adventure.py --model $(ADVENTURE_MODEL)
	$(PYTHON) adventure/generate_prefix_cache.py --model $(ADVENTURE_MODEL)
	$(PYTHON) adventure/generate_compute_layout.py --model $(ADVENTURE_MODEL)

phase7-world:
	$(PYTHON) tools/generate_phase7_world.py

phase7-data: phase7-world
	$(PYTHON) adventure/phase7/generate_dataset.py
	$(PYTHON) adventure/phase7/validate_dataset.py

phase7-train: phase7-data
	$(PYTHON) adventure/phase7/train_models.py
	$(PYTHON) adventure/phase7/train_models.py --candidate d24-f32-v232 --epochs 50
	$(PYTHON) adventure/phase7/train_models.py --select-only

phase7-export: phase7-data
	$(PYTHON) tools/model_package.py --model $(PHASE7_MODEL) --package adventure/phase7/model-package.json --range-json benchmarks/phase7/range-analysis.json --range-md benchmarks/phase7/range-analysis.md --vocab $(PHASE7_VOCAB) --validation $(PHASE7_DATA)/validation.jsonl --dataset-manifest $(PHASE7_DATA)/dataset-card.json
	$(PYTHON) adventure/export_adventure.py --model $(PHASE7_MODEL) --vocab $(PHASE7_VOCAB) --validation $(PHASE7_DATA)/validation.jsonl --report-dir benchmarks/phase7
	$(PYTHON) adventure/generate_compute_layout.py --model $(PHASE7_MODEL)
	$(PYTHON) adventure/generate_prefix_cache.py --model $(PHASE7_MODEL) --vocab $(PHASE7_VOCAB) --data $(PHASE7_DATA) --cached-slots 8 --bank 7
	$(PYTHON) adventure/phase7/generate_masks.py --data $(PHASE7_DATA)

phase7-host-test:
	$(PYTHON) tests/test_phase7_world.py
	$(PYTHON) tests/test_phase7_engine.py
	$(PYTHON) tests/test_phase7_routes.py
	$(PYTHON) tests/test_phase7_c_parity.py
	$(PYTHON) tests/test_phase7_narration.py
	$(PYTHON) tests/test_phase7_inference_parity.py
	$(PYTHON) tests/test_model_package.py

phase7-sim: phase7-world
	$(PYTHON) tools/simulate_phase7.py

phase7-report:
	$(PYTHON) tools/phase7_release_report.py

native:
	$(MAKE) -C native PROFILE=$(PROFILE)

# Copy the shared C into gb/src (native is the source of truth) then build.
gb: phase7-world sync-shared
	$(MAKE) -C gb GBDK_HOME=$(GBDK_HOME) PROFILE=$(PROFILE)
	$(PYTHON) tools/check_bank0.py gb/dmgformer.map --minimum 1024 --warning 2048

bank0-gate:
	$(PYTHON) tools/check_bank0.py gb/dmgformer.map --minimum 1024 --warning 2048

gb-benchmark: sync-shared
	$(MAKE) -C gb benchmark GBDK_HOME=$(GBDK_HOME)

gb-microbench: sync-shared
	$(MAKE) -C gb microbench GBDK_HOME=$(GBDK_HOME)

gb-eight: sync-shared
	$(MAKE) -C gb eight GBDK_HOME=$(GBDK_HOME)

gb-stage: sync-shared
	$(MAKE) -C gb stage GBDK_HOME=$(GBDK_HOME)

gb-multiply-bench:
	$(PYTHON) tools/generate_multiply_table.py
	$(MAKE) -C gb multiply-bench GBDK_HOME=$(GBDK_HOME)

gb-fixed-verify:
	$(PYTHON) adventure/generate_compute_layout.py --model $(ADVENTURE_MODEL)
	$(MAKE) -C gb fixed-verify GBDK_HOME=$(GBDK_HOME)

gb-quantized-ops-verify:
	$(PYTHON) -c "import shutil; [shutil.copy('native/'+f, 'gb/src/'+f) for f in 'model.h fixedpoint.c fixedpoint.h quantized_ops.c quantized_ops.h'.split()]"
	$(MAKE) -C gb quantized-ops-verify GBDK_HOME=$(GBDK_HOME)

gb-greedy: sync-shared
	$(MAKE) -C gb greedy GBDK_HOME=$(GBDK_HOME)

gb-attention: sync-shared
	$(MAKE) -C gb attention GBDK_HOME=$(GBDK_HOME)

gb-no-render: sync-shared
	$(MAKE) -C gb no-render GBDK_HOME=$(GBDK_HOME)

# Test suite: `python -m pytest tests/` runs everything (pytest-native files
# plus legacy standalone scripts; see tests/conftest.py) and reports every
# failure instead of stopping at the first red test.  Individual scripts
# still run standalone via `python tests/test_xxx.py`.
test:
	$(PYTHON) -m pytest tests/

benchmark:
	$(PYTHON) tools/benchmark.py

benchmark-baseline:
	$(PYTHON) tools/benchmark.py --update-baseline

benchmark-phase4: adventure-export gb gb-eight gb-stage gb-microbench gb-multiply-bench gb-fixed-verify
	$(PYTHON) tools/benchmark_phase4.py
	$(PYTHON) tools/read_phase4_microbench.py
	$(MAKE) test

benchmark-phase5: adventure-export gb gb-greedy gb-attention gb-no-render gb-fixed-verify
	$(PYTHON) tools/phase5_sampling_eval.py
	$(PYTHON) tools/audit_rom.py gb/dmgformer.gb --json benchmarks/phase5/audit.json
	$(PYTHON) tools/demo_phase5.py --rom gb/dmgformer.gb --screenshots
	$(PYTHON) tools/release_session.py --rom gb/dmgformer.gb --screenshots
	$(PYTHON) tools/benchmark_phase5.py
	$(MAKE) test

acceptance-phase6: adventure-export gb gb-quantized-ops-verify
	$(MAKE) test
	$(PYTHON) tests/test_quantized_ops_gb.py
	$(PYTHON) tools/release_session.py --rom gb/dmgformer.gb --output benchmarks/phase6/release-session.json
	$(PYTHON) tools/phase6_ui_acceptance.py --rom gb/dmgformer.gb --output benchmarks/phase6/ui-acceptance.json --screenshots --exhaustive
	$(PYTHON) tools/audit_rom.py gb/dmgformer.gb --json benchmarks/phase6/audit.json
	$(PYTHON) tools/benchmark_phase6.py

# Full reproducible Moon Below release pipeline.  Training is deliberately part
# of acceptance so candidate selection is evidence, not a committed-file claim.
acceptance-phase7: phase7-train
	$(MAKE) phase7-export
	$(MAKE) phase7-host-test
	$(MAKE) phase7-sim
	$(PYTHON) adventure/phase7/evaluate_masks.py --integer-prompts 2000
	$(MAKE) gb
	$(PYTHON) tools/audit_rom.py gb/dmgformer.gb --json benchmarks/phase7/audit.json --vocab $(PHASE7_VOCAB) --data $(PHASE7_DATA) --manifest benchmarks/phase7/manifest.json
	$(PYTHON) tools/acceptance_phase7_rom.py --rom gb/dmgformer.gb --output benchmarks/phase7/acceptance.json --screenshots
	$(PYTHON) tools/playtest_phase7_rom.py --rom gb/dmgformer.gb --output benchmarks/phase7/rom-playtests.json
	$(MAKE) phase7-report

# Product and ML acceptance for the final Moon Below showcase. The selected
# 96-epoch model is a versioned release artifact; acceptance rebuilds every
# derived table and the exact ROM without silently retraining it.
acceptance-phase7b1: phase7-export
	$(MAKE) phase7-host-test
	$(MAKE) phase7-sim
	$(PYTHON) adventure/phase7/evaluate_masks.py --integer-prompts 512
	$(PYTHON) adventure/phase7/audit_phase7b1.py
	$(MAKE) gb
	$(PYTHON) tools/audit_rom.py gb/dmgformer.gb --json benchmarks/phase7b1/rom-audit.json --vocab $(PHASE7_VOCAB) --data $(PHASE7_DATA) --manifest benchmarks/phase7b1/manifest.json
	$(PYTHON) tools/acceptance_phase7_rom.py --rom gb/dmgformer.gb --output benchmarks/phase7/acceptance.json --screenshots
	$(PYTHON) tools/acceptance_phase7b1_rom.py --rom gb/dmgformer.gb --output benchmarks/phase7b1/rom-acceptance.json --screenshots
	$(PYTHON) tools/render_phase7b1_title_layouts.py
	$(PYTHON) tools/phase7b1_release_report.py

clean:
	$(MAKE) -C native clean
	$(MAKE) -C gb clean
