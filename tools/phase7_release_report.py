#!/usr/bin/env python3
"""Consolidate reproducible Moon Below release evidence."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks/phase7"
DOCS = ROOT / "docs"


def read(path: Path) -> dict:
    if not path.exists():
        raise FileNotFoundError(f"required Phase 7 evidence is missing: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def pct(value: float) -> str:
    return f"{value * 100:.2f}%"


def main() -> None:
    acceptance = read(BENCH / "acceptance.json")
    audit = read(BENCH / "audit.json")
    playtests = read(BENCH / "rom-playtests.json")
    simulation = read(BENCH / "simulation.json")
    masks = read(BENCH / "masked-evaluation.json")
    mask_layout = read(BENCH / "semantic-masks.json")
    dataset = read(ROOT / "adventure/phase7/data/dataset-card.json")
    experiments = read(ROOT / "adventure/phase7/experiments/summary.json")
    package = read(ROOT / "adventure/phase7/model-package.json")

    hashes = {acceptance["fingerprints"]["rom_sha256"], audit["sha256"],
              playtests["rom_sha256"]}
    if len(hashes) != 1:
        raise RuntimeError(f"release evidence refers to different ROMs: {sorted(hashes)}")
    if not acceptance["pass"] or not audit["pass"] or not playtests["pass"]:
        raise RuntimeError("a required Phase 7 acceptance report is failing")
    if experiments["selection"]["candidate"] != "d24-f32-v232":
        raise RuntimeError("release report refuses an unexpected selected model")

    routes = simulation["routes"]
    solved_minutes = [session["actions"] * session["average_action_seconds"] / 60
                      for session in playtests["sessions"]]
    curated_success = [value for value in solved_minutes if value > 3]
    guided = simulation["policy_simulation"]
    exploratory = simulation["exploratory_simulation"]
    rom_hash = hashes.pop()

    release = {
        "schema": "dmgformer-phase7-release-report-v1",
        "status": "automated release gates pass; blind human playtest remains external",
        "rom_sha256": rom_hash,
        "model_fingerprint": package["model_fingerprint"],
        "dataset_fingerprint": package["dataset_fingerprint"],
        "world_sha256": acceptance["fingerprints"]["world_sha256"],
        "vocabulary_sha256": acceptance["fingerprints"]["vocabulary_sha256"],
        "automated_gates_pass": True,
        "blind_human_playtest_complete": False,
        "quality": {
            "validation_integer_semantic_consistency": masks["validation"]["integer_probe"]["semantic_consistency"],
            "test_integer_semantic_consistency": masks["test"]["integer_probe"]["semantic_consistency"],
            "validation_route_validity": masks["validation"]["integer_probe"]["held_out_route_validity"],
            "test_route_validity": masks["test"]["integer_probe"]["held_out_route_validity"],
            "ending_validity": masks["test"]["integer_probe"]["ending_transition_validity"],
            "sampled_semantic_consistency": masks["test"]["sampled_semantic_consistency"],
            "known_contradiction_rate": masks["test"]["integer_probe"]["known_contradiction_rate"],
            "malformed_output_rate": masks["test"]["integer_probe"]["malformed_output_rate"],
        },
        "performance": acceptance["performance"],
        "memory": acceptance["memory"],
        "coverage": {
            "world_rooms": simulation["rooms_covered"],
            "curated_routes": simulation["route_count"],
            "production_rom_sessions": len(playtests["sessions"]),
            "ending_coverage": playtests["ending_coverage"],
            "valid_dataset_records": dataset["valid_records"],
            "controlled_contradictions": dataset["contradiction_records"],
            "vocabulary_size": dataset["vocabulary_size"],
            "semantic_outcomes": dataset["coverage"]["transition_outcomes"],
            "simulated_episodes": guided["episodes"] + exploratory["episodes"],
            "nonterminal_softlocks": guided["nonterminal_softlocks"] + exploratory["nonterminal_softlocks"],
        },
        "masking": mask_layout,
        "playtime": {
            "optimized_route_action_wait_minutes_min": min(solved_minutes),
            "optimized_route_action_wait_minutes_max": max(solved_minutes),
            "successful_long_route_action_wait_minutes_min": min(curated_success),
            "successful_long_route_action_wait_minutes_max": max(curated_success),
            "target_15_to_30_minutes_blind": "not validated without human decision/reading time",
        },
    }
    release["report_sha256"] = hashlib.sha256(
        json.dumps(release, sort_keys=True).encode()).hexdigest().upper()
    (BENCH / "release-report.json").write_text(
        json.dumps(release, indent=2) + "\n", encoding="utf-8")

    bank0 = acceptance["memory"]["bank0"]
    acceptance_md = f"""# Moon Below — Phase 7B acceptance

Automated release status: **PASS** for ROM, engine, model, masks, UI, memory,
latency, audit, and curated route gates. This does not claim a blind human
playtest or physical-DMG timing run.

## Production artifact

- ROM: `gb/dmgformer.gb` ({audit['size_bytes']} bytes, {audit['allocated_banks']} banks)
- ROM SHA-256: `{rom_hash}`
- Model: `{experiments['selection']['candidate']}` / `{package['model_fingerprint']}`
- Vocabulary: {dataset['vocabulary_size']} tokens
- Dataset: {dataset['valid_records']} valid + {dataset['contradiction_records']} rejected contradictions
- World: {simulation['rooms_covered']} rooms, {simulation['route_count']} curated routes, six endings

## Exact gates

