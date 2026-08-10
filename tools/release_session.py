#!/usr/bin/env python3
"""Exercise repeated LOOK through the production ROM's real controller path.

Phase 7b1 semantics: the ROM boots to a title screen, plays four generated
prologue segments, then lands on the Moon Below action carousel.  The prologue
consumes PRNG samples, so the first action's decision seed is the seed carried
from the action screen, not the boot constant.  Repeated LOOK advances the
warden/threat clock (turn byte), which the gates below assert explicitly.
"""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import re
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
candidate = Path(os.environ.get("PYBOY_PATH", str(Path(tempfile.gettempdir()) / "pyboy-codex")))
if candidate.exists():
    sys.path.insert(0, str(candidate))
sys.path.insert(0, str(ROOT))
from pyboy import PyBoy  # noqa: E402
from adventure.phase7.engine import Action  # noqa: E402

UI_STATE_TITLE = 1
UI_STATE_INTRO_COMPLETE = 3
UI_STATE_ACTION_SELECT = 5
MOON_BYTE_TURN = 11

# The ROM's action carousel stores Action enum ints (LOOK = 0), not vocab ids.
LOOK_ACTION = int(Action.LOOK)

DEFAULT_ROM = ROOT / "gb" / "dmgformer.gb"


def symbols(path: Path) -> dict[str, int]:
    result: dict[str, int] = {}
    for line in path.read_text(errors="ignore").splitlines():
        match = re.match(r"DEF (_\w+) 0x([0-9A-Fa-f]+)", line)
        if match:
            result[match.group(1)] = int(match.group(2), 16)
    return result


def u16(pyboy: PyBoy, address: int) -> int:
    return int.from_bytes(bytes(pyboy.memory[address:address + 2]), "little")


def s16(pyboy: PyBoy, address: int) -> int:
    return int.from_bytes(bytes(pyboy.memory[address:address + 2]), "little", signed=True)


def array16(pyboy: PyBoy, address: int, count: int) -> list[int]:
    return [u16(pyboy, address + index * 2) for index in range(count)]


def press(pyboy: PyBoy, button: str, settle: int = 2) -> None:
    pyboy.button(button)
    for _ in range(3):
        pyboy.tick()
    pyboy.button_release(button)
    for _ in range(settle):
        pyboy.tick()


