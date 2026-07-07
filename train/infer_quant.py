"""Phase 2 CLI: run the quantized integer model in Python.

    python train/infer_quant.py "the cat"
    python train/infer_quant.py --steps 8 "the dog"
    python train/infer_quant.py --trace "the cat"

Uses train/model_quant.json (produced by quantize.py). This is the Python
reference that the native C binary must match token-for-token.
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import config as C
from quant_infer import QuantModel


def top_k(logits, itos, k=4):
    order = sorted(range(len(logits)), key=lambda i: logits[i], reverse=True)
    return [(itos[i], logits[i]) for i in order[:k]]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("prompt", nargs="*", default=["the", "cat"])
    ap.add_argument("--steps", type=int, default=6)
    ap.add_argument("--trace", action="store_true")
    args = ap.parse_args()

    with open(C.QUANT_PATH, "r", encoding="utf-8") as f:
        qm = QuantModel(json.load(f))
    ordered, stoi, itos = C.load_vocab()
    eos_id = stoi["<eos>"]

    prompt = " ".join(args.prompt)
    ids = C.encode(prompt, stoi)
    print(f"prompt: {prompt}")

    if args.trace:
        ctx = ids[-C.CTX:]
        tr = {}
        best, logits = qm.next_token(ctx, trace=tr)
        print("input token ids:", ctx)
        print("hidden after embeddings:", tr["embed"][-1])
        print("attention scores (last row):", tr["scores"][len(ctx) - 1][:len(ctx)])
        print("attention probs  (last row):", tr["probs"][len(ctx) - 1][:len(ctx)])
        print("hidden after block:", tr["hidden"][-1])
        print("logits:", logits)
        print("top-k:", top_k(logits, itos))
        print("next token:", itos[best])
        return

    out = qm.generate(ids, steps=args.steps, eos_id=eos_id)
    print("generated:", C.decode(out, itos))
    # top tokens for the final prediction from the prompt
    _, logits = qm.next_token(ids[-C.CTX:])
    disp = qm.display_scores(logits)
    print("top tokens:")
    order = sorted(range(len(disp)), key=lambda i: disp[i], reverse=True)
    for i in order[:4]:
        print(f"  {itos[i]:8s} {disp[i]}")


if __name__ == "__main__":
    main()
