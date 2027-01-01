---
name: identify-relevant-docs
description: Navigation map from a task description to the matching role, skill, and documentation file in this repo. Use at the start of a task to determine which roles, skills, and docs apply before diving in.
---

# Skill: Identify Relevant Documentation & Resources

**Use when**: You need to find which documentation, roles, or skills apply to your task.

---

## Quick Navigation Map

### 1. **Determine Your Role**

Match your primary responsibility to one of these roles in `/.github/agents/roles/`:

| Role                    | When to Use                                               | Key Scope                   |
| ----------------------- | --------------------------------------------------------- | --------------------------- |
| `backend-engineer`      | Building/modifying Flask APIs, services, DB operations    | `App/Backend/app/*`         |
| `frontend-engineer`     | Building/modifying React components, UI, pages, styling   | `App/Frontend/src/*`        |
| `qa-engineer`           | Writing/running tests, defining test strategies, coverage | Test files across both apps |
| `documentation-writer`  | Creating docs, guides, specs, architecture notes          | `Docs/*`, in-code comments  |
| `commit-message-writer` | Crafting clear, conventional commit messages              | Git workflow context        |

---

### 2. **Identify Required Skills**

Skills in `/.github/agents/skills/` provide step-by-step guidance for specific technical tasks:

#### Backend Skills

- **`add-backend-endpoint.prompt.md`**: Add new Flask-RESTX endpoints (routes, services, models, validation)
- **`cryptographic-randomness-for-security.prompt.md`**: Implement secure randomization (prize draws, tokens)
- **`datetime-timezone-best-practices.prompt.md`**: Handle dates/times correctly across years
- **`backend-docstring-guide.md`**: Write clear Python docstrings

#### Frontend Skills

- **`add-frontend-feature.prompt.md`**: Add new React features (components, pages, state management)
- **`extract-atomic-components.prompt.md`**: Refactor components for reusability
- **`testing-dumb-components.prompt.md`**: Test presentational/UI components
- **`frontend-jsdoc-completion-guide.md`**: Write TypeScript/React JSDoc
- **`frontend-docstring-guide.md`**: Document React components

#### Cross-Stack Skills

- **`api-url-prefix-validation.prompt.md`**: Ensure API URLs are correct (frontend↔backend mismatch debugging)
- **`requirements-based-testing.prompt.md`**: Write tests from requirements/specs
- **`testing-non-deterministic-code.prompt.md`**: Test randomness, timing, state changes
- **`typescript-type-safety-tests.prompt.md`**: Maximize type coverage in tests
- **`pre-commit-quality_check.prompt.md`**: Run checks before committing

---

### 3. **Find Supporting Documentation**

Documentation in `Docs/` provides context, specs, and best practices:

#### Architecture & Design

- **`Docs/documentation/architecture/`**
  - `project-structure.md` — File layout, folder conventions
  - `api-design.md` — API principles, versioning, validation
  - `security-architecture.md` — Auth, data protection, attack surfaces
  - (`ops/security/security-practices/detection/` — threat model, security detection cases, log signals, gaps, pipeline decision template)
  - `backend/` — Backend design patterns, operations
  - `frontend/architecture.md` — React/TS architecture decisions
  - `design-system/` — UI component standards, styling

#### Specifications & Domain Logic

- **`Docs/documentation/specs/`**
  - `draw/` — Prize draw algorithms, constraints, fairness
  - `customer/` — Customer models, addressing
  - `donator/` — Donor/prize management
  - `authentication.md` — JWT, roles, token lifecycle
  - `requirements/` — Feature requirements

#### Development Guides

- **`Docs/guides/`**
  - `setup/` — Environment setup, prerequisites, common issues
  - `setup-and-deploy/` — Deployment, authentication setup
  - `Testing/` — Test fundamentals, component testing, backend testing
  - `frontend/` — Component refactoring, styling, architecture
  - `features/` — Feature-specific guides (e.g., customer management)
  - `swagger/` — API workflows, error troubleshooting

#### Definitions of Done

- **`Docs/dods/`**
  - `DOD-global.md` — All PRs must satisfy this
  - `DOD-backend.md` — Python/Flask standards
  - `DOD-frontend.md` — React/TypeScript standards
  - `DOD-security.md` — Security checklist
  - `DOD-pr-release.md` — Release branch requirements

#### Common Pitfalls & Troubleshooting

- **`Docs/documentation/common-pitfalls/`**
  - `data-integrity/` — Year context, multi-tenancy mistakes
  - `frontend-api/` — URL prefix mismatches, response parsing
  - `testing/` — Ant Design testing, type safety
  - `environment/` — Docker, PowerShell, debugging tips

