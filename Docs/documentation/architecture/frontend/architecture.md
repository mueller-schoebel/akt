# Frontend Architecture

Frontend organized in three distinct layers with clear responsibilities.

## 3-Layer Model

```text
screens/    (feature screens)
  ↓
components/ (reusable UI)
  ↓
shared/     (infrastructure: single source of truth)
```

**Core Rule:** Never duplicate infrastructure in `@shared/`. Services, types, contexts, hooks, and utils live in ONE place only.

**Layer Responsibilities:**

- **`screens/`** – Complete feature screens; imports from components & shared
- **`components/`** – Reusable UI components; imports from shared only
- **`shared/`** – Single source of truth; no imports from screens/components

## Core Principles

1. Component composition
   - Build small, reusable components with clear input/output props.
   - Prefer functional components and hooks for state and effects.

2. State alignment
   - Keep local state local; global state only for cross-view concerns.
   - Store source of truth in the smallest scope needed.
   - **Single source of truth**: All shared concerns (contexts, services, hooks, types, utilities) live in `@shared/` only — never duplicate across locations.

3. Data interface contracts
   - Fetch backend via typed API clients.
   - Use schema validation at the boundary (e.g. runtime checks or TypeScript guards).

4. Screen-based component organization
   - Each major UI screen has a dedicated `/src/screens/{ScreenName}/` folder.
   - Screen-specific components live in `components/` subdirectory.
   - Shared concerns go in `@shared/` (contexts, services, hooks, utilities, types).
   - **Never maintain parallel implementations** — consolidation enforced by deletion.

5. Colocated components and feature units
   - Keep component code close to its own child components, services, hooks, styles, tests and test helpers.
   - Each component folder is a logical unit with orchestrator, presentation, style, testing and related domain vars.
   - Co-locate `.test.tsx` file next to component for easy discovery.
   - Prefer "dumb" presentational components and separate business orchestration into a parent container or hook.

6. UX resilience
   - Show loading/error/success states consistently.
   - Do not assume network or backend always succeed.

7. Accessibility and internationalization
   - Use semantic HTML and correct ARIA roles.
   - Keep user-facing strings separate for translation.

## Folder Structure

See [Folder Structure Reference](../../../guides/frontend/architecture/folder-structure.md) for complete directory layout.

## Import Patterns

See [Import Patterns Guide](../../../guides/frontend/architecture/import-patterns.md) for import rules and examples.

## Context & Providers

See [Context Provider Guide](../../../guides/frontend/architecture/context-providers.md) for implementation patterns and debugging.

## Related Documentation

- [Folder Structure Reference](../../../guides/frontend/architecture/folder-structure.md) – Complete directory layout
- [Import Patterns Guide](../../../guides/frontend/architecture/import-patterns.md) – Import rules by context
- [Context Provider Guide](../../../guides/frontend/architecture/context-providers.md) – Provider implementation & debugging
- [Screen Extraction Guide](../../../guides/frontend/component-refactoring/extract-component-to-screen.md) – How to create new screens
- [Testing Context Providers](../../../guides/testing/component-testing/context-provider-testing.md)
- [Context Provider/Hook Mismatch (Common Pitfall)](../../common-pitfalls/frontend-api/context-provider-mismatch.md)
- [Testing Best Practices](../../../guides/testing/fundamentals/testing-best-practices.md)
