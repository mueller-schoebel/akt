# ESLint Rules for i18n

Enforce consistent i18n usage in React components with custom ESLint rules.

---

## Hardcoded String Detection

### Custom Rule: `no-hardcoded-strings`

Warns when string literals appear in JSX without i18n translation.

File: `scripts/eslint-rules/no-hardcoded-strings.js`

```javascript
/**
 * Custom ESLint rule to prevent hardcoded strings in JSX
 * Warns when string literals appear in JSX without i18n translation.
 */

module.exports = {
  meta: {
    type: 'suggestion',
    docs: {
      description: 'Prefer using i18n keys instead of hardcoded strings in JSX',
      category: 'Best Practices',
    },
  },
  create(context) {
    return {
      JSXText(node) {
        const text = node.value.trim()

        // Skip empty, very short, or debug strings
        if (text.length < 2 || text.match(/^[\s\d-]*$/)) return

        // Skip common non-translatable patterns
        if (
          text.match(/^[A-Z][A-Z0-9_]*$/) || // CONSTANTS
          text.match(/^\{/) || // JSX expressions
          text.match(/^#/)
        ) {
          // Comments
          return
        }

        // Check if it looks like a UI string needing translation
        if (text.match(/^[A-Z]/) || text.match(/[a-z]\s+[a-z]/)) {
          context.report({
            node,
            message: `Hardcoded string "${text.substring(0, 50)}..." should use i18n. Use: t('namespace.key')`,
          })
        }
      },

      JSXAttribute(node) {
        // Check label, placeholder, title attributes
        if (['label', 'placeholder', 'title', 'alt'].includes(node.name.name)) {
          if (node.value?.type === 'Literal') {
            const value = node.value.value
            if (typeof value === 'string' && value.length > 1) {
              context.report({
                node,
                message: `Hardcoded attribute "${value.substring(0, 30)}..." should use i18n`,
              })
            }
          }
        }
      },
    }
  },
}
```

### Register in ESLint

File: `eslint.config.js`

```javascript
import noHardcodedStrings from './scripts/eslint-rules/no-hardcoded-strings.js'

export default [
  {
    files: ['src/**/*.tsx'],
    rules: {
      'no-hardcoded-strings': 'warn', // Or 'error' to enforce strictly
    },
    plugins: {
      'custom-rules': { rules: { 'no-hardcoded-strings': noHardcodedStrings } },
    },
  },
]
```

Or use production-ready plugin `eslint-plugin-no-hardcoded-strings`:

```bash
npm install --save-dev eslint-plugin-no-hardcoded-strings
```

---

## Translation File Validation

### JSON Schema

File: `scripts/i18n-schema.json` — Validate translation file structure:

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "i18n Translation File",
  "type": "object",
  "additionalProperties": {
    "$ref": "#/definitions/translations"
  },
  "definitions": {
    "translations": {
      "type": "object",
      "patternProperties": {
        "^[a-zA-Z][a-zA-Z0-9]*$": {
          "oneOf": [{ "type": "string" }, { "$ref": "#/definitions/translations" }]
        }
      },
      "additionalProperties": false
    }
  }
}
```

### Validate in npm Scripts

Add to `package.json`:

```json
{
  "scripts": {
    "lint:i18n": "node scripts/validate-i18n.js"
  }
}
```

Validation script `scripts/validate-i18n.js`:

```javascript
#!/usr/bin/env node
const fs = require('fs')
const Ajv = require('ajv')

const schema = JSON.parse(fs.readFileSync('scripts/i18n-schema.json', 'utf-8'))
const validate = new Ajv()
  .compile(schema)

  [('de', 'en')].forEach((locale) => {
    const file = `src/shared/i18n/locales/${locale}.json`
    const content = JSON.parse(fs.readFileSync(file, 'utf-8'))

    if (!validate(content)) {
      console.error(`❌ Invalid: ${file}`)
      validate.errors.forEach((err) => console.error(`  ${err.message}`))
      process.exit(1)
    }

    console.log(`✅ ${locale}.json valid`)
  })
```

Run:

```bash
npm run lint:i18n
```

---

## CI Integration

Add to `package.json`:

```json
{
  "scripts": {
    "lint": "eslint . && npm run lint:i18n",
    "build": "npm run lint:i18n && tsc -b && vite build"
  }
}
```

---

## Related Guides

- [Frontend i18n Setup](./i18n-setup.md)
- [Key Naming Conventions](./i18n-key-naming.md)
