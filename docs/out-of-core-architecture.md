# Out-of-core inference architecture

DMGFormer treats model parameters as an immutable byte stream. Transformer
kernels know tensor shapes and logical offsets, but they do not know whether a
byte comes from native memory, cartridge ROM, SRAM, flash, compression, or a
future host link.

## Before and after

The original linear kernel accepted `const int8_t *W` and `const int32_t *B`.
Generated C exposed every tensor as a typed array, so storage location and model
description were coupled at every call site. The arrays were `const` and already
lived in ROM on DMG, but the kernel's pointer contract could not cross a ROM-bank
boundary and could not support another backend.

The new execution path is:

```mermaid
flowchart LR
    A["Input activations in WRAM"] --> K["Transformer kernel"]
    M["ModelMetadata: shapes, offsets, shifts"] --> K
    K --> R["WeightReader: logical byte reads"]
    R --> B["Native const bytes"]
    R --> C["MBC5 banked ROM chunks"]
    R -. "future backend" .-> F["SRAM / flash / compressed / serial"]
    K --> O["Output activations in WRAM"]
```

`ModelMetadata` is an immutable compact root containing dimensions, embedding
descriptors, the uniform layer-region offset/stride, head layout, softmax
constants, parameter count, and storage size. Per-layer descriptors are streamed
from the image one at a time, so fixed-bank metadata does not grow with layers.
No descriptor contains a physical pointer or bank number.

`tf_forward_with_model()` accepts both objects explicitly. The existing
`tf_forward()` API remains as a compatibility wrapper around the generated
metadata and platform-default reader.

## Export and ROM layout

`tools/model_compiler.py` places every inference constant into one canonical,
little-endian image. The current bank-aware plan contains:

1. token and position embeddings (`int16`);
2. a compact descriptor and packed `[bias][weight row]` records per layer;
3. a local copy of the tiny exp LUT beside each layer;
4. the LM head.

For native C, the image is emitted as one `const uint8_t` array behind the same
chunked reader, simulating bank transitions. For Game Boy,
it is split into logical 16 KiB chunks. Each chunk is generated into its own C
translation unit with `#pragma bank N`; current model data starts at MBC5 bank
2, leaving fixed bank 0 for code and ordinary constants. The build sets MBC5
cartridge type `0x19` and lets GBDK choose the necessary ROM size.

The ROM reader maps `offset >> 14` to a chunk and `offset & 0x3fff` to a byte in
that chunk. It switches banks only when the requested chunk changes and caches
the active chunk. Banking is therefore completely hidden from the transformer.
The current 4,032-byte image occupies one bank; the same generated code scales
through bank 255 without changing a kernel.

## Streaming linear execution

Every linear layer now follows the same out-of-core loop:

```text
for each output row:
    span = reader.open_span([bias][weight row])
    accumulator = decode_i32(span[0:4])
    for each weight byte in the direct span pointer:
        accumulator += macmul(weight, activation)
    output = clamp16(rounding_shift(accumulator))
```

Dispatch occurs once per contiguous row fragment, never per MAC. No matrix or row
buffer is allocated in WRAM. Embeddings, descriptors, and LUTs also use the
reader, so the raw model image is never copied to RAM.

The activation buffers remain static and fixed-size. The tracked inference peak
is the sum of those buffers, the attention score row, and a documented stack
allowance. It deliberately excludes the UI, profiler state, and C runtime; a
GBDK linker map remains the authority for whole-program WRAM occupancy.

## Profiling architecture

Profiling is enabled with `PROFILE=1` and otherwise compiles away: release
translation units contain no calls, counters, or profiler object file.

The instrumented runtime records exact semantic counts for:

- bytes fetched from model storage;
- MBC5 bank switches;
- MAC operations;
- inference calls, maximum context, generated tokens, and tracked peak RAM.

It also records deterministic DMG cycle estimates. This approach is reproducible
on native, emulator, and hardware and avoids perturbing every byte read with a
hardware-timer sample. The estimates model the uninstrumented operation:

- model byte read: 52 CPU cycles;
- MBC5 bank switch: 24 CPU cycles;
- reader span dispatch: 84 CPU cycles;
- 16-bit attention/value MAC: 196 CPU cycles;
- int8-by-int16 `macmul`: 36 base cycles, 28 per magnitude bit, 16 per set bit,
  16 more for a negative result, or 20 cycles for zero;
- explicit fixed costs cover loop control, shifts, clamps, division, residual
  adds, and ReLU.

These values are instruction-based estimates, not claims of cycle-exact traces.
They should be recalibrated against a hardware trace when the generated SDCC
assembly or compiler version changes.

Phase 2 adds an uninstrumented WRAM-marker benchmark ROM for that calibration.
The committed calibration records both the deterministic estimate and measured
emulator frames; reports use their ratio for total wall-time projections while
leaving exclusive counters unscaled.

`PROFILE_BEGIN(name)` / `PROFILE_END(name)` create inclusive scopes for matrix
multiplication, attention, MLP, and LayerNorm. Inclusive stages overlap (matrix
work belongs to attention or MLP). The exclusive operation breakdown—MAC, ROM
reads, bank switching, activations, and other—sums to total estimated cycles and
is the correct set for percentages. LayerNorm reports zero because the current
model intentionally has no LayerNorm.

On native builds:

```powershell
mingw32-make native PROFILE=1
native\dmgformer.exe --profile --steps 6 "the cat" > profile.txt
python tools/profile_report.py profile.txt --format markdown
python tools/profile_report.py old.txt new.txt --format csv
python tools/profile_report.py profile.txt --format json -o profile.json
```

The DMG profile structure is a named WRAM global (`dmg_profile_data`) so a
headless emulator or debugger can read it without screen scraping.

## Remaining bottlenecks and boundaries

The architecture removes parameter RAM scaling, but it does not make inference
fast automatically. Span acquisition has removed byte-at-a-time callback
dispatch from the MAC loop; the measured bottlenecks are now software
multiplication/division, repeated full-prefix recomputation, and activation/KV
buffers that scale with context and hidden dimension. The generic 8-bit bank
index addresses the first 4 MiB of MBC5 ROM; all 8 MiB needs the separately
audited 9-bit switching path.

INT4/INT2 packing, compression, out-of-core KV cache, sparsity, and MoE are
intentionally left for later work. Compiler-driven bank-aware layout and span
streaming are implemented in Phase 2; see [the scaling foundation](scaling-foundation.md).
The storage boundary and logical offsets are designed so those backends can be
added without rewriting the mathematical kernels.
