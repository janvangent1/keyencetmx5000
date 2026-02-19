#!/usr/bin/env python3
"""
Build a single-file .exe for Keyence TMX-5000 Measurement Control.
Run: python build_exe.py
Output: dist/Keyence_TMX5000.exe
"""

import subprocess
import sys
from pathlib import Path


def main() -> None:
    project_root = Path(__file__).resolve().parent
    run_py = project_root / "run.py"

    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onefile",           # Single executable
        "--windowed",          # No console window (GUI app)
        "--name", "Keyence_TMX5000",
        "--clean",
        "--noconfirm",         # Overwrite without asking
        str(run_py),
    ]

    print("Building executable...")
    print(" ".join(cmd))
    result = subprocess.run(cmd, cwd=project_root)
    if result.returncode != 0:
        sys.exit(result.returncode)

    exe_path = project_root / "dist" / "Keyence_TMX5000.exe"
    print(f"\nDone! Executable: {exe_path}")
    print("Config, log, and default data folder will be created next to the .exe when run.")


if __name__ == "__main__":
    main()
