#!/usr/bin/env python3
"""Evaluate deterministic constrained decoding strategies for Phase 5."""
from __future__ import annotations
import json
from pathlib import Path
import statistics
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "train"))
from quant_infer import QuantModel

SEEDS = (1, 2, 4, 7, 10, 13, 16, 19, 22, 25, 28, 31, 34, 37, 40, 43)
START = {"a", "blue", "cold", "golden", "no", "only", "the", "without", "you"}
COMMON = {"a", "the", "you"}
LEXICONS = {
    "look": {"cold", "shadows", "fill", "room", "waits", "silence", "in"},
    "listen": {"owl", "wings", "soft", "sleeping", "breathes", "nearby", "waking",
               "whispers", "call", "answers", "wind", "empty", "silent", "dark",
               "golden", "eyes", "in", "only"},
    "lamp": {"lamp", "brass", "lift", "take", "carry", "find", "waits", "already",
             "not", "yours", "no", "is", "here"},
    "key": {"key", "silver", "small", "take", "carry", "find", "waits", "already",
            "not", "yours", "no", "is", "here"},
    "door": {"iron", "door", "stays", "locked", "closed", "move", "open", "opens",
             "swings", "key", "ahead", "already", "not", "will", "is"},
    "moved": {"pass", "step", "next", "room", "door", "open", "into", "through"},
    "rune": {"dark", "rune", "stays", "silent", "light", "sleeps", "blue", "fire",
             "wakes", "old", "shines", "without", "on"},
    "owl": {"owl", "opens", "golden", "eyes", "waking", "watches", "follow", "gone",
            "feathers", "remain", "only"},
    "win": {"blue", "light", "moon", "gate", "opens", "fire", "in"},
    "loss": {"crypt", "closes", "cold", "darkness", "seals", "endless", "in"},
}


def category(outcome: str) -> str:
    if outcome.startswith("look_"): return "look"
    if outcome.startswith("listen_"): return "listen"
    if outcome.startswith("lamp_"): return "lamp"
    if outcome.startswith("key_"): return "key"
    if outcome.startswith("door_"): return "door"
    if outcome == "moved": return "moved"
    if outcome.startswith("rune_"): return "rune"
    if outcome.startswith("owl_"): return "owl"
    if outcome == "win": return "win"
    return "loss"


def room_word(row: dict) -> str:
    return row["next_state"]["room"]


def semantic_mask(row: dict, output: list[str], grammar: bool = True) -> set[str]:
    kind = category(row["outcome"])
    if not output:
        allowed = set(START)
    else:
        allowed = set(COMMON) | set(LEXICONS[kind])
        if kind == "look": allowed.add(room_word(row))
        if len(output) >= 3: allowed |= {"<eos>", "."}
        allowed -= set(output)
        if output[-1] != "the": allowed.add("the")
    if kind == "door" and row["outcome"] == "door_locked":
        allowed -= {"open", "opens", "swings"}
    if not row["next_state"]["has_key"]: allowed.discard("key")
    if row["outcome"] == "rune_dark": allowed -= {"blue", "fire", "shines", "wakes"}
    if kind == "look":
        allowed -= {name for name in ("cellar", "hall", "library", "garden", "tower",
                                      "kitchen", "crypt", "gate") if name != room_word(row)}
    if not grammar or kind != "look": return allowed
    if not output: return {"cold", "the"}
    if len(output) >= 5: return {"."}
    previous = output[-1]
    if previous == "cold": return {"shadows"}
    if previous == "the": return {"room", room_word(row)}
    if previous == "shadows": return {"fill"}
    if previous in {"room", room_word(row)} and len(output) == 2: return {"waits"}
    if previous == "fill": return {"the"}
    if previous == "waits": return {"in"}
    if previous == "in": return {"silence"}
    return {"."}


def prng(state: int) -> int:
    value = state or 1
    value ^= (value << 7) & 0xFFFF
    value ^= value >> 9
    value ^= (value << 8) & 0xFFFF
    return value & 0xFFFF


def sample(logits: list[int], allowed: set[str], stoi: dict[str, int], state: int,
           k: int, temperature: int) -> tuple[int, int, list[int]]:
    ids = sorted((stoi[token] for token in allowed), key=lambda token: (-logits[token], token))[:k]
    weights = ((16, 4, 1, 1, 1), (8, 4, 2, 1, 1), (5, 4, 3, 2, 1))[temperature]
    if len(ids) <= 1: return ids[0], state, ids
    state = prng(state); roll = state % sum(weights[:len(ids)])
    for index, weight in enumerate(weights[:len(ids)]):
        if roll < weight: return ids[index], state, ids
        roll -= weight
    return ids[0], state, ids


