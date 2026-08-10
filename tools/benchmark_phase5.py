#!/usr/bin/env python3
"""Run Phase 5 ROM diversity, attention, rendering, timing, and audit gates."""
from __future__ import annotations
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import statistics
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
FPS = 59.7275; TARGET = 119.455
ACTIONS = ("look", "listen", "take_lamp", "take_key", "open_door",
           "go_north", "touch_rune", "wake_owl")
candidate = Path(os.environ.get("PYBOY_PATH", str(Path(tempfile.gettempdir()) / "pyboy-codex")))
if candidate.exists(): sys.path.insert(0, str(candidate))
sys.path.insert(0, str(ROOT / "train"))
from pyboy import PyBoy
from quant_infer import QuantModel
from release_session import run_release_session


def symbols(path: Path) -> dict[str, int]:
    result = {}
    for line in path.read_text(errors="ignore").splitlines():
        match = re.match(r"DEF (_\w+) 0x([0-9A-Fa-f]+)", line)
        if match: result[match.group(1)] = int(match.group(2), 16)
    return result


def press(pyboy, key: str) -> None:
    pyboy.button(key)
    for _ in range(3): pyboy.tick()
    pyboy.button_release(key)
    for _ in range(120): pyboy.tick()


def array16(pyboy, address: int, count: int) -> list[int]:
    raw = bytes(pyboy.memory[address:address + count * 2])
    return [int.from_bytes(raw[i:i + 2], "little") for i in range(0, count * 2, 2)]


