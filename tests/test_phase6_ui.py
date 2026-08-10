"""Production-ROM dirty-rendering and navigation gate (Moon Below flow)."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from phase6_ui_acceptance import run_ui_acceptance


def main() -> None:
    noi = ROOT / "gb/dmgformer.noi"
    if not noi.exists():
        print("test_phase6_ui: SKIPPED (no gb/dmgformer.noi; build the ROM "
              "first: mingw32-make gb)")
        return
    result = run_ui_acceptance(ROOT / "gb/dmgformer.gb")
    assert result["pass"], result["gates"]
    print("test_phase6_ui: PASSED")


def test_phase6_ui() -> None:
    """pytest entry point: same checks as `python tests/test_phase6_ui.py`."""
    main()


if __name__ == "__main__":
    main()
