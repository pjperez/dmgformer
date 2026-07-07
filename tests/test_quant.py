"""Phase 5 test: Python quantized inference vs golden vectors.

    python tests/test_quant.py

Checks that the integer model reproduces the golden next tokens and that the
built-in prompts still generate valid corpus sentences. Exit code != 0 on fail.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "train"))

import config as C
from quant_infer import QuantModel

GOLDEN = os.path.join(HERE, "golden_vectors.json")


def main():
    with open(C.QUANT_PATH, "r", encoding="utf-8") as f:
        qm = QuantModel(json.load(f))
    with open(GOLDEN, "r", encoding="utf-8") as f:
        golden = json.load(f)
    ordered, stoi, itos = C.load_vocab()

    fails = 0

    # 1) golden next-token + logits reproducibility
    for g in golden:
        best, logits = qm.next_token(g["tokens"])
        if best != g["expected_next_token"]:
            print(f"FAIL {g['prompt']!r}: next {itos[best]} != {g['expected_next_word']}")
            fails += 1
        elif logits != g["logits"]:
            print(f"FAIL {g['prompt']!r}: logits drifted from golden")
            fails += 1
        else:
            print(f"ok   {g['prompt']!r:12s} -> {g['expected_next_word']}")

    # 2) built-in prompts generate valid corpus sentences
    corpus = set(C.read_corpus())
    eos_id = stoi["<eos>"]
    for prompt in ["the cat", "the dog", "the bird", "the fish"]:
        ids = C.encode(prompt, stoi)
        out = qm.generate(ids, steps=6, eos_id=eos_id)
        toks = C.decode(out, itos).split()
        if "." in toks:
            toks = toks[: toks.index(".") + 1]
        sentence = " ".join(toks)
        if sentence in corpus:
            print(f"ok   {prompt!r:12s} => {sentence}")
        else:
            print(f"FAIL {prompt!r:12s} => {sentence} (not a corpus sentence)")
            fails += 1

    if fails:
        print(f"\ntest_quant: {fails} FAILURE(S)")
        sys.exit(1)
    print("\ntest_quant: PASSED")


if __name__ == "__main__":
    main()
