#!/usr/bin/env python3
"""Cross-platform backend linting script (runs file length checks, ruff, mypy, bandit, pydocstyle)."""

import sys
import subprocess
import os
from pathlib import Path

# Track overall status
lint_status = 0

def run_command(cmd, cwd=None):
    """Run command and return True if successful, False otherwise."""
    print(f"🔍 Running: {' '.join(cmd)}")
    try:
        # On Windows, we use shell=True to execute commands cleanly
        res = subprocess.run(cmd, cwd=cwd, shell=(sys.platform == 'win32'))
        return res.returncode == 0
    except Exception as e:
        print(f"❌ Error running command: {e}")
        return False

def get_venv_bin(name):
    """Get the path to a binary in the virtual environment if it exists, otherwise return the name."""
    venv_dir = Path("venv")
    if sys.platform == "win32":
        bin_path = venv_dir / "Scripts" / f"{name}.exe"
    else:
        bin_path = venv_dir / "bin" / name
    
    if bin_path.exists():
        return str(bin_path)
    return name

def main():
    global lint_status
    
    # Ensure we are in Backend directory
    backend_dir = Path(__file__).parent.parent
    os.chdir(backend_dir)
    
    # Define targets
    run_all = len(sys.argv) <= 1
    args = sys.argv[1:]
    
    run_files = run_all or "files" in args
    run_ruff = run_all or "ruff" in args
    run_mypy = run_all or "mypy" in args
    run_bandit = run_all or "bandit" in args
    run_docs = run_all or "docs" in args
    run_deptry = run_all or "deptry" in args
    
    # Ensure virtualenv binaries are located if present
    python_bin = get_venv_bin("python")
    ruff_bin = get_venv_bin("ruff")
    mypy_bin = get_venv_bin("mypy")
    bandit_bin = get_venv_bin("bandit")
    pydocstyle_bin = get_venv_bin("pydocstyle")
    deptry_bin = get_venv_bin("deptry")
    
    # 1. File Length Check
    if run_files:
        print("\n🔍 Running File Length Check...")
        if not run_command([python_bin, "scripts/check_file_lengths.py"]):
            lint_status = 1

    # 2. Ruff
    if run_ruff:
        print("\n🔍 Running ruff (code style & imports)...")
        if not run_command([ruff_bin, "check", "app/"]):
            lint_status = 1

    # 3. Mypy
    if run_mypy:
        print("\n🔍 Running mypy (type hints)...")
        if not run_command([mypy_bin, "app/"]):
            lint_status = 1

    # 4. Bandit
    if run_bandit:
        print("\n🔍 Running bandit (security)...")
        if not run_command([bandit_bin, "-r", "app/", "-x", "**/test_*.py,**/*_test.py,**/conftest.py", "-f", "txt"]):
            lint_status = 1
        # AT-351: optional JSON copy for the weekly trend report (counts only; the gate is the run above).
        bandit_report = os.environ.get("BANDIT_REPORT")
        if bandit_report:
            run_command([bandit_bin, "-r", "app/", "-x", "**/test_*.py,**/*_test.py,**/conftest.py",
                         "-q", "-f", "json", "-o", bandit_report])

    # 5. Pydocstyle
    if run_docs:
        print("\n🔍 Running pydocstyle (docstring enforcement)...")
        if not run_command([pydocstyle_bin, "app/"]):
            lint_status = 1
            
    # 6. Deptry
    if run_deptry:
        print("\n🔍 Running deptry (dependency checking)...")
        if not run_command([deptry_bin, "."]):
            lint_status = 1
            
    print("\n================================================")
    if lint_status == 0:
        print("✅ Linting successful!")
        sys.exit(0)
    else:
        print("❌ Linting failed! See issues above.")
        sys.exit(1)

if __name__ == '__main__':
    main()
