#!/usr/bin/env python3
"""Run the player-visible repeated-LOOK demonstration on the release ROM."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from release_session import run_release_session


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rom", type=Path, default=ROOT / "gb/dmgformer.gb")
    parser.add_argument("--screenshots", action="store_true")
    args = parser.parse_args()
    session = run_release_session(args.rom, screenshots=args.screenshots)
    rows = [{"repetition": run["repetition"], "seed": run["action_seed"],
             "prng_state_after": run["prng_state_after"],
             "token_ids": run["token_ids"], "text": run["text"],
             "inference_frames": run["inference_frames"],
             "attention_checksum": run["proof"]["attention_checksum"]}
            for run in session["runs"]]
    payload = {"schema": "dmgformer-phase51-demo-v1", "rom": str(args.rom),
               "input": session["input"], "memory_seed_injection": False,
               "runs": rows, "unique_responses": session["unique_outputs"],
               "pass": session["pass"]}
    output = ROOT / "benchmarks/phase51/demo.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, indent=2) + "\n")
    print(json.dumps(payload, indent=2))
    if not payload["pass"]:
        raise SystemExit("release demo gate failed")


if __name__ == "__main__":
    main()
