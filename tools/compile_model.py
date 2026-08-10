#!/usr/bin/env python3
"""Compile a transformer graph JSON into optimized ROM and C artifacts."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "train"))
from export_c import (emit_gb_storage, emit_model_header, emit_model_metadata,
                      emit_native_storage)
from model_compiler import bank_heatmap, compile_model


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("graph", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--strategy", choices=("sequential", "bank-aware"),
                        default="bank-aware")
    args = parser.parse_args()
    graph = json.loads(args.graph.read_text(encoding="utf-8"))
    compiled = compile_model(graph, args.strategy)
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "model.bin").write_bytes(compiled.blob)
    (args.output / "manifest.json").write_text(
        json.dumps(compiled.manifest, indent=2) + "\n", encoding="utf-8")
    (args.output / "heatmap.txt").write_text(
        bank_heatmap(compiled.manifest), encoding="utf-8")
    dummy = [{"tokens": [0], "expected_next_token": 0}] * 3
    header = emit_model_header(graph, compiled)
    metadata = emit_model_metadata(graph, compiled, dummy)
    native = args.output / "c" / "native"
    gb = args.output / "c" / "gb"
    native.mkdir(parents=True, exist_ok=True)
    gb.mkdir(parents=True, exist_ok=True)
    for directory in (native, gb):
        (directory / "model_weights.h").write_text(header, encoding="utf-8")
        (directory / "model_weights.c").write_text(metadata, encoding="utf-8")
    (native / "model_storage.c").write_text(
        emit_native_storage(compiled.blob), encoding="utf-8")
    storage, banks = emit_gb_storage(compiled.blob)
    (gb / "model_storage.c").write_text(storage, encoding="utf-8")
    for filename, source in banks.items():
        (gb / filename).write_text(source, encoding="utf-8")
    print(json.dumps({key: compiled.manifest[key] for key in
                      ("strategy", "storage_bytes", "banks", "padding_bytes",
                       "fragmentation_percent", "crossing_percent")}, indent=2))


if __name__ == "__main__": main()