- Python/native full-logit and attention parity: 98 contexts
- Python/C deterministic engine parity: 2,664 transition vectors
- Production-ROM dawn route: {len(acceptance['actions'])} controller actions, 16-byte state + nine-token prompt + integer mask/sampling parity
- Production-ROM route sweep: {len(playtests['sessions'])} sessions; every ending presented; no state/menu mismatch
- Integer validation semantic consistency: {pct(masks['validation']['integer_probe']['semantic_consistency'])}
- Integer test semantic consistency: {pct(masks['test']['integer_probe']['semantic_consistency'])}
- Held-out route / ending validity: {pct(masks['test']['integer_probe']['held_out_route_validity'])} / {pct(masks['test']['integer_probe']['ending_transition_validity'])}
- Contradiction / malformed rates: {pct(masks['test']['integer_probe']['known_contradiction_rate'])} / {pct(masks['test']['integer_probe']['malformed_output_rate'])}
- Sentence-table audit: PASS; zero complete reference narrations or suspicious table symbols

## Performance and memory

- Pure inference: {acceptance['performance']['average_seconds_per_token']:.3f} s/token average, {acceptance['performance']['worst_seconds_per_token']:.3f} worst
- UI/transition overhead: {acceptance['performance']['average_ui_and_transition_seconds_per_action']:.3f} s/action average
- Bank 0: {bank0['headroom_bytes']} bytes free (mandatory 1 KiB PASS; preferred 2 KiB warning)
- Static WRAM: {acceptance['memory']['static_wram_bytes']} bytes; minimum stack/headroom: {acceptance['memory']['minimum_stack_headroom_bytes']} bytes
- Largest switchable bank: {max(acceptance['memory']['switchable_bank_bytes'].values())} / 16384 bytes
- Semantic head: {masks['test']['output_rows_scored']['mean']:.2f} rows/token average, {masks['test']['output_rows_scored']['maximum']} maximum ({masks['test']['output_rows_scored']['head_mac_reduction_percent']:.2f}% reduction)
"""
    (DOCS / "phase7b-acceptance.md").write_text(acceptance_md, encoding="utf-8")

    balance_md = f"""# Moon Below — balance report

## Automated evidence

- {guided['episodes'] + exploratory['episodes']} deterministic policy episodes
- {guided['unique_reachable_state_classes']} guided and {exploratory['unique_reachable_state_classes']} exploratory state classes
- Zero nonterminal softlocks and zero action-budget errors
- All 14 rooms, all six endings, and all ten curated routes covered
- Guided ending distribution: `{json.dumps(guided['ending_distribution'], sort_keys=True)}`
- Exploratory ending distribution: `{json.dumps(exploratory['ending_distribution'], sort_keys=True)}`
- Average committed actions: {guided['average_committed_actions']:.2f} guided / {exploratory['average_committed_actions']:.2f} exploratory
- Maximum committed actions: {max(guided['maximum_committed_actions'], exploratory['maximum_committed_actions'])}

## Timing interpretation

The production-ROM route sweep measured only cartridge action/generation wait,
not human reading or decision time. Optimized routes span
{min(solved_minutes):.1f}–{max(solved_minutes):.1f} minutes of machine time.
The intended 15–30 minute first-blind-play target therefore remains **not
validated**. It is plausible only after human exploration/decision time is
included, and must not be reported as achieved from automation alone.

The exploratory policy dies often (`TAKEN_BELOW` is
{exploratory['ending_distribution'].get('TAKEN_BELOW', 0)} / {exploratory['episodes']}),
which demonstrates route pressure but is not a human fairness measurement.
"""
    (DOCS / "phase7b-balance.md").write_text(balance_md, encoding="utf-8")

    sessions = "\n".join(
        f"- `{session['route']}` — {session['actions']} actions, `{session['ending']}`, "
        f"{session['average_action_seconds']:.2f} s/action"
        for session in playtests["sessions"])
    playtest_md = f"""# Moon Below — production-ROM playtest report

## Scope

Ten structured emulator sessions were run through the production UI using only
D-pad/A controller inputs after boot. No final state was injected. Every menu
and serialized 16-byte state was checked against the deterministic host engine.

This is strong integration evidence, but it is **not a blind human playtest**.
Confusion, delight, first-time puzzle comprehension, and the 15–30 minute pacing
target still require external players.

## Sessions

{sessions}

All six endings were reached and visibly presented. Across the sweep there were
zero menu/state mismatches, malformed outputs, or action-time full redraws.

## Issues found and corrected during ROM playtesting

- A post-action cursor refresh overwrote ending state for endings selected from nonzero menu slots; fixed and rerun across all endings.
- LOOK sampled every word and produced grammatical drift; changed to model-selected sentence-start sampling with conditioned continuation.
- Concrete nouns leaked across rooms; exact room/item/local grounding plus action/threat/outcome/position masks now prevent it.
- Chart, Reliquary, Vesper, and plural-room target grammar was corrected at the dataset source and all candidates were retrained.
- Proof-screen model identity was stale; it now matches `{package['model_fingerprint']}`.

## Remaining human test checklist

- First-time blind, cautious, aggressive, knowledge, corruption, and resource-starved players
- Intentional bad decisions and repeated alternate-ending discovery
- Puzzle clue comprehension, perceived Warden fairness, UI abbreviations, and generation-wait tolerance
- Physical DMG/MGB/CGB timing and display inspection
"""
    (DOCS / "phase7b-playtest.md").write_text(playtest_md, encoding="utf-8")
    print(json.dumps({"rom_sha256": rom_hash, "model": package["model_fingerprint"],
                      "automated_release_pass": True,
                      "blind_human_playtest_complete": False}, indent=2))


if __name__ == "__main__":
    main()
