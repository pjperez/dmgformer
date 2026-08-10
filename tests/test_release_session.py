"""Gate the phase 7b1 ROM on eight real LOOK presses through the full
controller path (title screen, generated prologue, then action carousel)."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from release_session import run_release_session


def main() -> None:
    noi = ROOT / "gb/dmgformer.noi"
    if not noi.exists():
        print("test_release_session: SKIPPED (no gb/dmgformer.noi; build the ROM "
              "first: mingw32-make gb)")
        return
    result = run_release_session(ROOT / "gb/dmgformer.gb")
    assert result["pass"], result["gates"]
    assert result["memory_seed_injection"] is False
    assert result["unique_outputs"] >= 2
    print("test_release_session: PASSED")


def test_release_session() -> None:
    """pytest entry point: same checks as `python tests/test_release_session.py`."""
    main()


if __name__ == "__main__":
    main()
