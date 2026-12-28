# Contributing

## 1. Goal

This guide defines the standard for new contributions: clean workflow, clear commit history, and stable CI.

## 2. Workflow

1. Create branch from dev.
2. Apply small, focused changes.
3. Format, test, and lint locally using the root commands:
   - Run `make format` to format the workspace.
   - Run `make lint` to verify syntax and linting checks.
   - Run `make test` to execute frontend and backend test suites.
4. Write commit messages in Conventional Commit format.
5. Open pull request and complete CI successfully.

**Exception — Projektpraktikum (PWA) contributions:** changes under `App/CustomerPWA/**` or `App/Backend/app/features/customer_portal/**` branch directly from `main` (trunk-based, no long-lived collector branch) and PR directly against `main`. See `ProjectPraktikum/README.md` and `Docs/documentation/strategy/pp-team-integration.md` for the full rationale.

→ See [Workspace Setup Guide](./setup/environment/workspace-setup.md) to set up your IDE.
→ See [Backend Quality Checks](../documentation/ops/security/security-practices/code-quality/backend-quality.md) and [Frontend Quality Checks](../documentation/ops/security/security-practices/code-quality/frontend-quality.md) for detailed quality setup.

## 3. Branch naming

Recommended pattern:

- feature/<ticketnumber>-<short-description>
- fix/<ticketnumber>-<short-description>
- docs/<ticketnumber>-<short-description>
- refactor/<ticketnumber>-<short-description>
- chore/<ticketnumber>-<short-description>

Examples:

- feature/112-customer-year-filter
- fix/86-api-prefix-in-draw-service
- docs/315-add-dod-pr-release

## 4. Conventional commits

Format:

type(scope): short summary

Important types:

- `feat` (alias `feature`): new feature
- fix: bug fix
- docs: documentation only
- refactor: code restructure without behavior change
- test: new or updated tests
- chore: build/tooling/dependencies/housekeeping
- ci: CI/CD workflow updates
- perf: performance improvement
- revert: revert a commit

Rules:

- summary in imperative mood, short and clear
- no trailing period in summary
- scope optional but recommended
- one commit addresses one logical change

Examples:

- feat(frontend): add empty state for draw list
- feat(pwa): add winning-number lookup form
- fix(backend): enforce active year filter in customer service
- docs(wiki): add contributing guide with commit rules
- ci(workflows): add security audit gate for backend
- test(api): add error case for invalid token

Breaking changes:

- Format with !: feat(api)!: change customer endpoint response
- explain migration path in body.

## 5. Changelog & releases

`semantic-release` creates tags and GitHub releases from Conventional Commits. The release notes are in the GitHub releases, starting with the first automatic release after 3.11.2. Nothing is committed to `main`, no `CHANGELOG.md` is updated (`App/Frontend/CHANGELOG.md` ends at 3.10.0) and no package is published (npm/PyPI).

- Commits and PR titles use Conventional Commit format (`feat`, `fix`, `chore`, ...).
- Prefer `Squash and merge`: PR title becomes squash commit message and forms the release note entry.
- After a merge to `main` with green CI, `release.yml` determines the next version from the commits since the last tag, creates the tag `vX.Y.Z` and publishes the GitHub release. Without a `feat`, `fix`, `perf`, `revert` or breaking commit there is no release.

Note: PR title must be Conventional format to group and version releases correctly.

## 6. Pull request standard

PR should include:

- goal and context
- scope of changes in bullets
- test evidence
- open risks or known limitations

Check before merge:

- CI green (tests, security, integration)
- relevant DoD points addressed
- no secrets or sensitive data in diff

## 7. Quality baseline

- spec first, code derived from it
- tests derived from spec and acceptance criteria
- error handling visible and robust
- security and input validation considered
- improve modularity, avoid unnecessary duplicate logic
- maintain colocation and deliberate extraction

## 8. In-Code Documentation

All **exported** functions, components, classes, and modules require documentation. This is validated on every PR.

**See:** [In-Code Documentation Guide](./reference/in-code-documentation.md)

**Quick reference:**

- **Backend**: Google-style docstrings + type hints. Run `pydocstyle app/`, `pyright --verifytypes app/`, `mypy app/`
- **Frontend**: JSDoc comments on exports. Run `npm run lint`
- **Convention guides**: [Backend](../../.github/agents/skills/code-quality/backend-docstring-guide.md) | [Frontend](../../.github/agents/skills/code-quality/frontend-docstring-guide.md)

## 9. Internationalization (i18n)

All user-facing strings must be translatable. Use the i18n-ally VS Code extension to manage translations.

**Frontend:**

- Use `useTranslation('shared')` hook in components
- Replace hardcoded strings with `t('key.path')` calls
- Add translations to `src/shared/i18n/locales/{locale}.json`
- Use i18n-ally for key auto-completion and coverage reporting

**Backend:**

- Wrap user-facing strings with `_("string")` for Flask-Babel
- Example: `_("User not found")`, `_("Invalid password")`
- Run `pybabel extract` → `pybabel update` → `pybabel compile` when adding strings
- Backend respects `Accept-Language` header for localization

**Setup:**

- Recommended VS Code extensions are listed in [.vscode/extensions.example.json](../../.vscode/extensions.example.json)
- See [Workspace Setup Guide](./setup/environment/workspace-setup.md) for configuration instructions.
- See [i18n-ally Setup Guide](localization/i18n-ally-setup.md) for detailed usage.
- See [i18n Architecture](../documentation/architecture/backend/localization/i18n-architecture.md) for design rationale.

**Validation:**

- Use i18n-ally to report missing translations before PR
- CI checks ensure all extracted strings are translated
- See [i18n Testing](./testing/i18n-integration-testing.md) for test patterns

## 10. Versioning

This project uses Git-tag based automatic versioning.

**Local Development:**

- Running `make dev-frontend` or `make dev-backend` automatically executes `make version` (`python3 scripts/sync_version.py`).
- The script reads the version dynamically from the nearest Git tag (`git describe --tags --always --dirty`).
- To prevent polluting Git tracked files locally, the script only writes the computed version to `.env` files (`App/Backend/.env` as `APP_VERSION` and `App/Frontend/.env` as `VITE_APP_VERSION`), which are git-ignored.
- Code components dynamically consume these values (e.g. `__version__ = os.getenv("APP_VERSION", "1.0.0")` on the backend, and `import.meta.env.VITE_APP_VERSION` on the frontend).
- This keeps your working tree clean during local development.

**Production Releases:**

- Versions are officially established by tagging commits on the `main` branch (e.g., `git tag v1.2.0`).
- The production CI/CD builds inject the corresponding version via container environment variables or build parameters.

## 11. Quick commit cheatsheet

- new feature: feat(scope): ...
- bug fix: fix(scope): ...
- docs: docs(scope): ...
- tests: test(scope): ...
- CI change: ci(scope): ...
- i18n update: chore(i18n): add translations for <feature>
