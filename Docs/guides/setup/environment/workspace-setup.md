# Developer Workspace & Code Formatting

> [!NOTE]
> **AI TL;DR**
>
> - **Purpose**: Standardize developer environments (VS Code), code style, formatting, and linting tools across the monorepo.
> - **Core Rule**: All code must be formatted using Prettier (frontend/markdown/JSON/YAML) and Ruff (backend Python) before committing.
> - **Common Tasks**: Run `make format` at the repository root to auto-format the entire workspace. Copy `.vscode/*.example.json` templates to enable format-on-save.
> - **Relevant Files**: [.vscode/settings.example.json](../../../../.vscode/settings.example.json), [.vscode/extensions.example.json](../../../../.vscode/extensions.example.json), [Makefile](../../../../Makefile), [.prettierrc](../../../../.prettierrc)

This guide helps you set up a consistent local development environment using Visual Studio Code and explains the formatting rules enforced in the AdventskalenderTombola codebase.

## 1. VS Code Workspace Setup

The repository contains shared VS Code configurations in [.vscode/](../../../../.vscode) to align formatting, extensions, and workspace behaviors across all developers.

### Step 1: Copy Configuration Templates

To apply the shared workspace settings and recommended extensions without overriding your personal workspace customizations:

```bash
# Copy settings template
cp .vscode/settings.example.json .vscode/settings.json

# Copy extensions template
cp .vscode/extensions.example.json .vscode/extensions.json
```

### Step 2: Install Recommended Extensions

Open VS Code, open the Extensions sidebar (`Ctrl+Shift+X` or `Cmd+Shift+X`), search for `@recommended`, and install the recommended workspace extensions:

- **Prettier - Code formatter** (`esbenp.prettier-vscode`)
- **Ruff** (`charliermarsh.ruff`)

These extensions enable automatic formatting on save according to the repository's configuration.

---

## 2. Code Formatting Workflow

The repository enforces standard code styles through a unified command.

### Formatting Command

Before submitting a pull request, run the formatting target from the repository root:

```bash
make format
```

This runs:

1. **Prettier**: Formats TypeScript, JavaScript, CSS, JSON, Markdown, and YAML files based on [.prettierrc](../../../../.prettierrc) rules.
2. **Ruff**: Formats Python backend files based on [ruff.toml](../../../../App/Backend/ruff.toml) rules (equivalent to running `make format` in `App/Backend`).

### Format on Save

When using VS Code with the copied `settings.json`, files will be automatically formatted on save:

- **Web files & configs**: Prettier handles `.ts`, `.tsx`, `.js`, `.json`, `.css`, `.md`, and `.yml`.
- **Python files**: Ruff handles `.py` (enforcing PEP 8, import sorting, and linting rules).

---

## 3. Linting & Fallback Configurations

To prevent IDE extensions from failing in a monorepo setup:

- **ESLint Fallback**: A root-level [eslint.config.js](../../../../eslint.config.js) is provided. It ignores all root-level files (`**/*`) because ESLint is configured to run specifically in the frontend workspace. This prevents the VS Code ESLint extension from crashing when you open files in the root folder.
- **Changelog Ignored**: `App/Frontend/CHANGELOG.md` was generated up to 3.10.0 and is no longer updated (releases after 3.11.2: see the GitHub releases). It is ignored by:
  - Prettier via [.prettierignore](../../../../.prettierignore)
  - Markdownlint via [.markdownlintignore](../../../../.markdownlintignore)

---

## 4. Verification

To verify that your workspace is formatted correctly and passes all checks:

```bash
# Run formatting
make format

# Run linters
make lint

# Run all test suites
make test
```

If these commands pass, your changes are clean and ready to commit.
