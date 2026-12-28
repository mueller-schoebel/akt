#!/usr/bin/env python3
"""
Script to check that no file exceeds 200 lines.
Used as a pre-commit hook and in CI.

To mark a file as exception (ignore the 200-line limit),
add 'MAX_LINES_IGNORE' anywhere in the first 5 lines of the file.
"""

import os
import sys
from pathlib import Path

MAX_LINES = 200
EXCLUDE_DIRS = {'.git', 'node_modules', '__pycache__', 'htmlcov', 'dist', '.husky', '.vscode', 'migrations', 'instance', 'venv', 'Frontend', 'tests', '.ruff_cache', '.pytest_cache', 'build', '.egg-info', 'scripts'}
EXCLUDE_FILES = {'package-lock.json', 'yarn.lock', 'requirements.txt', 'requirements-dev.txt', 'requirements-release.txt', 'requirements-semgrep.txt', 'pyrightconfig.json', 'test_results.txt', 'coverage.xml', 'pytest.ini', 'conftest.py'}

def count_lines(file_path):
    """Count lines in a file, excluding import statements."""
    try:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            lines = []
            for line in f:
                stripped = line.strip()
                # Skip import statements for code files
                if file_path.suffix in {'.py'}:
                    if stripped.startswith(('import ', 'from ', 'export ')):
                        continue
                lines.append(line)
            return len(lines)
    except:
        return 0

def is_exception_file(file_path):
    """Check if file is marked as exception (ignore max lines)."""
    try:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            for i, line in enumerate(f):
                if i >= 5:  # Only check first 5 lines
                    break
                if 'MAX_LINES_IGNORE' in line:
                    return True
        return False
    except:
        return False


def is_test_file(file_name):
    """Check if file is a test file (Python/JS/TS/spec)."""
    name = file_name.lower()
    return (
        name.startswith("test_")
        or name.endswith(
            (
                "_test.py",
                ".test.ts",
                ".test.tsx",
                ".test.js",
                ".test.jsx",
                ".spec.ts",
                ".spec.tsx",
                ".spec.js",
                ".spec.jsx",
            )
        )
    )


def check_files(root_dir):
    """Check all files under root_dir."""
    violations = []
    for root, dirs, files in os.walk(root_dir):
        # Skip excluded dirs
        dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]

        # Also skip if we're inside an excluded directory
        relative_path = str(Path(root).relative_to(root_dir))
        if any(excluded in relative_path for excluded in EXCLUDE_DIRS):
            continue

        for file in files:
            if file in EXCLUDE_FILES:
                continue
            if is_test_file(file):
                continue
            file_path = Path(root) / file
            if file_path.suffix in {'.py', '.js', '.ts', '.tsx', '.jsx', '.md', '.txt', '.json', '.yml', '.yaml', '.toml', '.sh', '.ps1'} or not file_path.suffix:
                if is_exception_file(file_path):
                    continue  # Skip exception files
                lines = count_lines(file_path)
                if lines > MAX_LINES:
                    violations.append((str(file_path.relative_to(root_dir)), lines))
    
    return violations

if __name__ == '__main__':
    root_dir = Path(__file__).parent.parent.parent  # Assuming script is in App/Backend/scripts/
    violations = check_files(root_dir)
    if violations:
        print("❌ Files exceed 200 lines:")
        for file, lines in violations:
            print(f"  {file}: {lines} lines")
        sys.exit(1)
    else:
        print("✅ All files are within 200 lines.")