"""Structural regression checks for the trained adventure deliverables."""
from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "adventure"))
from generate_dataset import WorldState, transition


def main() -> None:
    train = [json.loads(line) for line in (ROOT / "adventure/data/train.jsonl").read_text().splitlines()]
    validation = [json.loads(line) for line in (ROOT / "adventure/data/validation.jsonl").read_text().splitlines()]
    assert 1000 <= len(train) + len(validation) <= 5000
    assert {row["state_id"] for row in train}.isdisjoint({row["state_id"] for row in validation})
    variants = {}
    for row in train + validation:
        variants.setdefault((row["state_id"], row["action"]), set()).add(tuple(row["narration"]))
    assert min(map(len, variants.values())) >= 2
    vocab = json.loads((ROOT / "adventure/vocab.json").read_text())["tokens"]
    assert 64 <= len(vocab) <= 160
    summary = json.loads((ROOT / "adventure/experiments/summary.json").read_text())
    assert len(summary["shapes"]) == 3
    assert summary["selection"]["parameters"] >= 8000
    state = WorldState("crypt", True, True, True, "awake", False)
    assert transition(state, "touch_rune") == transition(state, "touch_rune")
    assert transition(state, "touch_rune")[0].ending == "win"
    rom_size = (ROOT / "gb/dmgformer.gb").stat().st_size
    assert rom_size == 131072  # MBC5 image: release code/data through bank 4.
    print("test_adventure: PASSED")


if __name__ == "__main__": main()
