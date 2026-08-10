#!/usr/bin/env python3
"""Reproduce Phase 4 PyBoy timing, scenario, quality, and size gates."""
from __future__ import annotations

import argparse
from collections import Counter
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import statistics
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
FPS = 59.7275
TARGET = 119.455
ACTIONS = ("look", "listen", "take_lamp", "take_key", "open_door",
           "go_north", "touch_rune", "wake_owl")
STAGES = {
    1: "embedding", 2: "metadata", 3: "q_projection", 4: "k_projection",
    5: "v_projection", 6: "kv_write", 7: "attention_scores",
    8: "attention_normalization", 9: "weighted_value", 10: "output_projection",
    11: "attention_residual", 12: "ffn_first", 13: "relu",
    14: "ffn_second", 15: "ffn_residual", 16: "output_head",
    18: "semantic_mask", 19: "selection", 20: "rendering",
}


def import_pyboy():
    try:
        from pyboy import PyBoy
        return PyBoy
    except ImportError:
        candidates = [Path(tempfile.gettempdir()) / "pyboy-codex"]
        if os.environ.get("PYBOY_PATH"):
            candidates.insert(0, Path(os.environ["PYBOY_PATH"]))
        for candidate in candidates:
            if candidate.exists():
                sys.path.insert(0, str(candidate))
                from pyboy import PyBoy
                return PyBoy
        raise


def symbols(path: Path) -> dict[str, int]:
    found = {}
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        match = re.match(r"DEF (_\w+) 0x([0-9A-Fa-f]+)", line)
        if match:
            found[match.group(1)] = int(match.group(2), 16)
    return found


def press(pyboy, key: str, settle: int = 6) -> None:
    pyboy.button(key); pyboy.tick(); pyboy.button_release(key)
    for _ in range(settle):
        pyboy.tick()


def summarize(frames: list[int]) -> dict:
    return {
        "token_frames": frames,
        "total_inference_frames": sum(frames),
        "first_token_frames": frames[0],
        "average_token_frames": sum(frames) / len(frames),
        "average_subsequent_frames": sum(frames[1:]) / max(1, len(frames) - 1),
        "median_frames": statistics.median(frames),
        "worst_frames": max(frames),
        "average_token_seconds": (sum(frames) / len(frames)) / FPS,
        "worst_token_seconds": max(frames) / FPS,
    }


def measure_action(PyBoy, rom: Path, noi: Path, action: int,
                   vocab: list[str], collect_stages: bool = False) -> dict:
    sym = symbols(noi)
    pyboy = PyBoy(str(rom), window="null", sound_emulated=False)
    for _ in range(120):
        pyboy.tick()
    for _ in range(action):
        press(pyboy, "down")
    pyboy.button("a"); pyboy.tick(); pyboy.button_release("a")
    elapsed = 0
    stage_counts: Counter[int] = Counter()
    while pyboy.memory[sym["_adventure_benchmark_state"]] != 0x80 and elapsed < 3000:
        pyboy.tick(); elapsed += 1
        if collect_stages:
            stage_counts[pyboy.memory[sym["_dmg_stage_marker"]]] += 1
    length = pyboy.memory[sym["_adventure_generated_length"]]
    base = sym["_adventure_generated"]
    ids = list(pyboy.memory[base:base + length])
    base = sym["_adventure_token_frames"]
    raw = bytes(pyboy.memory[base:base + length * 2])
    frames = [int.from_bytes(raw[i:i + 2], "little")
              for i in range(0, length * 2, 2)]
    pyboy.stop()
    result = {"action": ACTIONS[action], "token_ids": ids,
              "text": " ".join(vocab[index] for index in ids),
              "visible_response_frames": elapsed, **summarize(frames)}
    if collect_stages:
        total = sum(stage_counts.values())
        result["stage_frames"] = [
            {"stage": STAGES.get(stage, f"marker_{stage}"), "frames": count,
             "percent": count * 100.0 / total}
            for stage, count in sorted(stage_counts.items()) if stage in STAGES
        ]
    return result


