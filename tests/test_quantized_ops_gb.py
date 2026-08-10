"""Read fixed-point golden vectors from the LR35902 verification ROM."""
from pathlib import Path
import os
import re
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
candidate = Path(os.environ.get("PYBOY_PATH", str(Path(tempfile.gettempdir()) / "pyboy-codex")))
if candidate.exists(): sys.path.insert(0, str(candidate))
from pyboy import PyBoy


def symbols(path: Path) -> dict[str, int]:
    result = {}
    for line in path.read_text(errors="ignore").splitlines():
        match = re.match(r"DEF (_\w+) 0x([0-9A-Fa-f]+)", line)
        if match: result[match.group(1)] = int(match.group(2), 16)
    return result


def signed16(pyboy: PyBoy, address: int) -> int:
    return int.from_bytes(bytes(pyboy.memory[address:address + 2]), "little", signed=True)


def main() -> None:
    rom = ROOT / "gb/dmgformer-quantized-ops-verify.gb"
    noi = rom.with_suffix(".noi")
    if not rom.exists() or not noi.exists():
        print("test_quantized_ops_gb: SKIPPED (no gb/dmgformer-quantized-ops-verify "
              "ROM/symbols; build it first: mingw32-make gb-quantized-ops-verify)")
        return
    sym = symbols(noi)
    pyboy = PyBoy(str(rom), window="null", sound_emulated=False)
    for _ in range(300):
        pyboy.tick()
        if pyboy.memory[sym["_quantized_verify_state"]] == 0x80: break
    assert pyboy.memory[sym["_quantized_verify_state"]] == 0x80
    base = sym["_quantized_verify_indices"]
    assert list(pyboy.memory[base:base + 64]) == list(range(64))
    base = sym["_quantized_verify_edges"]
    assert list(pyboy.memory[base:base + 3]) == [0, 63, 63]
    base = sym["_quantized_verify_normalized"]
    assert [signed16(pyboy, base), signed16(pyboy, base + 2)] == [-2, 2]
    base = sym["_quantized_verify_saturated"]
    assert [signed16(pyboy, base), signed16(pyboy, base + 2)] == [32767, -32768]
    pyboy.stop()
    print("test_quantized_ops_gb: PASSED (LR35902)")


if __name__ == "__main__": main()
