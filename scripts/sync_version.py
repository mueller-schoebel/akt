#!/usr/bin/env python3
"""
Synchronizes the Git tag version with project environment files:
- App/Backend/.env (APP_VERSION)
- App/Frontend/.env (VITE_APP_VERSION)
This approach prevents local development from polluting Git tracked files.
"""

import os
import re
import subprocess


def get_git_version():
    try:
        # Run git describe to get the version from the nearest tag
        result = subprocess.run(
            ["git", "describe", "--tags", "--always", "--dirty"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=True,
        )
        version = result.stdout.strip()
        # Strip leading 'v' if present (e.g. v1.2.0 -> 1.2.0)
        if version.startswith("v"):
            version = version[1:]
        return version
    except Exception as e:
        print(f"Warning: Could not get version from Git: {e}")
        return None


def update_env_file(filepath, var_name, value):
    if not os.path.exists(filepath):
        print(f"Warning: Environment file not found at {filepath}")
        return

    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    pattern = rf"^{var_name}\s*=.*"
    replacement = f"{var_name}={value}"

    new_content, count = re.subn(pattern, replacement, content, flags=re.MULTILINE)
    if count > 0:
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(new_content)
        print(f"Updated {var_name} to {value} in {os.path.basename(filepath)}")
    else:
        # Append if not found
        with open(filepath, "a", encoding="utf-8") as f:
            if not content.endswith("\n"):
                f.write("\n")
            f.write(f"{var_name}={value}\n")
        print(f"Appended {var_name}={value} to {os.path.basename(filepath)}")


def main():
    # Root of the repository is the parent of this script's directory
    root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

    version = get_git_version()
    if not version:
        print("Skipping version synchronization.")
        return

    backend_env_path = os.path.join(root_dir, "App", "Backend", ".env")
    frontend_env_path = os.path.join(root_dir, "App", "Frontend", ".env")

    update_env_file(backend_env_path, "APP_VERSION", version)
    update_env_file(frontend_env_path, "VITE_APP_VERSION", version)


if __name__ == "__main__":
    main()
