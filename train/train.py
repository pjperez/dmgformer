"""Phase 1: train the floating-point tiny transformer.

    python train/train.py

Produces train/model.pt and train/vocab.json, then prints sample generations.
"""
import os
import sys

import torch
import torch.nn.functional as F

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import config as C
import float_model
from float_model import TinyTransformer

SEED = 1234
EPOCHS = 3000       # float warmup
QAT_EPOCHS = 3000   # quantization-aware fine-tuning
LR = 3e-3


def build_dataset(stoi):
    """Return list of (input_ids, target_ids) for next-token prediction."""
    lines = C.read_corpus()
    samples = []
    for ln in lines:
        ids = [stoi[w] for w in ln.split()]
        if len(ids) < 2:
            continue
        ids = ids[: C.CTX]
        x = ids[:-1]
        y = ids[1:]
        samples.append((x, y))
    return samples


def collate(samples, pad_id):
    maxlen = max(len(x) for x, _ in samples)
    X, Y = [], []
    for x, y in samples:
        px = x + [pad_id] * (maxlen - len(x))
        py = y + [-100] * (maxlen - len(y))  # -100 ignored by cross_entropy
        X.append(px)
        Y.append(py)
    return torch.tensor(X), torch.tensor(Y)


def main():
    torch.manual_seed(SEED)
    ordered, stoi, itos = C.build_vocab()
    C.save_vocab(ordered)
    print(f"vocab_size = {len(ordered)}")
    print("vocab:", ordered)

    samples = build_dataset(stoi)
    pad_id = stoi["<pad>"]
    X, Y = collate(samples, pad_id)

    model = TinyTransformer(len(ordered))
    opt = torch.optim.Adam(model.parameters(), lr=LR)

    model.train()
    total = EPOCHS + QAT_EPOCHS
    for epoch in range(1, total + 1):
        float_model.QAT["on"] = epoch > EPOCHS
        logits = model(X)  # (B,T,V)
        loss = F.cross_entropy(
            logits.reshape(-1, logits.size(-1)), Y.reshape(-1), ignore_index=-100
        )
        opt.zero_grad()
        loss.backward()
        opt.step()
        if epoch % 500 == 0 or epoch == 1 or epoch == EPOCHS + 1:
            tag = "qat" if float_model.QAT["on"] else "flt"
            print(f"epoch {epoch:5d} [{tag}]  loss {loss.item():.4f}")

    float_model.QAT["on"] = False

    torch.save({"state_dict": model.state_dict(), "vocab": ordered}, C.MODEL_PATH)
    print(f"saved {C.MODEL_PATH}")

    # sample generations
    model.eval()
    eos_id = stoi["<eos>"]
    for prompt in ["the cat", "the dog", "the bird", "the fish"]:
        ids = C.encode(prompt, stoi)
        idx = torch.tensor([ids])
        out = model.generate(idx, max_new_tokens=6, eos_id=eos_id)[0].tolist()
        print(f"  {prompt!r:14s} -> {C.decode(out, itos)}")


if __name__ == "__main__":
    main()
