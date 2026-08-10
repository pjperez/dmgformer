#!/usr/bin/env python3
"""Read the Phase 4 multiplication benchmark ROM."""
from __future__ import annotations
import csv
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
    ("c_shift_add_i8_i16", 8192),
    ("asm_shift_add_i8_i16", 8192),
    ("asm_quarter_square_i8_i16", 8192),
    ("asm_quarter_square_u8_i16", 8192),
    ("asm_fused_dot24_i8_i16", 512 * 24),
    ("asm_fused_dot24_i16_i16", 512 * 24),
)


def main() -> None:
    rom = ROOT / "gb/dmgformer-multiply-bench.gb"
    noi = rom.with_suffix(".noi").read_text()
    address = int(re.search(r"DEF _multiply_bench_state 0x([0-9A-Fa-f]+)", noi).group(1), 16)
    pyboy = PyBoy(str(rom), window="null", sound_emulated=False)
    counts = {}; total = 0
    while pyboy.memory[address] != 0x80 and total < 30000:
        state = pyboy.memory[address]
        counts[state] = counts.get(state, 0) + 1
        pyboy.tick(1, False); total += 1
    pyboy.stop(save=False)
    rows = []
    for index, (name, operations) in enumerate(CASES, 1):
        frames = counts.get(index, 0); cycles = frames * 70224
        rows.append({"operation": name, "frames": frames, "operations": operations,
                     "cycles": cycles, "cycles_per_operation": cycles / operations})
    result = {"schema": "dmgformer-phase4-multiply-v1", "emulator": "PyBoy 2.7.0",
              "cycles_per_frame": 70224, "frame_uncertainty": 1,
              "notes": "Composite call loops; dot costs are normalized per MAC.",
              "results": rows}
    output = ROOT / "benchmarks/phase4/multiplication.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + "\n")
    with output.with_suffix(".csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0].keys())
        writer.writeheader(); writer.writerows(rows)
    print(json.dumps(result, indent=2))


if __name__ == "__main__": main()
