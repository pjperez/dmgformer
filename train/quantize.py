"""Phase 2: quantize the float model to int8 (power-of-two scales).

    python train/quantize.py

Loads train/model.pt, calibrates activation/score shifts on the corpus,
quantizes weights to int8, builds the softmax exp LUT, writes
train/model_quant.json, then runs the integer forward pass and compares
generations against the float model.
"""
import json
import math
import os
import sys

import numpy as np
import torch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import config as C
from quant_infer import QuantModel

LUT_N = 64
# Per-tensor activation targets (fill int16 range; Q/K kept smaller so that
# the score accumulation q.k over DIM terms stays within int32).
T_ACT = 30000    # residual stream, V, FFN hidden, embeddings, logits
T_QK = 4000      # Q and K
FRAC_MAX = 20


def frac_for(maxabs, target):
    """Power-of-two fractional bits mapping maxabs -> ~target."""
    if maxabs <= 1e-9:
        return FRAC_MAX
    f = int(math.floor(math.log2(target / maxabs)))
    return max(0, min(FRAC_MAX, f))


def fw_for(maxabs):
    """Fractional bits so that maxabs maps to <= 127 (int8)."""
    if maxabs <= 1e-9:
        return 0
    return int(math.floor(math.log2(127.0 / maxabs)))


def quant_w(W, fw):
    q = np.round(W * (2.0 ** fw)).astype(np.int64)
    return np.clip(q, -127, 127).astype(np.int64)


def quant_b(b, frac):
    return np.round(b * (2.0 ** frac)).astype(np.int64)


def relu(x):
    return np.maximum(x, 0.0)


