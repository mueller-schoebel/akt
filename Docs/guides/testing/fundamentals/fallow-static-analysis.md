# Fallow Static Analysis Guide

This guide introduces **Fallow**, a Rust-powered codebase intelligence and static analysis engine integrated into the `AdventskalenderTombola` frontend codebase (`App/Frontend`).

---

## What is Fallow?

Fallow performs advanced, graph-level analysis of JavaScript and TypeScript codebases. While standard linters (like ESLint) focus on syntax and local code style rules, Fallow analyzes the structural health of the codebase.

**Key Capabilities:**

- **Dead Code Detection:** Highlights unused files, unused exports, unused types, and unused dependencies.
- **Unlisted Dependencies:** Detects packages imported in the source code but missing from the dependencies list in `package.json`.
- **Code Duplication:** Identifies redundant, duplicate code fragments across the codebase.
- **Maintainability & Complexity:** Calculates function length, cognitive complexity, and CRAP (Change Risk Anti-Patterns) scores.

---

## Installation & Setup

Fallow is installed as a development dependency in the `App/Frontend` workspace:

```bash
npm install --save-dev fallow
```

### Configuration (`.fallowrc.json`)

Fallow is configured using the [App/Frontend/.fallowrc.json](../../../../App/Frontend/.fallowrc.json) file.

Below is our configured layout:

```json
{
  "$schema": "https://raw.githubusercontent.com/fallow-rs/fallow/main/schema.json",
  "entry": ["src/main.{ts,tsx,js,jsx}"],
  "ignorePatterns": [
    "**/node_modules/**",
    "**/dist/**",
    "**/*.spec.ts",
    "**/*.test.{ts,tsx}",
    "vite.config.ts",
    "playwright.config.ts",
    "eslint.config.js",
    "tsconfig*.json"
  ],
  "ignoreDependencies": [
    "eslint",
    "@eslint/js",
    "eslint-plugin-jsdoc",
    "eslint-plugin-react-refresh",
    "globals",
    "typescript-eslint",
    "prettier",
    "vitest",
    "@testing-library/react",
    "@testing-library/dom",
    "@testing-library/jest-dom",
    "@testing-library/user-event",
    "@types/react",
    "@types/react-dom",
    "@types/node",
    "jsdom",
    "@vitejs/plugin-react",
    "typescript",
    "typedoc",
    "@semantic-release/changelog",
    "@semantic-release/commit-analyzer",
    "@semantic-release/git",
    "@semantic-release/github",
    "@semantic-release/release-notes-generator",
    "semantic-release"
  ],
  "duplicates": {
    "minOccurrences": 3
  },
  "rules": {
    "unused-dependencies": "error",
    "unresolved-imports": "error"
  },
  "health": {
    "maxCyclomatic": 100,
    "maxCognitive": 100,
    "maxCrap": 1000
  }
}
```

---

## Execution Commands

You can run Fallow locally in `App/Frontend` using the following npm scripts:

### 1. Codebase Audit (PR / Commit Gate)

Checks changed files (using git diff comparison) for dead code and dependency boundaries. This is the command used during CI checks.

```bash
npm run fallow:audit
```

### 2. Codebase Health Check

Calculates maintainability metrics, hotspots, complexity, duplication rate, and file health scores for the entire codebase.

```bash
npm run fallow:health
```

---

## CI/CD Pipeline Integration

Fallow is integrated directly into the `lint` script in `App/Frontend/package.json`:

```json
"lint": "eslint . && fallow audit"
```

Whenever the CI pipeline runs, the `frontend-tests` and `docs-validation` jobs execute `npm run lint` which automatically runs both ESLint rules and Fallow audits.

> [!IMPORTANT]
> Because Fallow utilizes git comparisons to analyze changes, the GitHub Actions checkouts for linting jobs must be configured with `fetch-depth: 0` to retrieve full git history:
>
> ```yaml
> - name: Checkout code
>   uses: actions/checkout@v6
>   with:
>     fetch-depth: 0
> ```

---

## Troubleshooting Warnings

### 1. Unused Dev Dependencies or Tooling Packages

- **Warning:** Fallow flags tools like `eslint` or `prettier` as unused.
- **Resolution:** Add these package names to the `ignoreDependencies` list in `.fallowrc.json`.

### 2. Unlisted Dependencies

- **Warning:** Fallow flags a package as imported but missing in `package.json`.
- **Resolution:** Run `npm install <package-name>` in the frontend folder to explicitly add it to `dependencies`. Do not rely on transitive dependencies from other packages.
