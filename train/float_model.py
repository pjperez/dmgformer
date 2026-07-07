"""Floating-point tiny decoder-only transformer (PyTorch).

Deliberately simple and structurally real:
  token embedding + position embedding
  -> 1 causal self-attention block (residual)
  -> feed-forward block (residual)
  -> LM head

No LayerNorm: it is omitted on purpose to keep the integer/Game Boy
forward pass tractable. Everything else (Q/K/V, causal mask, softmax,
FFN with ReLU, residuals) is a genuine transformer forward pass.
"""
import math
import torch
import torch.nn as nn
import torch.nn.functional as F

import config as C


def fake_quant_pow2(W):
    """Straight-through fake quantization to int8 with a power-of-two scale,
    matching exactly what quantize.py deploys. Gradients pass through (STE)."""
    m = W.detach().abs().max()
    if m < 1e-9:
        return W
    fw = math.floor(math.log2(127.0 / m.item()))
    scale = 2.0 ** (-fw)
    q = torch.clamp(torch.round(W / scale), -127, 127) * scale
    return W + (q - W).detach()


# Global toggle: when True, Linear layers fake-quantize their weights.
QAT = {"on": False}

# Activation fractional bits (power-of-two), matching quantize.py deployment.
# Used for straight-through activation fake-quant during QAT.
ACT_FRAC = {"res": 9, "q": 9, "k": 9, "v": 12, "h": 10}


def fake_quant_act(x, frac):
    """Straight-through fake quantization of an activation to an int16 grid."""
    if not QAT["on"]:
        return x
    scale = 2.0 ** (-frac)
    q = torch.clamp(torch.round(x / scale), -32768, 32767) * scale
    return x + (q - x).detach()


def qlinear(x, weight, bias):
    w = fake_quant_pow2(weight) if QAT["on"] else weight
    return F.linear(x, w, bias)


class Block(nn.Module):
    def __init__(self, dim, n_heads, ffn_dim):
        super().__init__()
        self.dim = dim
        self.n_heads = n_heads
        self.head_dim = dim // n_heads
        self.wq = nn.Linear(dim, dim, bias=True)
        self.wk = nn.Linear(dim, dim, bias=True)
        self.wv = nn.Linear(dim, dim, bias=True)
        self.wo = nn.Linear(dim, dim, bias=True)
        self.w1 = nn.Linear(dim, ffn_dim, bias=True)
        self.w2 = nn.Linear(ffn_dim, dim, bias=True)

    def forward(self, x):
        # x: (B, T, D)
        B, T, D = x.shape
        x = fake_quant_act(x, ACT_FRAC["res"])
        q = fake_quant_act(qlinear(x, self.wq.weight, self.wq.bias), ACT_FRAC["q"])
        k = fake_quant_act(qlinear(x, self.wk.weight, self.wk.bias), ACT_FRAC["k"])
        v = fake_quant_act(qlinear(x, self.wv.weight, self.wv.bias), ACT_FRAC["v"])
        # single head (n_heads == 1): treat whole dim as one head
        scale = 1.0 / math.sqrt(self.head_dim)
        att = torch.matmul(q, k.transpose(-2, -1)) * scale  # (B,T,T)
        mask = torch.tril(torch.ones(T, T, device=x.device)).bool()
        att = att.masked_fill(~mask, float("-inf"))
        att = F.softmax(att, dim=-1)
        ctx = torch.matmul(att, v)  # (B,T,D)
        x = x + qlinear(ctx, self.wo.weight, self.wo.bias)   # residual
        x = fake_quant_act(x, ACT_FRAC["res"])
        h = F.relu(qlinear(x, self.w1.weight, self.w1.bias))
        h = fake_quant_act(h, ACT_FRAC["h"])
        h = qlinear(h, self.w2.weight, self.w2.bias)
        x = x + h                   # residual
        x = fake_quant_act(x, ACT_FRAC["res"])
        return x


class TinyTransformer(nn.Module):
    def __init__(self, vocab_size):
        super().__init__()
        self.vocab_size = vocab_size
        self.tok_emb = nn.Embedding(vocab_size, C.DIM)
        self.pos_emb = nn.Embedding(C.CTX, C.DIM)
        self.block = Block(C.DIM, C.N_HEADS, C.FFN_DIM)
        self.lm_head = nn.Linear(C.DIM, vocab_size, bias=True)

    def forward(self, idx):
        # idx: (B, T)
        B, T = idx.shape
        pos = torch.arange(T, device=idx.device)
        x = self.tok_emb(idx) + self.pos_emb(pos)[None, :, :]
        x = self.block(x)
        logits = qlinear(x, self.lm_head.weight, self.lm_head.bias)
        return logits

    @torch.no_grad()
    def generate(self, idx, max_new_tokens, eos_id=None):
        for _ in range(max_new_tokens):
            idx_cond = idx[:, -C.CTX:]
            logits = self(idx_cond)
            next_id = torch.argmax(logits[:, -1, :], dim=-1, keepdim=True)
            idx = torch.cat([idx, next_id], dim=1)
            if eos_id is not None and next_id.item() == eos_id:
                break
        return idx