def generate(model: QuantModel, row: dict, vocab: list[str], stoi: dict[str, int],
             seed: int, strategy: str, grammar: bool = True) -> list[str]:
    context = [stoi[token] for token in row["prompt"]]
    output: list[str] = []; state = seed
    for _ in range(8):
        logits = model.forward(context)
        allowed = semantic_mask(row, output, grammar)
        if strategy == "greedy": k, temperature = 1, 1
        elif strategy == "alternation": k, temperature = (2 if not output else 1), 1
        else:
            parts = strategy.split("-"); k = int(parts[1][1:]); temperature = int(parts[2][1:])
            if category(row["outcome"]) != "look" and output: k = 1
        token, state, _ = sample(logits, allowed, stoi, state, k, temperature)
        word = vocab[token]; output.append(word); context.append(token)
        if word in {".", "<eos>"}: break
    return output


def valid(output: list[str]) -> bool:
    visible = [word for word in output if word != "<eos>"]
    return (4 <= len(visible) <= 8 and visible[-1] == "." and
            visible.count(".") == 1 and "<eos>" not in output[:-1] and
            len(visible[:-1]) == len(set(visible[:-1])))


def main() -> None:
    graph = json.loads((ROOT / "adventure/experiments/phase4-int6/model_quant.json").read_text())
    vocab = json.loads((ROOT / "adventure/vocab.json").read_text())["tokens"]
    stoi = {token: index for index, token in enumerate(vocab)}
    rows = [json.loads(line) for line in
            (ROOT / "adventure/data/train.jsonl").read_text().splitlines()]
    initial = next(row for row in rows if row["state_id"].startswith("cellar|False|False")
                   and row["action"] == "look")
    model = QuantModel(graph)
    strategies = ("greedy", "alternation", "top-k3-t1", "top-k4-t0",
                  "top-k4-t1", "top-k4-t2", "top-k5-t1")
    results = []
    for strategy in strategies:
        outputs = [generate(model, initial, vocab, stoi, seed, strategy) for seed in SEEDS]
        texts = [" ".join(words) for words in outputs]
        references = {" ".join(row["narration"]) for row in rows
                      if row["state_id"] == initial["state_id"] and row["action"] == "look"}
        results.append({"strategy": strategy, "seeds": list(SEEDS), "outputs": texts,
                        "unique_responses": len(set(texts)),
                        "valid_responses": sum(valid(words) for words in outputs),
                        "malformed_rate": 1 - sum(valid(words) for words in outputs) / len(outputs),
                        "known_reference_matches": sum(text in references for text in texts),
                        "average_length": statistics.mean(len(words) for words in outputs),
                        "first_token_diversity": len({words[0] for words in outputs}),
                        "beyond_first_diversity": len({tuple(words[1:]) for words in outputs}),
                        "reproducible": all(generate(model, initial, vocab, stoi, seed, strategy) == output
                                            for seed, output in zip(SEEDS, outputs))})
    challenge_ids = ("tower|False|False|False|asleep|False|none",
                     "crypt|False|False|False|asleep|False|none",
                     "tower|True|True|False|asleep|False|none")
    validation = [json.loads(line) for line in
                  (ROOT / "adventure/data/validation.jsonl").read_text().splitlines()]
    challenges = []
    for state_id in challenge_ids:
        row = next(row for row in validation if row["state_id"] == state_id and row["action"] == "look")
        outputs = [generate(model, row, vocab, stoi, seed, "top-k4-t1") for seed in (1, 2, 4, 7)]
        challenges.append({"state_id": state_id, "split": "validation-held-out",
                           "outputs": [" ".join(words) for words in outputs],
                           "valid": [valid(words) for words in outputs]})
    payload = {"schema": "dmgformer-phase5-sampling-v1", "fixed_seeds": list(SEEDS),
               "selected_strategy": "top-k4-t1", "strategies": results,
               "held_out_challenges": challenges}
    output = ROOT / "benchmarks/phase5"; output.mkdir(parents=True, exist_ok=True)
    (output / "sampling.json").write_text(json.dumps(payload, indent=2) + "\n")
    lines = ["# Phase 5 decoding evaluation", "",
             "| Strategy | Unique | Valid | Malformed | First-token | Beyond-first |",
             "|---|---:|---:|---:|---:|---:|"]
    for row in results:
        lines.append(f"| {row['strategy']} | {row['unique_responses']} | "
                     f"{row['valid_responses']}/{len(SEEDS)} | {row['malformed_rate']:.1%} | "
                     f"{row['first_token_diversity']} | {row['beyond_first_diversity']} |")
    lines += ["", "Selected: balanced seeded top-k=4 with the LOOK token-class grammar.", ""]
    (output / "sampling.md").write_text("\n".join(lines))
    print(json.dumps({"selected": next(row for row in results if row["strategy"] == "top-k4-t1"),
                      "challenges": challenges}, indent=2))


if __name__ == "__main__": main()
