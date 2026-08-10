#!/usr/bin/env python3
"""Generate state-conditioned narration data for the DMGFormer adventure.

The engine transition is deterministic. Narration has several valid phrasings
per transition, and train/validation are split by complete pre-action state so
wording variants of a state can never leak across the split.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path
import random

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "adventure" / "data"

ROOMS = ("cellar", "hall", "library", "garden", "tower", "kitchen", "crypt", "gate")
ACTIONS = ("look", "listen", "take_lamp", "take_key", "open_door",
           "go_north", "touch_rune", "wake_owl")


@dataclass(frozen=True)
class WorldState:
    room: str
    has_lamp: bool
    has_key: bool
    door_open: bool
    owl: str
    rune_lit: bool
    ending: str = "none"

    def signature(self) -> str:
        return "|".join(map(str, asdict(self).values()))


def encode_state(state: WorldState, action: str, outcome: str | None = None) -> list[str]:
    tokens = [
        f"<ROOM_{state.room.upper()}>",
        "<HAS_LAMP>" if state.has_lamp else "<NO_LAMP>",
        "<HAS_KEY>" if state.has_key else "<NO_KEY>",
        "<DOOR_OPEN>" if state.door_open else "<DOOR_CLOSED>",
        f"<OWL_{state.owl.upper()}>",
        "<RUNE_LIT>" if state.rune_lit else "<RUNE_DARK>",
        f"<ENDING_{state.ending.upper()}>",
        f"<ACTION_{action.upper()}>",
    ]
    if outcome is not None:
        # Keep the engine-known outcome last. Its embedding becomes the direct
        # decoder seed; attention is still used for state and later words.
        tokens.append(f"<OUTCOME_{outcome.upper()}>")
    else:
        tokens.append("<NARRATE>")
    return tokens


def transition(state: WorldState, action: str) -> tuple[WorldState, str]:
    values = asdict(state)
    outcome = action
    if state.ending != "none":
        return state, "ending"
    if action == "take_lamp":
        if state.room == "cellar" and not state.has_lamp:
            values["has_lamp"] = True; outcome = "lamp_taken"
        else: outcome = "lamp_missing" if not state.has_lamp else "lamp_owned"
    elif action == "take_key":
        if state.room == "library" and not state.has_key:
            values["has_key"] = True; outcome = "key_taken"
        else: outcome = "key_missing" if not state.has_key else "key_owned"
    elif action == "open_door":
        if state.door_open: outcome = "door_open"
        elif state.has_key:
            values["door_open"] = True; outcome = "door_unlocked"
        else: outcome = "door_locked"
    elif action == "go_north":
        if state.door_open:
            index = (ROOMS.index(state.room) + 1) % len(ROOMS)
            values["room"] = ROOMS[index]; outcome = "moved"
        else: outcome = "door_locked"
    elif action == "touch_rune":
        if state.has_lamp:
            values["rune_lit"] = True; outcome = "rune_lit"
            if state.room == "crypt" and state.owl == "awake":
                values["ending"] = "win"; outcome = "win"
            elif state.room == "crypt" and state.owl == "gone":
                values["ending"] = "loss"; outcome = "loss"
        else: outcome = "rune_dark"
    elif action == "wake_owl":
        if state.owl == "asleep":
            values["owl"] = "awake"; outcome = "owl_wakes"
        elif state.owl == "awake": outcome = "owl_awake"
        else: outcome = "owl_gone"
    elif action == "listen":
        outcome = f"listen_{state.owl}"
    elif action == "look":
        outcome = f"look_{state.room}"
    return WorldState(**values), outcome


PHRASES = {
    "lamp_taken": ("you lift the brass lamp .", "the brass lamp is yours .", "you take the warm lamp ."),
    "lamp_missing": ("no lamp waits here .", "the lamp is not here .", "you find no lamp ."),
    "lamp_owned": ("you already carry the lamp .", "the lamp is already yours ."),
    "key_taken": ("you take the silver key .", "the small silver key is yours ."),
    "key_missing": ("no key waits here .", "you find no silver key ."),
    "key_owned": ("you already carry the key .", "the silver key is already yours ."),
    "door_unlocked": ("the iron door swings open .", "the silver key opens the door ."),
    "door_locked": ("the iron door stays locked .", "the closed door will not move ."),
    "door_open": ("the iron door is already open .", "the open door waits ahead ."),
    "moved": ("you pass through the open door .", "you step into the next room ."),
    "rune_lit": ("blue fire wakes on the rune .", "the old rune shines blue ."),
    "rune_dark": ("the dark rune stays silent .", "without light the rune sleeps ."),
    "owl_wakes": ("the owl opens golden eyes .", "golden eyes open in the dark ."),
    "owl_awake": ("the waking owl watches you .", "golden eyes follow you ."),
    "owl_gone": ("only silent feathers remain .", "the owl is gone ."),
    "listen_asleep": ("a sleeping owl breathes nearby .", "soft wings stir in sleep ."),
    "listen_awake": ("the waking owl whispers softly .", "a low owl call answers ."),
    "listen_gone": ("the empty room is silent .", "only cold wind answers ."),
    "win": ("blue light opens the moon gate .", "the moon gate opens in blue fire ."),
    "loss": ("the crypt closes in endless dark .", "cold darkness seals the crypt ."),
    "ending": ("your adventure has reached its end .", "the old story is complete ."),
}


def narration(state: WorldState, new_state: WorldState, outcome: str) -> tuple[str, ...]:
    if outcome.startswith("look_"):
        room = state.room
        return (f"cold shadows fill the {room} .", f"the {room} waits in silence .",
                f"you study the quiet {room} .")
    return PHRASES[outcome]


def make_states(count: int = 96, seed: int = 31337) -> list[WorldState]:
    rng = random.Random(seed)
    states: dict[str, WorldState] = {}
    for room in ROOMS:
        state = WorldState(room, False, False, False, "asleep", False)
        states[state.signature()] = state
    while len(states) < count:
        state = WorldState(rng.choice(ROOMS), bool(rng.randrange(2)), bool(rng.randrange(2)),
                           bool(rng.randrange(2)), rng.choice(("asleep", "awake", "gone")),
                           bool(rng.randrange(2)), "none")
        states[state.signature()] = state
    return list(states.values())


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for state in make_states():
        digest = int(hashlib.sha256(state.signature().encode()).hexdigest()[:8], 16)
        split = "validation" if digest % 5 == 0 else "train"
        for action in ACTIONS:
            new_state, outcome = transition(state, action)
            variants = narration(state, new_state, outcome)
            for text in variants[:2]:
                rows.append({"split": split, "state_id": state.signature(),
                             "state": asdict(state), "action": action,
                             "prompt": encode_state(state, action, outcome),
                             "narration": text.split(), "outcome": outcome,
                             "next_state": asdict(new_state)})
    for split in ("train", "validation"):
        selected = [row for row in rows if row["split"] == split]
        path = OUT / f"{split}.jsonl"
        path.write_text("".join(json.dumps(row, separators=(",", ":")) + "\n"
                                for row in selected), encoding="utf-8")
        print(f"{split}: {len(selected)} examples, {len({r['state_id'] for r in selected})} states")
    vocab = ["<pad>", "<bos>", "<eos>"] + sorted({token for row in rows
        for token in row["prompt"] + row["narration"]})
    (OUT / "vocab.json").write_text(json.dumps({"tokens": vocab}, indent=2) + "\n",
                                     encoding="utf-8")
    (OUT / "dataset-card.json").write_text(json.dumps({
        "examples": len(rows), "states": len({r["state_id"] for r in rows}),
        "vocab": len(vocab), "split_unit": "complete pre-action state combination",
        "rooms": len(ROOMS), "objects": 6, "actions": len(ACTIONS),
        "creatures": 1, "endings": 2,
    }, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
