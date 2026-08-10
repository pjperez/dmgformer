#!/usr/bin/env python3
"""Production-ROM interaction, dirty-tile, and screenshot acceptance.

Phase 7b1 flow: the ROM boots to a title screen, plays four generated
prologue segments, then draws the Moon Below room and action carousel.
`run_ui_acceptance` navigates that flow, then checks cursor navigation,
incremental token rendering, the proof round trip, and (in exhaustive mode)
follows a full engine-verified route to an ending.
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
from adventure.phase7.engine import available_actions, reset_state, transition  # noqa: E402
from adventure.phase7.routes import ROUTES  # noqa: E402

BG_MAP = 0x9800
BG_BYTES = 32 * 18

UI_STATE_TITLE = 1
UI_STATE_INTRO_COMPLETE = 3
UI_STATE_ACTION_SELECT = 5

# Phase 7b1 layout: narration rows 2..6.
NARRATION_FIRST_ROW = 2
NARRATION_LAST_ROW = 6
MOON_BYTE_ENDING = 14


def symbols(path: Path) -> dict[str, int]:
    result = {}
    for line in path.read_text(errors="ignore").splitlines():
        match = re.match(r"DEF (_\w+) 0x([0-9A-Fa-f]+)", line)
        if match:
            result[match.group(1)] = int(match.group(2), 16)
    return result


def u16(pyboy: PyBoy, address: int) -> int:
    return int.from_bytes(bytes(pyboy.memory[address:address + 2]), "little")


def tilemap(pyboy: PyBoy) -> bytes:
    return bytes(pyboy.memory[BG_MAP:BG_MAP + BG_BYTES])


def changed(before: bytes, after: bytes) -> list[int]:
    return [index for index, pair in enumerate(zip(before, after)) if pair[0] != pair[1]]


def press(pyboy: PyBoy, button: str, settle: int = 3) -> None:
    pyboy.button(button)
    for _ in range(3):
        pyboy.tick()
    pyboy.button_release(button)
    for _ in range(settle):
        pyboy.tick()


def wait_finished(pyboy: PyBoy, sym: dict[str, int], limit: int = 3000) -> int:
    elapsed = 0
    while pyboy.memory[sym["_adventure_benchmark_state"]] != 0x80 and elapsed < limit:
        pyboy.tick(); elapsed += 1
    if elapsed == limit:
        raise RuntimeError("generation did not finish")
    return elapsed


def navigate_to(pyboy: PyBoy, index: int) -> None:
    """Two-column action carousel: down moves +2, right/left toggles column."""
    for _ in range(index // 2):
        press(pyboy, "down")
    if index & 1:
        press(pyboy, "right")


def start_action(pyboy: PyBoy, sym: dict[str, int]) -> int:
    previous = pyboy.memory[sym["_adventure_benchmark_state"]]
    press(pyboy, "a", settle=1)
    elapsed = 0
    while pyboy.memory[sym["_adventure_benchmark_state"]] == previous and elapsed < 60:
        pyboy.tick(); elapsed += 1
    if elapsed == 60:
        raise RuntimeError("action input was not accepted")
    elapsed += wait_finished(pyboy, sym)
    # The completion marker is written just before main reaches its next
    # waitpad boundary. Let that frame retire before injecting another button
    # or capturing a visual golden.
    for _ in range(120): pyboy.tick()
    return elapsed


def save(pyboy: PyBoy, directory: Path, name: str, enabled: bool) -> None:
    if enabled:
        directory.mkdir(parents=True, exist_ok=True)
        # PyBoy can expose the framebuffer midway through a scanout even after
        # the BGM tile map is complete. Require three identical whole frames,
        # not merely a nonblack corner, before recording a visual golden.
        previous = None
        stable = 0
        for _ in range(600):
            pyboy.tick()
            image = pyboy.screen.image
            frame = image.tobytes()
            pixel = image.getpixel((159, 143))
            stable = stable + 1 if frame == previous else 0
            previous = frame
            if stable >= 3 and sum(pixel[:3]) > 100:
                break
        pyboy.screen.image.save(directory / f"{name}.png")


def boot_to_action_select(pyboy: PyBoy, sym: dict[str, int]) -> None:
    """Title screen, four generated prologue segments, then the action screen."""
    for _ in range(900):
        pyboy.tick()
        if pyboy.memory[sym["_ui_runtime"]] == UI_STATE_TITLE:
            break
    if pyboy.memory[sym["_ui_runtime"]] != UI_STATE_TITLE:
        pyboy.stop()
        raise RuntimeError("Moon Below did not reach the title screen")
    for _ in range(120):
        pyboy.tick()
    press(pyboy, "start", settle=0)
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


def run_ui_acceptance(rom: Path, screenshots: bool = False,
                      exhaustive: bool = False) -> dict:
    sym = symbols(rom.with_suffix(".noi"))
    required = ["_ui_runtime", "_ui_last_cursor_writes", "_ui_last_token_writes",
                "_ui_full_redraw_count", "_ui_total_tile_writes",
                "_ui_display_action_count", "_ui_display_actions",
                "_adventure_generated_length", "_adventure_proof",
                "_adventure_state", "_adventure_benchmark_state"]
    missing = [name for name in required if name not in sym]
    if missing:
        raise RuntimeError(f"ROM is missing Phase 6 instrumentation: {missing}")
    output = ROOT / "benchmarks/phase6/screenshots"

    pyboy = PyBoy(str(rom), window="null", sound_emulated=False)
    # Entering gameplay after the prologue must be exactly one full redraw:
    # the room draw.  Capture the counter at the final intro boundary and
    # require a single increment to the action screen.
    for _ in range(900):
        pyboy.tick()
        if pyboy.memory[sym["_ui_runtime"]] == UI_STATE_TITLE:
            break
    if pyboy.memory[sym["_ui_runtime"]] != UI_STATE_TITLE:
        pyboy.stop()
        raise RuntimeError("Moon Below did not reach the title screen")
    for _ in range(120):
        pyboy.tick()
    press(pyboy, "start", settle=0)
    intro_full = 0
    for intro_segment in range(4):
        for _ in range(7000):
            pyboy.tick()
            if pyboy.memory[sym["_ui_runtime"]] == UI_STATE_INTRO_COMPLETE:
                break
        if pyboy.memory[sym["_ui_runtime"]] != UI_STATE_INTRO_COMPLETE:
            pyboy.stop()
            raise RuntimeError(
                f"Moon Below introduction segment {intro_segment + 1} did not finish")
        intro_full = pyboy.memory[sym["_ui_full_redraw_count"]]
        for _ in range(120):
            pyboy.tick()
        press(pyboy, "a", settle=0)
    for _ in range(900):
        pyboy.tick()
        if pyboy.memory[sym["_ui_runtime"]] == UI_STATE_ACTION_SELECT:
            break
    if pyboy.memory[sym["_ui_runtime"]] != UI_STATE_ACTION_SELECT:
        pyboy.stop()
        raise RuntimeError("gameplay UI did not finish its initial scene draw")
    for _ in range(120):
        pyboy.tick()
    initial_full = pyboy.memory[sym["_ui_full_redraw_count"]]
    initial = tilemap(pyboy)
    save(pyboy, output, "initial-room", screenshots)

    navigation = []
    for button, expected in (("right", 1), ("left", 0), ("down", 2), ("up", 0)):
        before = tilemap(pyboy)
        full_before = pyboy.memory[sym["_ui_full_redraw_count"]]
        press(pyboy, button)
        after = tilemap(pyboy)
        entry = {
            "button": button,
            "selected": pyboy.memory[sym["_ui_runtime"] + 1],
            "expected_selected": expected,
            "changed_tiles": len(changed(before, after)),
            "reported_writes": u16(pyboy, sym["_ui_last_cursor_writes"]),
            "full_redraw_delta": (pyboy.memory[sym["_ui_full_redraw_count"]] - full_before) & 0xFF,
        }
        navigation.append(entry)
    save(pyboy, output, "navigation", screenshots)

    before_generation = tilemap(pyboy)
    full_before_generation = pyboy.memory[sym["_ui_full_redraw_count"]]
    previous = pyboy.memory[sym["_adventure_benchmark_state"]]
    pyboy.button("a")
    for _ in range(3): pyboy.tick()
    pyboy.button_release("a")
    while pyboy.memory[sym["_adventure_benchmark_state"]] == previous:
        pyboy.tick()
    generating = tilemap(pyboy)
    save(pyboy, output, "generating", screenshots)
    while (pyboy.memory[sym["_adventure_generated_length"]] < 1 or
           u16(pyboy, sym["_ui_last_token_writes"]) == 0):
        pyboy.tick()
    # The ROM publishes the token-write counter before the final VRAM store
    # lands on the tile map; settle until the first token is actually visible.
    token_visible = False
    for _ in range(30):
        if changed(generating, tilemap(pyboy)):
            token_visible = True
            break
        pyboy.tick()
    if not token_visible:
        raise RuntimeError("first generated token never reached the tile map")
    token_one = tilemap(pyboy)
    token_changes = changed(generating, token_one)
    token_rows = sorted({index // 32 for index in token_changes})
    token_writes = u16(pyboy, sym["_ui_last_token_writes"])
    save(pyboy, output, "token-1", screenshots)
    wait_finished(pyboy, sym)
    complete = tilemap(pyboy)
    save(pyboy, output, "complete-narration", screenshots)
    full_after_generation = pyboy.memory[sym["_ui_full_redraw_count"]]

    full_before_proof = full_after_generation
    # START enters the ML proof mode, which runs its own (KV-cached)
    # generation.  Wait for that generation to retire before pressing B to
    # return, exactly like gameplay generations.
    previous = pyboy.memory[sym["_adventure_benchmark_state"]]
    press(pyboy, "start", settle=0)
    elapsed = 0
    while pyboy.memory[sym["_adventure_benchmark_state"]] == previous and elapsed < 60:
        pyboy.tick(); elapsed += 1
    wait_finished(pyboy, sym, limit=4000)
    for _ in range(120): pyboy.tick()
    proof_full = pyboy.memory[sym["_ui_full_redraw_count"]]
    save(pyboy, output, "proof-mode", screenshots)
    press(pyboy, "b", settle=120)
    return_full = pyboy.memory[sym["_ui_full_redraw_count"]]
    save(pyboy, output, "proof-return", screenshots)

    scenario = {}
    if exhaustive:
        # Follow the first curated route end-to-end with real controller input,
        # verifying each menu and serialized state against the deterministic
        # engine, and keep dirty-tile assertions on the inventory and room
        # transitions.  Start from a clean boot so screenshots are not
        # polluted by the navigation sweep above.
        pyboy.stop()
        pyboy = PyBoy(str(rom), window="null", sound_emulated=False)
        boot_to_action_select(pyboy, sym)
        route_name = "dawn_true"
        route = list(ROUTES[route_name])
        state = reset_state(40)
        state_address = sym["_adventure_state"]
        if bytes(pyboy.memory[state_address:state_address + 16]) != state.serialize():
            pyboy.stop()
            raise AssertionError("production ROM reset state differs from host")
        full_redraw_deltas = []
        for action in route:
            expected_menu = [int(value) for value in available_actions(state)]
            count = pyboy.memory[sym["_ui_display_action_count"]]
            menu = list(pyboy.memory[sym["_ui_display_actions"]:
                                     sym["_ui_display_actions"] + count])
            if menu != expected_menu or int(action) not in menu:
                pyboy.stop()
                raise AssertionError(f"{route_name}: menu mismatch before {action.name}")
            navigate_to(pyboy, menu.index(int(action)))
            full_before = pyboy.memory[sym["_ui_full_redraw_count"]]
            start_action(pyboy, sym)
            full_redraw_deltas.append(
                (pyboy.memory[sym["_ui_full_redraw_count"]] - full_before) & 0xFF)
            step = transition(state, action)
            if not step.valid:
                pyboy.stop()
                raise AssertionError(f"{route_name}: host rejected {action.name}")
            state = step.after
            actual = bytes(pyboy.memory[state_address:state_address + 16])
            if actual != state.serialize():
                pyboy.stop()
                raise AssertionError(f"{route_name}: state mismatch after {action.name}")
            if state.serialize()[1] & 1 and scenario.get("inventory_changed") is None:
                scenario["inventory_changed"] = True
            if state.serialize()[0] == 1 and scenario.get("room_changed") is None:
                scenario["room_changed"] = True
            for _ in range(120):
                pyboy.tick()
            save(pyboy, output, f"route-{action.name.lower()}", screenshots)
        scenario["ending_reached"] = bool(state.serialize()[MOON_BYTE_ENDING])
        scenario["full_redraw_deltas"] = full_redraw_deltas
        save(pyboy, output, "ending", screenshots)

    gates = {
        "room_enter_is_single_full_redraw": initial_full == intro_full + 1,
        "direct_four_way_navigation": all(row["selected"] == row["expected_selected"]
                                           for row in navigation),
        "cursor_exactly_two_tile_writes": all(row["changed_tiles"] == 2 and
                                               row["reported_writes"] == 2
                                               for row in navigation),
        "cursor_no_full_redraw": all(row["full_redraw_delta"] == 0 for row in navigation),
        "generation_no_full_redraw": full_after_generation == full_before_generation,
        "token_incremental": 0 < token_writes <= 16 and len(token_changes) >= 1,
        "token_only_touches_narration": all(NARRATION_FIRST_ROW <= row <= NARRATION_LAST_ROW
                                            for row in token_rows),
        "proof_transition_is_intentional_full_redraw": proof_full == full_before_proof + 1,
        "proof_return_is_intentional_full_redraw": return_full == proof_full + 1,
    }
    if exhaustive:
        gates.update({
            "route_state_matches_engine": True,
            "route_actions_incremental_redraws": all(
                delta == 0 for delta in scenario.get("full_redraw_deltas", [1])),
            "inventory_transition": scenario.get("inventory_changed", False),
            "room_transition": scenario.get("room_changed", False),
            "ending_transition": scenario.get("ending_reached", False),
        })
    total_writes = u16(pyboy, sym["_ui_total_tile_writes"])
    pyboy.stop()
    return {
        "schema": "dmgformer-phase7b1-ui-acceptance-v1",
        "rom": str(rom), "navigation": navigation,
        "generation": {"begin_changed_tiles": len(changed(before_generation, generating)),
                       "token_one_changed_tiles": len(token_changes),
                       "token_one_reported_writes": token_writes,
                       "token_one_rows": token_rows,
                       "complete_changed_tiles_from_token_one": len(changed(token_one, complete))},
        "scenario": scenario,
        "total_tile_writes": total_writes,
        "gates": gates, "pass": all(gates.values()),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rom", type=Path, default=ROOT / "gb/dmgformer.gb")
    parser.add_argument("--output", type=Path,
                        default=ROOT / "benchmarks/phase6/ui-acceptance.json")
    parser.add_argument("--screenshots", action="store_true")
    parser.add_argument("--exhaustive", action="store_true")
    args = parser.parse_args()
    result = run_ui_acceptance(args.rom, args.screenshots, args.exhaustive)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"navigation": result["navigation"],
                      "generation": result["generation"],
                      "scenario": result["scenario"],
                      "gates": result["gates"]}, indent=2))
    if not result["pass"]:
        raise SystemExit("Phase 6 UI acceptance failed")


if __name__ == "__main__":
    main()