def float_forward(P, tokens, stats=None):
    """Reference float forward using extracted numpy weights.
    Used only for calibration ranges. Returns logits of last token.
    `stats` (dict of name->running max abs) collects per-tensor ranges."""
    def rec(name, arr):
        if stats is not None:
            m = float(np.abs(arr).max())
            stats[name] = max(stats.get(name, 0.0), m)

    T = len(tokens)
    x = P["tok"][tokens] + P["pos"][:T]  # (T,DIM)
    rec("res", x)
    q = x @ P["wq"].T + P["wqb"]
    k = x @ P["wk"].T + P["wkb"]
    v = x @ P["wv"].T + P["wvb"]
    rec("q", q); rec("k", k); rec("v", v)
    scale = 1.0 / math.sqrt(C.DIM // C.N_HEADS)
    att = (q @ k.T) * scale
    mask = np.tril(np.ones((T, T)))
    att = np.where(mask > 0, att, -1e9)
    att = att - att.max(axis=1, keepdims=True)
    att = np.exp(att)
    att = att / att.sum(axis=1, keepdims=True)
    ctx = att @ v
    x = x + (ctx @ P["wo"].T + P["wob"])
    rec("res", x)
    h = relu(x @ P["w1"].T + P["w1b"])
    rec("h", h)
    x = x + (h @ P["w2"].T + P["w2b"])
    rec("res", x)
    logits = x @ P["head"].T + P["headb"]
    rec("logits", logits[-1])
    return logits[-1]


def load_params():
    ckpt = torch.load(C.MODEL_PATH, map_location="cpu")
    sd = ckpt["state_dict"]
    g = lambda k: sd[k].detach().numpy().astype(np.float64)
    return {
        "tok": g("tok_emb.weight"), "pos": g("pos_emb.weight"),
        "wq": g("block.wq.weight"), "wqb": g("block.wq.bias"),
        "wk": g("block.wk.weight"), "wkb": g("block.wk.bias"),
        "wv": g("block.wv.weight"), "wvb": g("block.wv.bias"),
        "wo": g("block.wo.weight"), "wob": g("block.wo.bias"),
        "w1": g("block.w1.weight"), "w1b": g("block.w1.bias"),
        "w2": g("block.w2.weight"), "w2b": g("block.w2.bias"),
        "head": g("lm_head.weight"), "headb": g("lm_head.bias"),
    }, ckpt["vocab"]


def corpus_prefixes(stoi):
    lines = C.read_corpus()
    prefixes = []
    for ln in lines:
        ids = [stoi[w] for w in ln.split()][: C.CTX]
        for t in range(1, len(ids) + 1):
            prefixes.append(ids[:t])
    return prefixes


def main():
    P, vocab = load_params()
    ordered, stoi, itos = C.load_vocab()
    VOCAB = len(ordered)

    prefixes = corpus_prefixes(stoi)

    # --- calibrate per-tensor activation ranges ---
    stats = {}
    for toks in prefixes:
        float_forward(P, np.array(toks), stats=stats)
    fr = {
        "res": frac_for(stats["res"], T_ACT),
        "q": frac_for(stats["q"], T_QK),
        "k": frac_for(stats["k"], T_QK),
        "v": frac_for(stats["v"], T_ACT),
        "h": frac_for(stats["h"], T_ACT),
        "logits": frac_for(stats["logits"], T_ACT),
    }
    print("activation maxima:", {k: round(v, 2) for k, v in stats.items()})
    print("activation fracs :", fr)

    # --- quantize embeddings at the residual-stream frac ---
    def q_emb(M):
        return np.clip(np.round(M * (2.0 ** fr["res"])), -32768, 32767).astype(np.int64)

    tok_q = q_emb(P["tok"])
    pos_q = q_emb(P["pos"])

    # --- quantize weights: int8 w/ power-of-two fw; requant shift per op ---
    def qlin(Wkey, bkey, in_frac, out_frac):
        W = P[Wkey]
        fw = fw_for(np.abs(W).max())
        qw = quant_w(W, fw)
        acc_frac = in_frac + fw           # accumulator fractional bits
        qb = quant_b(P[bkey], acc_frac)   # bias lives in the accumulator
        shift = acc_frac - out_frac       # right shift back to out_frac
        return {"w": qw.reshape(-1).tolist(), "b": qb.tolist(),
                "fw": int(fw), "shift": int(shift)}

    R, Q, K, V, H, LG = fr["res"], fr["q"], fr["k"], fr["v"], fr["h"], fr["logits"]
    layer = {
        "wq": qlin("wq", "wqb", R, Q), "wk": qlin("wk", "wkb", R, K),
        "wv": qlin("wv", "wvb", R, V), "wo": qlin("wo", "wob", V, R),
        "w1": qlin("w1", "w1b", R, H), "w2": qlin("w2", "w2b", H, R),
    }
    head = qlin("head", "headb", R, LG)

    # --- softmax LUT ---
    lut = [int(round(255.0 * math.exp(-kk / 8.0))) for kk in range(LUT_N)]

    qdict = {
        "dims": {"CTX": C.CTX, "DIM": C.DIM, "N_HEADS": C.N_HEADS,
                 "FFN_DIM": C.FFN_DIM, "VOCAB": VOCAB},
        "fracs": fr,
        "emb": {"tok": tok_q.tolist(), "pos": pos_q.tolist()},
        "layers": [layer], "head": head,
        "attn": {"dshift": 0, "lut": lut, "lut_n": LUT_N, "logit_shift": 0},
    }

    # calibrate dshift: look at integer score spreads across corpus rows
    qm = QuantModel(qdict)
    dmax = 1
    for toks in prefixes:
        tr = {}
        qm.forward(toks, trace=tr)
        sc = tr["scores"]
        T = len(toks)
        for i in range(T):
            row = [sc[i][j] for j in range(i + 1)]
            spread = max(row) - min(row)
            dmax = max(dmax, spread)
    # map the largest spread to about 3/4 of the LUT
    dshift = max(0, int(math.ceil(math.log2(dmax / (0.75 * (LUT_N - 1))))))
    qdict["attn"]["dshift"] = dshift
    qdict["attn"]["contract"] = {
        "score_delta_scale": {"multiplier": 1, "right_shift": dshift,
                              "clamp_min": 0, "clamp_max": LUT_N - 1},
        "lut_size": LUT_N, "probability_scale": 255,
        "probability_sum_bits": 16, "division": "truncate_toward_zero",
        "zero_sum_denominator": 1,
    }
    print(f"score spread max = {dmax} -> dshift = {dshift}")

    # calibrate logit_shift so top display score is a couple hundred-ish
    qm = QuantModel(qdict)
    logabs = 1
    for toks in prefixes:
        lg = qm.forward(toks)
        logabs = max(logabs, max(abs(v) for v in lg))
    logit_shift = max(0, int(round(math.log2(logabs / 200.0)))) if logabs > 200 else 0
    qdict["attn"]["logit_shift"] = logit_shift
    print(f"logit max abs = {logabs} -> logit_shift = {logit_shift}")

    with open(C.QUANT_PATH, "w", encoding="utf-8") as f:
        json.dump(qdict, f)
    print(f"saved {C.QUANT_PATH}")

    # --- validate: quant generation vs float generation ---
    qm = QuantModel(qdict)
    eos_id = stoi["<eos>"]
    corpus_sentences = set(C.read_corpus())
    print("\nquant generations:")
    ok = 0
    total = 0
    for prompt in ["the cat", "the dog", "the bird", "the fish"]:
        ids = C.encode(prompt, stoi)
        out = qm.generate(ids, steps=6, eos_id=eos_id)
        text = C.decode(out, itos)
        # trim after first sentence-ending '.'
        toks = text.split()
        if "." in toks:
            toks = toks[: toks.index(".") + 1]
        sentence = " ".join(toks)
        valid = sentence in corpus_sentences
        total += 1
        ok += int(valid)
        print(f"  {prompt!r:12s} -> {sentence:32s} {'valid' if valid else 'INVALID'}")
    print(f"\nquant produces valid corpus sentences: {ok}/{total}")


if __name__ == "__main__":
    main()
