"""Architecture tests for synthetic generation, layout, cost, and regression."""
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from benchmark import compare, fit_cost_model
from model_compiler import bank_heatmap, compile_model
from synthetic_model import SyntheticConfig, generate, parameter_count


def main():
    config = SyntheticConfig(layers=3, dim=16, hidden=32, vocab=20, seed=99)
    first, second = generate(config), generate(config)
    assert first == second
    assert parameter_count(config) == 7268
    sequential = compile_model(first, "sequential")
    optimized = compile_model(first, "bank-aware")
    assert sequential.metadata["parameter_count"] == optimized.metadata["parameter_count"]
    assert optimized.metadata["n_layers"] == 3
    assert sum(p["kind"] == "lut" for p in optimized.manifest["placements"]) == 3
    assert "Bank 2" in bank_heatmap(optimized.manifest)
    try:
        generate(SyntheticConfig(quantization="int4"))
        raise AssertionError("INT4 must remain a future phase")
    except ValueError:
        pass

    rows = []
    for scale in (1, 2, 4, 8):
        rows.append({"mac_operations": 1000 * scale, "weight_bytes": 1200 * scale,
                     "bank_switches": scale, "stream_requests": 100 * scale,
                     "crossing_requests": 0, "span_dispatches": 100 * scale,
                     "mac_cycles": 150_000 * scale, "weight_read_cycles": 62_400 * scale,
                     "bank_switch_cycles": 24 * scale,
                     "reader_dispatch_cycles": 8_400 * scale,
                     "total_cycles": 220_824 * scale + 500})
    fit = fit_cost_model(rows)
    assert abs(fit["byte_cycles"] - 52) < 0.001
    assert abs(fit["switch_cycles"] - 24) < 0.001
    assert fit["r_squared"] > 0.999

    current = [{"target_parameters": 3000, "strategy": "bank-aware", "kernel": "span",
                "cycles_per_token": 110, "peak_ram_bytes": 100, "bank_switches": 1,
                "weight_bytes": 1000, "rom_size_bytes": 16384}]
    baseline = {"benchmarks": [{**current[0], "cycles_per_token": 100}]}
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "baseline.json"
        path.write_text(json.dumps(baseline), encoding="utf-8")
        regressions = compare(current, path, 5)
    assert regressions and regressions[0]["metric"] == "cycles_per_token"

    baseline_path = ROOT / "benchmarks" / "baseline.json"
    if baseline_path.exists():
        baseline_rows = json.loads(baseline_path.read_text(encoding="utf-8"))["benchmarks"]
        for target in (3000, 256000):
            seq = next(r for r in baseline_rows if r["target_parameters"] == target
                       and r["strategy"] == "sequential" and r["kernel"] == "span")
            opt = next(r for r in baseline_rows if r["target_parameters"] == target
                       and r["strategy"] == "bank-aware" and r["kernel"] == "span")
            assert seq["mac_cycles"] == opt["mac_cycles"]
            assert seq["weight_bytes"] == opt["weight_bytes"]
            assert seq["mac_operations"] == opt["mac_operations"]
    print("test_tooling: PASSED")


if __name__ == "__main__": main()