#### DevOps & CI/CD

- **`Docs/documentation/ops/devops/`**
  - `testing-ci-cd.md` — GitHub Actions, CI pipeline
  - `docker-setup/` — Docker, networking, environments
  - `github-actions/` — Workflow orchestration, runners

---

## Decision Tree: "What Do I Need?"

```
START: I have a task

├─ Do I need to understand the overall system?
│  └─ YES → Read Docs/documentation/architecture/architecture-overview.md
│           Then reference specific subdomain docs (backend/, frontend/, design-system/)
│
├─ Am I implementing a specific role-based task?
│  └─ YES → Load the corresponding role from /.github/agents/roles/
│           (backend-engineer.prompt.md, frontend-engineer.prompt.md, etc.)
│
├─ Do I need step-by-step instructions for a specific technique?
│  └─ YES → Find the matching skill in /.github/agents/skills/
│           (e.g., add-backend-endpoint.prompt.md, testing-dumb-components.prompt.md)
│
├─ Am I stuck or seeing unexpected behavior?
│  └─ YES → Check Docs/documentation/common-pitfalls/ for your domain
│           (data-integrity, frontend-api, testing, environment)
│
├─ Do I need to verify quality standards?
│  └─ YES → Read the relevant DoD from Docs/dods/
│           (DOD-global.md is mandatory for all work)
│
└─ Do I need setup/deployment/troubleshooting help?
   └─ YES → Check Docs/guides/ or Docs/documentation/ops/devops/
```

---

## Examples

### Example 1: "Add a new admin API endpoint"

1. **Role**: `backend-engineer.prompt.md` (it's a backend task)
2. **Skill**: `add-backend-endpoint.prompt.md` (step-by-step for new endpoints)
3. **Docs**:
   - `Docs/documentation/specs/platform/auth/authentication.md` (for JWT/authorization)
   - `Docs/documentation/architecture/cross-cutting/api-design.md` (API principles)
   - `Docs/dods/DOD-backend.md` (code quality checklist)
   - `Docs/dods/DOD-global.md` (general standards)

### Example 2: "Fix failing frontend tests for a component"

1. **Role**: `frontend-engineer.prompt.md` or `qa-engineer.prompt.md`
2. **Skill**: `testing-dumb-components.prompt.md` (component test patterns)
3. **Docs**:
   - `Docs/guides/testing/component-testing/` (test fundamentals)
   - `Docs/documentation/common-pitfalls/testing/ant-design-testing.md` (Ant Design quirks)
   - `Docs/dods/DOD-frontend.md` (frontend standards)

### Example 3: "Draw algorithm produces wrong results"

1. **Role**: `backend-engineer.prompt.md` (business logic)
2. **Skill**: `requirements-based-testing.prompt.md` (verify against requirements)
3. **Docs**:
   - `Docs/documentation/specs/draw/` (draw algorithm spec & constraints)
   - `Docs/documentation/common-pitfalls/data-integrity/year-context.md` (year scoping)
   - `Docs/dods/DOD-global.md` (data integrity requirements)

### Example 4: "Unsure if API URLs are correct"

1. **Skill**: `api-url-prefix-validation.prompt.md` (debugging URL mismatches)
2. **Docs**:
   - `Docs/documentation/common-pitfalls/frontend-api/` (all URL issues)
   - `Docs/documentation/architecture/cross-cutting/api-design.md` (API contract)

---

## Best Practice: Always Start Here

1. **Read `Docs/dods/DOD-global.md`** — Applies to every task
2. **Check your role** — Confirms approach and scope
3. **Find your skill** — Gets you step-by-step guidance
4. **Reference domain docs** — Deep context for business logic
5. **Run tests & checks** — Verify before submitting

---

## Quick Links Index

**Most referenced documents:**

- Architecture overview: `Docs/documentation/architecture/architecture-overview.md`
- Project structure: `Docs/documentation/architecture/project-structure.md`
- Definition of Done (global): `Docs/dods/DOD-global.md`
- Backend role: `/.github/agents/roles/backend-engineer.prompt.md`
- Frontend role: `/.github/agents/roles/frontend-engineer.prompt.md`
- API endpoint skill: `/.github/agents/skills/backend/add-backend-endpoint.prompt.md`
- Draw specs: `Docs/documentation/specs/draw/`
- Setup help: `Docs/guides/setup/`
- CI/CD: `Docs/documentation/ops/devops/testing-ci-cd.md`
