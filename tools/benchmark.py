#!/usr/bin/env python3
"""Reproducible synthetic scaling benchmark, cost fit, and regression checker."""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
import time

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "train"))
from export_c import emit_model_header, emit_model_metadata, emit_native_storage
from model_compiler import bank_heatmap, compile_model
from profile_report import parse_capture
from synthetic_model import SyntheticConfig, generate, parameter_count

TARGETS = (3_000, 8_000, 16_000, 32_000, 64_000, 128_000, 256_000)
RUNTIME_SOURCES = ("transformer.c", "transformer.h", "fixedpoint.c", "fixedpoint.h",
                   "multiply_table.c", "multiply_table.h",
                   "model.h", "weight_reader.c", "weight_reader.h",
                   "chunked_weight_reader.c", "chunked_weight_reader.h",
                   "profile.c", "profile.h")


def config_for_target(target: int) -> SyntheticConfig:
    base = SyntheticConfig(layers=1)
    per_layer = parameter_count(SyntheticConfig(layers=2)) - parameter_count(base)
    without_layers = parameter_count(base) - per_layer
    layers = max(1, round((target - without_layers) / per_layer))
    return SyntheticConfig(layers=layers)


def harness_source() -> str:
    keys = [
        ("total_cycles", "p->cycles[PROFILE_TOTAL]"),
        ("matrix_cycles", "p->cycles[PROFILE_MATRIX]"),
        ("weight_read_cycles", "p->cycles[PROFILE_ROM_READ]"),
        ("bank_switch_cycles", "p->cycles[PROFILE_BANK_SWITCH]"),
        ("mac_cycles", "p->cycles[PROFILE_MAC]"),
        ("attention_cycles", "p->cycles[PROFILE_ATTENTION]"),
        ("mlp_cycles", "p->cycles[PROFILE_MLP]"),
        ("layernorm_cycles", "p->cycles[PROFILE_LAYERNORM]"),
        ("activation_cycles", "p->cycles[PROFILE_ACTIVATION]"),
        ("reader_dispatch_cycles", "p->cycles[PROFILE_READER_DISPATCH]"),
        ("cache_cycles", "p->cycles[PROFILE_CACHE]"),
        ("other_cycles", "p->cycles[PROFILE_OTHER]"),
        ("weight_bytes", "p->weight_bytes"), ("bank_switches", "p->bank_switches"),
        ("stream_requests", "p->stream_requests"),
        ("crossing_requests", "p->crossing_requests"),
        ("cache_read_bytes", "p->cache_read_bytes"),
        ("cache_write_bytes", "p->cache_write_bytes"),
        ("mac_operations", "p->mac_operations"),
        ("peak_ram_bytes", "p->peak_ram_bytes"),
    ]
    lines = ["#include <stdio.h>", '#include "transformer.h"', '#include "profile.h"',
             "int main(void) {", "  uint8_t tokens[2] = { 1, 1 };",
             "  const ProfileData *p;", "  profile_reset();", "  tf_forward(tokens, 2);",
             "  dmg_profile_data.generated_tokens = 1;", "  p = &dmg_profile_data;",
             '  printf("DMGFORMER_PROFILE_V1\\n");',
             '  printf("parameters=%lu\\n", (unsigned long)p->parameter_count);',
             '  printf("context_length=%u\\n", (unsigned)p->max_context);',
             '  printf("generated_tokens=1\\n");', '  printf("inference_calls=1\\n");']
    for key, expr in keys:
        lines.append(f'  printf("{key}=%lu\\n", (unsigned long)({expr}));')
    lines.extend(["  return 0;", "}", ""])
    return "\n".join(lines)


