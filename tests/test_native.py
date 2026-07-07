"""Phase 5 test: native C binary vs Python quantized inference (bit-exact).

    python tests/test_native.py

Builds the native binary, runs its self-test, and then compares the full
int16 logits vector produced by C against the Python reference for every
corpus prefix. Any mismatch fails the test. Exit code != 0 on fail.
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
NATIVE = os.path.join(ROOT, "native")
sys.path.insert(0, os.path.join(ROOT, "train"))

import config as C
from quant_infer import QuantModel

IS_WIN = os.name == "nt"
EXE = os.path.join(NATIVE, "dmgformer.exe" if IS_WIN else "dmgformer")
MAKE = "mingw32-make" if IS_WIN else "make"


def build():
    print("building native...")
    r = subprocess.run([MAKE], cwd=NATIVE, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout)
        print(r.stderr)
        raise SystemExit("native build failed")


def run(args):
    return subprocess.run([EXE] + args, capture_output=True, text=True).stdout


def native_logits(prompt):
    out = run(["--trace", prompt])
    m = re.search(r"^logits:(.*)$", out, re.MULTILINE)
    if not m:
        raise RuntimeError(f"no logits in trace for {prompt!r}:\n{out}")
    return [int(x) for x in m.group(1).split()]


def corpus_prefixes(stoi):
    prefixes = []
    for ln in C.read_corpus():
        ids = [stoi[w] for w in ln.split()][: C.CTX]
        for t in range(1, len(ids) + 1):
            prefixes.append(ids[:t])
    return prefixes


def main():
    build()

    # 1) native self-test
    st = run(["--selftest"])
    print(st.strip())
    if "SELFTEST PASSED" not in st:
        raise SystemExit("native selftest failed")

    with open(C.QUANT_PATH, "r", encoding="utf-8") as f:
        qm = QuantModel(json.load(f))
    ordered, stoi, itos = C.load_vocab()

    # 2) bit-exact logits comparison over all corpus prefixes
    fails = 0
    n = 0
    for ids in corpus_prefixes(stoi):
        prompt = " ".join(ordered[i] for i in ids)
        _, py = qm.next_token(ids)
        c = native_logits(prompt)
        n += 1
        if c != py:
            fails += 1
            print(f"FAIL {prompt!r}\n  py={py}\n  c ={c}")
    print(f"compared {n} corpus prefixes, {fails} mismatch(es)")

    if fails:
        print("\ntest_native: FAILED")
        sys.exit(1)
    print("test_native: PASSED (native C == python quant, bit-exact)")


if __name__ == "__main__":
    main()
