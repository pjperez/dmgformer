#!/usr/bin/env python3
"""Aggregate the Phase 7B.1 ML, parity, UI, ROM, and fingerprint evidence."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks/phase7b1"
DOCS = ROOT / "docs"


def load(path: Path) -> dict:
    if not path.exists():
        raise FileNotFoundError(f"required acceptance artifact is missing: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def main() -> None:
    ml_path = BENCH / "ml-audit.json"
    if ml_path.exists():
        ml = load(ml_path)
    else:
        # Compatibility with the first audit implementation.  Preserve the
        # core report before release-report.json becomes the aggregate.
        previous = load(BENCH / "release-report.json")
        if previous.get("schema") == "dmgformer-phase7b1-release-report-v1":
            ml = previous
        elif previous.get("schema") == "dmgformer-phase7b1-release-v1" and isinstance(previous.get("ml_audit"), dict):
            ml = previous["ml_audit"]
        else:
            raise RuntimeError("could not recover the Phase 7B.1 ML audit")
        if ml.get("schema") != "dmgformer-phase7b1-release-report-v1":
            raise RuntimeError("recovered Phase 7B.1 ML audit has the wrong schema")
        ml_path.write_text(json.dumps(ml, indent=2) + "\n", encoding="utf-8")
    rom = load(BENCH / "rom-acceptance.json")
    parity = load(ROOT / "benchmarks/phase7/acceptance.json")
    rom_audit = load(BENCH / "rom-audit.json")
    package = load(ROOT / "adventure/phase7/model-package.json")
    dataset = load(ROOT / "adventure/phase7/data/dataset-card.json")
    ui_source = (ROOT / "gb/src/ui.c").read_text(encoding="utf-8")

    required_screens = [
        "title.png", "intro-1.png", "intro-2.png", "intro-3.png", "intro-4.png",
        "gameplay.png", "status.png",
        "proof-same-state-a.png", "proof-same-state-b.png",
        "proof-changed-state.png", "proof-token-data.png",
        "ending-1.png", "ending-2.png", "ending-3.png",
    ]
    screen_dir = BENCH / "screenshots"
    screenshots = {name: (screen_dir / name).exists() for name in required_screens}
    cryptic = sorted(set(re.findall(r"\b(?:F|L|W|C|K):", ui_source)))
    memory = {
        "rom_bytes": rom["rom_bytes"],
        "bank0": rom["bank0"],
        "switchable_bank_bytes": rom["banks"],
        "static_wram_bytes": rom["static_wram_bytes"],
        "minimum_stack_headroom_bytes": 8192 - rom["static_wram_bytes"],
    }
    fingerprints = {
        "rom_sha256": sha256(ROOT / "gb/dmgformer.gb"),
        "model_sha256": package["tensors"]["graph_sha256"].upper(),
        "model_fingerprint": package["model_fingerprint"],
        "dataset_fingerprint": package["dataset_fingerprint"],
        "dataset_split_manifest_sha256": sha256(ROOT / "adventure/phase7/data/split-manifest.json"),
        "vocabulary_sha256": sha256(ROOT / "adventure/phase7/data/vocab.json"),
        "world_sha256": sha256(ROOT / "adventure/phase7/generated/world.json"),
    }
    gates = {
        "ml_behavior_audit": bool(ml["pass"]),
        "production_rom_flow": bool(rom["pass"]),
        "phase7_rom_parity": bool(parity["pass"]),
        "sentence_table_audit": bool(rom_audit["pass"]),
        "no_complete_runtime_sentences": not rom_audit["strings"]["complete_reference_narrations_found"],
        "no_sentence_table_symbols": not rom_audit["sentence_table_symbols"],
        "no_cryptic_status_labels": not cryptic,
        "all_required_screenshots": all(screenshots.values()),
        "screenshot_pixel_integrity": rom["gates"]["screenshot_integrity"],
        "same_state_variation_in_rom": rom["gates"]["proof_same_state_variation"],
        "changed_state_conditioning_in_rom": rom["gates"]["proof_changed_state"],
        "generated_introduction_in_rom": rom["gates"]["four_generated_intro_segments"],
        "generated_ending_in_rom": rom["gates"]["three_generated_ending_segments"],
        "bank0_hard_gate": rom["gates"]["bank0"],
        "static_wram_gate": rom["gates"]["static_wram"],
    }
    report = {
        "schema": "dmgformer-phase7b1-release-v1",
        "pass": all(gates.values()),
        "gates": gates,
        "fingerprints": fingerprints,
        "selected_model": {
            "candidate": package["quality_metrics"]["candidate"],
            "epochs": package["quality_metrics"]["epochs"],
            "parameters": package["quality_metrics"]["parameters"],
            "quality_metrics": package["quality_metrics"],
        },
        "dataset": dataset,
        "ml_audit": ml,
        "production_rom": rom,
        "phase7_parity": parity,
        "rom_audit": rom_audit,
        "performance": {
            **parity["performance"],
            "average_render_frames": rom["timing"]["average_render_frames"],
        },
        "memory": memory,
        "screenshots": screenshots,
        "ui_source_scan": {"cryptic_single_letter_labels": cryptic},
    }
    (BENCH / "release-report.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# Phase 7B.1 release acceptance", "",
        f"- Result: **{'PASS' if report['pass'] else 'FAIL'}**",
        f"- ROM: `{fingerprints['rom_sha256']}`",
        f"- Model: `{fingerprints['model_fingerprint']}` ({package['quality_metrics']['epochs']} epochs)",
        f"- Average inference: {parity['performance']['average_seconds_per_token']:.3f} s/token",
        f"- Worst inference: {parity['performance']['worst_seconds_per_token']:.3f} s/token",
        f"- UI/transition overhead: {parity['performance']['average_ui_and_transition_seconds_per_action']:.3f} s/action",
        f"- Bank 0 headroom: {rom['bank0']['headroom_bytes']} bytes",
        f"- Static WRAM: {rom['static_wram_bytes']} bytes",
        f"- Minimum stack headroom: {memory['minimum_stack_headroom_bytes']} bytes", "",
        "## Gates", "",
    ]
    lines.extend(f"- {'PASS' if value else 'FAIL'} — `{name}`"
                 for name, value in gates.items())
    lines.extend(["", "## Visible generated evidence", ""])
    lines.extend(f"- Intro: {item['text']}" for item in rom["intro"])
    lines.extend(f"- Same-state proof: {item['text']}"
                 for item in rom["proof"]["same_state_outputs"][:2])
    lines.append(f"- Changed-state proof: {rom['proof']['changed_state_output']['text']}")
    lines.extend(f"- Ending: {item['text']}" for item in rom["ending"])
    (DOCS / "phase7b1-acceptance.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(json.dumps({"pass": report["pass"], "gates": gates,
                      "fingerprints": fingerprints, "memory": memory}, indent=2))
    if not report["pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