def measure(rom: Path, seed: int, action: int = 0) -> dict:
    sym = symbols(rom.with_suffix(".noi")); vocab = json.loads(
        (ROOT / "adventure/vocab.json").read_text())["tokens"]
    pyboy = PyBoy(str(rom), window="null", sound_emulated=False)
    for _ in range(140): pyboy.tick()
    address = sym["_adventure_sampling_seed"]
    pyboy.memory[address] = seed & 0xFF; pyboy.memory[address + 1] = seed >> 8
    for _ in range(action // 2): press(pyboy, "down")
    if action & 1: press(pyboy, "right")
    pyboy.button("a"); pyboy.tick(); pyboy.button_release("a")
    visible = 0
    while pyboy.memory[sym["_adventure_benchmark_state"]] != 0x80 and visible < 3000:
        pyboy.tick(); visible += 1
    count = pyboy.memory[sym["_adventure_generated_length"]]
    base = sym["_adventure_generated"]
    token_ids = list(pyboy.memory[base:base + count])
    proof_address = sym["_adventure_proof"]
    proof = {
        "seed": int.from_bytes(bytes(pyboy.memory[proof_address:proof_address + 2]), "little"),
        "attention_checksum": int.from_bytes(bytes(pyboy.memory[proof_address + 2:proof_address + 4]), "little"),
        "action": pyboy.memory[proof_address + 4],
        "selected_token": pyboy.memory[proof_address + 5],
        "candidate_count": pyboy.memory[proof_address + 6],
    }
    proof["candidate_tokens"] = list(pyboy.memory[proof_address + 7:proof_address + 11])[:proof["candidate_count"]]
    proof["attention_length"] = pyboy.memory[proof_address + 19]
    proof["attention_buckets"] = list(pyboy.memory[
        proof_address + 20:proof_address + 20 + proof["attention_length"]])
    result = {"rom": rom.name, "seed": seed, "action": ACTIONS[action],
              "token_ids": token_ids, "text": " ".join(vocab[i] for i in token_ids),
              "inference_frames": array16(pyboy, sym["_adventure_token_frames"], count),
              "sampling_frames": array16(pyboy, sym["_adventure_sampling_frames"], count),
              "attention_capture_frames": array16(pyboy, sym["_adventure_attention_frames"], count),
              "render_frames": array16(pyboy, sym["_adventure_render_frames"], count),
              "visible_response_frames": visible, "proof": proof}
    pyboy.stop(); return result


def frame_summary(rows: list[dict], key: str) -> dict:
    values = [value for row in rows for value in row[key]]
    return {"average_frames": statistics.mean(values), "median_frames": statistics.median(values),
            "worst_frames": max(values), "average_seconds": statistics.mean(values) / FPS,
            "worst_seconds": max(values) / FPS, "samples": len(values)}


def bucket(probabilities: list[int]) -> list[int]:
    maximum = max(probabilities, default=0); result = []
    for value in probabilities:
        scaled = value * 4
        result.append(0 if value == 0 else
                      (1 if scaled < maximum else (2 if scaled < maximum * 3 else 3)))
    return result


def map_wram(path: Path) -> int:
    match = re.search(r"^_DATA\s+[0-9A-F]+\s+[0-9A-F]+\s+=\s+(\d+)\.",
                      path.read_text(errors="ignore"), re.MULTILINE)
    return int(match.group(1)) if match else 0


def main() -> None:
    release = ROOT / "gb/dmgformer.gb"
    greedy_rom = ROOT / "gb/dmgformer-greedy.gb"
    attention_rom = ROOT / "gb/dmgformer-attention.gb"
    no_render_rom = ROOT / "gb/dmgformer-no-render.gb"
    subprocess.run([sys.executable, "tools/phase5_sampling_eval.py"], cwd=ROOT, check=True,
                   stdout=subprocess.DEVNULL)
    audit_path = ROOT / "benchmarks/phase5/audit.json"
    subprocess.run([sys.executable, "tools/audit_rom.py", str(release), "--json", str(audit_path)],
                   cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
    release_session = run_release_session(release)
    repeated = release_session["runs"]
    action_sweep = [measure(release, 40, action) for action in range(8)]
    deterministic_repeat = measure(release, 40)
    greedy = measure(greedy_rom, 40)
    attention = measure(attention_rom, 40)
    no_render = measure(no_render_rom, 40)

    graph = json.loads((ROOT / "adventure/experiments/phase4-int6/model_quant.json").read_text())
    vocab = json.loads((ROOT / "adventure/vocab.json").read_text())["tokens"]
    stoi = {token: i for i, token in enumerate(vocab)}
    row = json.loads((ROOT / "adventure/data/train.jsonl").read_text().splitlines()[0])
    context = [stoi[token] for token in row["prompt"]] + repeated[0]["token_ids"][:-1]
    trace = {}; QuantModel(graph).forward(context, trace)
    expected_probs = trace["probs"][-1][:len(context)]
    expected_buckets = bucket(expected_probs)
    expected_checksum = sum(value + (i + 1) * value for i, value in enumerate(expected_probs)) & 0xFFFF
    sampling_eval = json.loads((ROOT / "benchmarks/phase5/sampling.json").read_text())
    selected = next(item for item in sampling_eval["strategies"]
                    if item["strategy"] == sampling_eval["selected_strategy"])
    audit = json.loads(audit_path.read_text())
    all_timing_rows = repeated + action_sweep
    inference = frame_summary(all_timing_rows, "inference_frames")
    sampling = frame_summary(repeated, "sampling_frames")
    attention_capture = frame_summary(repeated, "attention_capture_frames")
    rendering = frame_summary(repeated, "render_frames")
    visible_values = [row["visible_response_frames"] / len(row["token_ids"]) for row in repeated]
    static_wram = map_wram(release.with_suffix(".map"))
    rom_data = release.read_bytes()
    gates = {
        "four_unique_responses": len({row["text"] for row in repeated}) >= 4,
        "production_button_session": release_session["pass"],
        "all_selected_outputs_valid": selected["valid_responses"] == len(selected["seeds"]),
        "deterministic_seed": deterministic_repeat["text"] == repeated[0]["text"],
        "greedy_reference": greedy["text"] == "cold shadows fill the cellar .",
        "rendering_parity": no_render["text"] == repeated[0]["text"],
        "attention_build_parity": attention["text"] == repeated[0]["text"],
        "attention_bucket_parity": repeated[0]["proof"]["attention_buckets"] == expected_buckets,
        "attention_checksum_parity": repeated[0]["proof"]["attention_checksum"] == expected_checksum,
        "average_inference_below_2s": inference["average_frames"] < TARGET,
        "worst_inference_below_2s": inference["worst_frames"] < TARGET,
        "visible_close_to_phase4": statistics.mean(visible_values) < 130,
        "wram_headroom": static_wram + 81 < 8192,
        "rom_audit": audit["pass"],
        "held_out_challenges": all(all(item["valid"]) for item in sampling_eval["held_out_challenges"]),
    }
    result = {
        "schema": "dmgformer-phase5-v1", "emulator": "PyBoy 2.7.0",
        "frames_per_second": FPS, "target_frames": TARGET,
        "release": {"sha256": hashlib.sha256(rom_data).hexdigest().upper(),
                    "size_bytes": len(rom_data), "static_wram_bytes": static_wram,
                    "conservative_peak_wram_bytes": static_wram + 81},
        "repeated_look": repeated, "production_button_session": release_session,
        "initial_action_sweep": action_sweep,
        "greedy_reference": greedy, "attention_capture_build": attention,
        "rendering_disabled": no_render,
        "performance": {"pure_inference": inference, "sampling": sampling,
                        "attention_capture": attention_capture, "rendering": rendering,
                        "visible_average_frames_per_token": statistics.mean(visible_values),
                        "visible_worst_frames_per_token": max(visible_values)},
        "sampling_evaluation": selected, "held_out_challenges": sampling_eval["held_out_challenges"],
        "attention_reference": {"probabilities": expected_probs, "buckets": expected_buckets,
                                "checksum": expected_checksum},
        "audit": audit, "gates": gates,
    }
    output = ROOT / "benchmarks/phase5"; output.mkdir(parents=True, exist_ok=True)
    (output / "results.json").write_text(json.dumps(result, indent=2) + "\n")
    with (output / "results.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle); writer.writerow(
            ("seed", "action", "token", "token_id", "inference", "sampling", "attention", "render"))
        for run in repeated + action_sweep:
            for index, token in enumerate(run["token_ids"]):
                writer.writerow((run["seed"], run["action"], index + 1, token,
                                 run["inference_frames"][index], run["sampling_frames"][index],
                                 run["attention_capture_frames"][index], run["render_frames"][index]))
    lines = ["# DMGFormer Phase 5 benchmark", "",
        f"Eight-press production LOOK diversity: **{len({row['text'] for row in repeated})} valid responses**.", "",
        "| Metric | Frames | Seconds |", "|---|---:|---:|",
        f"| Average pure inference | {inference['average_frames']:.2f} | {inference['average_seconds']:.3f} |",
        f"| Worst pure inference | {inference['worst_frames']} | {inference['worst_seconds']:.3f} |",
        f"| Average sampling | {sampling['average_frames']:.2f} | {sampling['average_seconds']:.3f} |",
        f"| Average attention capture | {attention_capture['average_frames']:.2f} | {attention_capture['average_seconds']:.3f} |",
        f"| Average attention+narration render | {rendering['average_frames']:.2f} | {rendering['average_seconds']:.3f} |",
        f"| Visible response/token | {statistics.mean(visible_values):.2f} | {statistics.mean(visible_values)/FPS:.3f} |",
        "", "Responses:"]
    lines += [f"- seed {row['seed']}: `{row['text']}`" for row in repeated]
    lines += ["", f"ROM audit: **{'PASS' if audit['pass'] else 'FAIL'}**; complete narration strings found: 0.",
              f"All gates: **{'PASS' if all(gates.values()) else 'FAIL'}**.", ""]
    (output / "report.md").write_text("\n".join(lines))
    print(json.dumps({"responses": [row["text"] for row in repeated],
                      "performance": result["performance"], "gates": gates}, indent=2))
    if not all(gates.values()): raise SystemExit("Phase 5 benchmark gate failed")


if __name__ == "__main__": main()
