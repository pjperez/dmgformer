"""Checks the storage-independent exporter and multi-bank layout."""
import importlib.util
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRAIN = os.path.join(ROOT, "train")
sys.path.insert(0, TRAIN)
PATH = os.path.join(TRAIN, "export_c.py")
SPEC = importlib.util.spec_from_file_location("export_c", PATH)
EXPORT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(EXPORT)


def main():
    with open(os.path.join(TRAIN, "model_quant.json"), encoding="utf-8") as handle:
        model = json.load(handle)
    blob, tensors, parameters = EXPORT.build_model_image(model)
    assert len(blob) == 4032
    assert parameters == 2948
    assert tensors["layer0.wq"][0] > tensors["embedding.position"][0]

    synthetic = bytes(range(256)) * 65  # crosses one 16 KiB boundary
    storage, sources = EXPORT.emit_gb_storage(synthetic)
    assert sorted(sources) == ["model_bank_002.c", "model_bank_003.c"]
    assert "#pragma bank 2" in sources["model_bank_002.c"]
    assert "#pragma bank 3" in sources["model_bank_003.c"]
    assert "{ model_blob_bank_003, 3 }" in storage

    with open(os.path.join(ROOT, "native", "model_weights.c"), encoding="utf-8") as handle:
        metadata_source = handle.read()
    assert "const ModelMetadata model_metadata" in metadata_source
    assert "wq_w" not in metadata_source
    print("test_export: PASSED")


if __name__ == "__main__":
    main()
