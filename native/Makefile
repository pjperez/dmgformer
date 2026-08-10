# DMGFormer native reference build (desktop C).
# Uses gcc. On Windows run with mingw32-make.

CC      = gcc
CFLAGS  = -O2 -Wall -Wextra -std=c99
TARGET  = dmgformer
OBJS    = main.o transformer.o fixedpoint.o quantized_ops.o multiply_table.o sampling.o generation_mask.o weight_reader.o \
          chunked_weight_reader.o model_weights.o model_storage.o vocab.o

ifeq ($(PROFILE),1)
  CFLAGS += -DDMGFORMER_PROFILE
  OBJS += profile.o
endif

ifeq ($(OS),Windows_NT)
  EXE = $(TARGET).exe
  RM  = del /Q
else
  EXE = $(TARGET)
  RM  = rm -f
endif

all: $(EXE)

$(EXE): $(OBJS)
	$(CC) $(CFLAGS) -o $@ $(OBJS)

%.o: %.c transformer.h fixedpoint.h quantized_ops.h model.h weight_reader.h chunked_weight_reader.h profile.h model_weights.h vocab.h
	$(CC) $(CFLAGS) -c -o $@ $<

.PHONY: test clean
test: $(EXE)
	./$(EXE) --selftest

clean:
	-$(RM) $(OBJS) $(EXE)
