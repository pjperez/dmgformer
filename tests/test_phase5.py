"""Phase 5 sampling, grammar, prefix-attention, and display-bucket gates."""
from __future__ import annotations
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "train"), str(ROOT / "tools")]
from quant_infer import QuantModel, clamp16, rshift_round
from phase5_sampling_eval import prng


def buckets(probabilities: list[int]) -> list[int]:
    maximum = max(probabilities, default=0)
    result = []
    for value in probabilities:
        scaled = value * 4
        result.append(0 if value == 0 else
                      (1 if scaled < maximum else
                       (2 if scaled < maximum * 3 else 3)))
    return result


def main() -> None:
    sampling = json.loads((ROOT / "benchmarks/phase5/sampling.json").read_text())
    selected = next(row for row in sampling["strategies"]
                    if row["strategy"] == sampling["selected_strategy"])
    assert selected["unique_responses"] >= 4
    assert selected["valid_responses"] == len(selected["seeds"])
    assert selected["malformed_rate"] == 0
    assert selected["reproducible"]
    assert all(all(challenge["valid"]) for challenge in sampling["held_out_challenges"])

    state = 1; sequence = []
    for _ in range(8): state = prng(state); sequence.append(state)
    assert sequence == [33153, 24609, 59801, 11787, 46494, 55715, 12071, 17913]
    assert buckets([0, 1, 63, 128, 255]) == [0, 1, 1, 2, 3]

    graph = json.loads((ROOT / "adventure/experiments/phase4-int6/model_quant.json").read_text())
    vocab = json.loads((ROOT / "adventure/vocab.json").read_text())["tokens"]
    stoi = {token: index for index, token in enumerate(vocab)}
    row = json.loads((ROOT / "adventure/data/train.jsonl").read_text().splitlines()[0])
    tokens = [stoi[token] for token in row["prompt"]]
    model = QuantModel(graph); trace = {}; model.forward(tokens, trace)
    full_attention = trace["probs"][-1][:len(tokens)]

    layer = graph["layers"][0]; dim = graph["dims"]["DIM"]
    keys = []
    for position, token in enumerate(tokens):
        hidden = [clamp16(model.tok[token][d] + model.pos[position][d]) for d in range(dim)]
        keys.append(model.linear(layer["wk"]["w"], layer["wk"]["b"],
                                 layer["wk"]["shift"], hidden, dim, dim))
    position = len(tokens) - 1; token = tokens[-1]
    hidden = [clamp16(model.tok[token][d] + model.pos[position][d]) for d in range(dim)]
    query = model.linear(layer["wq"]["w"], layer["wq"]["b"],
                         layer["wq"]["shift"], hidden, dim, dim)
    scores = [sum(query[d] * key[d] for d in range(dim)) for key in keys]
    maximum = max(scores); seeded_attention = []
    for score in scores:
        index = max(0, min(graph["attn"]["lut_n"] - 1,
                           rshift_round(maximum - score, graph["attn"]["dshift"])))
        seeded_attention.append(graph["attn"]["lut"][index])
    assert seeded_attention == full_attention
    assert len(buckets(full_attention)) == len(tokens)
    print("test_phase5: PASSED")


if __name__ == "__main__": main()
