#!/usr/bin/env python3
"""Read LR35902 microbenchmark case durations from a built ROM with PyBoy."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
candidate = Path(os.environ.get("TEMP", "")) / "pyboy-codex"
if candidate.exists(): sys.path.insert(0, str(candidate))
from pyboy import PyBoy

CASES = (
    ("signed_i8xi16_multiply", 8192), ("multiply_accumulate", 8192),
    ("accumulator_widening", 8192), ("random_rom_byte", 4096),
    ("sequential_cursor_byte", 8192), ("bank_switch_read", 1024),
    ("span_setup", 8192), ("cache_read_write_byte", 65536),
    ("output_head_150x24", 4),
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rom", type=Path, default=ROOT / "gb/dmgformer-microbench.gb")
    parser.add_argument("--output", type=Path,
                        default=ROOT / "benchmarks/adventure/microbench.json")
    args = parser.parse_args()
    noi = args.rom.with_suffix(".noi").read_text()
    address = int(re.search(r"DEF _microbench_state 0x([0-9A-Fa-f]+)", noi).group(1), 16)
    emulator = PyBoy(str(args.rom), window="null", sound_emulated=False)
    counts: dict[int, int] = {}
    total = 0
    while emulator.memory[address] != 0x80 and total < 30000:
        state = emulator.memory[address]
        counts[state] = counts.get(state, 0) + 1
        emulator.tick(1, False); total += 1
    emulator.stop(save=False)
    rows = []
    for index, (name, operations) in enumerate(CASES, 1):
        frames = counts.get(index, 0); cycles = frames * 70224
        rows.append({"operation": name, "frames": frames, "operations": operations,
                     "cycles": cycles, "cycles_per_operation": cycles / operations})
    payload = {"schema": "dmgformer-lr35902-microbench-v1",
               "platform": "DMG LR35902", "toolchain": "GBDK-2020 4.5.0",
               "emulator": "PyBoy 2.7.0", "cycles_per_frame": 70224,
               "frame_uncertainty": 1,
               "notes": "Uninstrumented composite loop costs; not additive exclusive buckets.",
               "results": rows}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, indent=2) + "\n")
    print(json.dumps(payload, indent=2))


if __name__ == "__main__": main()
