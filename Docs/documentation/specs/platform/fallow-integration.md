# Specification: Fallow Integration for Code Quality Control

This specification outlines the integration of **Fallow**, a Rust-powered static analysis tool for JS/TS codebases, into the `AdventskalenderTombola` repository. It defines target files, configurations, CI/CD pipelines, development workflows, and documentation.

---

## 📋 Objectives & Scope

- **Target:** `App/Frontend` codebase (JavaScript/TypeScript).
- **Actions:**
  - Install the latest stable version of `fallow` as a devDependency.
  - Configure Fallow via `.fallowrc.json` with zero-config defaults plus project-specific ignore patterns.
  - Add a local script to `App/Frontend/package.json` for running audits and health checks.
  - Integrate Fallow into the main local `make lint` tasks.
  - Integrate Fallow into the GitHub Actions CI/CD pipeline.
  - Document the tool, configuration, and commands for future maintainers.

---

## 🛠️ Detailed Tasks & Status

### Phase 1: Installation & Configuration

- [x] **Task 1.1:** Install `fallow` package as a devDependency in `App/Frontend`.
- [x] **Task 1.2:** Initialize Fallow configuration via `npx fallow init` (or manual `.fallowrc.json` creation).
- [x] **Task 1.3:** Configure `.fallowrc.json` to exclude `node_modules`, build output (`dist`), test files, and configuration files, while setting up standard rules.

### Phase 2: Local Development Integration

- [x] **Task 2.1:** Add scripts to `App/Frontend/package.json`:
  - `fallow:audit`: Runs `fallow audit` (for changed files check).
  - `fallow:health`: Runs `fallow health` (for codebase quality summary).
- [x] **Task 2.2:** Add Fallow verification step to the frontend `lint` script in `App/Frontend/package.json` or `Makefile` so it is checked locally.

### Phase 3: CI/CD Pipeline Integration

- [x] **Task 3.1:** Update `.github/workflows/tests.yml` to run `npx fallow audit` or `npm run fallow:audit` inside the `frontend-tests` job to enforce codebase cleanliness on pull requests and pushes.

### Phase 4: Documentation

- [x] **Task 4.1:** Write a comprehensive guide `Docs/guides/testing/fundamentals/fallow-static-analysis.md` outlining what Fallow is, how it's configured, how to run it, and how to resolve common warnings.

---

## 🔍 Verification Plan

### Automated Checks

- Run `npm run build` to verify there are no compilation issues.
- Run `npm run lint` in `App/Frontend` to verify Fallow runs and finds no errors.
- Run `make lint` in workspace root to verify full pipeline passes.
- Trigger a local test E2E build to check that dependencies remain compatible.

### Manual Verification

- Execute `npx fallow health` to see the current codebase score and ensure output renders cleanly.
