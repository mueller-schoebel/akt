# Frontend Folder Structure Reference

> [!IMPORTANT]
> **Strict Component Folder Structure**:
> Every UI component must reside in its own dedicated subdirectory matching the component name (e.g., `components/CreateUserModal/CreateUserModal.tsx`), along with its respective tests, styles, and an `index.ts` barrel file. Placing component files directly under a parent `components/` directory is **not allowed**.

Complete directory layout of the three-layer architecture.

## Complete Structure

```text
src/
├── screens/                          # Layer 1: Feature screens
│   ├── AuthScreen/
│   ├── CustomerManagementScreen/
│   ├── DonatorManagementScreen/
│   ├── ItemManagementScreen/
│   ├── DrawScreen/
│   ├── YearMetadataScreen/
│   └── index.ts                      # Barrel: export { AuthScreen, ... }
│
├── components/                       # Layer 2: Reusable UI
│   ├── EntityList/
│   ├── ExportButton.tsx
│   ├── YearSelector/
│   ├── Tabs/Welcome/
│   └── index.ts
│
├── shared/                           # Layer 3: Infrastructure
│   ├── context/
│   │   ├── AuthContext/
│   │   ├── YearContext/
│   │   ├── AppContext/
│   │   └── index.ts
│   ├── services/
│   │   ├── api/
│   │   ├── item/
│   │   ├── customer/
│   │   ├── donator/
│   │   ├── draw/
│   │   ├── yearMetadata/
│   │   └── index.ts
│   ├── hooks/
│   │   ├── useAuth.ts
│   │   ├── useYear.ts
│   │   └── index.ts
│   ├── types/
│   │   ├── auth.ts
│   │   ├── item.ts
│   │   ├── customer.ts
│   │   ├── draw.ts
│   │   └── index.ts
│   ├── utils/
│   │   └── index.ts
│   └── components/
│
├── assets/                           # Static resources
├── tests/                            # Test setup
├── App.tsx                           # Root (providers + tabs)
└── main.tsx                          # Entry point
```

## Screen Folder Pattern

Each screen follows this structure:

```text
src/screens/{ScreenName}/
├── {ScreenName}.tsx              # Wrapper component
├── components/
│   ├── {Component1}/
│   │   ├── {Component1}.tsx
│   │   └── index.ts
│   ├── {Component2}/
│   │   ├── {Component2}.tsx
│   │   └── index.ts
│   └── index.ts                  # Barrel: export all
└── index.ts                      # Barrel: export screen
```

### Example: ItemManagementScreen

```text
src/screens/ItemManagementScreen/
├── ItemManagementScreen.tsx
├── components/
│   ├── ItemList/
│   │   ├── ItemList.tsx
│   │   └── index.ts
│   ├── ItemForm/
│   │   ├── ItemForm.tsx
│   │   └── index.ts
│   └── index.ts
└── index.ts
```

## Shared/ Layer Detail

Each domain in `services/` follows the same pattern:

```text
src/shared/services/item/
├── itemService.ts            # Main service file
├── itemService.test.ts       # Tests (optional)
└── index.ts                  # Barrel: export { itemService }
```

## Related Documentation

- [Extract Component to Screen](../component-refactoring/extract-component-to-screen.md)
- [Frontend Architecture Overview](../../../documentation/architecture/frontend/architecture.md)
