# Phase 6 runtime ownership and buffer lifetimes

The runtime remains fully static. Phase 6 organizes storage without inserting
indirect dispatch into per-weight or per-MAC loops.

## Persistent structures

| Owner | Lifetime | Reset boundary | Contents |
|---|---|---|---|
| `AdventureState` | game | new game/challenge | room, inventory, door, owl, rune, ending |
| `GameplayRuntimeState` | game | new game | action list, count, spatial selection |
| sampling state | game | new game or explicit fixed-seed mode | persistent xorshift state and proof seed |
| `UiRuntimeState` | application | UI transition | screen state, cursor, narration append position |
| `InferenceWorkspace` | process | cache reset selectively | KV cache, token scratch vectors, FFN, logits |
| `ModelContext` | cache session | `tf_cache_reset` | read-only metadata and weight reader |
| profiling/trace arrays | last generation | trace reset | frame counts, candidates, masks, attention proof |

Instrumentation globals retain stable linker symbols for PyBoy acceptance;
they are compatibility views, not hidden control state.

## Inference workspace

`InferenceWorkspace` in `transformer.h` is the single owner of mutable model
storage. On the production exact-KV build:

- `key_cache` and `value_cache` survive token pushes and reset per generation;
- `hidden_state`, `query_vector`, `projected_key`, `projected_value`, and
  `attention_output` reset naturally on every token push;
- `attention_probabilities` holds the last causal row for proof capture;
- `ffn_intermediate` and `residual_projection` are token scratch;
- `output_logits` remains valid until the next scored token;
- `ModelContext` points to compile-time metadata and the injected storage
  reader; and
- `sequence_length` and `cache_length` describe the last result/cache.

The selected package estimates the workspace at 2,600 bytes; the linked Phase
6 ROM uses 3,645 bytes of static WRAM in total. The structure is file-scope
static on Game Boy, never allocated dynamically, and never copied to stack.

Short aliases such as `cache_h` remain only as preprocessor aliases inside
`transformer.c`. They preserve SDCC's fixed-address code generation around the
Phase 4 assembly kernels while the declared storage and public contract use
descriptive names. The portable native build uses the same structure.

## Module boundaries

- `adventure.*`: deterministic state transitions and generation masks.
- `generation.*`, `sampling.*`: sampling decisions and reproducible traces.
- `ui.*`: UI states, layout, shadow map, dirty flush, proof presentation.
- `ui_vocab.*`: bank-safe token-to-text copy for presentation only.
- `model.h`, `model_weights.*`: graph and quantized metadata.
- `weight_reader.*`, `chunked_weight_reader.*`, `rom_weight_reader.*`: physical
  model storage injection.
- `quantized_ops.*`, `fixedpoint.*`: normative portable fixed-point reference.
- `transformer.*`: portable/reference inference and exact KV orchestration.
- `adventure_compute.*` and LR35902 assembly: fixed-shape optimized kernels.
- tools under `tools/`: packaging, range checks, audit, PyBoy acceptance, and
  performance reporting.

The UI never mutates cache, logits, masks, or PRNG state. Inference never
clears a screen or knows a tile coordinate. `main.c` is the controller that
turns inference milestones into UI events.

