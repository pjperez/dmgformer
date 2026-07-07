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
#   mingw32-make export     # emit C weight/vocab arrays + golden vectors
#   mingw32-make native     # build native/dmgformer.exe
#   mingw32-make gb         # sync shared C + build gb/dmgformer.gb
#
# GBDK-2020 location (override if yours lives elsewhere):
#   mingw32-make gb GBDK_HOME=C:/gbdk

PYTHON    ?= python
GBDK_HOME ?= C:/src/gbdk

# Shared, hand-written C that must stay identical between the native reference
# and the Game Boy build. native/ is the source of truth; it is copied into
# gb/src/ before the ROM is built. (The weight/vocab arrays are emitted into
# both trees directly by train/export_c.py.)
SHARED = transformer.c transformer.h fixedpoint.c fixedpoint.h

.PHONY: all model train quant export native gb test clean

# Default: build both binaries from the already-exported weights.
all: native gb

# Full offline pipeline: (re)train, quantize, and export the C arrays.
model: train quant export

train:
	$(PYTHON) train/train.py

quant:
	$(PYTHON) train/quantize.py

export:
	$(PYTHON) train/export_c.py

native:
	$(MAKE) -C native

# Copy the shared C into gb/src (native is the source of truth) then build.
gb:
	$(PYTHON) -c "import shutil; [shutil.copy('native/'+f, 'gb/src/'+f) for f in '$(SHARED)'.split()]"
	$(MAKE) -C gb GBDK_HOME=$(GBDK_HOME)

# Bit-exactness tests: Python quant self-check + native-C-vs-Python over the corpus.
test:
	$(PYTHON) tests/test_quant.py
	$(PYTHON) tests/test_native.py

clean:
	$(MAKE) -C native clean
	$(MAKE) -C gb clean
