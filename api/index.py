"""Vercel serverless entrypoint exposing KathaVault's /api/* endpoints."""

from pathlib import Path
import sys

_ROOT = Path(__file__).resolve().parent.parent
_PYTHON_DIR = str(_ROOT / "python")
if _PYTHON_DIR not in sys.path:
    sys.path.insert(0, _PYTHON_DIR)

from server import VercelHandler as handler  # noqa: E402, F401
