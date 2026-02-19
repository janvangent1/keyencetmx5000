"""Launcher for Keyence TMX-5000 Measurement Control application."""
import sys
from pathlib import Path

# When running as script (not frozen), add project root to path
if not getattr(sys, "frozen", False):
    project_root = Path(__file__).resolve().parent
    sys.path.insert(0, str(project_root))

from src.main import main

if __name__ == "__main__":
    main()
