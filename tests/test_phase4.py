"""Phase 4 quality, layout, and benchmark regression gates."""
from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    experiment = ROOT / "adventure/experiments/phase4-int6"
    graph = json.loads((experiment / "model_quant.json").read_text())
    metrics = json.loads((experiment / "metrics.json").read_text())
    assert metrics["token_accuracy"] >= 0.8258293838862559
    assert metrics["exact_match"] >= 0.425
    assert metrics["state_consistency"] >= 0.425
    assert metrics["unique_responses"] >= 40
    for tensor in graph["layers"][0].values():
        assert min(tensor["w"]) >= -32 and max(tensor["w"]) <= 31
    result_path = ROOT / "benchmarks/phase4/results.json"
    if result_path.exists():
        result = json.loads(result_path.read_text())
        assert all(result["gates"].values())
        assert result["scenario_aggregate"]["worst_frames"] < 119.455
        assert result["fixed_eight_token"]["worst_frames"] < 119.455
    print("test_phase4: PASSED")


if __name__ == "__main__":
    main()
