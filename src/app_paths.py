"""Resolve application paths for both script and PyInstaller frozen exe."""

import sys
from pathlib import Path


def get_app_dir() -> Path:
    """
    Return the application base directory.
    - When running as PyInstaller exe: directory containing the .exe
    - When running as script: project root (parent of src/)
    """
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent
