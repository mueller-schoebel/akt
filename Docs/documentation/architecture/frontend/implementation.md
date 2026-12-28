# Frontend Architecture & Features

**TL;DR**: React/TypeScript frontend uses Component-Service-Context pattern. Tech stack: React 19.2.0, TypeScript 5.9.3, Vite 7.1.9. Features: JWT auth with token refresh, protected routes, global AuthContext. See [Architecture Principles](architecture.md) for design philosophy and [Frontend Setup](../../../guides/setup/frontend/frontend-setup.md) for setup instructions.

## Tech Stack Versions

| Component      | Version | Purpose                 |
| -------------- | ------- | ----------------------- |
| **React**      | 19.2.0  | UI framework            |
| **TypeScript** | 5.9.3   | Type safety             |
| **Vite**       | 7.1.9   | Build tool & dev server |
| **Axios**      | 1.12.2  | HTTP client             |
| **Vitest**     | 3.0.3   | Unit testing            |

## Architecture Pattern

**Component → Context → Service → Backend**

Three-layer pattern:

1. **Components** — UI layer (Login, Register, Dashboard)
   - Handles user interactions
   - Displays data from contexts
   - Minimal business logic

2. **Contexts** — State management (AuthContext, AppContext)
   - Global auth state (user, token, login status)
   - Share auth across components (avoid prop-drilling)
   - Pre-loaded via Layout wrapper

3. **Services** — API layer (apiService)
   - Encapsulates HTTP calls (Axios)
   - Token management & refresh logic
   - Error handling before components

## Key Features

### AuthContext

Global authentication state with login/logout/refresh:

```typescript
{
  user: User | null,
  isAuthenticated: boolean,
  token: string | null,
  login(username, password): Promise,
  logout(): void,
  refreshToken(): Promise
}
```

Automatically refreshes expired tokens on API calls.

### Protected Routes

Route-level access control via `ProtectedRoute` component:

- Redirects unauthenticated users to login
- Automatically refreshes token if expired
- Preserves redirect destination for post-login redirect

### Auto Token-Refresh

JWT token lifecycle management:

- Detect expired tokens on API 401 responses
- Automatically refresh without user action
- Retry original request with new token
- Fall back to login on refresh failure

### Path Aliasing

Simplified imports using `@/` alias:

```typescript
// Instead of:
import { Button } from '../../../components/Button'

// Use:
import { Button } from '@/components/Button'
```

Configured in `vite.config.ts` and `tsconfig.json`.

### TypeScript

Strict type checking across codebase:

- All props required unless explicitly optional
- API response types for backend contracts
- Utility types for common patterns (Omit, Pick, etc.)

## Folder Structure

```text
App/Frontend/
├── src/
│   ├── components/      # UI components (Login, Register, etc.)
│   ├── pages/          # Page components (layouts)
│   ├── contexts/       # React Context providers (AuthContext)
│   ├── services/       # API services (apiService)
│   ├── types/          # TypeScript types (auth.ts, api.ts)
│   ├── hooks/          # Custom hooks (useAuth, etc.)
│   ├── utils/          # Helper functions
│   ├── styles/         # Global CSS/Tailwind
│   ├── App.tsx         # Root component
│   └── main.tsx        # Entry point (React.createRoot)
├── public/             # Static assets (favicon, images)
├── index.html          # Entry HTML
├── vite.config.ts      # Vite configuration
├── tsconfig.json       # TypeScript configuration
└── package.json        # Dependencies
```

## Testing Strategy

- **Unit tests** — Vitest for components & services
- **Integration tests** — Test component + context interaction
- **Mock backend** — Mock API calls in tests
- See [Testing Guide](../../../guides/testing/fundamentals/integration/frontend-integration-testing.md) for details

## References

- [Frontend Setup](../../../guides/setup/frontend/frontend-setup.md)
- [Frontend Troubleshooting](../../../guides/setup/frontend/frontend-troubleshooting.md)
- [Testing Guide](../../../guides/testing/fundamentals/integration/frontend-integration-testing.md)
- [Architecture Principles](architecture.md)
