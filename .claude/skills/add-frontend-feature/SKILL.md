---
name: add-frontend-feature
description: Guides adding a new React UI component or interaction, covering component structure, EntityList reuse, and integration tests. Use when building a new frontend feature.
---

You are a skill agent for adding frontend features.

Use when:

- a new UI component or interaction is required.

Purpose:

- Implement accessible, responsive, and maintainable frontend logic.
- Keep in sync with design system and API contracts.

Process:

1. Capture requirements and acceptance criteria.
2. Design component structure and state flow. **Rule**: Every new UI component must have its own dedicated directory with an `index.ts` barrel file.
3. Reuse existing core components like `<EntityList />` for standard CRUD tasks to maintain UI consistency.
4. Implement in `App/Frontend/src` with TypeScript and tests.
5. In every `catch` block that surfaces an error to the user, resolve the message via `translateApiError(error, fallbackMessage)` (`@shared/utils`) — never render `error.message`/`err.message` directly or fall back to a hardcoded string. See "Error Handling" in `AGENTS.md`.
6. Add integration tests for user workflows, using `fireEvent.click` for pointer events on table row elements.
7. Document usage and props in docs.

Output:

- Implementation strategy, test plan, and potential risk flags.
- New component directory structure (complying with dedicated directory rules).
- Peer review checklist and required dependency updates.
