#!/usr/bin/env python3
"""Cross-platform Python formatter wrapper."""

import sys
import subprocess
import os
from pathlib import Path

def get_venv_bin(name):
    """Get path to virtual environment binary if it exists."""
    venv_dir = Path("venv")
    if sys.platform == "win32":
        bin_path = venv_dir / "Scripts" / f"{name}.exe"
    else:
        bin_path = venv_dir / "bin" / name
    
    if bin_path.exists():
        return str(bin_path)
    return name

def main():
    # Ensure we are in Backend directory
    backend_dir = Path(__file__).parent.parent
    os.chdir(backend_dir)
    
    ruff_bin = get_venv_bin("ruff")
    print("🧹 Formatting backend Python files with Ruff...")
    
    # Run ruff check --fix and ruff format
    subprocess.run([ruff_bin, "check", "--fix", "app/"], shell=(sys.platform == 'win32'))
    res = subprocess.run([ruff_bin, "format", "app/"], shell=(sys.platform == 'win32'))
    
    sys.exit(res.returncode)

if __name__ == '__main__':
    main()