def navigate_to(pyboy: PyBoy, index: int) -> None:
    """Two-column action carousel: down moves +2, right/left toggles column."""
    for _ in range(index // 2):
        press(pyboy, "down")
    if index & 1:
        press(pyboy, "right")


def boot_to_action_select(pyboy: PyBoy, sym: dict[str, int]) -> None:
    """Navigate the title screen and the four generated prologue segments."""
    for _ in range(900):
        pyboy.tick()
        if pyboy.memory[sym["_ui_runtime"]] == UI_STATE_TITLE:
            break
    if pyboy.memory[sym["_ui_runtime"]] != UI_STATE_TITLE:
        pyboy.stop()
        raise RuntimeError("Moon Below did not reach the title screen")
    for _ in range(120):
        pyboy.tick()
    pyboy.button("start")
    for _ in range(3):
        pyboy.tick()
    pyboy.button_release("start")
    for intro_segment in range(4):
        for _ in range(7000):
            pyboy.tick()
            if pyboy.memory[sym["_ui_runtime"]] == UI_STATE_INTRO_COMPLETE:
                break
        if pyboy.memory[sym["_ui_runtime"]] != UI_STATE_INTRO_COMPLETE:
            pyboy.stop()
            raise RuntimeError(
                f"Moon Below introduction segment {intro_segment + 1} did not finish")
        for _ in range(120):
            pyboy.tick()
        press(pyboy, "a", settle=0)
    for _ in range(900):
        pyboy.tick()
        if pyboy.memory[sym["_ui_runtime"]] == UI_STATE_ACTION_SELECT:
            break
    if pyboy.memory[sym["_ui_runtime"]] != UI_STATE_ACTION_SELECT:
        pyboy.stop()
        raise RuntimeError("Moon Below did not reach the action screen")
    for _ in range(120):
        pyboy.tick()


def valid_narration(text: str, vocab: list[str]) -> bool:
    tokens = text.split()
    return (len(tokens) >= 3 and text.endswith(".") and
            all(token in vocab for token in tokens))


def run_release_session(rom: Path, repetitions: int = 8,
                        screenshots: bool = False) -> dict:
    noi = rom.with_suffix(".noi")
    if not noi.exists():
        raise FileNotFoundError(f"production interaction test needs linker symbols: {noi}")
    sym = symbols(noi)
    vocab = json.loads((ROOT / "adventure/phase7/data/vocab.json").read_text())["tokens"]
    pyboy = PyBoy(str(rom), window="null", sound_emulated=False)
    boot_to_action_select(pyboy, sym)
    state_address = sym["_adventure_state"]
    initial_state = list(pyboy.memory[state_address:state_address + 16])
    boot_sampling_seed = u16(pyboy, sym["_adventure_sampling_seed"])
    runs = []
    look_unavailable = False
    for repetition in range(repetitions):
        if repetition:
            # The ROM redraws the room and action carousel after a response.
            # Wait for that player-visible screen before the next physical-style
            # button press; do not inject input during redraw.
            for _ in range(120):
                pyboy.tick()
        count = pyboy.memory[sym["_ui_display_action_count"]]
        menu = list(pyboy.memory[sym["_ui_display_actions"]:
                                 sym["_ui_display_actions"] + count])
        if LOOK_ACTION not in menu:
            look_unavailable = True
            pyboy.stop()
            break
        navigate_to(pyboy, menu.index(LOOK_ACTION))
        previous_benchmark = pyboy.memory[sym["_adventure_benchmark_state"]]
        turn_before = pyboy.memory[state_address + MOON_BYTE_TURN]
        press(pyboy, "a", settle=1)
        elapsed = 0
        while (pyboy.memory[sym["_adventure_benchmark_state"]] == previous_benchmark and
               elapsed < 60):
            pyboy.tick(); elapsed += 1
        if pyboy.memory[sym["_adventure_benchmark_state"]] == previous_benchmark:
            pyboy.stop()
            raise RuntimeError(f"LOOK {repetition + 1} input was not accepted")
        while (pyboy.memory[sym["_adventure_benchmark_state"]] != 0x80 and
               elapsed < 3000):
            pyboy.tick(); elapsed += 1
        if elapsed >= 3000:
            pyboy.stop()
            raise RuntimeError(f"LOOK {repetition + 1} did not finish")
        length = pyboy.memory[sym["_adventure_generated_length"]]
        token_ids = list(pyboy.memory[sym["_adventure_generated"]:
                                      sym["_adventure_generated"] + length])
        candidates = []
        for token_index in range(length):
            count = pyboy.memory[sym["_adventure_trace_candidate_count"] + token_index]
            base = token_index * 4
            ids = list(pyboy.memory[sym["_adventure_trace_candidate_tokens"] + base:
                                    sym["_adventure_trace_candidate_tokens"] + base + count])
            scores = [s16(pyboy, sym["_adventure_trace_candidate_scores"] +
                          (base + index) * 2) for index in range(count)]
            selected = pyboy.memory[sym["_adventure_trace_selected"] + token_index]
            candidates.append({
                "position": token_index,
                "seed_before": u16(pyboy, sym["_adventure_trace_seed_before"] + token_index * 2),
                "seed_after": u16(pyboy, sym["_adventure_trace_seed_after"] + token_index * 2),
                "mask_count": pyboy.memory[sym["_adventure_trace_mask_count"] + token_index],
                "mask_hash": u16(pyboy, sym["_adventure_trace_mask_hash"] + token_index * 2),
                "candidate_ids": ids,
                "candidates": [vocab[token] for token in ids],
                "scores": scores,
                "selected_id": selected,
                "selected": vocab[selected],
            })
        text = " ".join(vocab[token] for token in token_ids)
        state_after = list(pyboy.memory[state_address:state_address + 16])
        turn_after = state_after[MOON_BYTE_TURN]
        proof_address = sym["_adventure_proof"]
        proof_count = pyboy.memory[proof_address + 6]
        proof_length = pyboy.memory[proof_address + 19]
        proof = {
            "seed": u16(pyboy, proof_address),
            "attention_checksum": u16(pyboy, proof_address + 2),
            "action": pyboy.memory[proof_address + 4],
            "selected_token": pyboy.memory[proof_address + 5],
            "candidate_count": proof_count,
            "candidate_tokens": list(pyboy.memory[proof_address + 7:
                                                    proof_address + 7 + proof_count]),
            "attention_length": proof_length,
            "attention_buckets": list(pyboy.memory[proof_address + 20:
                                                     proof_address + 20 + proof_length]),
        }
        runs.append({
            "rom": rom.name,
            "repetition": repetition + 1,
            "seed": u16(pyboy, sym["_adventure_last_seed"]),
            "action_seed": u16(pyboy, sym["_adventure_last_seed"]),
            "action": "look",
            "prng_state_after": u16(pyboy, sym["_adventure_sampling_seed"]),
            "token_ids": token_ids,
            "text": text,
            "stop_position": token_ids.index(3) + 1 if 3 in token_ids else None,
            "turn_before": turn_before,
            "turn_after": turn_after,
            "state_unchanged": state_after[:7] == initial_state[:7],
            "valid": valid_narration(text, vocab),
            "visible_frames": elapsed,
            "visible_response_frames": elapsed,
            "inference_frames": array16(pyboy, sym["_adventure_token_frames"], length),
            "sampling_frames": array16(pyboy, sym["_adventure_sampling_frames"], length),
            "attention_capture_frames": array16(pyboy, sym["_adventure_attention_frames"], length),
            "render_frames": array16(pyboy, sym["_adventure_render_frames"], length),
            "proof": proof,
            "decisions": candidates,
        })
    if screenshots and runs:
        output = ROOT / "benchmarks/phase51"
        output.mkdir(parents=True, exist_ok=True)
        for _ in range(240): pyboy.tick()
        pyboy.screen.image.save(output / "gameplay.png")
        press(pyboy, "start", settle=240)
        pyboy.screen.image.save(output / "inspection.png")
    pyboy.stop()
    longest = streak = 0
    previous = None
    for run in runs:
        streak = streak + 1 if run["text"] == previous else 1
        longest = max(longest, streak)
        previous = run["text"]
    gates = {
        "eight_real_button_presses": len(runs) == repetitions,
        "look_always_available": not look_unavailable,
        "two_or_more_distinct_outputs": len({run["text"] for run in runs}) >= 2,
        "all_outputs_valid": all(run["valid"] for run in runs),
        "turn_advances_each_look": all(
            run["turn_after"] == run["turn_before"] + 1 for run in runs),
        "boot_seed_carried_through_intro": bool(runs) and
            runs[0]["action_seed"] == boot_sampling_seed,
        "prng_state_carried_between_actions": all(
            runs[index]["action_seed"] == runs[index - 1]["prng_state_after"]
            for index in range(1, len(runs))),
        "persistent_seed_changes": all(run["action_seed"] != run["prng_state_after"]
                                       for run in runs),
        "all_decisions_traced": all(len(run["decisions"]) == len(run["token_ids"])
                                    for run in runs),
    }
    return {
        "schema": "dmgformer-phase7b1-release-session-v1",
        "rom": str(rom),
        "input": "eight repeated controller LOOK actions in one boot session",
        "memory_seed_injection": False,
        "boot_sampling_seed": boot_sampling_seed,
        "unique_outputs": len({run["text"] for run in runs}),
        "longest_identical_streak": longest,
        "runs": runs,
        "gates": gates,
        "pass": all(gates.values()),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rom", type=Path, default=DEFAULT_ROM)
    parser.add_argument("--output", type=Path,
                        default=ROOT / "benchmarks/phase51/release-session.json")
    parser.add_argument("--screenshots", action="store_true")
    args = parser.parse_args()
    result = run_release_session(args.rom, screenshots=args.screenshots)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"outputs": [run["text"] for run in result["runs"]],
                      "seeds": [run["action_seed"] for run in result["runs"]],
                      "gates": result["gates"]}, indent=2))
    if not result["pass"]:
        raise SystemExit("production ROM repeated-LOOK gate failed")


if __name__ == "__main__":
    main()
