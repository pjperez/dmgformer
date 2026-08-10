#!/usr/bin/env python3
"""Fine-tune the selected adventure model with narrow internal projections."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import random

import torch
import torch.nn.functional as F
from torch.utils.data import DataLoader, TensorDataset

from train_adventure import (AdventureModel, CTX, DATA, ROOT, SEED, evaluate,
                             quantize, read_rows, tensors)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--epochs", type=int, default=20)
    parser.add_argument("--lr", type=float, default=5e-4)
    parser.add_argument("--bits", type=int, choices=(4, 5, 6), default=4)
    args = parser.parse_args()
    torch.manual_seed(SEED + 404); random.seed(SEED + 404)
    vocab = json.loads((DATA / "vocab.json").read_text(encoding="utf-8"))["tokens"]
    stoi = {token: i for i, token in enumerate(vocab)}
    train_rows, validation_rows = read_rows("train"), read_rows("validation")
    x, y = tensors(train_rows, stoi)
    model = AdventureModel(len(vocab), 24, 32)
    state_path = ROOT / "adventure" / "experiments" / "d24-f32" / "model.pt"
    model.load_state_dict(torch.load(state_path, map_location="cpu", weights_only=True))
    model.block.weight_bits = args.bits
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-4)
    loader = DataLoader(TensorDataset(x, y), batch_size=128, shuffle=True,
                        generator=torch.Generator().manual_seed(SEED + 404))
    model.train()
    for epoch in range(args.epochs):
        total = 0.0
        for xb, yb in loader:
            logits = model(xb, qat=True)
            loss = F.cross_entropy(logits.reshape(-1, len(vocab)), yb.reshape(-1),
                                   ignore_index=-100)
            optimizer.zero_grad(); loss.backward(); optimizer.step()
            total += float(loss.detach())
        print(json.dumps({"epoch": epoch + 1, "loss": total / len(loader)}), flush=True)
    model.eval()
    calibration = []
    for row in train_rows[:192] + validation_rows[:64]:
        ids = [stoi[token] for token in row["prompt"] + row["narration"]]
        calibration.append(ids[:CTX])
    graph = quantize(model, 24, 32, calibration, len(vocab),
                     block_weight_bits=args.bits)
    metrics = evaluate(graph, validation_rows, stoi, vocab)
    metrics.update({"internal_weight_bits": args.bits, "head_weight_bits": 8,
                    "epochs": args.epochs, "learning_rate": args.lr})
    output = ROOT / "adventure" / "experiments" / f"phase4-int{args.bits}"
    output.mkdir(parents=True, exist_ok=True)
    torch.save(model.state_dict(), output / "model.pt")
    (output / "model_quant.json").write_text(json.dumps(graph) + "\n", encoding="utf-8")
    (output / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n",
                                          encoding="utf-8")
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
