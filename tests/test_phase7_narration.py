#!/usr/bin/env python3
"""Phase 7 dataset and controlled-contradiction acceptance."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from adventure.phase7.validate_dataset import validate  # noqa: E402


def main() -> int:
    report = validate(ROOT / "adventure" / "phase7" / "data")
    assert report["valid_records"] == 15_000
    assert report["contradictions_rejected"] == 3_000
    assert report["vocabulary_size"] <= 232
    assert report["route_holdouts"] >= 12
    print("test_phase7_narration: PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
