"""pytest integration for DMGFormer's mixed test suite.

Two kinds of test files live in tests/:

1. pytest-native files that define `def test_*()` functions (collected as-is,
   e.g. tests/test_phase7_engine.py, tests/test_native.py).
2. legacy standalone scripts invoked as `python tests/test_xxx.py` (the
   Makefile runner).  These have no discoverable test functions, so they are
   collected here as one subprocess-based test each: the script runs in a
   child interpreter with the repository root as its working directory
   (mirroring the Makefile), and a non-zero exit fails the test.

A session-scoped autouse fixture regenerates the deterministic Moon Below
world tables (adventure/phase7/generated/world.json and the
gb/src/moon_world_generated.[ch] sources) before anything runs.  Those
artifacts are intentionally not committed; the Makefile regenerates them via
`tools/generate_phase7_world.py` and the pytest session does the same.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT_TIMEOUT_SECONDS = 2400  # full-suite child cap (40 min)


@pytest.fixture(scope="session", autouse=True)
def regenerate_world() -> None:
    """Regenerate deterministic world tables once per session (0.3 s)."""
    result = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "generate_phase7_world.py")],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(
            "generate_phase7_world.py failed:\n"
            f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
        )


class StandaloneScriptFile(pytest.File):
    """Collector node for a script-style test_*.py file."""

    def collect(self):
        yield StandaloneScriptItem.from_parent(
            self, name=self.path.stem, path=self.path
        )


class StandaloneScriptItem(pytest.Item):
    """Runs one script-style test file in a child interpreter."""

    def __init__(self, name, parent, path: Path):
        super().__init__(name, parent)
        self.script = path

    def runtest(self) -> None:
        result = subprocess.run(
            [sys.executable, str(self.script)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=SCRIPT_TIMEOUT_SECONDS,
        )
        if result.returncode != 0:
            raise AssertionError(
                f"{self.script.name} failed (exit {result.returncode})\n"
                f"--- stdout (tail) ---\n{result.stdout[-4000:]}\n"
                f"--- stderr (tail) ---\n{result.stderr[-4000:]}"
            )

    def repr_failure(self, excinfo) -> str:
        if isinstance(excinfo.value, AssertionError):
            return str(excinfo.value)
        return super().repr_failure(excinfo)


def pytest_collect_file(file_path: Path, parent):
    """Wrap script-style test files (no `def test_` functions) as subprocess tests."""
    if file_path.suffix == ".py" and file_path.name.startswith("test_"):
        try:
            source = file_path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            return None
        if "def test_" not in source:
            return StandaloneScriptFile.from_parent(parent, path=file_path)
    return None
