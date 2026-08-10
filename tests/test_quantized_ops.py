"""Golden fixed-point vectors against the portable C operator library."""
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def rshift_round(value: int, shift: int) -> int:
    return (value + (1 << (shift - 1))) >> shift


def clamp(value: int, low: int, high: int) -> int:
    return max(low, min(high, value))


def main() -> None:
    exe = ROOT / "tests/quantized_ops_harness.exe"
    compiler = shutil.which("gcc") or shutil.which("clang")
    if not compiler:
        raise SystemExit("quantized-operator test requires gcc or clang")
    subprocess.run([
        compiler, "-std=c99", "-Wall", "-Wextra", "-I", str(ROOT / "native"),
        str(ROOT / "tests/quantized_ops_harness.c"),
        str(ROOT / "native/quantized_ops.c"), str(ROOT / "native/fixedpoint.c"),
        "-o", str(exe),
    ], check=True)
    lines = subprocess.check_output([str(exe)], text=True).splitlines()
    requantized = [line.split() for line in lines if line.startswith("R ")]
    for _, raw, actual in requantized:
        expected = clamp(rshift_round(int(raw), 3), -32768, 32767)
        assert int(actual) == expected, (raw, actual, expected)
    indices = [line.split() for line in lines if line.startswith("L ")]
    assert [int(row[2]) for row in indices] == list(range(64))
    assert next(line for line in lines if line.startswith("E ")) == "E 0 63 63"
    assert next(line for line in lines if line.startswith("N ")) == "N -2 2"
    assert next(line for line in lines if line.startswith("S ")) == "S 32767 -32768"
    exe.unlink(missing_ok=True)
    print("test_quantized_ops: PASSED (Python/native C)")


if __name__ == "__main__":
    main()
