# Backend i18n String Validation

Validate that user-facing strings are marked for translation and compiled correctly in Python/Gettext.

---

## Verify Marked Strings

Create a Python linter to check that strings are marked with `_()`:

File: `scripts/check_i18n_strings.py`

```python
#!/usr/bin/env python
"""
Validate that user-facing strings are marked with _() for translation.
"""

import re
from pathlib import Path

# Pattern: strings likely needing translation
SHOULD_BE_MARKED = re.compile(
    r'(\bmessage\b|\berror\b|\blabel\b|\bdescription\b)\s*[:=]\s*["\']([^"\']+)["\']'
)

MARKED_PATTERN = re.compile(r'_\(["\'](.+?)["\']')

def check_file(file_path):
    """Check a Python file for unmarked translatable strings."""
    issues = []

    with open(file_path, 'r') as f:
        for i, line in enumerate(f, 1):
            # Skip comments and docstrings
            if line.strip().startswith('#'):
                continue

            # Check for potential untranslated strings
            if SHOULD_BE_MARKED.search(line):
                if not MARKED_PATTERN.search(line) and '_(' not in line:
                    issues.append((i, line.strip()))

    return issues

def main():
    """Check all Python files in app/."""
    app_dir = Path('app')
    has_errors = False

    for py_file in app_dir.rglob('*.py'):
        if 'migration' in str(py_file) or 'test' in str(py_file):
            continue

        issues = check_file(py_file)
        if issues:
            has_errors = True
            print(f"\n❌ {py_file}:")
            for line_num, line in issues:
                print(f"  Line {line_num}: {line}")

    if not has_errors:
        print("✅ All user-facing strings are marked for translation")

    return 1 if has_errors else 0

if __name__ == '__main__':
    exit(main())
```

Run:

```bash
python scripts/check_i18n_strings.py
```

---

## Validate .po Files

Check translation file syntax:

```bash
# Check German translations
msgfmt --check-format translations/de/LC_MESSAGES/messages.po

# Check English translations
msgfmt --check-format translations/en/LC_MESSAGES/messages.po

# Check for duplicates
msgfmt --check-duplicates translations/de/LC_MESSAGES/messages.po
```

---

## Integration with Makefile

Add to `Makefile`:

```makefile
.PHONY: lint-i18n
lint-i18n:
 @echo "Checking i18n strings..."
 python scripts/check_i18n_strings.py
 @echo "Validating .po files..."
 pybabel compile -d translations --check-for-duplicates

lint: lint-i18n
 flake8 app/
 black --check app/

.PHONY: build
build: lint-i18n
 # ... rest of build steps
```

---

## CI Integration

In GitHub Actions or CI script:

```bash
for locale in de en; do
  echo "Checking ${locale} translations..."
  msgfmt --check-format "translations/${locale}/LC_MESSAGES/messages.po" || exit 1
done
```

---

## Related Guides

- [Backend String Marking](./i18n-marking-strings.md)
