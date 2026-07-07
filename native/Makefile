# DMGFormer native reference build (desktop C).
# Uses gcc. On Windows run with mingw32-make.

CC      = gcc
CFLAGS  = -O2 -Wall -Wextra -std=c99
TARGET  = dmgformer
OBJS    = main.o transformer.o fixedpoint.o model_weights.o vocab.o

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

%.o: %.c transformer.h fixedpoint.h model_weights.h vocab.h
	$(CC) $(CFLAGS) -c -o $@ $<

.PHONY: test clean
test: $(EXE)
	./$(EXE) --selftest

clean:
	-$(RM) $(OBJS) $(EXE)
