# Phase 6 acceptance guide

Run `mingw32-make acceptance-phase6`. The target rebuilds the selected model
package and ROM, runs Python/native/KV/sampling/quality parity, runs portable
and LR35902 quantized-operator goldens, drives the production ROM with real
buttons, captures screenshots, audits the ROM, measures inference/rendering
separately, and writes JSON/CSV/Markdown reports under `benchmarks/phase6/`.

The exhaustive UI path confirms every action and then performs a clean-boot
stateful playthrough: take the lamp, open the door, travel to the crypt, wake
the owl, touch the rune, enter the ending, enter proof, and return without
resetting sampling state. Dirty-map checks cover cursor movement, generation
start, token one, complete narration, proof transitions, inventory, and room.

The authoritative result is `benchmarks/phase6/report.md`; any false gate makes
the command exit nonzero.

