#!/usr/bin/env python3
"""Exercise every curated Moon Below route through production-ROM controls.

These are structured emulator playtests, not a claim of blind human testing.
They deliberately use only controller input after boot and compare the ROM's
serialized state and menus with the authoritative deterministic engine.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
candidate = Path(os.environ.get("PYBOY_PATH", str(Path(tempfile.gettempdir()) / "pyboy-codex")))
if candidate.exists():
    sys.path.insert(0, str(candidate))
sys.path.insert(0, str(ROOT))
from pyboy import PyBoy  # noqa: E402
from adventure.phase7.engine import available_actions, reset_state, transition  # noqa: E402
from adventure.phase7.routes import ROUTES  # noqa: E402

FPS = 59.7275
UI_STATE_ACTION_SELECT = 2
UI_STATE_ENDING = 6


def symbols(path: Path) -> dict[str, int]:
    result = {}
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        if line.startswith("DEF _"):
            parts = line.split()
            if len(parts) >= 3:
                result[parts[1]] = int(parts[2], 16)
    return result


def press(pyboy: PyBoy, button: str, settle: int = 2) -> None:
    pyboy.button(button)
    for _ in range(3):
        pyboy.tick()
    pyboy.button_release(button)
    for _ in range(settle):
        pyboy.tick()


def navigate_to(pyboy: PyBoy, index: int) -> None:
    for _ in range(index // 2):
        press(pyboy, "down")
    if index & 1:
        press(pyboy, "right")


def boot(rom: Path, sym: dict[str, int]) -> PyBoy:
    pyboy = PyBoy(str(rom), window="null", sound_emulated=False)
    for _ in range(900):
        pyboy.tick()
        if pyboy.memory[sym["_ui_runtime"]] == UI_STATE_ACTION_SELECT:
            return pyboy
    pyboy.stop()
    raise RuntimeError("Moon Below did not reach the action screen")


def exercise(rom: Path, sym: dict[str, int], vocab: list[str],
             route_name: str, actions: tuple) -> dict:
    pyboy = boot(rom, sym)
    state = reset_state(40)
    state_addr = sym["_adventure_state"]
    if bytes(pyboy.memory[state_addr:state_addr + 16]) != state.serialize():
        pyboy.stop()
        raise AssertionError(f"{route_name}: reset-state mismatch")
    reports = []
    full_redraws = 0
    for action in actions:
        expected_menu = list(map(int, available_actions(state)))
        count = pyboy.memory[sym["_ui_display_action_count"]]
        menu = list(pyboy.memory[sym["_ui_display_actions"]:
                                 sym["_ui_display_actions"] + count])
        if menu != expected_menu or int(action) not in menu:
            pyboy.stop()
            raise AssertionError(f"{route_name}: menu mismatch before {action.name}")
        navigate_to(pyboy, menu.index(int(action)))
        step = transition(state, action)
        if not step.valid:
            pyboy.stop()
            raise AssertionError(f"{route_name}: host rejected {action.name}")
        benchmark_before = pyboy.memory[sym["_adventure_benchmark_state"]]
        redraw_before = pyboy.memory[sym["_ui_full_redraw_count"]]
        press(pyboy, "a", settle=0)
        elapsed = 0
        while (pyboy.memory[sym["_adventure_benchmark_state"]] == benchmark_before and
               elapsed < 120):
            pyboy.tick(); elapsed += 1
        while (pyboy.memory[sym["_adventure_benchmark_state"]] != 0x80 and
               elapsed < 4000):
            pyboy.tick(); elapsed += 1
        if elapsed >= 4000:
            pyboy.stop()
            raise RuntimeError(f"{route_name}: {action.name} did not finish")
        for _ in range(120):
            pyboy.tick()
        actual = bytes(pyboy.memory[state_addr:state_addr + 16])
        if actual != step.after.serialize():
            pyboy.stop()
            raise AssertionError(f"{route_name}: state mismatch after {action.name}")
        length = pyboy.memory[sym["_adventure_generated_length"]]
        tokens = list(pyboy.memory[sym["_adventure_generated"]:
                                   sym["_adventure_generated"] + length])
        malformed = not (4 <= length <= 10 and tokens[-1] == vocab.index("."))
        redraw_delta = ((pyboy.memory[sym["_ui_full_redraw_count"]] - redraw_before) & 0xFF)
        full_redraws += redraw_delta
        reports.append({
            "action": action.name,
            "outcome": step.after.last_outcome.name,
            "text": " ".join(vocab[token] for token in tokens),
            "token_count": length,
            "malformed": malformed,
            "elapsed_frames": elapsed,
            "full_redraw_delta": redraw_delta,
        })
        state = step.after
    ending_ui = pyboy.memory[sym["_ui_runtime"]]
    pyboy.stop()
    return {
        "route": route_name,
        "actions": len(actions),
        "ending": state.ending.name,
        "ending_screen": ending_ui == UI_STATE_ENDING,
        "full_redraws_during_actions": full_redraws,
        "malformed_outputs": sum(row["malformed"] for row in reports),
        "average_action_seconds": (
            sum(row["elapsed_frames"] for row in reports) / len(reports) / FPS),
        "narration": reports,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rom", type=Path, default=ROOT / "gb/dmgformer.gb")
    parser.add_argument("--output", type=Path,
                        default=ROOT / "benchmarks/phase7/rom-playtests.json")
    args = parser.parse_args()
    vocab = json.loads((ROOT / "adventure/phase7/data/vocab.json").read_text())["tokens"]
    sym = symbols(args.rom.with_suffix(".noi"))
    required = {"_ui_runtime", "_ui_display_action_count", "_ui_display_actions",
                "_ui_full_redraw_count", "_adventure_state",
                "_adventure_benchmark_state", "_adventure_generated_length",
                "_adventure_generated"}
    missing = sorted(required - sym.keys())
    if missing:
        raise RuntimeError(f"production ROM is missing playtest symbols: {missing}")
    sessions = []
    for index, (name, actions) in enumerate(ROUTES.items(), 1):
        print(f"[{index}/{len(ROUTES)}] {name}", flush=True)
        sessions.append(exercise(args.rom, sym, vocab, name, actions))
    endings = Counter(session["ending"] for session in sessions)
    report = {
        "schema": "dmgformer-phase7-production-rom-playtests-v1",
        "method": "structured emulator sessions using controller input only after boot",
        "blind_human_playtest": False,
        "memory_state_injection": False,
        "rom_sha256": hashlib.sha256(args.rom.read_bytes()).hexdigest().upper(),
        "sessions": sessions,
        "ending_coverage": dict(sorted(endings.items())),
        "gates": {
            "all_curated_routes_complete": len(sessions) == len(ROUTES),
            "all_six_endings_observed": len(endings) == 6,
            "all_endings_presented": all(session["ending_screen"] for session in sessions),
            "zero_state_or_menu_mismatches": True,
            "zero_malformed_outputs": all(not session["malformed_outputs"] for session in sessions),
            "zero_action_full_redraws": all(not session["full_redraws_during_actions"]
                                            for session in sessions),
        },
    }
    report["pass"] = all(report["gates"].values())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"ending_coverage": report["ending_coverage"],
                      "gates": report["gates"]}, indent=2))
    if not report["pass"]:
        raise SystemExit("structured production-ROM playtests failed")


if __name__ == "__main__":
    main()
