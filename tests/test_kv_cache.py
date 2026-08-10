"""Bit-exact incremental KV-cache validation against the Python reference.

    python tests/test_kv_cache.py            # standalone script
    python -m pytest tests/test_kv_cache.py  # pytest

Builds the native C binary with -DDMGFORMER_KV_CACHE and compares its
incremental cache push path (logits + last-row attention) against the
Python integer reference for every prefix of sampled Moon Below validation
contexts. A mismatch means the cached path diverges from the batch forward.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / "native"
sys.path.insert(0, str(ROOT / "train"))

from quant_infer import QuantModel  # noqa: E402

MODEL = ROOT / "adventure/phase7/experiments/d24-f32-v232/model_quant.json"
VOCAB = ROOT / "adventure/phase7/data/vocab.json"
VALIDATION = ROOT / "adventure/phase7/data/validation.jsonl"

CTX = 20
MAX_CONTEXTS = 32  # sampled contexts; every prefix of each is checked


def build(exe: Path) -> None:
    compiler = shutil.which("gcc") or shutil.which("clang")
    if not compiler:
        raise SystemExit("KV-cache test requires gcc or clang")
    sources = ["main.c", "transformer.c", "fixedpoint.c", "multiply_table.c",
               "weight_reader.c", "chunked_weight_reader.c", "model_weights.c",
               "model_storage.c", "vocab.c"]
    command = [compiler, "-O2", "-std=c99", "-DDMGFORMER_KV_CACHE",
               "-o", str(exe)] + sources
    built = subprocess.run(command, cwd=NATIVE, text=True, capture_output=True)
    if built.returncode:
        raise SystemExit(f"KV-cache build failed:\n{built.stdout}\n{built.stderr}")


def sampled_contexts() -> list[list[str]]:
    """List[list[str]] of Moon Below contexts (<= CTX tokens), deduplicated."""
    rows = [json.loads(line) for line in VALIDATION.read_text(encoding="utf-8").splitlines()]
    contexts: list[list[str]] = []
    seen: set[tuple[str, ...]] = set()
    stride = max(1, len(rows) // 16)
    for row in rows[::stride]:
        for visible in range(3):
            context = (row["prompt"] + row["narration"][:visible])[-CTX:]
            key = tuple(context)
            if key in seen:
                continue
            seen.add(key)
            contexts.append(context)
            if len(contexts) >= MAX_CONTEXTS:
                return contexts
    return contexts


def main() -> None:
    exe = NATIVE / ("dmgformer-kv.exe" if os.name == "nt" else "dmgformer-kv")
    build(exe)

    qm = QuantModel(json.loads(MODEL.read_text(encoding="utf-8")))
    vocab = json.loads(VOCAB.read_text(encoding="utf-8"))["tokens"]
    stoi = {token: index for index, token in enumerate(vocab)}

    failures = 0
    n = 0
    for context in sampled_contexts():
        ids = [stoi[token] for token in context]
        for length in range(1, len(ids) + 1):
            prefix = ids[:length]
            prompt = " ".join(vocab[token] for token in prefix)
            run = subprocess.run([str(exe), "--trace", prompt], cwd=NATIVE,
                                 text=True, capture_output=True)
            match = re.search(r"^logits:(.*)$", run.stdout, re.MULTILINE)
            attention_match = re.search(r"^attention probs \(last row\):(.*)$",
                                        run.stdout, re.MULTILINE)
            if not match or not attention_match:
                raise SystemExit(f"KV-cache trace failed for {prompt!r}:\n{run.stdout}\n{run.stderr}")
            native = [int(value) for value in match.group(1).split()]
            native_attention = [int(value) for value in attention_match.group(1).split()]
            trace = {}
            python = qm.forward(prefix, trace=trace)
            python_attention = trace["probs"][-1][:length]
            n += 1
            if native != python:
                failures += 1
                print(f"FAIL {prompt!r}\n  python={python}\n  cache ={native}")
            if native_attention != python_attention:
                failures += 1
                print(f"ATTN FAIL {prompt!r}\n  python={python_attention}\n  cache ={native_attention}")

    print(f"KV cache: {n} prefixes, {failures} mismatch(es)")
    if failures:
        raise SystemExit(1)
    try:
        exe.unlink()
    except OSError:
        pass


def test_kv_cache_bit_exact():
    """pytest entry point: same checks as `python tests/test_kv_cache.py`."""
    main()


if __name__ == "__main__":
    main()
