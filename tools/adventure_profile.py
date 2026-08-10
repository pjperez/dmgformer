#!/usr/bin/env python3
"""Profile the exact selected adventure graph and six-token LOOK response."""
from __future__ import annotations

import json
import argparse
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "train"), str(ROOT / "tools")]
from export_c import emit_model_header, emit_model_metadata, emit_native_storage
from model_compiler import compile_model
from quant_infer import QuantModel, clamp16


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=Path,
                        default=ROOT / "adventure/experiments/phase4-int6/model_quant.json")
    args = parser.parse_args()
    graph = json.loads(args.model.read_text())
    vocab = json.loads((ROOT / "adventure" / "vocab.json").read_text())["tokens"]
    stoi = {token: i for i, token in enumerate(vocab)}
    row = json.loads((ROOT / "adventure" / "data" / "train.jsonl").read_text().splitlines()[0])
    prompt = [stoi[token] for token in row["prompt"]]
    output = [stoi[token] for token in "the cellar waits in silence .".split()]
    model = QuantModel(graph); layer = graph["layers"][0]; dim = graph["dims"]["DIM"]
    projected = []
    for position, token in enumerate(prompt[:-1]):
        hidden = [clamp16(model.tok[token][d] + model.pos[position][d]) for d in range(dim)]
        key = model.linear(layer["wk"]["w"], layer["wk"]["b"], layer["wk"]["shift"], hidden, dim, dim)
        value = model.linear(layer["wv"]["w"], layer["wv"]["b"], layer["wv"]["shift"], hidden, dim, dim)
        projected.append((key, value))
    allowed_tokens = [
        ["a", "blue", "cold", "golden", "no", "only", "the", "without", "you"],
        ["a", "the", "you", "cold", "shadows", "fill", "room", "waits", "silence", "in", "cellar"],
        ["a", "the", "you", "cold", "shadows", "fill", "room", "waits", "silence", "in"],
        ["<eos>", ".", "a", "the", "you", "cold", "shadows", "fill", "room", "silence", "in", "cellar"],
        ["<eos>", ".", "a", "the", "you", "cold", "shadows", "fill", "room", "waits", "silence", "cellar"],
        ["<eos>", ".", "a", "the", "you", "cold", "shadows", "fill", "room", "waits", "in", "cellar"],
    ]
    masks = [[1 if token in set(words) else 0 for token in vocab] for words in allowed_tokens]
    build = ROOT / "benchmarks" / "adventure" / "profile-build"
    if build.exists(): shutil.rmtree(build)
    build.mkdir(parents=True)
    for name in ("transformer.c", "transformer.h", "fixedpoint.c", "fixedpoint.h",
                 "multiply_table.c", "multiply_table.h",
                 "model.h", "weight_reader.c", "weight_reader.h", "chunked_weight_reader.c",
                 "chunked_weight_reader.h", "profile.c", "profile.h"):
        shutil.copy2(ROOT / "native" / name, build / name)
    compiled = compile_model(graph, "bank-aware")
    golden = [{"tokens": prompt, "expected_next_token": output[0]}] * 3
    (build / "model_weights.h").write_text(emit_model_header(graph, compiled))
    (build / "model_weights.c").write_text(emit_model_metadata(graph, compiled, golden))
    (build / "model_storage.c").write_text(emit_native_storage(compiled.blob))
    lines = ['#include <stdio.h>', '#include "transformer.h"', '#include "profile.h"',
             f"static const int16_t keys[8][DIM] = {{"]
    lines += ["{" + ",".join(map(str, key)) + "}," for key, _ in projected]
    lines += ["};", "static const int16_t values[8][DIM] = {"]
    lines += ["{" + ",".join(map(str, value)) + "}," for _, value in projected]
    lines += ["};", f"static const uint8_t masks[6][VOCAB] = {{"]
    lines += ["{" + ",".join(map(str, mask)) + "}," for mask in masks]
    lines += ["};", "int main(void) { uint8_t i; tf_cache_reset();",
              "for(i=0;i<8;i++) tf_cache_seed_projected(keys[i],values[i]);",
              "for(i=0;i<6;i++){ profile_reset();",
              f"if(i==0) tf_cache_push_masked({prompt[-1]},masks[i]); else tf_cache_push_masked(((const uint8_t[]){{{','.join(map(str, output))}}})[i-1],masks[i]);",
              'printf("%u,%lu,%lu,%lu,%lu,%lu,%u\\n",i,(unsigned long)dmg_profile_data.cycles[PROFILE_TOTAL],(unsigned long)dmg_profile_data.weight_bytes,(unsigned long)dmg_profile_data.bank_switches,(unsigned long)dmg_profile_data.mac_operations,(unsigned long)(dmg_profile_data.cache_read_bytes+dmg_profile_data.cache_write_bytes),dmg_profile_data.peak_ram_bytes);}',
              "return 0;}"]
    (build / "main.c").write_text("\n".join(lines))
    compiler = shutil.which("clang") or shutil.which("gcc")
    command = [compiler, "-O2", "-std=c99", "-DDMGFORMER_PROFILE", "-DDMGFORMER_KV_CACHE",
               "-o", str(build / "profile.exe"), "main.c", "transformer.c", "fixedpoint.c", "multiply_table.c",
               "weight_reader.c", "chunked_weight_reader.c", "profile.c", "model_weights.c", "model_storage.c"]
    subprocess.run(command, cwd=build, check=True)
    result = subprocess.run([str(build / "profile.exe")], cwd=build, text=True,
                            capture_output=True, check=True)
    rows = []
    for line in result.stdout.splitlines():
        token, cycles, byte_count, switches, macs, cache_bytes, peak = map(int, line.split(","))
        rows.append({"token": token + 1, "estimated_cycles": cycles,
                     "streamed_bytes": byte_count, "bank_switches": switches,
                     "macs": macs, "cache_bytes_accessed": cache_bytes,
                     "profile_peak_ram_bytes": peak})
    payload = {"schema": "dmgformer-adventure-profile-v1", "tokens": rows,
               "prefix_projected_bytes": len(projected) * dim * 4}
    (ROOT / "benchmarks" / "adventure" / "profile.json").write_text(json.dumps(payload, indent=2) + "\n")
    print(json.dumps(payload, indent=2))


if __name__ == "__main__": main()
