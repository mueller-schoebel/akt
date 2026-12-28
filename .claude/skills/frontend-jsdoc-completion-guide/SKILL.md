---
name: frontend-jsdoc-completion-guide
description: Tracks JSDoc documentation completion status across the frontend codebase and provides copy-paste templates for components, services, contexts, and hooks. Use when adding missing JSDoc to existing frontend files.
---

# Frontend JSDoc Completion Guide

**Status:** 20/103 files documented (19% complete)
**Completed Sections:**

- ✅ Types: 8/8 (auth, block, customer, donator, draw, item, yearMetadata, index)
- ✅ Services: 9/9 (api, block, customer, donator, draw, export, deliveryMethod, item, yearMetadata)
- ✅ Hooks: 3/3 (useAuth, useAppContext, useYear)

**Remaining (83 files):**

- Contexts: 5 files (AppContext.tsx, AuthContext.tsx, YearContext.tsx, index files)
- Components: 54 files (screens/, shared/components/)
- Utils: 1 file (shared/utils/index.ts)
- Service Index files: 9 files (api/index.ts, block/index.ts, etc.)
- Shared component index files: 7 files

## Quick JSDoc Templates

### React Component Pattern

````typescript
/**
 * [Component Name] Component
 *
 * [Brief description of what component renders and its purpose].
 * [When to use it and any important constraints].
 *
 * @param props - Component props
 * @returns React element
 *
 * @example
 * ```tsx
 * <ComponentName prop1={value} onAction={handleAction} />
 * ```
 */
export function ComponentName(props: ComponentNameProps): React.ReactElement {
  // Implementation
}

/**
 * Props for [Component Name].
 *
 * @property {Type} propName - Description of what this prop does
 */
export interface ComponentNameProps {
  propName: Type
}
````

### Service Function Pattern

````typescript
/**
 * Brief description of what function does.
 *
 * [Longer description with context and behavior].
 *
 * @param {Type} paramName - Description
 * @returns {Promise<ReturnType>} Description of return value
 *
 * @throws {ErrorType} When this error occurs
 *
 * @example
 * ```typescript
 * const result = await functionName(param);
 * ```
 */
export async function functionName(paramName: Type): Promise<ReturnType> {
  // Implementation
}
````

### Context/Provider Pattern

````typescript
/**
 * [Context Name] module
 *
 * Global state management for [feature]. Provides [functionality] throughout the app.
 */

/**
 * Context type defining the shape of [context name].
 *
 * @property {Type} stateProp - Description
 * @property {() => Promise<void>} method - Description
 */
export interface ContextType {
  stateProp: Type
  method: () => Promise<void>
}

export const Context = createContext<ContextType | undefined>(undefined)

/**
 * Provider component for [Context Name].
 *
 * Wraps child components and provides [functionality].
 *
 * @param children - Child components
 * @returns Provider element
 *
 * @example
 * ```tsx
 * <ContextProvider>
 *   <App />
 * </ContextProvider>
 * ```
 */
export function ContextProvider({ children }: { children: React.ReactNode }): React.ReactElement {
  // Implementation
}
````

### Utility Function Pattern

````typescript
/**
 * Brief description of utility function.
 *
 * [Details about what it does and when to use it].
 *
 * @template T - Generic type description (if applicable)
 * @param {Type} param - Parameter description
 * @returns {ReturnType} Return value description
 *
 * @example
 * ```typescript
 * const result = utilityFunction(input);
 * ```
 */
export function utilityFunction<T>(param: Type): ReturnType {
  // Implementation
}
````

## Files Requiring Documentation

### Context Files (5)

- `shared/context/AppContext/AppContext.tsx` - Provider component
- `shared/context/AuthContext/AuthContext.tsx` - Provider component
- `shared/context/YearContext/YearContext.tsx` - Provider component
- `shared/context/AppContext/index.ts` - Re-exports
- `shared/context/AuthContext/index.ts` - Re-exports
- `shared/context/YearContext/index.ts` - Re-exports

### Shared Components (7 files core)

- `shared/components/FormActionButtons/FormActionButtons.tsx` - Button group component
- `shared/components/FormErrorAlert/FormErrorAlert.tsx` - Error display
- `shared/components/ListRenderers/*` - Data renderers (6 files)

### Screen Components (47 files)

Key areas:

- `screens/AuthScreen/` - Login/register (6 components)
- `screens/CustomerManagementScreen/` - Customer CRUD (4 components)
- `screens/DonatorManagementScreen/` - Donator CRUD (4 components)
- `screens/ItemManagementScreen/` - Item CRUD (7 components)
- `screens/DrawScreen/` - Draw process (12 components)
- `screens/YearMetadataScreen/` - Year config (2 components)
- Top-level screens (4 components)

### Utility & Index Files

- `shared/utils/index.ts` - Helper functions
- Service index files (9 re-exports)
- Component index files (7 re-exports)

## Batch Documentation Strategy

For efficiency, document in this order:

1. **Context files** (5) - Similar structure, quick
2. **Utility/Index files** (17) - Re-exports, minimal JSDoc
3. **Shared components** (7) - Reusable, well-defined
4. **Screen components** (47) - Largest batch, but formulaic

## Form Components Priority

These form components appear across screens and should be prioritized:

- `FormActionButtons` - Used in every form
- `FormErrorAlert` - Error handling
- `CustomerForm`, `DonatorForm`, `ItemForm` - Core CRUD forms
- `WinningNumberForm` - Customer sub-form
- `YearMetadataManager` - Configuration form

## Important Notes

- All components have TypeScript props interfaces (document these)
- Service functions follow standard CRUD/API patterns (use service template)
- Contexts manage state using reducer pattern (document both context + provider)
- Index files are re-exports (brief JSDoc pointing to implementations)
- Screen components are containers (document page-level behavior, not React details)

## Next Steps After Core Documentation

1. Run TypeScript compiler to verify no type errors
2. Verify IDE shows JSDoc on hover
3. Consider adding `@category` tags for better IDE organization:
   ```typescript
   /**
    * @category Components
    * Component description...
    */
   ```

## Integration with Tests

Once JSDoc is complete:

- Tests should validate that JSDoc @param/@returns match actual signatures
- Verify examples in JSDoc are syntactically valid (linters can check this)
- Ensure deprecation warnings (@deprecated) are documented in test coverage
