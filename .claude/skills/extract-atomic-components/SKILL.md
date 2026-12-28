---
name: extract-atomic-components
description: Guides extracting React components with more than 60 lines of inline render logic into small, fully-typed, reusable dumb components with tests. Use when a component's JSX is large, repeated, or hard to test.
---

# Extract Atomic Dumb Components

Use when:

- A component has >60 lines of inline render logic
- Same rendering pattern appears in multiple places
- Component has nested conditional rendering or complex JSX
- You want to improve testability and reusability
- Goal is to have small, single-responsibility components

Process:

1. **Identify candidates:**
   - Search for repeated render patterns (loop through examples: buttons, cells, rows)
   - Look for `render: (_, record) => (...)` in table columns
   - Check for conditional blocks that could be separate components
   - Measure: >50 lines of render logic = extract candidate

2. **Extract to new component:**
   - Create component folder: `src/path/ComponentName/ComponentName.tsx`
   - Accept **all state as props** (no hooks except React.ReactNode)
   - No services, context, or business logic
   - No hooks (custom hooks allowed only for component-internal state)
   - Export interface: `ComponentNameProps`

3. **Type comprehensively:**
   - Every prop explicitly typed
   - No `any` types allowed
   - Optional props marked with `?`
   - Callback props: `onAction: (value) => void`

4. **Update consumers:**
   - Import from new component
   - Pass all necessary props
   - Remove inline render logic

5. **Create barrel exports:**
   - Component file: `ComponentName.tsx`
   - Component folder: `index.ts` (re-export)
   - Parent `components/index.ts` (re-export all)
   - Usage: `import { Component } from '../components'`

6. **Write unit tests (≥80% coverage):**
   - Props validation (all combinations)
   - Callback triggers
   - Conditional rendering
   - Edge cases (null, empty, undefined)

Output:

- New atomic dumb component (fully typed, testable, reusable)
- Updated consuming components (cleaner, smaller)
- Unit tests with comprehensive coverage
- Barrel export structure for easy imports
- Commit message documenting lines removed and impact