def linked_wram(map_path: Path) -> int:
    text = map_path.read_text(encoding="utf-8", errors="ignore")
    match = re.search(r"^_DATA\s+[0-9A-F]+\s+[0-9A-F]+\s+=\s+(\d+)\.",
                      text, re.MULTILINE)
    return int(match.group(1)) if match else 0


def verify_marker(PyBoy, rom: Path, symbol: str) -> bool:
    sym = symbols(rom.with_suffix(".noi"))
    pyboy = PyBoy(str(rom), window="null", sound_emulated=False)
    for _ in range(200):
        pyboy.tick()
    passed = pyboy.memory[sym[symbol]] == 0x42
    pyboy.stop()
    return passed


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rom", type=Path, default=ROOT / "gb/dmgformer.gb")
    parser.add_argument("--eight-rom", type=Path,
                        default=ROOT / "gb/dmgformer-eight-token.gb")
    parser.add_argument("--stage-rom", type=Path,
                        default=ROOT / "gb/dmgformer-stage.gb")
    parser.add_argument("--fixed-verify-rom", type=Path,
                        default=ROOT / "gb/dmgformer-fixed-verify.gb")
    args = parser.parse_args()
    PyBoy = import_pyboy()
    vocab = json.loads((ROOT / "adventure/vocab.json").read_text())["tokens"]
    scenarios = [measure_action(PyBoy, args.rom, args.rom.with_suffix(".noi"),
                                action, vocab) for action in range(8)]
    fixed = measure_action(PyBoy, args.eight_rom, args.eight_rom.with_suffix(".noi"),
                           0, vocab)
    stage = None
    if args.stage_rom.exists() and args.stage_rom.with_suffix(".noi").exists():
        stage = measure_action(PyBoy, args.stage_rom, args.stage_rom.with_suffix(".noi"),
                               0, vocab, True)
    all_frames = [frame for scenario in scenarios
                  for frame in scenario["token_frames"]]
    baseline = json.loads((ROOT / "benchmarks/adventure/e2e.json").read_text())
    baseline8 = json.loads((ROOT / "benchmarks/adventure/e2e-eight-token.json").read_text())
    profile = json.loads((ROOT / "benchmarks/adventure/profile.json").read_text())
    quality = json.loads((ROOT / "adventure/experiments/phase4-int6/metrics.json").read_text())
    manifest = json.loads((ROOT / "benchmarks/adventure/manifest.json").read_text())
    rom_bytes = args.rom.read_bytes()
    static_wram = linked_wram(args.rom.with_suffix(".map"))
    fixed_parity = verify_marker(PyBoy, args.fixed_verify_rom,
                                 "_fixed_matrix_verify_result")
    natural_rows = [9, 10, 10, 11, 10, 9]
    aggregate = summarize(all_frames)
    result = {
        "schema": "dmgformer-phase4-v1", "emulator": "PyBoy 2.7.0",
        "timing": {"frames_per_second": FPS, "target_frames": TARGET,
                   "frame_uncertainty": 1},
        "release": {"rom": str(args.rom.relative_to(ROOT)).replace("\\", "/"),
                    "rom_size_bytes": len(rom_bytes),
                    "rom_sha256": hashlib.sha256(rom_bytes).hexdigest().upper(),
                    "model_id": "D24F32-I6", "build_id": "P4-20260712",
                    "build_fingerprint": "29F2EC82",
                    "linked_static_wram_bytes": static_wram,
                    "conservative_peak_wram_bytes": static_wram + 81,
                    "model_storage_bytes": manifest["storage_bytes"],
                    "model_rom_banks": manifest["banks"],
                    "rom_banks_allocated": len(rom_bytes) // 16384},
        "natural": scenarios[0], "initial_action_scenarios": scenarios,
        "scenario_aggregate": aggregate, "fixed_eight_token": fixed,
        "stage_profile": stage,
        "operation_profile": {
            "natural_output_rows_scored": natural_rows,
            "tokens": profile["tokens"],
            "prefix_projected_bytes": profile["prefix_projected_bytes"],
            "candidate_vocab_rows_scanned_before": 150,
            "candidate_vocab_rows_scanned_after": 92,
        },
        "quality": quality,
        "phase3_baseline": {"natural": baseline, "fixed_eight_token": baseline8},
        "gates": {
            "average_below_2s": aggregate["average_token_frames"] < TARGET,
            "worst_below_2s": aggregate["worst_frames"] < TARGET,
            "natural_text_preserved": scenarios[0]["text"] == baseline["text"],
            "fixed_eight_text_preserved": fixed["text"] == baseline8["text"],
            "quality_token_accuracy": quality["token_accuracy"] >= 0.8258293838862559,
            "quality_consistency": quality["state_consistency"] >= 0.425,
            "quality_diversity": quality["unique_responses"] >= 40,
            "fixed_matrix_scalar_parity": fixed_parity,
        },
    }
    output = ROOT / "benchmarks/phase4"
    output.mkdir(parents=True, exist_ok=True)
    (output / "results.json").write_text(json.dumps(result, indent=2) + "\n")
    with (output / "results.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(("scenario", "token", "token_id", "frames", "seconds"))
        for scenario in scenarios + [dict(fixed, action="fixed_eight_token")]:
            for index, (token, frames) in enumerate(zip(scenario["token_ids"],
                                                        scenario["token_frames"]), 1):
                writer.writerow((scenario["action"], index, token, frames, frames / FPS))
    natural = scenarios[0]
    reduction = 100 * (1 - natural["average_token_frames"] /
                       (sum(baseline["token_frames"]) / len(baseline["token_frames"])))
    report = f"""# DMGFormer Phase 4 benchmark

PyBoy 2.7.0 DMG timing at {FPS} frames/s. The strict threshold is `< {TARGET}` frames.

| Measurement | Phase 3 | Phase 4 | Change |
|---|---:|---:|---:|
| Natural average token | {sum(baseline['token_frames']) / len(baseline['token_frames']):.2f} fr | {natural['average_token_frames']:.2f} fr | -{reduction:.1f}% |
| Natural worst token | {baseline['worst_token_frames']} fr | {natural['worst_frames']} fr | {natural['worst_frames'] / FPS:.3f}s |
| Fixed-8 average token | {sum(baseline8['token_frames']) / 8:.2f} fr | {fixed['average_token_frames']:.2f} fr | {fixed['average_token_seconds']:.3f}s |
| Eight-action average | n/a | {aggregate['average_token_frames']:.2f} fr | {aggregate['average_token_seconds']:.3f}s |
| Eight-action worst | n/a | {aggregate['worst_frames']} fr | {aggregate['worst_token_seconds']:.3f}s |
| Static WRAM | {baseline['linked_static_wram_bytes']} B | {static_wram} B | +{static_wram - baseline['linked_static_wram_bytes']} B |
| ROM image | {baseline['rom_size_bytes']} B | {len(rom_bytes)} B | {len(rom_bytes) // 16384} allocated banks |

Natural output: `{natural['text']}`  
Natural frames: `{natural['token_frames']}`  
Fixed-8 output: `{fixed['text']}`  
Fixed-8 frames: `{fixed['token_frames']}`

Quality: token accuracy `{quality['token_accuracy']:.4f}`, strict consistency `{quality['state_consistency']:.4f}`, unique responses `{quality['unique_responses']}`. The internal projections use trained 6-bit weights in int8 storage; the untied autoregressive head remains int8.

Release SHA-256: `{result['release']['rom_sha256']}`.

All gates: **{'PASS' if all(result['gates'].values()) else 'FAIL'}**.
"""
    (output / "report.md").write_text(report, encoding="utf-8")
    print(json.dumps({"natural": natural["token_frames"],
                      "fixed_eight": fixed["token_frames"],
                      "aggregate_average": aggregate["average_token_frames"],
                      "aggregate_worst": aggregate["worst_frames"],
                      "gates": result["gates"]}, indent=2))
    if not all(result["gates"].values()):
        raise SystemExit("Phase 4 regression gate failed")


if __name__ == "__main__":
    main()
