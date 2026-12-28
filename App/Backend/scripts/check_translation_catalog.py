#!/usr/bin/env python3
"""Check the Flask-Babel gettext translation catalogs for drift.

Backend export code (Excel/PDF generation) calls gettext("German text")
directly; those strings are cataloged in translations/{locale}/LC_MESSAGES/
messages.po. This script regenerates a fresh .pot from current source (via
the pybabel CLI, already installed as part of the Flask-Babel dependency)
and compares it against each locale's .po file:

- "Missing": a gettext() string in source with no catalog entry at all.
- "Untranslated": a catalog entry present but with an empty msgstr.
- "Stale": a catalog entry whose msgid no longer appears in source.

Usage: python3 scripts/check_translation_catalog.py
"""

import subprocess
import sys
import tempfile
from pathlib import Path

from babel.messages.pofile import read_po

BACKEND_DIR = Path(__file__).parent.parent
BABEL_CFG = BACKEND_DIR / "babel.cfg"
TRANSLATIONS_DIR = BACKEND_DIR / "translations"
LOCALES = ["de", "en"]


def extract_current_msgids() -> set[str]:
    """Run pybabel extract to get the msgids current source actually references."""
    with tempfile.NamedTemporaryFile(suffix=".pot", delete=False) as tmp:
        tmp_path = Path(tmp.name)
    try:
        subprocess.run(
            ["pybabel", "extract", "-F", str(BABEL_CFG), "-o", str(tmp_path), str(BACKEND_DIR / "app")],
            check=True,
            capture_output=True,
        )
        with open(tmp_path, "rb") as f:
            catalog = read_po(f)
        msgids = {message.id for message in catalog if message.id != ""}
        return msgids
    finally:
        tmp_path.unlink()


def parse_po(path: Path) -> dict[str, str]:
    """Parse a .po file into {msgid: msgstr}, skipping the header entry."""
    entries: dict[str, str] = {}
    with open(path, "rb") as f:
        catalog = read_po(f)
    for message in catalog:
        if message.id == "":
            continue
        entries[message.id] = message.string
    return entries


def main() -> int:
    current_msgids = extract_current_msgids()
    had_issues = False

    for locale in LOCALES:
        po_path = TRANSLATIONS_DIR / locale / "LC_MESSAGES" / "messages.po"
        entries = parse_po(po_path)
        catalog_msgids = set(entries.keys())

        missing = sorted(current_msgids - catalog_msgids)
        untranslated = sorted(msgid for msgid, msgstr in entries.items() if msgstr == "")
        stale = sorted(catalog_msgids - current_msgids)

        if not missing and not untranslated and not stale:
            print(f"✅ {locale}: no missing, untranslated, or stale catalog entries.")
            continue

        had_issues = True
        print(f"\n❌ {locale} ({po_path.relative_to(BACKEND_DIR)}):")
        if missing:
            print(f"  Missing ({len(missing)}) — in source, not in catalog:")
            for m in missing:
                print(f"    {m!r}")
        if untranslated:
            print(f"  Untranslated ({len(untranslated)}) — empty msgstr:")
            for u in untranslated:
                print(f"    {u!r}")
        if stale:
            print(f"  Stale ({len(stale)}) — in catalog, source no longer references it:")
            for s in stale:
                print(f"    {s!r}")

    return 1 if had_issues else 0


if __name__ == "__main__":
    sys.exit(main())