def build_and_run(q: dict, strategy: str, kernel: str, build: Path,
                  compiler: str, calibration_factor: float) -> tuple[dict, dict]:
    compiled = compile_model(q, strategy)
    build.mkdir(parents=True, exist_ok=True)
    for filename in RUNTIME_SOURCES:
        shutil.copy2(ROOT / "native" / filename, build / filename)
    dummy = [{"tokens": [1], "expected_next_token": 1}] * 3
    (build / "model_weights.h").write_text(emit_model_header(q, compiled), encoding="utf-8")
    (build / "model_weights.c").write_text(
        emit_model_metadata(q, compiled, dummy), encoding="utf-8")
    (build / "model_storage.c").write_text(emit_native_storage(compiled.blob), encoding="utf-8")
    (build / "benchmark_main.c").write_text(harness_source(), encoding="utf-8")
    exe = build / ("benchmark.exe" if sys.platform == "win32" else "benchmark")
    sources = ["benchmark_main.c", "transformer.c", "fixedpoint.c", "multiply_table.c", "weight_reader.c",
               "chunked_weight_reader.c", "profile.c", "model_weights.c", "model_storage.c"]
    command = [compiler, "-O2", "-std=c99", "-DDMGFORMER_PROFILE"]
    if kernel == "bytewise": command.append("-DDMGFORMER_BENCH_BYTE_READER")
    if kernel == "cursor": command.append("-DDMGFORMER_BENCH_CURSOR")
    command += ["-o", str(exe)] + sources
    result = subprocess.run(command, cwd=build, text=True, capture_output=True)
    if result.returncode:
        raise RuntimeError(f"benchmark compile failed:\n{result.stdout}\n{result.stderr}")
    started = time.perf_counter()
    run = subprocess.run([str(exe)], cwd=build, text=True, capture_output=True)
    elapsed = time.perf_counter() - started
    if run.returncode: raise RuntimeError(f"benchmark failed:\n{run.stderr}")
    profile = parse_capture(run.stdout, build.name)
    profile.update({
        "strategy": strategy, "kernel": kernel,
        "storage_bytes": len(compiled.blob),
        "rom_size_bytes": math.ceil(len(compiled.blob) / 16384) * 16384,
        "host_runtime_seconds": elapsed,
        "estimated_runtime_seconds": profile["total_cycles"] / 4_194_304,
        "calibrated_runtime_seconds": (profile["total_cycles"] * calibration_factor /
                                       4_194_304),
        "average_sequential_read": (profile["weight_bytes"] / profile["stream_requests"]
                                    if profile["stream_requests"] else 0),
        "span_dispatches": profile["stream_requests"] + profile["crossing_requests"],
        "crossing_percent": (100 * profile["crossing_requests"] / profile["stream_requests"]
                             if profile["stream_requests"] else 0),
    })
    return profile, compiled.manifest


def fit_cost_model(rows: list[dict]) -> dict:
    # Byte, switch, and dispatch coefficients are identifiable from exclusive
    # profiler buckets. Fit the remaining compute/control cost against MACs;
    # unconstrained OLS cannot separate MACs and bytes because model weights
    # make those features almost perfectly collinear.
    byte_cycles = sum(r["weight_read_cycles"] for r in rows) / sum(r["weight_bytes"] for r in rows)
    switch_cycles = (sum(r["bank_switch_cycles"] for r in rows) /
                     max(1, sum(r["bank_switches"] for r in rows)))
    dispatch_cycles = (sum(r["reader_dispatch_cycles"] for r in rows) /
                       max(1, sum(r["span_dispatches"] for r in rows)))
    x = np.array([row["mac_operations"] for row in rows], dtype=float)
    y = np.array([row["total_cycles"] for row in rows], dtype=float)
    fixed = np.array([row["weight_bytes"] * byte_cycles +
                      row["bank_switches"] * switch_cycles +
                      row["span_dispatches"] * dispatch_cycles for row in rows])
    scale = max(float(np.max(x)), 1.0)
    design = np.column_stack((x / scale, np.ones(len(rows))))
    beta, _, _, _ = np.linalg.lstsq(design, y - fixed, rcond=None)
    mac_cycles = beta[0] / scale
    prediction = fixed + x * mac_cycles + beta[1]
    residual = float(np.sum((y - prediction) ** 2))
    total = float(np.sum((y - np.mean(y)) ** 2))
    return {"mac_cycles": mac_cycles, "byte_cycles": byte_cycles,
            "switch_cycles": switch_cycles, "dispatch_cycles": dispatch_cycles,
            "constant_cycles": beta[1], "r_squared": 1.0 - residual / total if total else 1.0,
            "method": "exclusive counters + constrained least squares"}


def compare_changes(current: list[dict], baseline_path: Path | None,
                    threshold: float) -> list[dict]:
    if not baseline_path or not baseline_path.exists(): return []
    old_payload = json.loads(baseline_path.read_text(encoding="utf-8"))
    old = {(r["target_parameters"], r["strategy"], r["kernel"]): r
           for r in old_payload["benchmarks"]}
    changes = []
    for row in current:
        key = (row["target_parameters"], row["strategy"], row["kernel"])
        if key not in old: continue
        for metric in ("cycles_per_token", "peak_ram_bytes", "bank_switches",
                       "weight_bytes", "rom_size_bytes"):
            before, after = old[key].get(metric, 0), row.get(metric, 0)
            change = 100 * (after - before) / before if before else 0
            if abs(change) > threshold:
                changes.append({"case": key, "metric": metric, "before": before,
                                "after": after, "change_percent": change,
                                "status": "regression" if change > 0 else "improvement"})
    return changes


