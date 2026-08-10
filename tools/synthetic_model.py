#!/usr/bin/env python3
"""Generate deterministic synthetic int8 transformer graphs for stress tests."""
from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import json
from pathlib import Path

from model_compiler import bank_heatmap, compile_model


@dataclass(frozen=True)
class SyntheticConfig:
    layers: int = 1
    dim: int = 16
    hidden: int = 32
    vocab: int = 20
    context: int = 8
    heads: int = 1
    quantization: str = "int8"
    seed: int = 1234


class Lcg:
    def __init__(self, seed: int): self.state = seed & 0xFFFFFFFF
    def next(self) -> int:
        self.state = (1664525 * self.state + 1013904223) & 0xFFFFFFFF
        return self.state
    def signed(self, magnitude=7) -> int:
        return int(self.next() % (2 * magnitude + 1)) - magnitude


def parameter_count(config: SyntheticConfig) -> int:
    embedding = (config.vocab + config.context) * config.dim
    per_layer = (4 * config.dim * config.dim +
                 2 * config.dim * config.hidden +
                 5 * config.dim + config.hidden)
    head = config.vocab * config.dim + config.vocab
    return embedding + config.layers * per_layer + head


def generate(config: SyntheticConfig) -> dict:
    if config.quantization != "int8":
        raise ValueError("Phase 2 intentionally supports int8 only")
    if config.layers < 1 or config.layers > 65535 or config.dim < 1 or config.hidden < 1:
        raise ValueError("layers, dim, and hidden must be positive")
    if config.dim > 65531 or config.hidden > 65531:
        raise ValueError("dim and hidden plus the packed bias must fit uint16")
    if config.vocab < 2 or config.vocab > 255 or config.context < 1 or config.context > 255:
        raise ValueError("vocab must be 2..255 and context must be 1..255")
    if config.dim % config.heads:
        raise ValueError("embedding dimension must be divisible by heads")
    rng = Lcg(config.seed)

    def matrix(rows, cols, magnitude=7):
        return [rng.signed(magnitude) for _ in range(rows * cols)]
    def embedding(rows, cols):
        return [[rng.signed(63) for _ in range(cols)] for _ in range(rows)]
    def linear(rows, cols, shift=7):
        return {"w": matrix(rows, cols), "b": [0] * rows,
                "fw": 7, "shift": shift}

    layers = []
    for _ in range(config.layers):
        layers.append({
            "wq": linear(config.dim, config.dim),
            "wk": linear(config.dim, config.dim),
            "wv": linear(config.dim, config.dim),
            "wo": linear(config.dim, config.dim),
            "w1": linear(config.hidden, config.dim),
            "w2": linear(config.dim, config.hidden),
        })
    lut = [max(0, 255 - i * 4) for i in range(64)]
    return {
        "synthetic": asdict(config),
        "dims": {"CTX": config.context, "DIM": config.dim,
                 "N_HEADS": config.heads, "FFN_DIM": config.hidden,
                 "VOCAB": config.vocab},
        "fracs": {"res": 9, "q": 9, "k": 9, "v": 9, "h": 9, "logits": 9},
        "emb": {"tok": embedding(config.vocab, config.dim),
                "pos": embedding(config.context, config.dim)},
        "layers": layers,
        "head": linear(config.vocab, config.dim),
        "attn": {"dshift": 12, "lut": lut, "lut_n": 64, "logit_shift": 7},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--layers", type=int, default=1)
    parser.add_argument("--dim", type=int, default=16)
    parser.add_argument("--hidden", type=int, default=32)
    parser.add_argument("--vocab", type=int, default=20)
    parser.add_argument("--context", type=int, default=8)
    parser.add_argument("--heads", type=int, default=1)
    parser.add_argument("--quantization", default="int8")
    parser.add_argument("--seed", type=int, default=1234)
    parser.add_argument("--strategy", choices=("sequential", "bank-aware"),
                        default="bank-aware")
    parser.add_argument("--output", type=Path, required=True,
                        help="output graph JSON")
    parser.add_argument("--compile-dir", type=Path)
    args = parser.parse_args()
    config = SyntheticConfig(args.layers, args.dim, args.hidden, args.vocab,
                             args.context, args.heads, args.quantization, args.seed)
    graph = generate(config)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(graph, separators=(",", ":")) + "\n",
                           encoding="utf-8")
    if args.compile_dir:
        compiled = compile_model(graph, args.strategy)
        args.compile_dir.mkdir(parents=True, exist_ok=True)
        (args.compile_dir / "model.bin").write_bytes(compiled.blob)
        (args.compile_dir / "manifest.json").write_text(
            json.dumps(compiled.manifest, indent=2) + "\n", encoding="utf-8")
        (args.compile_dir / "heatmap.txt").write_text(
            bank_heatmap(compiled.manifest), encoding="utf-8")
    print(f"parameters={parameter_count(config)}")


if __name__ == "__main__": main()
