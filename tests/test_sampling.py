"""Compile the production C sampler and compare it with the Python policy."""
from __future__ import annotations
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def python_select(logits, allowed, seed, k=4, temperature=1):
    ids = sorted((i for i, value in enumerate(allowed) if value),
                 key=lambda i: (-logits[i], i))[:k]
    weights = ((16, 4, 1, 1, 1), (8, 4, 2, 1, 1), (5, 4, 3, 2, 1))[temperature]
    if len(ids) == 1: return ids[0], seed, ids
    value = seed or 1
    value ^= (value << 7) & 0xFFFF; value ^= value >> 9
    value ^= (value << 8) & 0xFFFF; value &= 0xFFFF
    roll = value % sum(weights[:len(ids)])
    for index, weight in enumerate(weights[:len(ids)]):
        if roll < weight: return ids[index], value, ids
        roll -= weight
    return ids[0], value, ids


def main() -> None:
    compiler = shutil.which("gcc") or shutil.which("clang")
    if not compiler: raise SystemExit("sampling C parity requires gcc or clang")
    executable = ROOT / ("benchmarks/phase5/sampling-test.exe" if __import__("os").name == "nt"
                         else "benchmarks/phase5/sampling-test")
    executable.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([compiler, "-O2", "-Inative", "-o", str(executable),
                    "tests/sampling_harness.c", "native/sampling.c",
                    "native/generation_mask.c"], cwd=ROOT, check=True)
    lines = subprocess.run([str(executable)], cwd=ROOT, text=True, capture_output=True,
                           check=True).stdout.splitlines()
    sequence = [int(value) for value in lines[0].split()[1:]]
    assert sequence == [33153, 24609, 59801, 11787, 46494, 55715, 12071, 17913]
    logits_values = [10, 40, 30, 20, 0, -1]
    allowed_values = [1, 1, 1, 1, 0, 1]
    case_lines = [line for line in lines[1:] if line.startswith("case ")]
    for line in case_lines:
        parts = line.split(); seed_value, selected, actual_seed, count = map(int, parts[1:5])
        actual = [(int(item.split(":")[0]), int(item.split(":")[1])) for item in parts[5:]]
        expected, expected_seed, expected_top = python_select(
            logits_values, allowed_values, seed_value)
        assert selected == expected and actual_seed == expected_seed and count == len(expected_top)
        assert actual == [(i, logits_values[i]) for i in expected_top]
    expected_masks = {
        "start": [72, 136], "the": [69, 117], "cold": [120],
        "noun": [139], "shadows": [81], "fill": [136],
        "waits": [91], "in": [122], "complete": [3],
    }
    actual_masks = {parts[1]: [int(value) for value in parts[2:]]
                    for parts in (line.split() for line in lines)
                    if parts[0] == "mask"}
    assert actual_masks == expected_masks
    try: executable.unlink()
    except OSError: pass
    print("test_sampling: PASSED")


if __name__ == "__main__": main()
