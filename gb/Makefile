# DMGFormer Game Boy ROM build (GBDK-2020).
#
# Override GBDK_HOME if your GBDK lives elsewhere, e.g.
#   mingw32-make GBDK_HOME=C:/gbdk

GBDK_HOME ?= C:/src/gbdk
LCC        = $(GBDK_HOME)/bin/lcc

# --opt-code-speed / --max-allocs-per-node bias SDCC toward faster (larger)
# code, which matters because the transformer forward pass is CPU-bound.
CFLAGS = -Isrc -Wf--opt-code-speed -Wf--max-allocs-per-node50000

ROM   = dmgformer.gb
SRCS  = src/main.c src/ui.c src/transformer.c src/fixedpoint.c \
        src/model_weights.c src/vocab.c

all: $(ROM)

$(ROM): $(SRCS)
	$(LCC) $(CFLAGS) -o $(ROM) $(SRCS)

clean:
	-$(RM) $(ROM) src/*.o src/*.lst src/*.sym src/*.asm src/*.rel src/*.map $(ROM:.gb=.map) $(ROM:.gb=.sym)

.PHONY: all clean
