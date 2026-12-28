# i18n Quality & Best Practices

Principles for maintaining high-quality, translatable code and complete language coverage.

---

## Quality Principles

1. **Validate early** — Check i18n in pre-commit hooks, not just CI/CD
2. **Fail the build** — Treat i18n validation errors as build failures
3. **Enforce rules** — Use linting to catch hardcoded strings before review
4. **Document patterns** — Keep naming and marking conventions clear
5. **Review translations** — Have native speakers validate .po and .json files
6. **Test validation** — Unit test validation scripts
7. **Track coverage** — Monitor translation completeness over time

---

## Pre-commit Validation

Install hook to catch issues before they enter the repository:

File: `.git/hooks/pre-commit`

```bash
#!/bin/bash

echo "Running i18n checks..."

# Frontend
cd App/Frontend && npm run lint:i18n || exit 1

# Backend
cd ../Backend && python scripts/check_i18n_strings.py || exit 1

echo "✅ i18n checks passed"
```

Install:

```bash
chmod +x .git/hooks/pre-commit
```

---

## Translation Completeness Metrics

Track coverage across languages:

File: `scripts/i18n-metrics.js`

```javascript
#!/usr/bin/env node

const fs = require('fs')

function countKeys(obj) {
  let count = 0
  for (const key in obj) {
    if (typeof obj[key] === 'object') {
      count += countKeys(obj[key])
    } else {
      count++
    }
  }
  return count
}

const de = JSON.parse(fs.readFileSync('App/Frontend/src/shared/i18n/locales/de.json'))
const en = JSON.parse(fs.readFileSync('App/Frontend/src/shared/i18n/locales/en.json'))

const deCount = countKeys(de)
const enCount = countKeys(en)
const coverage = Math.round((Math.min(deCount, enCount) / Math.max(deCount, enCount)) * 100)

console.log('📊 Translation Coverage')
console.log(`  German (de): ${deCount} keys`)
console.log(`  English (en): ${enCount} keys`)
console.log(`  Coverage: ${coverage}%`)

if (coverage < 100) {
  process.exit(1)
}
```

Run:

```bash
node scripts/i18n-metrics.js
```

---

## Review Checklist

Before merging PRs with i18n changes:

- [ ] All user-facing strings use translation keys (no hardcoded text)
- [ ] Backend strings marked with `_()`, frontend strings use `t()`
- [ ] No missing translations: `i18n Ally: Report Missing` shows zero results
- [ ] No unused keys: `i18n Ally: Report Unused` shows zero results
- [ ] `.po` files compile without errors: `msgfmt --check-format`
- [ ] Translation file keys are consistent across languages
- [ ] Linting passes: `npm run lint:i18n`

---

## References

- [Frontend ESLint Rules](../../../guides/localization/frontend/eslint-i18n-rules.md)
- [Backend String Validation](../../../guides/localization/backend/linting-i18n.md)
- [Backend String Marking](../../../guides/localization/backend/i18n-marking-strings.md)
- [Frontend i18n Setup](../../../guides/localization/frontend/i18n-setup.md)
