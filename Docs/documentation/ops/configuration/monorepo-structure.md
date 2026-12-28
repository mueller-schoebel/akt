# Monorepo Structure & Configuration

<!-- MAX_LINES_IGNORE -->

**Purpose:** Reference guide for the project's monorepo organization and how it enables i18n-ally and other tools.

---

## Monorepo Layout

```
AdventskalenderTombola/              ← Workspace root
├── package.json                      ← Root manifest (npm workspaces)
├── .i18nrc.json                     ← i18n-ally configuration
├── App/
│   ├── Frontend/
│   │   ├── package.json             ← Frontend dependencies (npm)
│   │   ├── src/
│   │   │   └── shared/i18n/         ← i18n-ally scans translations here
│   │   │       ├── de.json
│   │   │       └── en.json
│   │   └── ...
│   └── Backend/
│       ├── requirements.txt          ← Backend dependencies (pip)
│       ├── requirements-dev.txt
│       ├── babel.cfg                ← Flask-Babel configuration
│       ├── translations/            ← Backend i18n files
│       │   ├── de/LC_MESSAGES/
│       │   └── en/LC_MESSAGES/
│       └── ...
├── Docs/
├── .github/
└── ...
```

---

## Why Root package.json?

### The Problem

i18n-ally looks for a package manager file at workspace root (`package.json`, `Gemfile`, `pubspec.yaml`, `composer.json`) to recognize the project as valid. Without it:

```
⚠ Current workspace is not a valid project, extension disabled
🕳 Packages file "package.json" not exists
```

This project is a **monorepo** with:

- Frontend: `App/Frontend/package.json`
- Backend: `App/Backend/requirements.txt` (Python)

Tools couldn't find a root package manager file.

### The Solution

Root `package.json` created that:

1. ✅ Declares npm workspaces (Frontend and Backend)
2. ✅ Makes i18n-ally recognize the workspace as valid
3. ✅ Provides convenient root-level scripts
4. ✅ Helps other tools understand the structure

---

## Root package.json Contents

```json
{
  "name": "adventskalender-tombola",
  "version": "1.0.0",
  "description": "Advent calendar raffle management software",
  "private": true,
  "workspaces": ["App/Frontend", "App/Backend"],
  "keywords": ["internationalization", "i18n", "advent-calendar", "raffle"],
  "scripts": {
    "dev": "cd App/Frontend && npm run dev",
    "build": "cd App/Frontend && npm run build && cd ../Backend && npm run build",
    "test": "cd App/Frontend && npm run test",
    "test:backend": "cd App/Backend && make test",
    "test:all": "npm run test && npm run test:backend"
  }
}
```

### What Each Part Does

| Part         | Purpose                                                           |
| ------------ | ----------------------------------------------------------------- |
| `workspaces` | Declares monorepo structure (Frontend + Backend as separate apps) |
| `keywords`   | Helps tools find i18n support; i18n-ally searches these           |
| `scripts`    | Convenience commands for development (run from project root)      |

---

## Root Scripts Reference

Run from project root:

| Command                | What It Does                 | Runs From       |
| ---------------------- | ---------------------------- | --------------- |
| `npm run dev`          | Start frontend dev server    | `App/Frontend/` |
| `npm run build`        | Build frontend + backend     | Both apps       |
| `npm run test`         | Test frontend only           | `App/Frontend/` |
| `npm run test:backend` | Test backend only            | `App/Backend/`  |
| `npm run test:all`     | Test both frontend & backend | Both apps       |

---

## Important Constraints

### ✅ What This package.json Does

- Enables npm workspaces recognition
- Makes i18n-ally recognize the project
- Provides root-level convenience scripts
- Documents i18n support via keywords

### ❌ What This package.json Does NOT Do

- **Does not replace** `App/Frontend/package.json` — Frontend has its own dependencies
- **Does not replace** `App/Backend/requirements.txt` — Backend uses Python/pip
- **Does not affect** Docker deployments — Each app builds independently
- **Does not change** CI/CD — Each app's tests run in isolation
- **Does NOT install dependencies** — Install each app separately

### Installation (Do This, Not `npm install` at root)

```bash
# Frontend
cd App/Frontend
npm install

# Backend (new terminal)
cd App/Backend
pip install -r requirements-dev.txt
```

---

## File Locations Reference

### Frontend Translations (JSON)

**Shared:**

```
App/Frontend/src/shared/i18n/locales/
├── de.json
└── en.json
```

**Component-level (colocated):**

```
App/Frontend/src/components/FeatureName/i18n/
├── de.json
└── en.json
```

### Backend Translations (Gettext)

```
App/Backend/translations/
├── babel.cfg
├── messages.pot
├── de/LC_MESSAGES/
│   ├── messages.po
│   └── messages.mo
└── en/LC_MESSAGES/
    ├── messages.po
    └── messages.mo
```

---

## Troubleshooting

**i18n-ally still shows "extension disabled"?**

1. Verify root file exists:

   ```bash
   ls -la package.json
   ```

2. Reload VS Code:
   - Command: `Developer: Reload Window`

3. Restart i18n-ally:
   - Command: `i18n Ally: Restart Language Server`

4. Check `.i18nrc.json` is valid:

   ```bash
   cat .i18nrc.json
   ```
