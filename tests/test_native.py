"""Phase 7 test: native C binary vs Python quantized inference (bit-exact).

    python tests/test_native.py            # standalone script
    python -m pytest tests/test_native.py  # pytest

Builds the native binary, runs its self-test, and then compares the full
int16 logits vector and the last-row attention produced by C against the
Python integer reference for every prefix of sampled Moon Below validation
contexts. Any mismatch fails the test. Exit code != 0 on fail.
"""
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
NATIVE = os.path.join(ROOT, "native")
sys.path.insert(0, os.path.join(ROOT, "train"))

from quant_infer import QuantModel  # noqa: E402

IS_WIN = os.name == "nt"
EXE = os.path.join(NATIVE, "dmgformer.exe" if IS_WIN else "dmgformer")
MAKE = "mingw32-make" if IS_WIN else "make"

MODEL_PATH = os.path.join(ROOT, "adventure/phase7/experiments/d24-f32-v232/model_quant.json")
VOCAB_PATH = os.path.join(ROOT, "adventure/phase7/data/vocab.json")
VALIDATION_PATH = os.path.join(ROOT, "adventure/phase7/data/validation.jsonl")

CTX = 20
MAX_CONTEXTS = 48  # sampled contexts; every prefix of each is checked


def build():
    print("building native...")
    if shutil.which(MAKE):
        command = [MAKE]
    else:
        compiler = shutil.which("gcc") or shutil.which("clang")
        if not compiler:
            raise SystemExit("native build requires make, gcc, or clang")
        sources = ["main.c", "transformer.c", "fixedpoint.c", "multiply_table.c",
                   "weight_reader.c", "chunked_weight_reader.c", "model_weights.c",
                   "model_storage.c", "vocab.c"]
        command = [compiler, "-O2", "-Wall", "-Wextra", "-std=c99", "-o", EXE] + sources
    r = subprocess.run(command, cwd=NATIVE, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout)
        print(r.stderr)
        raise SystemExit("native build failed")


def run(args):
    return subprocess.run([EXE] + args, capture_output=True, text=True).stdout


def native_trace(prompt):
    out = run(["--trace", prompt])
    m = re.search(r"^logits:(.*)$", out, re.MULTILINE)
    a = re.search(r"^attention probs \(last row\):(.*)$", out, re.MULTILINE)
    if not m or not a:
        raise RuntimeError(f"no logits in trace for {prompt!r}:\n{out}")
    return ([int(x) for x in m.group(1).split()],
            [int(x) for x in a.group(1).split()])


def sampled_contexts():
    """List[list[str]] of Moon Below contexts (<= CTX tokens), deduplicated."""
    with open(VALIDATION_PATH, "r", encoding="utf-8") as f:
        rows = [json.loads(line) for line in f if line.strip()]
    contexts = []
    seen = set()
    stride = max(1, len(rows) // 24)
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


def main():
    build()

    # 1) native self-test
    st = run(["--selftest"])
    print(st.strip())
    if "SELFTEST PASSED" not in st:
        raise SystemExit("native selftest failed")

    # 2) bit-exact logits + attention comparison over every prefix
    with open(MODEL_PATH, "r", encoding="utf-8") as f:
        qm = QuantModel(json.load(f))
    vocab = json.load(open(VOCAB_PATH, encoding="utf-8"))["tokens"]
    stoi = {token: index for index, token in enumerate(vocab)}

    fails = 0
    n = 0
    for context in sampled_contexts():
        ids = [stoi[token] for token in context]
        for length in range(1, len(ids) + 1):
            prefix = ids[:length]
            prompt = " ".join(vocab[token] for token in prefix)
            trace = {}
            py = qm.forward(prefix, trace=trace)
            c, attention = native_trace(prompt)
            py_attention = trace["probs"][-1][:length]
            n += 1
            if c != py:
                fails += 1
                print(f"FAIL {prompt!r}\n  py={py}\n  c ={c}")
            if attention != py_attention:
                fails += 1
                print(f"ATTN FAIL {prompt!r}\n  py={py_attention}\n  c ={attention}")
    print(f"compared {n} prefixes, {fails} mismatch(es)")

    if fails:
        print("\ntest_native: FAILED")
        sys.exit(1)
    print("test_native: PASSED (native C == python quant, bit-exact)")


def test_native_bit_exact_parity():
    """pytest entry point: same checks as `python tests/test_native.py`."""
    main()


if __name__ == "__main__":
    main()