def compare(current: list[dict], baseline_path: Path | None, threshold: float) -> list[dict]:
    return [change for change in compare_changes(current, baseline_path, threshold)
            if change["status"] == "regression"]


def markdown(payload: dict) -> str:
    rows, fit = payload["benchmarks"], payload["cost_model"]
    optimized = [r for r in rows if r["strategy"] == "bank-aware" and r["kernel"] == "span"]
    lines = ["# DMGFormer Synthetic Scaling Report", "", "## Cost model", "",
             f"Method: {fit['method']}.", "",
             "The fitted deterministic model is:", "", "```text",
             f"cycles = MACs * {fit['mac_cycles']:.3f}",
             f"       + streamed_bytes * {fit['byte_cycles']:.3f}",
             f"       + bank_switches * {fit['switch_cycles']:.3f}",
             f"       + reader_dispatches * {fit['dispatch_cycles']:.3f}",
             f"       + {fit['constant_cycles']:.1f}", "```", "",
             f"R² = {fit['r_squared']:.6f}", "",
             f"Total wall time uses an uninstrumented GBDK/PyBoy calibration factor of "
             f"{payload['hardware_calibration']['wall_clock_calibration_factor']:.3f}×; "
             "exclusive bucket coefficients remain deterministic instruction estimates.",
             "", "## Scaling", "",
             "| Parameters | ROM | RAM | Cycles/token | Bytes/token | Switches/token | MACs/token | Avg read | Cross-bank | Attention | MLP | Runtime |",
             "|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for r in optimized:
        lines.append(f"| {r['parameters']:,} | {r['rom_size_bytes']:,} | "
                     f"{r['peak_ram_bytes']:,} | {r['cycles_per_token']:,} | "
                     f"{r['weight_bytes']:,} | {r['bank_switches']} | "
                     f"{r['mac_operations']:,} | {r['average_sequential_read']:.2f} B | "
                     f"{r['crossing_percent']:.2f}% | {r['attention_cycles']:,} | "
                     f"{r['mlp_cycles']:,} | {r['calibrated_runtime_seconds']:.3f}s |")
    largest = optimized[-1]
    bandwidth = largest["weight_read_cycles"] + largest["bank_switch_cycles"]
    compute = largest["mac_cycles"]
    extrapolation = 1_000_000 / largest["parameters"]
    predicted_million = (
        largest["mac_operations"] * extrapolation * fit["mac_cycles"] +
        largest["weight_bytes"] * extrapolation * fit["byte_cycles"] +
        largest["bank_switches"] * extrapolation * fit["switch_cycles"] +
        largest["span_dispatches"] * extrapolation * fit["dispatch_cycles"] +
        fit["constant_cycles"])
    lines.extend(["", "## Bottleneck finding", "",
                  f"At {largest['parameters']:,} parameters, arithmetic accounts for "
                  f"{100*compute/largest['total_cycles']:.2f}% of estimated cycles; "
                  f"ROM reads plus switching account for {100*bandwidth/largest['total_cycles']:.2f}%.",
                  "The current kernel is compute-bound across the measured range; ROM bandwidth does not overtake arithmetic before 256K parameters.",
                  f"A same-shape one-million-parameter extrapolation is approximately {predicted_million:,.0f} estimated cycles/token "
                  f"({predicted_million*payload['hardware_calibration']['wall_clock_calibration_factor']/4_194_304:.1f} calibrated seconds), "
                  "without generating or committing such a model."])
    lines.extend(["", "## Layout comparison", "",
                  "| Parameters | Sequential switches | Bank-aware switches | Before crossings | After crossings |",
                  "|---:|---:|---:|---:|---:|"])
    for target in TARGETS:
        seq = next(r for r in rows if r["target_parameters"] == target and r["strategy"] == "sequential" and r["kernel"] == "span")
        opt = next(r for r in rows if r["target_parameters"] == target and r["strategy"] == "bank-aware" and r["kernel"] == "span")
        lines.append(f"| {opt['parameters']:,} | {seq['bank_switches']} | {opt['bank_switches']} | "
                     f"{seq['crossing_percent']:.2f}% | {opt['crossing_percent']:.2f}% |")
    lines.extend(["", "## Hot-loop dispatch comparison", "",
                  "| Parameters | Bytewise cycles | Cursor cycles | Span cycles | Byte→span dispatch reduction |",
                  "|---:|---:|---:|---:|---:|"])
    for target in TARGETS:
        old = next(r for r in rows if r["target_parameters"] == target and r["strategy"] == "bank-aware" and r["kernel"] == "bytewise")
        new = next(r for r in rows if r["target_parameters"] == target and r["strategy"] == "bank-aware" and r["kernel"] == "span")
        cursor = next(r for r in rows if r["target_parameters"] == target and r["strategy"] == "bank-aware" and r["kernel"] == "cursor")
        reduction = 100 * (old["stream_requests"] - new["stream_requests"]) / old["stream_requests"]
        lines.append(f"| {new['parameters']:,} | {old['cycles_per_token']:,} | "
                     f"{cursor['cycles_per_token']:,} | {new['cycles_per_token']:,} | "
                     f"{reduction:.2f}% |")
    if payload["regressions"]:
        lines.extend(["", "## Regressions", ""])
        lines.extend(f"- {r['case']}: {r['metric']} +{r['change_percent']:.2f}%"
                     for r in payload["regressions"])
    if payload.get("improvements"):
        lines.extend(["", "## Improvements", ""])
        lines.extend(f"- {r['case']}: {r['metric']} {r['change_percent']:.2f}%"
                     for r in payload["improvements"])
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "benchmarks" / "results")
    parser.add_argument("--baseline", type=Path, default=ROOT / "benchmarks" / "baseline.json")
    parser.add_argument("--update-baseline", action="store_true")
    parser.add_argument("--threshold", type=float, default=5.0)
    parser.add_argument("--calibration", type=Path,
                        default=ROOT / "benchmarks" / "hardware-calibration.json")
    args = parser.parse_args()
    compiler = shutil.which("gcc") or shutil.which("clang")
    if not compiler: raise SystemExit("benchmark requires gcc or clang")
    calibration = json.loads(args.calibration.read_text(encoding="utf-8"))
    calibration_factor = float(calibration["wall_clock_calibration_factor"])
    build_root = args.output / "build"
    if build_root.exists(): shutil.rmtree(build_root)
    args.output.mkdir(parents=True, exist_ok=True)
    rows, manifests = [], {}
    for target in TARGETS:
        config = config_for_target(target)
        q = generate(config)
        actual = parameter_count(config)
        for strategy, kernel in (("sequential", "span"), ("bank-aware", "span"),
                                 ("bank-aware", "cursor"), ("bank-aware", "bytewise")):
            name = f"p{target}-{strategy}-{kernel}"
            row, manifest = build_and_run(q, strategy, kernel, build_root / name,
                                          compiler, calibration_factor)
            row.update({"target_parameters": target, "configured_layers": config.layers,
                        "parameters": actual, "cycles_per_token": row["total_cycles"]})
            rows.append(row)
            manifests[(target, strategy)] = manifest
            print(f"{name}: {actual} params, {row['total_cycles']} cycles")
    optimized = [r for r in rows if r["strategy"] == "bank-aware" and r["kernel"] == "span"]
    changes = compare_changes(rows, args.baseline, args.threshold)
    regressions = [change for change in changes if change["status"] == "regression"]
    improvements = [change for change in changes if change["status"] == "improvement"]
    if args.update_baseline:
        regressions = []
        improvements = []
    payload = {"schema": "dmgformer-benchmark-v1", "clock_hz": 4_194_304,
               "hardware_calibration": calibration,
               "cost_model": fit_cost_model(optimized), "benchmarks": rows,
               "regressions": regressions, "improvements": improvements}
    json_text = json.dumps(payload, indent=2) + "\n"
    (args.output / "benchmark.json").write_text(json_text, encoding="utf-8")
    fields = sorted({key for row in rows for key in row})
    with (args.output / "benchmark.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields); writer.writeheader(); writer.writerows(rows)
    (args.output / "benchmark.md").write_text(markdown(payload), encoding="utf-8")
    for strategy in ("sequential", "bank-aware"):
        (args.output / f"heatmap-{strategy}.txt").write_text(
            bank_heatmap(manifests[(TARGETS[-1], strategy)]), encoding="utf-8")
    if args.update_baseline:
        args.baseline.parent.mkdir(parents=True, exist_ok=True)
        args.baseline.write_text(json_text, encoding="utf-8")
    print(f"reports written to {args.output}")
    if regressions: raise SystemExit(f"{len(regressions)} benchmark regression(s)")


if __name__ == "__main__": main()
