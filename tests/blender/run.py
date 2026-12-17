"""Run the Blender tests: ``blender --background --factory-startup --python tests/blender/run.py [-- pytest args]``."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

sys.path[:0] = [str(ROOT / "src"), str(ROOT / ".venv" / "Lib" / "site-packages")]

import pytest  # noqa: E402

args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
sys.exit(pytest.main([str(ROOT / "tests" / "blender"), "-q", "-p", "no:cacheprovider", *args]))
