---
paths:
  - "App/**"
---

# Component structure rules

## 6. Component Folder Structure

The full, machine-checked structure convention (frontend FE-1..7 and backend BE-1..3) lives in [`Docs/documentation/architecture/project-structure.md`](../../Docs/documentation/architecture/project-structure.md) and is enforced by `npm run lint:structure` (frontend) and `scripts/check_project_structure.py` (backend). The essentials:

- **Dedicated Directories**: Every UI component (screens, forms, dialogs, etc.) must reside in its own dedicated folder matching the component's name (e.g., `@screens/UserManagementScreen/components/CreateUserModal/`). Hooks, services, and context follow the same rule — each artifact gets its own folder inside its typed group (`hooks/useX/useX.ts`, `services/<domain>/xService/xService.ts`), with a barrel.
- **Component-scoped helpers**: Hooks, column builders and helpers that belong to one component go in `hooks/`, `utils/` or `columns/` subfolders of that component's folder, never as bare files beside the component. See [Component-helper placement](../../Docs/documentation/strategy/standards/component-helper-placement.md).
- **Backend test naming**: Backend tests are co-located and named `<Name>_test.py` (e.g. `item_service_test.py` beside `item_service.py`) — never a separate `tests/` directory. (Underscore, not a dot: a dotted `<Name>.test.py` would shadow the sibling module in Python's import system.)
- **Co-located Files**: The directory should contain the component file (`CreateUserModal.tsx`), its corresponding test file (if separate from the screen test, e.g., `CreateUserModal.test.tsx`), style files (`CreateUserModal.styles.ts` if applicable), and a clean export file (`index.ts`).
- **Clean Exports**: The `index.ts` must export the component (and optionally its props type) to keep import paths simple:
  ```typescript
  export { CreateUserModal } from './CreateUserModal'
  export type { CreateUserModalProps } from './CreateUserModal'
  ```
