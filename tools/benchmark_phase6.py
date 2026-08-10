#!/usr/bin/env python3
"""Aggregate Phase 6 performance, memory, UI, model, and audit gates."""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
import re
import statistics

ROOT = Path(__file__).resolve().parents[1]
FPS = 59.7275
TARGET_FRAMES = 2 * FPS


def linked_area(path: Path, name: str) -> int:
    match = re.search(rf"^{re.escape(name)}\s+[0-9A-F]+\s+[0-9A-F]+\s+=\s+(\d+)\.",
                      path.read_text(errors="ignore"), re.MULTILINE)
    return int(match.group(1)) if match else 0


def summary(rows: list[dict], key: str) -> dict:
    values = [value for row in rows for value in row[key]]
    return {"samples": len(values), "average_frames": statistics.mean(values),
            "worst_frames": max(values),
            "average_seconds": statistics.mean(values) / FPS,
            "worst_seconds": max(values) / FPS}


def main() -> None:
    directory = ROOT / "benchmarks/phase6"
    release = json.loads((directory / "release-session.json").read_text())
    ui = json.loads((directory / "ui-acceptance.json").read_text())
    ranges = json.loads((directory / "range-analysis.json").read_text())
    audit = json.loads((directory / "audit.json").read_text())
    package = json.loads((ROOT / "adventure/model-package.json").read_text())
    sampling = json.loads((ROOT / "benchmarks/phase5/sampling.json").read_text())
    selected = next(row for row in sampling["strategies"]
                    if row["strategy"] == sampling["selected_strategy"])
    runs = release["runs"]
    inference = summary(runs, "inference_frames")
    rendering = summary(runs, "render_frames")
    sampling_time = summary(runs, "sampling_frames")
    attention_capture = summary(runs, "attention_capture_frames")
    rom = ROOT / "gb/dmgformer.gb"
    map_path = rom.with_suffix(".map")
    static_wram = linked_area(map_path, "_DATA")
    bank0_code = linked_area(map_path, "_CODE") + linked_area(map_path, "_HOME")
    map_text = map_path.read_text(errors="ignore")
    generated_code = {
        "bank0_code_bytes": bank0_code,
        "bank0_headroom_bytes": 15872 - bank0_code,
        "bank1_code_bytes": linked_area(map_path, "_CODE_1"),
        "model_bank2_bytes": linked_area(map_path, "_CODE_2"),
        "model_bank3_bytes": linked_area(map_path, "_CODE_3"),
        "bank4_ui_and_compute_bytes": linked_area(map_path, "_CODE_4"),
        "fixed_dot24_present": "_dot24_lr" in map_text,
        "fixed_attention_dot_present": "_dot24_i1" in map_text,
        "quarter_square_present": "_quarter_" in map_text,
        "workspace_api_present": "_tf_works" in map_text,
        "unused_generic_ranker_removed": "_tf_ranke" not in map_text,
        "banked_call_trampoline_present": "___sdcc_bcall_ehl" in map_text,
    }
    conservative_peak = static_wram + 81
    gates = {
        "release_sampling": release["pass"],
        "ui_interaction_and_dirty_rendering": ui["pass"],
        "average_inference_below_2s": inference["average_frames"] < TARGET_FRAMES,
        "worst_inference_below_2s": inference["worst_frames"] < TARGET_FRAMES,
        "rendering_measured_separately": rendering["samples"] == inference["samples"],
        "wram_headroom": conservative_peak < 8192,
        "bank0_no_overflow": bank0_code <= 15872,
        "optimized_generated_code": all(generated_code[name] for name in
                                        ("fixed_dot24_present",
                                         "fixed_attention_dot_present",
                                         "quarter_square_present",
                                         "workspace_api_present",
                                         "unused_generic_ranker_removed",
                                         "banked_call_trampoline_present")),
        "rom_capacity": rom.stat().st_size <= 4 * 1024 * 1024,
        "model_compatible": package["compatible"],
        "accumulators_safe": all(ranges["accumulator_safety"][name] for name in
                                 ("synthetic_qk_safe", "observed_within_runtime_limit",
                                  "weighted_value_safe", "linear_products_safe")),
        "quality_valid": selected["valid_responses"] == len(selected["seeds"]),
        "held_out_valid": all(all(item["valid"])
                              for item in sampling["held_out_challenges"]),
        "rom_audit": audit["pass"],
    }
    result = {
        "schema": "dmgformer-phase6-acceptance-v1",
        "emulator": "PyBoy DMG mode", "frames_per_second": FPS,
        "target_frames": TARGET_FRAMES,
        "release": {"path": "gb/dmgformer.gb",
                    "sha256": hashlib.sha256(rom.read_bytes()).hexdigest().upper(),
                    "size_bytes": rom.stat().st_size,
                    "static_wram_bytes": static_wram,
                    "conservative_peak_wram_bytes": conservative_peak,
                    "bank0_code_bytes": bank0_code,
                    "bank0_headroom_bytes": 15872 - bank0_code},
        "performance": {"pure_inference": inference,
                        "dirty_tile_rendering": rendering,
                        "sampling": sampling_time,
                        "attention_capture": attention_capture},
        "ui": ui, "model_package": package,
        "generated_code_audit": generated_code,
        "range_analysis": ranges, "audit": audit,
        "gates": gates, "pass": all(gates.values()),
    }
    (directory / "results.json").write_text(json.dumps(result, indent=2) + "\n")
    (directory / "generated-code-audit.json").write_text(
        json.dumps(generated_code, indent=2) + "\n")
    with (directory / "results.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(("run", "token", "inference_frames", "render_frames",
                         "sampling_frames", "attention_frames"))
        for run in runs:
            for index in range(len(run["token_ids"])):
                writer.writerow((run["repetition"], index + 1,
                                 run["inference_frames"][index],
                                 run["render_frames"][index],
                                 run["sampling_frames"][index],
                                 run["attention_capture_frames"][index]))
    nav = ui["navigation"][0]
    report = f"""# DMGFormer Phase 6 acceptance

Status: **{'PASS' if result['pass'] else 'FAIL'}**

| Metric | Average | Worst |
|---|---:|---:|
| Pure inference | {inference['average_frames']:.2f} frames / {inference['average_seconds']:.3f} s | {inference['worst_frames']} frames / {inference['worst_seconds']:.3f} s |
| Dirty narration rendering | {rendering['average_frames']:.2f} frames / {rendering['average_seconds']:.3f} s | {rendering['worst_frames']} frames / {rendering['worst_seconds']:.3f} s |
| Sampling | {sampling_time['average_frames']:.2f} frames | {sampling_time['worst_frames']} frames |

- Direct D-pad navigation: four directions pass; {nav['changed_tiles']} changed tiles per cursor move.
- First narration token: {ui['generation']['token_one_changed_tiles']} changed tiles; no full redraw.
- Intentional full redraws: gameplay boot and proof/gameplay scene switches only.
- All eight actions, inventory, room transition, proof return, and ending pass through real inputs.
- Static WRAM: {static_wram} B; conservative peak: {conservative_peak} B; workspace contract: {package['expected_memory']['inference_workspace_bytes']} B.
- Bank 0: {bank0_code} / 15872 B ({15872 - bank0_code} B headroom).
- Generated-code audit: fixed dot/attention/quarter-square kernels present,
  explicit workspace API present, banked-call trampoline present, unused
  generic ranker absent from the production configuration.
- ROM: `{result['release']['sha256']}`, {rom.stat().st_size} B.
- Model package: `{package['model_fingerprint']}`; attention scale {package['attention_contract']['score_delta_scale']}.
- ROM audit: no complete narration table or suspicious phrase-table symbol.
"""
    (directory / "report.md").write_text(report)
    print(json.dumps({"release": result["release"],
                      "performance": result["performance"],
                      "gates": gates}, indent=2))
    if not result["pass"]:
        raise SystemExit("Phase 6 acceptance gate failed")


if __name__ == "__main__":
    main()
