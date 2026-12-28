# Contributing to AdventskalenderTombola

Thank you for your interest in contributing!

> **Pull requests are by invitation for now.** Only collaborators can open pull requests at the moment. Issues (bug reports, feature ideas, questions) are welcome from everyone. If you would like to contribute code, open an issue first and describe what you have in mind; maintainers will invite you if it fits. Pull requests from outside will be opened up once a Contributor License Agreement is in place (issue #1155).

This file is the entry point. The detailed rules live in the repository docs, linked below, so there is only one place to keep up to date.

## Before you start

- **Bugs and small fixes:** check the [issue tracker](https://github.com/mueller-schoebel/akt/issues) for an existing report. If there is none, open one with the bug template so it can be reproduced.
- **Larger features:** open an issue first and describe the goal and the acceptance criteria. Work that is not agreed beforehand may not be merged.
- **Security issues:** do **not** open a public issue. Follow [SECURITY.md](SECURITY.md).
- **Behaviour in the project:** everyone taking part follows the [Code of Conduct](CODE_OF_CONDUCT.md).

## Workflow

1. Fork the repository and clone your fork.
2. Create a branch from the current `dev` branch, named `<type>/<issue-number>-<short-description>` (for example `fix/123-draw-empty-year`).
3. Keep changes small and focused: one logical change per commit and per pull request.
4. Format, lint and test locally before you push:

   ```bash
   make format   # format the workspace
   make lint     # syntax and lint checks
   make test     # frontend and backend test suites
   ```

5. Open a pull request **against `dev`** (not against `main`). Use the pull request template and link the issue (`Refs #<n>`).
6. Wait for CI to pass. Review feedback is normal; please respond to comments or push follow-up commits.

Maintainers merge into `dev`. Releases from `dev` to `main` are made by the maintainers only.

## Commit messages and PR titles

Use [Conventional Commits](https://www.conventionalcommits.org/): `type(scope): summary`, for example `fix(backend): enforce active year filter`.

- The **scope** is the affected component (for example `frontend`, `backend`, `ci`, `docs`), not the issue number.
- Put the issue reference in the body: `Refs #<n>`.
- PR titles must follow the same format, because the squash-merge commit becomes the changelog entry.

The full rules, including branch naming and examples, are in the [Contributing Guide](Docs/guides/contributing-guide.md).

## Definition of Done

A change is ready for review when it meets the checklists in the repository:

- [Global Definition of Done](Docs/dods/DOD-global.md)
- [Backend DoD](Docs/dods/DOD-backend.md) and [Frontend DoD](Docs/dods/DOD-frontend.md)
- [PR and release DoD](Docs/dods/DOD-pr-release.md)
- [Security DoD](Docs/dods/DOD-security.md) for changes that touch authentication, personal data or dependencies

Tests are expected for new behaviour and for bug fixes (a regression test that fails without the fix).

## Contributor License Agreement (CLA)

A CLA is **not yet in place**. For that reason pull requests are limited to invited collaborators (see above); it will be introduced before external pull requests are opened up (tracked in issue #1155). Invited contributors confirm in their first pull request that they have the right to submit the contribution under the project licence.

## Licence

AdventskalenderTombola is licensed under the [PolyForm Noncommercial License 1.0.0](LICENSE). By submitting a contribution you confirm that you have the right to do so and that it may be distributed under the terms of that licence. Commercial use requires a separate agreement with the copyright holder (see [Licensing Strategy](Docs/documentation/strategy/licensing.md)).

## Questions

Open an issue with the `question` label. Please do not use this channel for security reports.
