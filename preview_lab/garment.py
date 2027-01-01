"""Lab compatibility import for the shared admission policy."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from fashion_api.preview_assets import Asset, Key, admit, decode, flat_screen

__all__ = ["Asset", "Key", "admit", "decode", "flat_screen"]
